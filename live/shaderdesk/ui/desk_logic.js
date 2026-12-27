/* desk_logic.js — pure helpers for the Desk panel (no DOM): which control sections apply to the sources in use,
   shader search/ranking for the picker, value units. Tested in ui/test/desk_logic.test.js. */
(function (root) {
  'use strict';
  const Rank = typeof module !== 'undefined' ? require('./shader_rank.js') : root.ShaderRank;

  /* Which deck/layer sources use each section of controls. A section not listed here is "always relevant". */
  const GROUP_SOURCES = {
    'Shader': ['neon', 'particles'],
    'Channels': ['neon'],
    '3D object': ['object', 'text'],
    '3D text': ['text'],
    'Image and video': ['texture', 'live'],
    'Sprite': ['sprite'],
    'Transformation': ['object', 'text'],
  };
  const SOURCE_LABELS = {
    neon: 'Shader', texture: 'Image', object: '3D object', text: '3D text', grid: 'Grid', live: 'Video',
    sprite: 'Sprite', particles: 'Particles',
  };
  /* Sections that are always on show, first. */
  const CORE = ['Decks', 'Mix', 'Global'];
  /* Final-output tuning: collapsed until opened, and kept out of the basic view (Projection has its own panel). */
  const OUTPUT_TUNING = ['Color', 'Margin', 'Crop', 'Projection'];
  const ADVANCED = ['Channels'].concat(OUTPUT_TUNING);
  const UNITS = { rotX: '°', rotY: '°', rotZ: '°', luz: '°' };

  const listJoin = (items, word) => items.length < 2 ? items.join('') : items.slice(0, -1).join(', ') + ' ' + word + ' ' + items[items.length - 1];

  /* Sources currently in use: {sourceId: ['Deck A', ...]}. In layers mode these are the visible layers. */
  function usedSources(state) {
    const used = {};
    const add = (source, by) => { if (source) (used[source] ||= []).push(by); };
    const render = state && state.render;
    if (render && render.modo === 'layers') {
      for (const layer of (state.activeLayers || [])) if (layer.enabled !== false) add(layer.source, layer.name || 'a layer');
    } else {
      const values = (state && state.values) || {};
      add(values.deckA || (render && render.decks && render.decks.A && render.decks.A.activa), 'Deck A');
      add(values.deckB || (render && render.decks && render.decks.B && render.decks.B.activa), 'Deck B');
    }
    return used;
  }

  /* Description of a section for the given sources in use.
     {tier, used, hint}: tier orders the sections (lower first); used false means "collapsed unless the user opens it". */
  function groupInfo(group, used, layers) {
    const wanted = GROUP_SOURCES[group];
    const advanced = ADVANCED.includes(group);
    if (CORE.includes(group)) return { tier: CORE.indexOf(group), used: true, hint: '', advanced };
    // The tiles at the top show the useful ones; the full list waits until it is asked for.
    if (group === 'Post-processing') return { tier: 50, used: false, hint: 'All effects, one slider each', advanced };
    if (OUTPUT_TUNING.includes(group)) return { tier: 90, used: false, hint: 'Output adjustment — usually set once per venue', advanced };
    if (group === 'Title') return { tier: 80, used: false, hint: 'Where the small title in the corner sits', advanced };
    if (!wanted) return { tier: 60, used: true, hint: '', advanced };
    const by = [];
    for (const source of wanted) for (const name of used[source] || []) if (!by.includes(name)) by.push(name);
    if (by.length) return { tier: 10 + Object.keys(GROUP_SOURCES).indexOf(group), used: true, hint: 'In use: ' + by.join(', '), advanced };
    const names = wanted.map(source => SOURCE_LABELS[source] || source);
    const where = layers ? 'a layer uses' : 'a deck is set to';
    return { tier: 70 + Object.keys(GROUP_SOURCES).indexOf(group), used: false, hint: 'Used when ' + where + ' ' + listJoin(names, 'or'), advanced };
  }

  /* Unit text shown after a value: the schema's own `unit` first, then a few known ones. */
  const unitFor = (key, spec) => (spec && spec.unit) || UNITS[key] || '';

  /* ---- shader picker ---- */
  const BUILTIN = { id: 'neon', title: 'Neon', cost: 'low', runnable: true, builtin: true, author: 'kuboshow', controls: {} };
  const withBuiltin = shaders => (shaders || []).some(s => s.id === BUILTIN.id) ? shaders : [BUILTIN].concat(shaders || []);

  /* Filter and order the shaders for the picker.
     opts: {query, cost, knobs, recent: [id...], favs: Set|array, only: '' | 'recent' | 'favs', current: id,
            builtin: false to take the list as it is, curated: Set, plain: Set, words: Map id -> words a search finds it by}
     Base order is ShaderRank's (made for this desk, named knobs, ...); current, recent, favourites and curated ones go
     above it, and the ones with nothing to see in their picture (plain) go last. */
  function rankShaders(shaders, opts) {
    const o = opts || {};
    const recent = o.recent || [];
    const favs = new Set(o.favs || []);
    const tokens = String(o.query || '').toLowerCase().split(/\s+/).filter(Boolean);
    const curated = o.curated || new Set(), plain = o.plain || new Set(), words = o.words || new Map();
    const out = [];
    for (const shader of o.builtin === false ? shaders || [] : withBuiltin(shaders)) {
      if (o.cost && shader.cost !== o.cost) continue;
      if (o.knobs && !Rank.knobCount(shader)) continue;
      if (o.only === 'recent' && !recent.includes(shader.id)) continue;
      if (o.only === 'favs' && !favs.has(shader.id)) continue;
      let score = 0;
      if (tokens.length) {
        const title = String(shader.title || shader.id).toLowerCase();
        const rest = (String(shader.author || '') + ' ' + shader.id).toLowerCase();
        let ok = true;
        for (const token of tokens) {
          if (title.startsWith(token)) score += 0;
          else if (title.includes(' ' + token)) score += 1;
          else if (title.includes(token)) score += 2;
          else if ((' ' + (words.get(shader.id) || '')).includes(' ' + token)) score += 3;
          else if (rest.includes(token)) score += 4;
          else { ok = false; break; }
        }
        if (!ok) continue;
      }
      const r = recent.indexOf(shader.id);
      // Without a query: current first, then recent (newest first), favourites, curated, then the default order.
      const rank = shader.id === o.current ? 0 : r >= 0 ? 1 : favs.has(shader.id) ? 2 : curated.has(shader.id) ? 3 : 4;
      const last = rank > 2 && plain.has(shader.id) ? 1 : 0;      // what the operator used or starred stays up
      out.push({ shader, score, rank, last, recentAt: r < 0 ? 1e9 : r });
    }
    const base = (a, b) => Rank.compare(a.shader, b.shader);
    out.sort(tokens.length
      ? (a, b) => a.last - b.last || a.score - b.score || a.rank - b.rank || a.recentAt - b.recentAt || base(a, b)
      : (a, b) => a.last - b.last || a.rank - b.rank || a.recentAt - b.recentAt || base(a, b));
    return out.map(item => item.shader);
  }

  /* New "recently used" list after picking `id` (newest first, no duplicates, at most `max`). */
  const pushRecent = (recent, id, max = 12) => [id].concat((recent || []).filter(x => x !== id)).slice(0, max);

  /* A random look on the current shader: its knobs, the hue and at most one effect. `taken` are the controls
     that an input or a track already moves, left alone. Strobe is never picked. */
  const LOOK_EFFECTS = ['bloom', 'aberration', 'kaleidoscope', 'feedback', 'ink_edges', 'screen_print', 'stipple', 'duotone', 'thermal',
    'mirror', 'swirl', 'ripple', 'fluted', 'vhs', 'crt', 'led_wall', 'neon_edges', 'posterize', 'solarize', 'hologram'];
  function randomLook(schema, taken = [], random = Math.random) {
    const patch = {}, skip = new Set(taken);
    const put = (key, value) => { if (schema[key] && !skip.has(key)) patch[key] = Math.round(value * 100) / 100; };
    for (const knob of ['mando1', 'mando2', 'mando3', 'mando4']) put(knob, random());
    if (schema.hue) put('hue', schema.hue.min + random() * (schema.hue.max - schema.hue.min));
    const known = LOOK_EFFECTS.filter(key => schema[key]);
    const chosen = random() < 0.65 ? known[Math.floor(random() * known.length)] : null;
    for (const key of known) put(key, key === chosen ? 0.3 + random() * 0.5 : 0);
    return patch;
  }

  const api = { randomLook, GROUP_SOURCES, SOURCE_LABELS, usedSources, groupInfo, unitFor, rankShaders, pushRecent, withBuiltin, BUILTIN };
  if (typeof module !== 'undefined') module.exports = api;
  else root.DeskLogic = api;
})(typeof window !== 'undefined' ? window : globalThis);
