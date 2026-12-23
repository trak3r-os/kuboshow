/* shader_picker.js — the Desk's shader chooser: a button with the current shader's thumbnail that opens a
   searchable grid (lazy thumbnails, cost badge, recently used first). Used by panel_mesa.js. */
(() => {
  'use strict';
  const L = DeskLogic;
  const RECENT_KEY = 'desk.shader.recent';
  const FAV_KEY = 'kuboshow.lib.favs';      // shared with the Library panel's stars
  const CHUNK = 48;
  const COST = { low: ['ok', 'low'], medium: ['warn', 'medium'], high: ['bad', 'high'] };
  const COST_HELP = { low: 'Light on the GPU: smooth on the Raspberry Pi', medium: 'Medium GPU cost', high: 'Heavy: may drop frames on the Raspberry Pi' };

  const readList = key => { try { const v = JSON.parse(localStorage.getItem(key)); return Array.isArray(v) ? v : []; } catch (_) { return []; } };
  const writeList = (key, list) => { try { localStorage.setItem(key, JSON.stringify(list)); } catch (_) {} };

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
    dialog.desk-pick {
      width: min(960px, calc(100vw - 20px)); max-width: none; height: min(760px, calc(100dvh - 20px)); max-height: none;
      padding: 0; background: var(--panel); color: var(--text); border: 1px solid var(--line); border-radius: var(--r);
    }
    dialog.desk-pick::backdrop { background: var(--scrim,#000b); }
    dialog.desk-pick[open] { display: flex; flex-direction: column; }
    .desk-pick-head { display: grid; gap: .6rem; padding: .8rem .9rem; border-bottom: 1px solid var(--line); }
    .desk-pick-top { display: flex; gap: .6rem; align-items: center; }
    .desk-pick-top h2 { margin: 0; flex: none; }
    .desk-pick-search {
      flex: 1 1 auto; min-width: 0; min-height: var(--touch); font-size: var(--t15); background: var(--field); color: var(--text);
      border: 1px solid var(--line); border-radius: var(--r-sm); padding: 6px 10px;
    }
    .desk-pick-filters { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; }
    .desk-pick-filters .btn { min-height: var(--touch-s); padding: 2px 11px; }
    .desk-pick-count { margin-left: auto; color: var(--dim); font-size: var(--t12); }
    .desk-pick-body { flex: 1 1 auto; overflow: auto; padding: .8rem .9rem; }
    .desk-pick-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(168px, 1fr)); gap: .7rem; align-items: start; }
    .desk-pick-card {
      position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; text-align: left;
      background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); color: var(--text); font: inherit; cursor: pointer;
    }
    .desk-pick-card:hover { border-color: var(--accent-d); }
    .desk-pick-card[aria-current="true"] { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
    .desk-pick-card:disabled { opacity: .45; cursor: not-allowed; }
    .desk-pick-thumb { width: 100%; aspect-ratio: 16 / 9; }
    .desk-pick-card .chip { position: absolute; top: 6px; right: 6px; background: #000c; }
    .desk-pick-knobs { margin-left: .5em; padding: 0 6px; border-radius: 99px; font-size: var(--t10); color: var(--accent); border: 1px solid var(--accent-d); white-space: nowrap; }
    .desk-pick-star { position: absolute; top: 6px; left: 8px; color: var(--amber); text-shadow: 0 0 4px #000; }
    .desk-pick-title { padding: 6px 9px 8px; font-size: var(--t13); font-weight: 600; line-height: 1.25; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .desk-pick-title small { display: block; color: var(--dim); font-weight: 400; font-size: var(--t11); }
    .desk-pick-empty { padding: 2rem 0; text-align: center; color: var(--dim); }
    .desk-pick-more { margin: .9rem auto 0; display: flex; }
    .desk-pick-help { padding: .45rem .9rem; border-top: 1px solid var(--line); color: var(--dim); font-size: var(--t12); }
    @media (max-width: 600px) {
      .desk-pick-top { flex-wrap: wrap; }
      .desk-pick-top h2 { flex: 1 1 auto; }
      .desk-pick-top > .btn { order: 2; }
      .desk-pick-search { order: 3; flex: 1 1 100%; }
      dialog.desk-pick { width: 100vw; height: 100dvh; max-height: none; border-radius: 0; border: 0; }
      .desk-pick-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .5rem; }
      .desk-shader { flex-wrap: wrap; gap: .4rem; }
      .desk-shader-label { flex: 1 0 100%; }
      .desk-shader-change { display: none; }
    }
  `);

  const costChip = shader => {
    const [kind, text] = COST[shader.cost] || ['', ''];
    return text ? App.el('span', { class: 'chip ' + kind, title: 'GPU cost: ' + COST_HELP[shader.cost] }, text) : null;
  };
  /* "4 knobs" badge: this shader names what Knob 1–4 do. */
  const knobBadge = shader => {
    const text = ShaderRank.knobBadge(shader);
    if (!text) return null;
    return App.el('span', { class: 'desk-pick-knobs', title: Object.values(ShaderRank.knobNames(shader)).join(' · ') }, text);
  };
  const thumb = (shader, cls) => shader.thumbnail
    ? App.el('img', { class: cls, src: shader.thumbnail, alt: '', loading: 'lazy', width: 320, height: 180,
      onerror: event => event.target.removeAttribute('src') })
    : App.el('div', { class: cls });

  App.shaderPicker = () => {
    let shaders = [], unlisted = [], current = null, filter = { query: '', cost: '', only: '', knobs: false }, shown = CHUNK, ranked = [], recent = readList(RECENT_KEY);
    let dialog, search, grid, count, moreBtn, filterBtns = {};

    const button = App.el('button', { type: 'button', class: 'desk-shader-btn', 'aria-haspopup': 'dialog', onclick: () => open() });
    const root = App.el('div', { class: 'card desk-shader edit-only' },
      App.el('span', { class: 'desk-shader-label' }, 'Shader'), button);

    const isOn = patch => patch.knobs ? filter.knobs : patch.cost !== undefined ? filter.cost === patch.cost : filter.only === patch.only;
    // `unlisted`: unmeasured shaders, chosen from the Library only; the button still shows their name.
    const byId = id => L.withBuiltin(shaders).find(s => s.id === id) || unlisted.find(s => s.id === id) || { id, title: id };
    const notMeasured = shader => (shader.measured === false ? 'Not measured on the Pi' : '');

    function paintButton() {
      const shader = byId(current || 'neon');
      const label = shader.title || shader.id;
      const key = shader.id + '|' + label + '|' + shader.thumbnail + '|' + shader.cost;
      if (button.dataset.key === key) return;
      button.dataset.key = key;
      button.setAttribute('aria-label', 'Shader: ' + label + '. Change shader');
      button.replaceChildren(thumb(shader, 'desk-shader-thumb'),
        App.el('span', { class: 'desk-shader-name' }, label,
          App.el('span', { class: 'desk-shader-sub' }, shader.builtin ? 'Built-in default'
            : [shader.author ? 'by ' + shader.author : '', notMeasured(shader)].filter(Boolean).join(' · '))),
        costChip(shader), App.el('span', { class: 'desk-shader-change', 'aria-hidden': 'true' }, 'Change ›'));
    }

    function remember(id) {
      recent = L.pushRecent(recent, id);
      writeList(RECENT_KEY, recent);
    }

    function pick(shader) {
      if (!shader.runnable && !shader.builtin) return;
      remember(shader.id);
      dialog.close();
      if (shader.id !== current) App.shader(shader.id);
    }

    function build() {
      search = App.el('input', {
        type: 'search', class: 'desk-pick-search', placeholder: 'Search by name or author…', 'aria-label': 'Find a shader',
        autocomplete: 'off', spellcheck: false,
        oninput: App.debounce(() => { filter.query = search.value; refilter(); }, 120),
        onkeydown: event => {
          if (event.key === 'ArrowDown') { event.preventDefault(); focusCard(0); }
          else if (event.key === 'Enter' && ranked[0]) { event.preventDefault(); pick(ranked[0]); }
        },
      });
      const chip = (id, text, patch, title) => {
        const btn = App.el('button', { type: 'button', class: 'btn', 'aria-pressed': 'false', title,
          onclick: () => {
            const on = isOn(patch);
            if (patch.knobs) filter.knobs = !on;
            else if (patch.cost !== undefined) filter.cost = on ? '' : patch.cost; else filter.only = on ? '' : patch.only;
            refilter();
          } }, text);
        filterBtns[id] = { btn, patch };
        return btn;
      };
      count = App.el('span', { class: 'desk-pick-count', role: 'status' });
      grid = App.el('div', { class: 'desk-pick-grid', onkeydown: gridKeys });
      moreBtn = App.el('button', { type: 'button', class: 'btn desk-pick-more', onclick: () => { shown += CHUNK; paint(false); } }, 'Show more');
      dialog = App.el('dialog', { class: 'dlg desk-pick', 'aria-labelledby': 'desk-pick-title' },
        App.el('div', { class: 'desk-pick-head' },
          App.el('div', { class: 'desk-pick-top' },
            App.el('h2', { id: 'desk-pick-title' }, 'Choose a shader'),
            search,
            App.el('button', { type: 'button', class: 'btn', onclick: () => dialog.close() }, 'Close')),
          App.el('div', { class: 'desk-pick-filters', role: 'group', 'aria-label': 'Filters' },
            chip('recent', 'Recent', { only: 'recent' }), chip('favs', '★ Favorites', { only: 'favs' }),
            chip('knobs', 'With knobs', { knobs: true }, 'Shaders whose Knob 1–4 are named, so you know what they do'),
            chip('low', 'Low cost', { cost: 'low' }), chip('medium', 'Medium', { cost: 'medium' }), chip('high', 'High', { cost: 'high' }),
            count)),
        App.el('div', { class: 'desk-pick-body' }, grid, moreBtn),
        App.el('div', { class: 'desk-pick-help' },
          'Cost shows how hard a shader works the Raspberry Pi. Recently used shaders come first; star favorites in Library.'));
      dialog.addEventListener('close', () => button.focus({ preventScroll: true }));
      dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });   // backdrop
      document.body.append(dialog);
    }

    const cards = () => [...grid.querySelectorAll('.desk-pick-card')];
    function focusCard(index) {
      const list = cards();
      const card = list[Math.max(0, Math.min(list.length - 1, index))];
      if (card) card.focus();
      return card;
    }
    function gridKeys(event) {
      const list = cards(), i = list.indexOf(document.activeElement);
      if (i < 0) return;
      const cols = list.filter(c => c.offsetTop === list[0].offsetTop).length || 1;
      let next = null;
      if (event.key === 'ArrowRight') next = i + 1;
      else if (event.key === 'ArrowLeft') next = i - 1;
      else if (event.key === 'ArrowDown') next = i + cols;
      else if (event.key === 'ArrowUp') next = i - cols;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = list.length - 1;
      else return;
      event.preventDefault();
      if (next < 0) { search.focus(); return; }
      if (next >= list.length && shown < ranked.length) { shown += CHUNK; paint(false); }
      focusCard(next);
    }

    function refilter() {
      shown = CHUNK;
      ranked = L.rankShaders(shaders, { ...filter, recent, favs: readList(FAV_KEY), current });
      for (const { btn, patch } of Object.values(filterBtns)) {
        const on = isOn(patch);
        btn.setAttribute('aria-pressed', String(on));
        btn.classList.toggle('on', on);
      }
      paint(true);
    }

    function paint(reset) {
      const favs = new Set(readList(FAV_KEY));
      const from = reset ? 0 : grid.children.length;
      if (reset) grid.replaceChildren();
      const slice = ranked.slice(from, shown);
      for (const shader of slice) {
        const dead = !shader.runnable && !shader.builtin;
        grid.append(App.el('button', {
          type: 'button', class: 'desk-pick-card', disabled: dead,
          'aria-current': shader.id === current ? 'true' : null,
          'aria-label': (shader.title || shader.id) + (shader.cost ? ', cost ' + shader.cost : '') + (dead ? ', not runnable' : '')
            + (shader.id === current ? ', current' : ''),
          onclick: () => pick(shader),
        }, thumb(shader, 'desk-pick-thumb'), costChip(shader), favs.has(shader.id) ? App.el('span', { class: 'desk-pick-star', 'aria-hidden': 'true' }, '★') : null,
        App.el('span', { class: 'desk-pick-title' }, shader.title || shader.id,
          App.el('small', {}, shader.builtin ? 'Built-in default'
            : (dead ? 'Not runnable' : [shader.author, notMeasured(shader)].filter(Boolean).join(' · ')), knobBadge(shader)))));
      }
      if (!ranked.length) grid.replaceChildren(App.el('div', { class: 'desk-pick-empty' },
        shaders.length ? 'No shaders match.' : 'Loading shaders…'));
      moreBtn.hidden = shown >= ranked.length;
      moreBtn.textContent = 'Show more (' + (ranked.length - shown) + ' left)';
      count.textContent = ranked.length + (ranked.length === 1 ? ' shader' : ' shaders');
    }

    function open() {
      if (!dialog) build();
      filter = { query: '', cost: '', only: '', knobs: false };
      search.value = '';
      recent = readList(RECENT_KEY);
      refilter();
      if (!dialog.open) dialog.showModal();
      search.focus();
      const active = grid.querySelector('[aria-current="true"]');
      if (active) active.scrollIntoView({ block: 'nearest' });
    }

    return {
      root,
      open,
      setShaders(list, extra) { shaders = list || []; unlisted = extra || []; current = current || 'neon'; paintButton(); if (dialog && dialog.open) refilter(); },
      render(state) {
        if (state.shader !== current) {
          // Shaders chosen anywhere (Library, scenes, cues) count as recently used too.
          if (current !== null && state.shader && state.shader !== 'neon') { recent = L.pushRecent(recent, state.shader); writeList(RECENT_KEY, recent); }
          current = state.shader;
        }
        paintButton();
      },
    };
  };
})();
