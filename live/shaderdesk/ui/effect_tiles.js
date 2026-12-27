/* effect_tiles.js — the Desk's effects at a glance: tap a tile to put an effect on, tap again to take it off; under
   them the strength of each one that is on and "To the beat". The rules are in effect_logic.js. Also App.effects,
   which panel_mesa.js uses to stop whatever moves a control before resetting it. */
(() => {
  'use strict';
  const E = App.el, L = EffectLogic;
  const KEY = 'desk.fx.strength';     // {tile: strength} as last used on this device
  const HEAVY_MS = 8;                 // cost_logic.js: from here the Pi may drop below 30 fps

  App.addCSS(`
    .fx-card { padding: .6rem .7rem .7rem; margin-bottom: .75rem; }
    .fx-head { display: flex; align-items: center; flex-wrap: wrap; gap: .4rem .6rem; margin-bottom: .5rem; }
    .fx-head h2 { margin: 0; flex: 1 1 auto; color: var(--amber); }
    .fx-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
    @media (min-width: 700px) { .fx-grid { grid-template-columns: repeat(6, minmax(0, 1fr)); } }
    .fx-tile {
      position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; min-height: var(--touch);
      background: var(--panel2); border: 2px solid var(--line); border-radius: var(--r-sm); color: var(--text); font: inherit; cursor: pointer;
      touch-action: manipulation; user-select: none; -webkit-user-select: none;
    }
    .fx-tile img { display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; background: var(--field); }
    .fx-tile span { display: block; padding: 3px 2px 4px; font-size: var(--t12); font-weight: 600; line-height: 1.15; }
    .fx-tile small {
      position: absolute; top: 3px; right: 3px; padding: 0 5px; border-radius: 99px; background: var(--warn-bg); color: var(--warn);
      font-size: var(--t10); font-weight: 600;
    }
    .fx-tile[aria-pressed="true"] { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent), 0 0 16px -4px var(--accent); }
    .fx-tile[aria-pressed="true"] span { background: var(--accent); color: var(--accent-ink); }
    .fx-tile[aria-pressed="true"] span::before { content: '✓ '; }
    .fx-row {
      grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 4.6em) minmax(0, 1fr) 2.2em auto;
      gap: 0 .5rem; align-items: center; padding: .2rem .4rem .2rem .5rem;
      background: var(--panel2); border-left: 3px solid var(--accent); border-radius: var(--r-sm);
    }
    .fx-row b { font-size: var(--t13); line-height: 1.2; }
    .fx-row input { width: 100%; height: var(--touch); margin: 0; }
    .fx-row output { text-align: right; font: .75rem var(--mono); }
    .fx-row .btn { min-height: var(--touch); padding: 2px 8px; font-size: var(--t12); }
    .fx-row p { grid-column: 1 / -1; margin: 0; color: var(--dim); font-size: var(--t12); }
    .fx-note { margin: .5rem 0 0; color: var(--dim); font-size: var(--t12); }
    .fx-tempo { display: flex; align-items: center; gap: .6rem; margin-top: .5rem; color: var(--dim); font-size: var(--t12); }
  `);

  const memory = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (_) { return {}; } };
  const remember = (id, strength) => {
    if (!(strength >= L.MIN_STRENGTH)) return;
    try { localStorage.setItem(KEY, JSON.stringify({ ...memory(), [id]: strength })); } catch (_) {}
  };

  /* Changes of the document go one after another: each starts from what the previous one left. */
  let queue = Promise.resolve();
  const inTurn = job => (queue = queue.then(job, job));
  const undo = () => ({ label: 'Undo', run: () => App.stepHistory('undo') });

  /* Write `values` into `doc`, unless an instant look is on: a look never edits the show under it. */
  const setBase = (doc, values) => { if (!App.state.play.look) Object.assign(doc.base, values); };

  /* Put `values` on the controls after taking away the links that would keep moving them. One undo step brings back
     both. Returns the removed links. */
  async function stop(values, matches = L.selfMoving) {
    const doc = App.show();
    const removed = L.unlink(doc, Object.keys(values), matches, App.state.scene.current);
    if (removed.length) {
      setBase(doc, values);
      if (!await App.configure(doc)) return [];
    }
    App.set(values);
    return removed;
  }
  App.effects = { stop: (values, matches) => inTurn(() => stop(values, matches)) };

  const heavy = tile => window.CostLogic && Object.keys(tile.params)
    .reduce((sum, name) => sum + ((CostLogic.EFFECTS[name] || [0])[0]), 0) > HEAVY_MS;
  const percent = v => Math.round(v * 100);
  const wide = matchMedia('(min-width: 700px)');          // the breakpoint of the grid above

  App.effectTiles = () => {
    const tiles = new Map(), rows = new Map();
    let shownRows = '';
    const refresh = () => { if (App.state) render(App.state); };
    const tileState = tile => L.tileState(tile, App.state);

    async function turnOff(tile) {
      const removed = await stop(L.values(tile, 0));
      if (removed.length) App.toast(tile.label + ' off. It no longer moves by itself.', 'ok', { action: undo() });
    }
    function toggle(tile) {
      const now = tileState(tile);
      if (now.on) {
        remember(tile.id, now.strength);
        inTurn(() => turnOff(tile)).then(refresh);
      } else App.set(L.values(tile, memory()[tile.id] || tile.start));
      refresh();
    }

    /* The strength of a tile that moves by itself is the top of its swing. */
    async function scaleLinks(tile, strength) {
      const doc = App.show(), values = L.values(tile, strength);
      const scale = list => (list || []).map(b => (b.param in values && L.selfMoving(b.source) ? L.rescale(b, values[b.param]) : b));
      doc.bindings = scale(doc.bindings);
      const scene = doc.scenes.find(s => s.name === App.state.scene.current);
      if (scene && scene.bindings) scene.bindings = scale(scene.bindings);
      setBase(doc, values);
      await App.configure(doc);
    }
    function setStrength(tile, strength, done) {
      remember(tile.id, strength);
      const { link } = tileState(tile);
      if (link && L.selfMoving(link.source)) { if (done) inTurn(() => scaleLinks(tile, strength)); }
      else App.set(L.values(tile, strength));
    }

    async function toBeat(tile) {
      const now = tileState(tile), values = L.values(tile, now.strength);
      if (now.beat) return stop(values);
      const doc = App.show();
      const source = App.animate.lfo(doc, L.BEAT.wave, L.BEAT.beats);
      if (!source) return;
      const removed = L.unlink(doc, Object.keys(tile.params), () => true, App.state.scene.current);
      doc.bindings.push(...L.beatLinks(tile, now.strength, source));
      setBase(doc, values);
      if (await App.configure(doc) && removed.length) {
        App.toast(tile.label + ' now goes to the beat instead of following ' + InputsLogic.describe(removed[0].source).label + '.',
          'ok', { action: undo() });
      }
    }

    function makeRow(tile) {
      const read = E('output', {});
      const input = E('input', { type: 'range', min: 0, max: 1, step: .01, 'aria-label': tile.label + ' strength' });
      const value = () => Math.max(L.MIN_STRENGTH, input.valueAsNumber);
      input.addEventListener('input', () => { read.textContent = percent(value()); setStrength(tile, value()); });
      input.addEventListener('change', () => { setStrength(tile, value(), true); input.blur(); });
      const beat = E('button', { type: 'button', class: 'btn', 'aria-pressed': 'false', 'aria-label': tile.label + ' to the beat',
        onclick: () => inTurn(() => toBeat(tile)).then(refresh) }, 'To the beat');
      const note = E('p', { hidden: true });
      const root = E('div', { class: 'fx-row' }, E('b', {}, tile.label), input, read, beat, note);
      return { root, input, read, beat, note };
    }

    const grid = E('div', { class: 'fx-grid', role: 'group', 'aria-label': 'Effects on the picture' });
    for (const tile of L.TILES) {
      const button = E('button', { type: 'button', class: 'fx-tile', 'data-fx': tile.id, 'aria-pressed': 'false',
        title: heavy(tile) ? tile.label + ': heavy for the Raspberry Pi, the picture may get less smooth' : tile.label,
        onclick: () => toggle(tile) },
      E('img', { src: '/assets/thumbs/fx_' + tile.id + '.jpg', alt: '', width: 160, height: 90 }),
      E('span', {}, tile.label), heavy(tile) ? E('small', {}, 'Heavy') : null);
      tiles.set(tile.id, button);
      grid.append(button);
    }

    const allOff = E('button', { type: 'button', class: 'btn', hidden: true, onclick: () => inTurn(async () => {
      for (const tile of L.TILES) { const now = tileState(tile); if (now.on) remember(tile.id, now.strength); }
      const on = effectKeys(App.state).filter(name => (Number(App.state.values[name]) || 0) > 0 || L.linkFor(App.state, name));
      await stop(Object.fromEntries(on.map(name => [name, 0])));
      App.toast('All effects off', 'ok', { action: undo() });
    }).then(refresh) }, 'All off');
    const all = E('button', { type: 'button', class: 'btn', title: 'Every effect, one slider each', onclick: () => {
      if (!App.desk.reveal('bloom')) return;
      document.querySelector('details[data-group="Post-processing"]').scrollIntoView({ block: 'start', behavior: 'smooth' });
    } }, 'All effects');

    const others = E('p', { class: 'fx-note', hidden: true });
    const unseen = E('p', { class: 'fx-note', role: 'status', hidden: true },
      'Effects change the main picture only, and your surfaces show their own content: you will not see them now.');
    const bpm = E('span', {});
    const tempo = E('div', { class: 'fx-tempo', hidden: true }, bpm, E('button', { type: 'button', class: 'btn',
      title: 'Tap in time with the music', onclick: () => App.post('/api/tempo', { action: 'tap' }) }, 'Tap the beat'));
    const root = E('section', { class: 'card fx-card edit-only', 'aria-label': 'Effects' },
      E('div', { class: 'fx-head' }, E('h2', {}, 'Effects'), allOff, all), grid, tempo, others, unseen);

    const effectKeys = state => Object.keys(state.schema).filter(key => state.schema[key].group === 'Post-processing');
    const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };

    function render(state) {
      const active = [];
      let beating = false;
      for (const tile of L.TILES) {
        const now = L.tileState(tile, state);
        const pressed = String(now.on), button = tiles.get(tile.id);
        if (button.getAttribute('aria-pressed') !== pressed) button.setAttribute('aria-pressed', pressed);
        if (now.on) active.push([tile, now]);
        beating = beating || (now.on && now.beat);
      }
      const ids = active.map(([tile]) => tile.id).join();
      if (ids !== shownRows) {
        shownRows = ids;
        for (const [id, row] of [...rows]) if (!active.some(([tile]) => tile.id === id)) { row.root.remove(); rows.delete(id); }
        for (const [tile] of active) {
          if (rows.has(tile.id)) continue;
          rows.set(tile.id, makeRow(tile));
          tiles.get(tile.id).after(rows.get(tile.id).root);
        }
      }
      // The controls of a tile go under its row of tiles, so the tile that was tapped never moves.
      const columns = wide.matches ? 6 : 4;
      L.TILES.forEach((tile, i) => {
        tiles.get(tile.id).style.order = i * 100;
        const row = rows.get(tile.id);
        if (row) row.root.style.order = (Math.floor(i / columns) * columns + columns - 1) * 100 + 1 + i;
      });
      for (const [tile, now] of active) {
        const row = rows.get(tile.id);
        if (document.activeElement !== row.input) {
          if (Math.abs(row.input.valueAsNumber - now.strength) > .004) row.input.valueAsNumber = now.strength;
          text(row.read, String(percent(now.strength)));
        }
        row.beat.classList.toggle('on', now.beat);
        row.beat.setAttribute('aria-pressed', String(now.beat));
        const note = now.link && !now.beat ? L.linkName(state, now.link.source, InputsLogic.describe).short
          : now.track ? 'The timeline moves it while the show plays' : '';
        row.note.hidden = !note;
        text(row.note, note);
      }
      const anyEffect = effectKeys(state).some(name => (Number(state.values[name]) || 0) > 0 || L.linkFor(state, name));
      allOff.hidden = !anyEffect;
      const extra = L.otherEffects(state, effectKeys(state)).map(name => state.schema[name].label);
      others.hidden = !extra.length;
      text(others, extra.length ? 'Also on: ' + extra.join(', ') + '.' : '');
      unseen.hidden = !(anyEffect && L.hidden(state));
      tempo.hidden = !beating;
      text(bpm, 'Tempo ' + Math.round(state.tempo.bpm) + ' BPM');
    }

    return { root, render };
  };
})();
