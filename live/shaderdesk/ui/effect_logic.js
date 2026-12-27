/* effect_logic.js — pure rules of the effect tiles and of the links that move a control: what each tile drives, how
   strong it is, which links move a control without anybody touching it, and their names. No DOM; tested in
   ui/test/effect_logic.test.js. */
(function (root) {
  'use strict';

  /* One tile: the effects it drives (the first one says whether it is on; the others follow at a share of the
     strength) and the strength it starts with, chosen on output pictures. The names are the ones of the Play pads. */
  const tile = (id, label, params, start) => ({ id, label, params, start });
  const TILES = [
    tile('glow', 'Glow', { bloom: 1 }, .8),
    tile('glitch', 'Glitch', { glitch: 1, aberration: .7 }, .8),
    tile('kaleido', 'Kaleido', { kaleidoscope: 1 }, 1),       // below 1 it is a half-folded picture
    tile('mirror', 'Mirror', { mirror: 1 }, 1),               // the same
    tile('swirl', 'Swirl', { swirl: 1 }, .6),
    tile('trails', 'Trails', { feedback: 1 }, .85),
    tile('pixels', 'Pixels', { pixelate: 1 }, .2),            // already blocky: 13 px squares at 800x600
    tile('heat', 'Heat', { thermal: 1 }, .8),
    tile('neon', 'Neon edges', { neon_edges: 1 }, .8),
    tile('led', 'LED wall', { led_wall: 1 }, .7),
    tile('ripple', 'Ripple', { ripple: 1 }, .7),
    tile('strobe', 'Strobe', { strobe: 1 }, .8),
  ];
  /* "To the beat": an oscillator that starts high on every beat and falls to this share of the strength. */
  const BEAT = { wave: 'ramp', beats: 1, floor: .1 };
  const MIN_STRENGTH = .05;
  const clamp = v => Math.min(1, Math.max(0, v));
  const round = v => Math.round(v * 100) / 100;

  /* The links that drive the picture now: the show's, and on top the ones of the scene on air (show.py
     _input_bindings). */
  function links(state) {
    const show = state.show || {};
    const current = state.scene && state.scene.current;
    const scene = current && (show.scenes || []).find(s => s.name === current);
    if (!scene || !scene.bindings) return (show.bindings || []).slice();
    const taken = new Set(scene.bindings.map(b => b.param));
    return (show.bindings || []).filter(b => !taken.has(b.param)).concat(scene.bindings);
  }
  const linkFor = (state, param) => links(state).find(b => b.param === param) || null;

  /* Sources that move a control with nobody touching anything; a MIDI knob or a button only moves it when used. */
  const selfMoving = source => /^(lfo\.|clock\.|audio\.|camera\.)/.test(String(source || ''));

  const lfoOf = (state, source) => {
    const m = /^lfo\.(\d)$/.exec(source || '');
    const lfos = (state.show && state.show.tempo && state.show.tempo.lfos) || [];
    return m ? lfos.find(l => l.id === Number(m[1])) || null : null;
  };
  const onBeat = (state, source) => {
    if (source === 'clock.beat' || source === 'clock.bar') return true;
    const lfo = lfoOf(state, source);
    return !!lfo && lfo.beats <= BEAT.beats;
  };

  /* A link in plain words: {short, long}. `describe` is InputsLogic.describe, for the names of the inputs. */
  function linkName(state, source, describe) {
    const family = String(source).split('.')[0];
    const lfo = lfoOf(state, source);
    const every = lfo ? (lfo.beats === 1 ? 'every beat' : 'every ' + lfo.beats + ' beats') : '';
    if (onBeat(state, source)) return { short: 'On the beat', long: 'It jumps on every beat of the tempo clock' };
    if (family === 'lfo' || family === 'clock') {
      return { short: 'Moving by itself', long: 'It swings by itself with the tempo clock' + (every ? ', once ' + every : '') };
    }
    const name = describe ? describe(source).label : source;
    if (family === 'audio') return { short: 'Follows the sound: ' + name, long: 'It follows the sound (' + name + ')' };
    if (family === 'camera') return { short: 'Follows the camera', long: 'It follows the movement the camera sees' };
    return { short: 'Linked to ' + name, long: 'It follows ' + name + ': move it and this control moves' };
  }

  /* "It no longer …", for a link that moved a control by itself. */
  const ended = (state, source) => onBeat(state, source) ? 'jumps to the beat'
    : /^audio\./.test(source) ? 'follows the sound' : /^camera\./.test(source) ? 'follows the camera' : 'moves by itself';

  const stopText = (state, source) => onBeat(state, source) ? 'Stop jumping to the beat'
    : /^audio\./.test(source) ? 'Stop following the sound' : /^camera\./.test(source) ? 'Stop following the camera'
      : 'Stop moving by itself';

  /* What a tile shows, from the desk's state and nothing else: {on, strength, beat, link, track, others}. */
  function tileState(tileDef, state) {
    const names = Object.keys(tileDef.params);
    const primary = names[0];
    const link = linkFor(state, primary);
    const peak = name => {
      const bound = linkFor(state, name);
      if (bound && selfMoving(bound.source)) return Math.max(bound.low, bound.high);
      return Number(state.values[name]) || 0;
    };
    const level = peak(primary);
    return {
      on: level > .001,
      strength: round(clamp(level / tileDef.params[primary])),
      link,
      beat: !!link && onBeat(state, link.source),
      track: (state.show.tracks || []).some(t => names.includes(t.param)),
    };
  }

  /* {param: value} of a tile at a strength (0 = off). */
  const values = (tileDef, strength) => Object.fromEntries(
    Object.entries(tileDef.params).map(([name, share]) => [name, round(clamp(strength * share))]));

  /* The links of a tile to the beat, from `source`: high on the beat, then down. */
  const beatLinks = (tileDef, strength, source) => Object.entries(values(tileDef, strength))
    .map(([param, value]) => ({ source, param, low: value, high: round(value * BEAT.floor) }));

  /* A link with its range scaled so that its peak is `value`. */
  function rescale(link, value) {
    const peak = Math.max(link.low, link.high);
    const factor = peak > 0 ? value / peak : 0;
    return { ...link, low: round(clamp(peak > 0 ? link.low * factor : value)), high: round(clamp(link.high * factor)) };
  }

  /* Take out of `doc` (a copy of the show) the links of `params` that `matches` accepts, in the show and in the scene
     on air. Returns the removed links. */
  function unlink(doc, params, matches, sceneName) {
    const wanted = new Set(params), removed = [];
    const keep = list => list.filter(b => {
      const drop = wanted.has(b.param) && matches(b.source);
      if (drop) removed.push(b);
      return !drop;
    });
    if (doc.bindings) doc.bindings = keep(doc.bindings);
    const scene = (doc.scenes || []).find(s => s.name === sceneName);
    if (scene && scene.bindings) scene.bindings = keep(scene.bindings);
    return removed;
  }

  /* Effects that are on and that no tile shows. */
  function otherEffects(state, effects) {
    const shown = new Set(TILES.flatMap(t => Object.keys(t.params).slice(0, 1)));
    for (const t of TILES) if (tileState(t, state).on) for (const name of Object.keys(t.params)) shown.add(name);
    return effects.filter(name => !shown.has(name) && ((Number(state.values[name]) || 0) > .001 || !!linkFor(state, name)));
  }

  /* True when no drawn output shows the main picture, so the effects (which only touch it) cannot be seen. */
  function hidden(state) {
    const outputs = (state.show.outputs || []).filter(o => o.enabled !== false);
    return !!outputs.length && outputs.every(o => (o.zones || []).length
      && !o.zones.some(z => z.enabled !== false && (z.mode || 'scene') === 'scene'));
  }

  const api = { TILES, BEAT, MIN_STRENGTH, links, linkFor, selfMoving, onBeat, linkName, ended, stopText, tileState, values, beatLinks,
    rescale, unlink, otherEffects, hidden };
  if (typeof module !== 'undefined') module.exports = api;
  else root.EffectLogic = api;
})(typeof window !== 'undefined' ? window : globalThis);
