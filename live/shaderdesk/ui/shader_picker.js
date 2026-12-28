/* shader_picker.js — choosing a shader by trying it: the one chooser of the decks and of the surfaces. It keeps the
   picture of the wall in view, a tap puts the shader on at once, and it stays open until "Keep" or "Go back".
     App.shaderBrowser.open({title, current, only, onPick(id), onRevert(), context: 'deck' | 'zone' | 'act'})
     App.shaderPicker()   the Desk's button with the shader on the decks, which opens it (panel_mesa.js)
   Themes and the order of the shaders come from shader_tags.js (tools/make_shader_tags.py). */
(() => {
  'use strict';
  const L = DeskLogic, E = App.el;
  const RECENT_KEY = 'desk.shader.recent';
  const FAV_KEY = 'kuboshow.lib.favs';      // shared with the Library panel's stars
  const FILTER_KEY = 'desk.shader.filter';  // {query, theme}: the search of last time
  const CHUNK = 48;
  const COST_HELP = { low: 'Light on the GPU: smooth on the Raspberry Pi', medium: 'Medium GPU cost', high: 'Heavy: may drop frames on the Raspberry Pi' };
  const COST = { low: ['ok', 'low'], medium: ['warn', 'medium'], high: ['bad', 'high'] };

  const readJSON = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch (_) { return fallback; } };
  const readList = key => { const v = readJSON(key, []); return Array.isArray(v) ? v : []; };
  const write = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch (_) {} };

  App.addCSS(`
    .desk-shader { display: flex; align-items: center; gap: .8rem; padding: .6rem .8rem; margin-bottom: .75rem; }
    .desk-shader-label { color: var(--amber); font-size: var(--t12); font-weight: 700; letter-spacing: 2px; text-transform: uppercase; }
    .desk-shader-btn {
      display: flex; align-items: center; gap: .75rem; flex: 1 1 auto; min-width: 0; min-height: calc(56px*(.4 + .6*var(--sp))); padding: 4px 10px 4px 4px;
      background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); color: var(--text);
      font: inherit; text-align: left; cursor: pointer;
    }
    .desk-shader-btn:hover { border-color: var(--accent-d); }
    .desk-shader-thumb, .desk-pick-thumb { background: linear-gradient(135deg, #12806c, #3a1d5a 60%, #ff4fa3); object-fit: cover; display: block; }
    .desk-shader-thumb { width: 80px; height: 45px; border-radius: var(--r-xs); flex: none; }
    .desk-shader-name { font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
    .desk-shader-sub { display: block; color: var(--dim); font-size: var(--t11); font-weight: 400; }
    .desk-shader-btn .chip { flex: none; }
    .desk-shader-change { margin-left: auto; color: var(--accent); font-size: var(--t12); white-space: nowrap; flex: none; }
    @media (max-width: 600px) {
      .desk-shader { flex-wrap: wrap; gap: .4rem; }
      .desk-shader-label { flex: 1 0 100%; }
      .desk-shader-change { display: none; }
    }

    dialog.desk-pick {
      width: min(1200px, calc(100vw - 24px)); max-width: none; height: min(800px, calc(100dvh - 24px)); max-height: none;
      padding: 0; overflow: hidden; background: var(--panel); color: var(--text); border: 1px solid var(--line); border-radius: var(--r);
    }
    dialog.desk-pick::backdrop { background: var(--scrim,#000b); }
    dialog.desk-pick[open] { display: grid; grid-template-columns: 400px minmax(0, 1fr); grid-template-rows: minmax(0, 1fr) auto;
      grid-template-areas: 'side main' 'foot main'; }
    .desk-pick-side { grid-area: side; display: flex; flex-direction: column; gap: .5rem; min-height: 0; overflow: auto; padding: .8rem .9rem; }
    .desk-pick-title { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 .6rem; }
    .desk-pick-title h2 { margin: 0; }
    .desk-pick-title span { color: var(--dim); font-size: var(--t12); }
    .desk-pick-stage { position: relative; flex: none; aspect-ratio: 16 / 9; width: 100%; background: #000; border: 1px solid var(--line);
      border-radius: var(--r-sm); overflow: hidden; }
    .desk-pick-stage img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
    .desk-pick-stage p { position: absolute; top: 40%; width: 100%; margin: 0; text-align: center; color: var(--dim); font-size: var(--t12); }
    .desk-pick-now { display: flex; align-items: center; flex-wrap: wrap; gap: .3rem .6rem; }
    .desk-pick-now b { flex: 1 1 8rem; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .desk-pick-now .btn { min-width: var(--touch); min-height: var(--touch); font-size: var(--t17); }
    .desk-pick-now .btn[aria-pressed="true"] { color: var(--amber); border-color: var(--amber-d); }
    .desk-pick-notes { display: grid; gap: .35rem; }
    .desk-pick-notes:empty { display: none; }
    .desk-pick-note { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .6rem; padding: .35rem .6rem; font-size: var(--t12);
      line-height: 1.35; background: var(--warn-bg); color: var(--amber); border: 1px solid var(--amber-d); border-radius: var(--r-sm); }
    .desk-pick-note .btn { min-height: var(--touch); }
    .desk-pick-main { grid-area: main; display: flex; flex-direction: column; min-height: 0; min-width: 0; border-left: 1px solid var(--line); }
    .desk-pick-tools { display: grid; grid-template-columns: minmax(0, 1fr); gap: .45rem; padding: .7rem .8rem .5rem; border-bottom: 1px solid var(--line); }
    .desk-pick-search { width: 100%; box-sizing: border-box; min-height: var(--touch); font-size: var(--t15); background: var(--field); color: var(--text);
      border: 1px solid var(--line); border-radius: var(--r-sm); padding: 6px 10px; }
    .desk-pick-chips { display: flex; flex-wrap: wrap; gap: .4rem; }
    .desk-pick-chips .btn { flex: none; min-height: var(--touch); border-radius: 99px; padding: 2px 13px; font-size: var(--t13); }
    .desk-pick-chips .btn[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
    .desk-pick-body { flex: 1 1 auto; overflow: auto; overscroll-behavior: contain; padding: .6rem .8rem .9rem; }
    .desk-pick-count { display: flex; align-items: center; gap: .6rem; margin: 0 0 .4rem; color: var(--dim); font-size: var(--t12); }
    .desk-pick-count .btn { min-height: var(--touch); }
    .desk-pick-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: .55rem; align-items: start; }
    .desk-pick-card { position: relative; display: flex; flex-direction: column; min-width: 0; padding: 0; overflow: hidden; text-align: left;
      background: var(--panel2); border: 2px solid var(--line); border-radius: var(--r-sm); color: var(--text); font: inherit; cursor: pointer; }
    .desk-pick-card:hover { border-color: var(--accent-d); }
    .desk-pick-card[aria-current="true"] { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }
    .desk-pick-card:disabled { opacity: .45; cursor: not-allowed; }
    .desk-pick-thumb { width: 100%; height: auto; aspect-ratio: 16 / 9; }
    .desk-pick-name { padding: 4px 6px 6px; font-size: var(--t12); font-weight: 600; line-height: 1.25; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .desk-pick-card[aria-current="true"] .desk-pick-name { background: var(--accent); color: var(--accent-ink); }
    .desk-pick-card .chip { position: absolute; top: 4px; right: 4px; padding: 0 6px; background: var(--warn-bg); font-size: var(--t10); }
    .desk-pick-star { position: absolute; top: 3px; left: 6px; color: var(--amber); text-shadow: 0 0 4px #000; }
    .desk-pick-empty { grid-column: 1 / -1; padding: 1.5rem 0; text-align: center; color: var(--dim); }
    .desk-pick-more { margin: .9rem auto 0; display: flex; min-height: var(--touch); }
    .desk-pick-foot { grid-area: foot; display: grid; grid-template-columns: 1fr 1fr; gap: .6rem; padding: .6rem .9rem .8rem; }
    .desk-pick-foot .btn { min-height: calc(var(--touch) + 4px); justify-content: center; font-weight: 700; }

    @media (max-width: 900px) {
      dialog.desk-pick { width: 100vw; height: 100dvh; border: 0; border-radius: 0; }
      dialog.desk-pick[open] { display: flex; flex-direction: column; }
      .desk-pick-side { flex: none; max-height: 48dvh; gap: .35rem; padding: .5rem .6rem; }
      .desk-pick-stage { width: auto; height: 22dvh; align-self: center; max-width: 100%; }
      .desk-pick-main { flex: 1 1 auto; border-left: 0; border-top: 1px solid var(--line); }
      .desk-pick-tools { padding: .4rem .6rem; }
      .desk-pick-chips { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
      .desk-pick-chips::-webkit-scrollbar { display: none; }
      .desk-pick-body { padding: .4rem .6rem .7rem; }
      .desk-pick-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .4rem; }
      .desk-pick-foot { padding: .4rem .6rem calc(.5rem + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); }
    }
    @media (max-height: 500px) and (max-width: 900px) {
      .desk-pick-stage { height: 30dvh; }
    }
  `);

  const thumb = (shader, cls) => shader.thumbnail
    ? E('img', { class: cls, src: shader.thumbnail, alt: '', loading: 'lazy', width: 320, height: 180,
      onerror: event => event.target.removeAttribute('src') })
    : E('div', { class: cls });
  const notMeasured = shader => (shader.measured === false ? 'Not measured on the Pi' : '');

  /* The shaders of the chooser: the ones measured or imported, and the ones that follow the outlines of the zones. */
  let shaderList = null;
  App.on('shaders', () => { shaderList = null; });
  function load() {
    if (!shaderList) {
      shaderList = fetch('/api/shaders').then(res => res.json()).then(data => [...(data.shaders || []),
        ...(data.unmeasured || []).filter(item => item.follows_contours || item.uses_camera)].filter(item => /^[\w-]{1,64}$/.test(item.id)))
        .catch(() => { shaderList = null; return []; });
    }
    return shaderList;
  }

  const tags = () => (typeof ShaderTags !== 'undefined' ? ShaderTags : { themes: [], first: [], last: [] });
  const rankTags = () => {
    const { themes, first, last } = tags(), words = new Map();
    for (const theme of themes) for (const id of theme.shaders) words.set(id, (words.get(id) || '') + ' ' + theme.words);
    return { words, curated: new Set(first), plain: new Set(last) };
  };

  /* ------------------------------------------------------------------ the chooser */
  let dialog, ui, shaders = [], ranked = [], shown = CHUNK, job = null, filter = { query: '', theme: '' };
  let knownNotes = '', ownPreview = false, previewOff = 0, previewVersion = 0;

  const restricted = () => !!(job && job.only);
  const byId = id => L.withBuiltin(shaders).find(s => s.id === id) || { id, title: id };
  const titleOf = id => (id ? byId(id).title || id : 'No shader yet');
  const changed = () => job.chosen !== job.initial || !!job.deckBefore;

  function chips() {
    const themes = tags().themes.map(t => [t.id, t.label]);
    return [['favs', '★ Favorites'], ['recent', 'Recent'], ...themes, ['walls', 'Around windows'], ['knobs', 'With knobs']];
  }

  function build() {
    const search = E('input', {
      type: 'search', class: 'desk-pick-search', placeholder: 'Search: fire, water, snow, a name…', 'aria-label': 'Find a shader',
      autocomplete: 'off', spellcheck: false,
      oninput: App.debounce(() => { filter.query = search.value; refilter(); }, 150),
      onkeydown: event => {
        if (event.key === 'ArrowDown') { event.preventDefault(); focusCard(0); }
        else if (event.key === 'Enter') { event.preventDefault(); if (ranked[0]) pick(ranked[0]); search.blur(); }
      },
    });
    ui = {
      search,
      heading: E('h2', { id: 'desk-pick-title' }),
      image: E('img', { alt: 'What the wall shows', hidden: true, onload: () => { ui.image.hidden = false; ui.waiting.hidden = true; } }),
      waiting: E('p', {}, 'Turning on the picture…'),
      name: E('b', { role: 'status' }),
      star: E('button', { type: 'button', class: 'btn', onclick: () => toggleFavorite() }, '★'),
      cost: App.cost.badge(),
      notes: E('div', { class: 'desk-pick-notes' }),
      chips: E('div', { class: 'desk-pick-chips', role: 'group', 'aria-label': 'Themes' }),
      count: E('p', { class: 'desk-pick-count' }),
      grid: E('div', { class: 'desk-pick-grid', onkeydown: gridKeys }),
      more: E('button', { type: 'button', class: 'btn desk-pick-more', onclick: () => { shown += CHUNK; paint(false); } }, 'Show more'),
      back: E('button', { type: 'button', class: 'btn', onclick: () => goBack() }, 'Go back'),
      keep: E('button', { type: 'button', class: 'btn pri', onclick: () => dialog.close() }, 'Keep'),
    };
    for (const [id, label] of chips()) {
      ui.chips.append(E('button', { type: 'button', class: 'btn', 'data-chip': id, 'aria-pressed': 'false',
        onclick: () => { filter.theme = filter.theme === id ? '' : id; refilter(); } }, label));
    }
    ui.body = E('div', { class: 'desk-pick-body' }, ui.count, ui.grid, ui.more);
    dialog = E('dialog', { class: 'dlg desk-pick', 'aria-labelledby': 'desk-pick-title', tabindex: '-1' },
      E('div', { class: 'desk-pick-side' },
        E('div', { class: 'desk-pick-title' }, ui.heading, E('span', {}, 'A tap puts it on the wall at once')),
        E('div', { class: 'desk-pick-stage' }, ui.waiting, ui.image),
        E('div', { class: 'desk-pick-now' }, ui.name, ui.cost, ui.star),
        ui.notes),
      E('div', { class: 'desk-pick-main' }, E('div', { class: 'desk-pick-tools' }, search, ui.chips), ui.body),
      E('div', { class: 'desk-pick-foot' }, ui.back, ui.keep));
    dialog.addEventListener('close', closed);
    dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });   // backdrop
    document.body.append(dialog);
  }

  /* ---- the list ---- */
  const cards = () => [...ui.grid.querySelectorAll('.desk-pick-card')];
  function focusCard(index) {
    const list = cards();
    const card = list[Math.max(0, Math.min(list.length - 1, index))];
    if (card) card.focus();
  }
  function gridKeys(event) {
    const list = cards(), i = list.indexOf(document.activeElement);
    if (i < 0) return;
    const cols = list.filter(c => c.offsetTop === list[0].offsetTop).length || 1;
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, ArrowDown: i + cols, ArrowUp: i - cols, Home: 0, End: list.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    if (next < 0) { ui.search.focus(); return; }
    if (next >= list.length && shown < ranked.length) { shown += CHUNK; paint(false); }
    focusCard(next);
  }

  function refilter() {
    if (!restricted()) write(FILTER_KEY, filter);
    shown = CHUNK;
    const theme = filter.theme, own = theme === 'favs' || theme === 'recent' ? theme : '';
    const members = tags().themes.find(t => t.id === theme);
    let list = L.withBuiltin(shaders);
    if (job.only) list = shaders.filter(job.only);
    else if (job.context !== 'deck') list = shaders;               // a surface has no built-in shader
    // The shaders that draw around the windows are for surfaces: nobody measured them over the whole picture.
    else list = list.filter(s => s.measured !== false);
    if (members) { const wanted = new Set(members.shaders); list = list.filter(s => wanted.has(s.id)); }
    else if (theme === 'walls') list = list.filter(s => s.follows_contours);
    ranked = L.rankShaders(list, { query: filter.query, only: own, knobs: theme === 'knobs', recent: readList(RECENT_KEY),
      favs: readList(FAV_KEY), current: job.chosen, builtin: false, ...rankTags() });
    for (const button of ui.chips.children) button.setAttribute('aria-pressed', String(button.dataset.chip === theme));
    paint(true);
  }

  function paint(reset) {
    const favs = new Set(readList(FAV_KEY));
    const from = reset ? 0 : ui.grid.children.length;
    if (reset) { ui.grid.replaceChildren(); ui.body.scrollTop = 0; }
    for (const shader of ranked.slice(from, shown)) {
      const dead = !shader.runnable && !shader.builtin;
      const title = shader.title || shader.id;
      const heavy = shader.cost && shader.cost !== 'low';
      ui.grid.append(E('button', {
        type: 'button', class: 'desk-pick-card', disabled: dead, 'data-id': shader.id,
        title: [title, shader.author ? 'by ' + shader.author : '', notMeasured(shader), heavy ? COST_HELP[shader.cost] : '']
          .filter(Boolean).join(' · '),
        'aria-label': title + (heavy ? ', heavy for the Pi' : '') + (dead ? ', not runnable' : ''),
        onclick: () => pick(shader),
      }, thumb(shader, 'desk-pick-thumb'), heavy ? E('span', { class: 'chip warn' }, 'Heavy') : null,
      favs.has(shader.id) ? E('span', { class: 'desk-pick-star', 'aria-hidden': 'true' }, '★') : null,
      E('span', { class: 'desk-pick-name' }, title)));
    }
    mark();
    if (!ranked.length) {
      ui.grid.replaceChildren(E('div', { class: 'desk-pick-empty' }, shaders.length ? 'No shaders match.' : 'Loading shaders…'));
    }
    ui.more.hidden = shown >= ranked.length;
    ui.more.textContent = 'Show more (' + (ranked.length - shown) + ' left)';
    const filtered = !!(filter.query || filter.theme);
    ui.count.replaceChildren(E('span', { role: 'status' }, ranked.length + (ranked.length === 1 ? ' shader' : ' shaders')),
      filtered ? E('button', { type: 'button', class: 'btn', onclick: () => {
        filter = { query: '', theme: '' }; ui.search.value = ''; refilter();
      } }, 'Show all') : '');
  }

  function mark() {
    for (const card of cards()) {
      const current = card.dataset.id === job.chosen;
      if (current) card.setAttribute('aria-current', 'true'); else card.removeAttribute('aria-current');
    }
    ui.name.textContent = titleOf(job.chosen);
    const fav = readList(FAV_KEY).includes(job.chosen);
    ui.star.hidden = !job.chosen;
    ui.star.setAttribute('aria-pressed', String(fav));
    ui.star.setAttribute('aria-label', (fav ? 'Remove from favorites: ' : 'Add to favorites: ') + titleOf(job.chosen));
    ui.back.disabled = !changed();
  }

  function toggleFavorite() {
    const favs = readList(FAV_KEY), id = job.chosen;
    write(FAV_KEY, favs.includes(id) ? favs.filter(x => x !== id) : [...favs, id]);
    for (const card of cards()) {
      if (card.dataset.id !== id) continue;
      const star = card.querySelector('.desk-pick-star');
      if (star) star.remove(); else card.append(E('span', { class: 'desk-pick-star', 'aria-hidden': 'true' }, '★'));
    }
    mark();
  }

  /* ---- trying ---- */
  function remember(id) { if (id && id !== 'neon') write(RECENT_KEY, L.pushRecent(readList(RECENT_KEY), id)); }

  function pick(shader) {
    if (!shader.runnable && !shader.builtin) return;
    remember(shader.id);
    if (shader.id !== job.chosen) {
      job.chosen = shader.id;
      job.onPick(shader.id);
    }
    mark();
  }

  function revert(was) {
    if (was.chosen !== was.initial) was.onRevert();
    if (was.deckBefore) App.set(was.deckBefore);
  }
  function goBack() {
    job.reverted = true;
    revert(job);
    dialog.close();
  }
  function closed() {
    const was = job;
    // The picture goes off a moment later: the state still says "on" for a while, and a chooser reopened then
    // would ask for a picture that is gone.
    if (ownPreview) previewOff = setTimeout(() => { previewOff = 0; ownPreview = false; App.post('/api/preview', { enabled: false }); }, 1500);
    if (!was.reverted && (was.chosen !== was.initial)) {
      App.toast('“' + titleOf(was.chosen) + '” is on the wall', 'ok', { action: { label: 'Go back', run: () => revert(was) } });
    }
    job = null;
    if (was.opener && was.opener.isConnected) was.opener.focus({ preventScroll: true });
  }

  /* ---- what stands between the tap and the wall ---- */
  function warnings(state) {
    const out = [];
    const say = (text, button) => out.push({ text, button });
    if (state.values.blackout) say('Blackout is on: nothing shows on the wall.');
    else if (state.values.freeze) say('The output is frozen: the wall changes when you unfreeze.');
    const staged = state.scene.staged;
    if (staged) say('“' + staged.name + '” is staged. This changes what is on the wall now, and Take will replace it.');
    if (job.context === 'act') say('You see it on the wall only while this act is playing.');
    if (job.context === 'deck') {
      if (state.play.look) say('An instant look is on: choosing a shader ends it. Go back returns to the look.');
      if (state.render?.modo === 'layers') {
        const users = (state.activeLayers || []).filter(l => l.enabled !== false && l.source === 'neon' && !l.shader);
        say(users.length ? 'Layers draw the picture: this shader goes to ' + users.map(l => '“' + l.name + '”').join(', ') + '.'
          : 'Layers draw the picture and none uses this shader: choose theirs in Layers.');
      } else if (!CostLogic.drawnDecks(state.values).some(([, source]) => source === 'neon')) {
        say('No deck is showing a shader now.', { label: 'Show it on deck A', run: () => {
          job.deckBefore = job.deckBefore || { deckA: App.state.values.deckA, mix: App.state.values.mix };
          App.set({ deckA: 'neon', mix: 0 });
          mark();
        } });
      }
      if (EffectLogic.hidden(state)) say('Your surfaces show their own content, so this shader is not on the wall. Choose theirs in Surfaces.');
    }
    if (state.render?.error) say('The desk could not draw it: ' + String(state.render.error).slice(0, 120));
    return out;
  }

  function follow(state) {
    if (!job || !dialog.open) return;
    const list = warnings(state), key = list.map(n => n.text).join('|');
    if (key !== knownNotes) {
      knownNotes = key;
      ui.notes.replaceChildren(...list.map(n => E('div', { class: 'desk-pick-note', role: 'status' }, E('span', {}, n.text),
        n.button ? E('button', { type: 'button', class: 'btn', onclick: n.button.run }, n.button.label) : null)));
    }
    App.cost.paint(ui.cost, App.cost.live(state));
    const { enabled, version, error } = state.preview;
    if (!enabled || !version || error) {
      ui.image.hidden = true; ui.waiting.hidden = false; previewVersion = 0;
      ui.waiting.textContent = OperatorAccess.guest ? 'No picture for guests' : error ? 'The picture cannot be read' : 'Turning on the picture…';
    } else if (version !== previewVersion && (!ui.image.getAttribute('src') || ui.image.complete)) {
      previewVersion = version;
      ui.image.src = '/preview.jpg?v=' + version;
    }
  }
  App.on('state', follow);
  App.on('perform', on => { if (on && dialog && dialog.open) dialog.close(); });

  function open(options) {
    if (!dialog) build();
    if (dialog.open) return dialog;
    const context = options.context || 'zone';
    job = { ...options, context, initial: options.current || '', chosen: options.current || '', opener: document.activeElement,
      onRevert: options.onRevert || (() => { if (options.current) options.onPick(options.current); }) };
    const stored = readJSON(FILTER_KEY, {});
    filter = restricted() ? { query: '', theme: '' } : { query: String(stored.query || ''), theme: String(stored.theme || '') };
    ui.search.value = filter.query;
    ui.heading.textContent = options.title || 'Choose a shader';
    ui.chips.hidden = restricted();
    ui.chips.querySelector('[data-chip="walls"]').hidden = context === 'deck';
    if (context === 'deck' && filter.theme === 'walls') filter.theme = '';
    knownNotes = null; previewVersion = 0; ui.image.removeAttribute('src');
    if (previewOff) { clearTimeout(previewOff); previewOff = 0; }        // still ours, still on
    else {
      ownPreview = !App.state.preview.enabled && !OperatorAccess.guest;
      if (ownPreview) App.post('/api/preview', { enabled: true });
    }
    refilter();
    dialog.showModal();
    follow(App.state);
    // A keyboard that pops up would hide the shaders: only a device with a mouse starts in the search box.
    if (matchMedia('(hover: hover)').matches) ui.search.focus(); else dialog.focus();
    const current = ui.grid.querySelector('[aria-current="true"]');
    if (current) current.scrollIntoView({ block: 'nearest' });
    load().then(list => { if (job) { shaders = list; refilter(); } });
    return dialog;
  }
  App.shaderBrowser = { open, load };

  /* ------------------------------------------------------------------ the Desk's button */
  App.shaderPicker = () => {
    let known = [], unlisted = [], current = null;
    const button = E('button', { type: 'button', class: 'desk-shader-btn', 'aria-haspopup': 'dialog', onclick: () => openDeck() });
    const root = E('div', { class: 'card desk-shader edit-only' }, E('span', { class: 'desk-shader-label' }, 'Shader'), button);
    // `unlisted`: unmeasured shaders, chosen from the Library only; the button still shows their name.
    const find = id => L.withBuiltin(known).find(s => s.id === id) || unlisted.find(s => s.id === id) || { id, title: id };

    function paintButton() {
      const shader = find(current || 'neon');
      const label = shader.title || shader.id;
      const key = shader.id + '|' + label + '|' + shader.thumbnail + '|' + shader.cost;
      if (button.dataset.key === key) return;
      button.dataset.key = key;
      button.setAttribute('aria-label', 'Shader: ' + label + '. Change shader');
      const [kind, cost] = COST[shader.cost] || [];
      button.replaceChildren(thumb(shader, 'desk-shader-thumb'),
        E('span', { class: 'desk-shader-name' }, label,
          E('span', { class: 'desk-shader-sub' }, shader.builtin ? 'Built-in default'
            : [shader.author ? 'by ' + shader.author : '', notMeasured(shader)].filter(Boolean).join(' · '))),
        cost ? E('span', { class: 'chip ' + kind, title: 'GPU cost: ' + COST_HELP[shader.cost] }, cost) : '',
        E('span', { class: 'desk-shader-change', 'aria-hidden': 'true' }, 'Change ›'));
    }

    function openDeck() {
      const look = App.state.play.look, initial = App.state.shader;
      open({ title: 'Shaders for the decks', context: 'deck', current: initial, onPick: id => App.shader(id),
        onRevert: () => (look ? App.post('/api/play', { action: 'look', id: look }) : App.shader(initial)) });
    }

    return {
      root,
      open: openDeck,
      setShaders(list, extra) { known = list || []; unlisted = extra || []; current = current || 'neon'; paintButton(); },
      render(state) {
        if (state.shader !== current) {
          // Shaders chosen anywhere (Library, scenes, cues) count as recently used too.
          if (current !== null) remember(state.shader);
          current = state.shader;
        }
        paintButton();
      },
    };
  };
})();
