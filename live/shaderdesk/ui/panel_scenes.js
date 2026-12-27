(() => {
  const command = (action, values = {}) => {
    const grid = App.music?.config(App.state).grid || 'off';
    if (grid !== 'off') {
      if (action === 'take') return App.music.queue('take', values, grid);
      if (action === 'launch') return App.music.queue('scene', values, grid);
      if (action === 'next' || action === 'previous') {
        const steps = SceneLogic.cueSteps(App.state.scene.cue, App.state.show.cues.length, App.state.scene.left);
        const index = steps[action] ?? -1;
        return App.music.queue('scene', { index }, grid);
      }
    }
    return App.post('/api/scene', { action, ...values });
  };
  /* Previous / Go for every cue button: the desk advances on each request, so a double tap would skip a cue. The
     buttons (.cue-step) are locked until the desk answers, and for 300 ms at least. */
  let stepping = false;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const showLock = () => document.querySelectorAll('.cue-step')
    .forEach(b => b.setAttribute('aria-disabled', String(stepping)));
  App.cueStep = action => {
    if (stepping) return;
    stepping = true;
    showLock();
    Promise.all([Promise.race([command(action), wait(4000)]), wait(300)])
      .finally(() => { stepping = false; showLock(); });
  };
  const button = (text, action, attrs = {}) =>
    App.el('button', { type: 'button', class: 'btn', onclick: action, ...attrs }, text);

  App.addCSS(`
    .cue-bar, .sc-form { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
    .cue-bar { margin-bottom: 1rem; }
    .cue-bar button:disabled { opacity: .4; cursor: default; }
    .cue-step[aria-disabled=true] { opacity: .55; }
    .cue-position { color: var(--dim); margin-inline-start: .25rem; }
    .cue-group { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; padding: .35rem .5rem; border: 1px solid var(--line); border-radius: var(--r-xs); }
    .cue-group-label { color: var(--dim); font-size: .85rem; }
    .cue-stage { color: var(--accent); }

    .sc-layout { display: grid; gap: 1rem; }
    .sc-lead { margin: 0 0 .75rem; color: var(--dim); }
    .sc-form { align-items: flex-end; gap: .75rem 1rem; }
    .sc-form label, .sc-field { display: grid; gap: .25rem; color: var(--dim); }
    .sc-form input[type=text] { min-height: var(--touch); min-width: 0; width: min(100%, 15rem); }
    .sc-form input[type=number] { min-height: var(--touch); width: 6ch; }
    .sc-form select, .sc-auto select { min-height: var(--touch); }
    .sc-auto { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; margin-bottom: .75rem; }
    .sc-auto label { display: flex; align-items: center; gap: .4rem; color: var(--dim); }
    .sc-auto input { min-height: var(--touch); width: 7ch; }
    .sc-auto [role=status] { color: var(--dim); font-variant-numeric: tabular-nums; }
    .sc-chips { display: flex; flex-wrap: wrap; gap: .35rem; }
    .sc-chips .btn { min-width: 3.4rem; padding-inline: .6rem; }
    .sc-check { display: flex; align-items: center; gap: .5rem; min-height: var(--touch); color: var(--text); }
    .sc-check input { width: 1.2rem; height: 1.2rem; }
    .sc-save { align-self: flex-end; }
    .sc-empty { color: var(--dim); margin: 0; }

    .sc-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: .85rem; }
    .sc-card { display: flex; flex-direction: column; background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); overflow: hidden; }
    .sc-card.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
    .sc-thumb { position: relative; aspect-ratio: 16 / 9; background: var(--bg); display: grid; place-items: center; color: var(--dim); font-size: .85rem; text-align: center; padding: .4rem; overflow: hidden; }
    .sc-thumb img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
    .sc-live, .sc-tag { font-size: .7rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; border-radius: 99px; padding: .1rem .5rem; }
    .sc-live { position: absolute; top: .4rem; left: .4rem; background: var(--accent); color: var(--accent-ink); }
    .sc-card:not(.on) .sc-live { display: none; }
    .sc-body { display: flex; flex-direction: column; gap: .5rem; padding: .65rem .75rem .75rem; flex: 1; }
    .sc-title { font-weight: 600; overflow-wrap: anywhere; line-height: 1.25; }
    .sc-meta { display: flex; flex-wrap: wrap; gap: .35rem; }
    .sc-acts { display: flex; flex-wrap: wrap; gap: .4rem; margin-top: auto; }
    .sc-acts .sc-launch { flex: 1 1 auto; min-height: calc(48px*(.4 + .6*var(--sp))); font-size: 1rem; }
    .sc-more summary { border: 1px solid var(--line); border-radius: var(--r-sm); justify-content: center; min-height: var(--touch); display: flex; align-items: center; cursor: pointer; color: var(--dim); padding: 0 .25rem; list-style-position: inside; }
    .sc-more[open] summary { color: var(--text); }
    .sc-more-body { display: flex; flex-wrap: wrap; gap: .4rem; padding-bottom: .25rem; }

    .sc-cuehead { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .75rem; margin-bottom: .75rem; }
    .sc-cuehead p { margin: 0; color: var(--dim); flex: 1 1 14rem; }
    .sc-go { min-height: calc(56px*(.4 + .6*var(--sp))); min-width: 9rem; font-size: 1.15rem; letter-spacing: .04em; max-width: 100%; }
    .sc-go span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 14rem; font-weight: 500; font-size: .85rem; }
    .sc-cues { list-style: none; margin: 0; padding: 0; display: grid; gap: .4rem; }
    .sc-cue { position: relative; display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); padding: .25rem .4rem; touch-action: pan-y; }
    .sc-cue.on { border-color: var(--accent); background: var(--on-bg); }
    .sc-cue.next { border-color: var(--amber); border-style: dashed; }
    .sc-cue.drag { z-index: 3; box-shadow: 0 6px 18px var(--shade); border-color: var(--accent); transition: none; }
    .sc-cue.settle { transition: transform .12s; }
    .sc-grip { cursor: grab; touch-action: none; min-width: var(--touch); padding-inline: 0; color: var(--dim); letter-spacing: -2px; user-select: none; }
    .sc-num { width: 1.6rem; text-align: center; color: var(--dim); font-family: var(--mono); }
    .sc-cuename { flex: 1 1 8rem; min-width: 0; justify-content: flex-start; text-align: left; overflow-wrap: anywhere; border-color: transparent; background: transparent; }
    .sc-cuename small { color: var(--dim); margin-inline-start: .5rem; font-weight: 400; }
    .sc-tag.live { background: var(--accent); color: var(--accent-ink); }
    .sc-tag.next { background: var(--amber); color: var(--amber-ink); }
    .sc-tag.staged { border: 1px solid var(--accent); color: var(--accent); }
    .sc-mini { min-width: var(--touch); padding-inline: .5rem; }
    .sc-mini:disabled { opacity: .35; cursor: default; }
    .sc-cuebtns { display: flex; gap: .25rem; margin-inline-start: auto; }
    .sc-miss { align-self: flex-start; background: var(--amber); color: var(--amber-ink); font-weight: 700; font-size: .8rem;
      border-radius: var(--r-xs); padding: .15rem .45rem; overflow-wrap: anywhere; }
    .sc-miss:empty { display: none; }
    .sc-cue .sc-miss { order: 9; flex-basis: 100%; }
    .sc-numbtn { min-width: var(--touch); padding-inline: 0; font-family: var(--mono); }
    body:not(.is-direct) .p-scenes .locked-only { display: none; }
    .dlg.sc-edit { width: min(420px, calc(100vw - 24px)); }
    .sc-edit .sc-field, .sc-edit label { display: grid; gap: .25rem; margin-bottom: .75rem; }
    .sc-edit select, .sc-edit input[type=number] { min-height: var(--touch); }
    .sc-edit .sc-check { display: flex; }

    /* On a phone, running the show comes first: the cue list and its GO, then the scenes, then saving a new one.
       Previous and Next are in the bar at the bottom there (live_bar.js), so the row at the top goes. */
    @media ${LiveLogic.PHONE} {
      .sc-layout.has-cues > .sc-cue-card { order: -1; }
      .sc-layout.has-cues > .sc-save-card { order: 1; }
      body.has-bar .p-scenes .cue-live { display: none; }
      body.has-bar.basic-view .p-scenes .cue-bar { display: none; }
    }
    @media (max-width: 560px) {
      .sc-cards { grid-template-columns: 1fr; }
      .sc-card { flex-direction: row; }
      .sc-thumb { width: 38%; aspect-ratio: auto; min-height: 100px; flex: none; }
      .sc-form input[type=text] { width: 100%; }
      .sc-form > label:first-child { flex: 1 1 100%; }
      .sc-go { width: 100%; }
      .sc-cuename { flex-basis: 40%; }
    }
  `);

  // Shared cue controls used by Desk and Scenes.
  App.cueControls = () => {
    const prev = button('‹ Previous', () => App.cueStep('previous'), { class: 'btn cue-step', 'aria-label': 'Previous cue' });
    const next = button('Next ›', () => App.cueStep('next'), { class: 'btn cue-step', 'aria-label': 'Next cue' });

    const liveStatus = App.el('span', { class: 'cue-position', role: 'status' });
    const stagedStatus = App.el('span', { class: 'cue-position cue-stage', role: 'status' });

    const stageNext = button('Stage next', () => stageNextAction(), { class: 'btn' });
    const take = button('Take', () => takeAction(), { class: 'btn pri' });
    const clear = button('Clear staged cue', () => clearAction(), { class: 'btn bad' });

    const liveGroup = App.el('div', { class: 'cue-group cue-live' },
      App.el('span', { class: 'cue-group-label' }, 'Live'),
      prev, next, liveStatus);
    const cost = App.cost.badge();          // how the staged scene will run on the Pi; never blocks Take
    // Stage/Take is an operator workflow; the basic view keeps only Previous/Next.
    const stagedGroup = App.el('div', { class: 'cue-group advanced' },
      App.el('span', { class: 'cue-group-label' }, 'Staged'),
      stageNext, take, cost, clear, stagedStatus);

    const root = App.el('div', { class: 'cue-bar' }, liveGroup, stagedGroup);

    let pending = false;
    let renderedRevision = null;

    function stageNextAction() {
      if (pending) return;
      const { cue, left } = App.state.scene;
      const index = SceneLogic.nextCue(cue, App.state.show.cues.length, left);
      if (index == null) return;
      pending = true;
      stageNext.disabled = true;
      command('stage', { index }).finally(() => {
        pending = false;
        stageNext.disabled = false;
        render(App.state);
      });
    }

    function takeAction() {
      if (pending || renderedRevision == null) return;
      const revision = renderedRevision;
      pending = true;
      take.disabled = true;
      clear.disabled = true;
      command('take', { revision }).finally(() => {
        pending = false;
        render(App.state);
      });
    }

    function clearAction() {
      if (pending || renderedRevision == null) return;
      const revision = renderedRevision;
      pending = true;
      take.disabled = true;
      clear.disabled = true;
      command('clear_stage', { revision }).finally(() => {
        pending = false;
        render(App.state);
      });
    }

    function render(state) {
      const { current, cue, left, staged } = state.scene;
      const size = state.show.cues.length;

      const steps = SceneLogic.cueSteps(cue, size, left);
      prev.disabled = steps.previous == null;
      next.disabled = steps.next == null;

      const liveLabel = cue == null
        ? (current ? `Live: ${current}` : 'Live: no cue')
        : `Live: ${cue + 1}/${size} · ${current}`;
      if (liveStatus.textContent !== liveLabel) liveStatus.textContent = liveLabel;

      renderedRevision = staged ? staged.revision : null;

      stageNext.disabled = pending || steps.next == null;

      take.disabled = pending || !staged;
      clear.disabled = pending || !staged;

      let stagedLabel;
      if (!staged) {
        stagedLabel = 'Staged: none';
      } else {
        const cueNum = staged.cue == null ? 'no cue' : `cue ${staged.cue + 1}`;
        const style = SceneLogic.TRANSITIONS.find(t => t[0] === staged.transition);
        const fade = staged.fade === 0 ? 'Cut' : `${staged.fade} s${style ? ' ' + style[1].toLowerCase() : ''}`;
        stagedLabel = `Staged: ${cueNum} · ${staged.name} · ${fade}`;
      }
      const queued = state.musical?.pending.find(item => item.kind === 'take' || item.kind === 'scene');
      if (queued) stagedLabel += ' · Queued for ' + App.music.location(queued.at, state);
      if (stagedStatus.textContent !== stagedLabel) stagedStatus.textContent = stagedLabel;
      App.cost.paint(cost, staged && staged.source !== 'recipe' ? App.cost.scenes(state).get(staged.name) : null);
    }

    return { root, render };
  };

  /* ---- Scenes panel: save a look, scene cards, cue list ---- */
  const ask = (message, opts) => App.confirm ? App.confirm(message, opts) : Promise.resolve(confirm(message));
  const askName = (label, value, validate) => App.prompt
    ? App.prompt(label, { value, maxLength: 64, validate, ok: 'Rename', title: 'Rename scene' })
    : Promise.resolve(prompt(label, value));
  /* One shared request for the shader catalogue (Scenes shows thumbnails from it, the Library lists it). */
  App.shaderCatalog = App.shaderCatalog || (() => {
    let promise = null;
    App.on('shaders', () => { promise = null; });          // imported or deleted
    return () => promise || (promise = fetch('/api/shaders')
      .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(j => Array.isArray(j.shaders) ? j.shaders : [])
      .catch(error => { promise = null; throw error; }));
  })();
  let catalog = new Map();          // shader id -> catalogue entry (thumbnail, title), once loaded
  const FADES = [['Cut', 0], ['1 s', 1], ['2 s', 2], ['5 s', 5]];
  const deckLabels = () => ({ ...(App.schema?.deckA?.option_labels || {}) });

  let layout, nav, root, nameInput, fadeInput, addToCues, saveButton, fadeButtons, cardsBox, cueBox, goButton, cueHint;
  let styleSelect, autoButton, autoInterval, autoUnit, autoStatus, autoKey;
  let nameTouched = false, dragging = false;
  let cardsKey, cueKey, cards = new Map(), cueRows = [];

  function init(host) {
    root = host;
    nav = App.cueControls();
    nameInput = App.el('input', {
      type: 'text', maxLength: 64, required: true, autocomplete: 'off', 'aria-label': 'Scene name',
      oninput: () => { nameTouched = true; syncSaveLabel(); }
    });
    fadeInput = App.el('input', {
      type: 'number', min: 0, max: 15, step: .5, value: 2, 'aria-label': 'Fade (s)',
      oninput: syncFadeChips
    });
    fadeButtons = FADES.map(([text, seconds]) => App.el('button', {
      type: 'button', class: 'btn', 'aria-pressed': 'false', 'aria-label': 'Fade ' + (seconds ? text : 'none (cut)'),
      onclick: () => { fadeInput.value = seconds; syncFadeChips(); }
    }, text));
    styleSelect = App.el('select', { 'aria-label': 'Transition style',
      title: 'How the fade into this scene looks. A cut (fade 0) has no transition.' },
      SceneLogic.TRANSITIONS.map(([value, text]) => App.el('option', { value }, text)));
    addToCues = App.el('input', { type: 'checkbox', checked: true });
    saveButton = App.el('button', { class: 'btn pri sc-save', type: 'submit' }, 'Save this look');
    const form = App.el('form', { class: 'sc-form', onsubmit: saveLook },
      App.el('label', {}, 'Scene name', nameInput),
      App.el('div', { class: 'sc-field' }, App.el('span', {}, 'Fade into it'),
        App.el('div', { class: 'sc-chips', role: 'group', 'aria-label': 'Fade presets' }, ...fadeButtons)),
      App.el('label', {}, 'Fade (s)', fadeInput),
      App.el('label', {}, 'Transition', styleSelect),
      App.el('label', { class: 'sc-check' }, addToCues, 'Also add to the cue list'),
      saveButton);
    cardsBox = App.el('div', { class: 'sc-cards' });
    cueBox = App.el('ol', { class: 'sc-cues', 'aria-label': 'Running order' });
    cueHint = App.el('p', {}, '');
    goButton = App.el('button', { type: 'button', class: 'btn pri sc-go cue-step', onclick: () => App.cueStep('next') });
    autoButton = App.el('button', { type: 'button', class: 'btn', 'aria-pressed': 'false',
      title: 'Keep launching the next cue, wrapping around at the end. Blackout stops it.',
      onclick: () => sendAuto(!App.state.scene.auto.on) }, 'Auto-cycle');
    const autoChanged = () => {
      App.autoChoice?.(autoUnit.value, autoInterval.valueAsNumber);      // the Auto button of the phone bar uses it too
      if (App.state.scene.auto.on) sendAuto(true);
    };
    autoInterval = App.el('input', { type: 'number', min: 1, max: 3600, step: 1, value: 10, 'aria-label': 'Auto-cycle interval',
      onchange: autoChanged });
    autoUnit = App.el('select', { 'aria-label': 'Auto-cycle unit', onchange: autoChanged },
      App.el('option', { value: 'seconds' }, 'seconds'), App.el('option', { value: 'bars' }, 'bars'));
    autoStatus = App.el('span', { role: 'status' });
    const autoRow = App.el('div', { class: 'sc-auto' }, autoButton, App.el('label', {}, 'every', autoInterval), autoUnit, autoStatus);
    syncFadeChips();
    const loadCatalog = () => App.shaderCatalog().then(list => { catalog = new Map(list.map(shader => [shader.id, shader])); cardsKey = null; }).catch(() => {});
    App.on('shaders', loadCatalog);
    loadCatalog();
    layout = App.el('div', { class: 'sc-layout' },
      App.el('section', { class: 'card edit-only sc-save-card', 'aria-label': 'Save this look' },
        App.el('h2', {}, 'Save this look'),
        App.el('p', { class: 'sc-lead' }, 'Saves what is on the output right now (shader, decks, sliders, layers) as a scene you can bring back with one tap.'),
        form),
      App.el('section', { class: 'card', 'aria-label': 'Scenes' }, App.el('h2', {}, 'Scenes'), cardsBox),
      App.el('section', { class: 'card sc-cue-card', 'aria-label': 'Cue list' },
        App.el('h2', {}, 'Cue list'),
        App.el('div', { class: 'sc-cuehead' }, cueHint, goButton), autoRow, cueBox));
    root.append(nav.root, layout);
  }

  function sendAuto(on) {
    return command('auto', { on, unit: autoUnit.value, interval: autoInterval.valueAsNumber });
  }

  function renderAuto(state) {
    const auto = state.scene.auto;
    const key = `${auto.unit}|${auto.interval}`;
    if (key !== autoKey && document.activeElement !== autoInterval && document.activeElement !== autoUnit) {
      autoKey = key;
      autoInterval.value = auto.interval;
      autoUnit.value = auto.unit;
    }
    autoButton.classList.toggle('on', auto.on);
    if (autoButton.getAttribute('aria-pressed') !== String(auto.on)) autoButton.setAttribute('aria-pressed', String(auto.on));
    autoButton.disabled = !auto.on && !state.show.cues.length;
    const text = SceneLogic.autoLabel(auto);
    if (autoStatus.textContent !== text) autoStatus.textContent = text;
  }

  function syncFadeChips() {
    const value = fadeInput.valueAsNumber;
    fadeButtons.forEach((b, i) => {
      const on = value === FADES[i][1];
      if (b.getAttribute('aria-pressed') !== String(on)) b.setAttribute('aria-pressed', String(on));
      b.classList.toggle('on', on);
    });
  }

  function syncSaveLabel() {
    const exists = App.state.show.scenes.some(s => s.name === nameInput.value.trim());
    const label = exists ? 'Overwrite this scene' : 'Save this look';
    if (saveButton.textContent !== label) saveButton.textContent = label;
    saveButton.classList.toggle('bad', exists);
    saveButton.classList.toggle('pri', !exists);
  }

  async function saveLook(event) {
    event.preventDefault();
    const name = nameInput.value.trim();
    const fade = fadeInput.valueAsNumber;
    if (!name) { nameInput.focus(); return; }
    if (!(fade >= 0 && fade <= 15)) { App.toast('The fade must be between 0 and 15 seconds', 'bad'); fadeInput.focus(); return; }
    const exists = App.state.show.scenes.some(s => s.name === name);
    if (exists && !await ask(`A scene called "${name}" already exists. Replace it with what is on screen now?`,
      { danger: true, ok: 'Replace', title: 'Replace scene?' })) return;
    const result = await command('save', { name, fade, transition: styleSelect.value });
    if (!result) return;
    if (!exists && !addToCues.checked) {
      const cues = result.show.cues;
      if (cues[cues.length - 1] === name) await setCues(cues.slice(0, -1));
    }
    App.toast(exists ? `Scene "${name}" updated` : `Saved "${name}"` + (addToCues.checked ? ' and added to the cue list' : ''), 'ok');
    nameTouched = false;
    nameInput.value = '';
  }

  function setCues(cues) {
    return command('set_cues', { cues });
  }

  /* ---- scene cards ---- */
  function sceneCard(scene) {
    const { name, shader, fade, transition } = scene;
    const look = SceneLogic.lookSummary(scene, deckLabels());
    const entry = catalog.get(shader);
    const thumb = App.el('div', { class: 'sc-thumb' },
      look.shaderDeck ? (entry?.title || shader.replace(/_/g, ' ')) : (look.decks.join(' + ') || 'Scene'));
    if (look.shaderDeck && entry?.thumbnail) {
      thumb.append(App.el('img', { src: entry.thumbnail, alt: '', loading: 'lazy', decoding: 'async', width: 320, height: 180,
        onerror: event => event.target.remove() }));
    }
    thumb.append(App.el('span', { class: 'sc-live' }, 'Live'));
    const where = App.el('span', { class: 'chip' });
    const cost = App.cost.badge();
    const missing = App.el('div', { class: 'sc-miss' });
    const launch = button('Launch', () => command('launch', { name }),
      { class: 'btn pri sc-launch', 'aria-label': 'Launch ' + name, 'aria-pressed': 'false' });
    const stage = button('Stage', () => command('stage', { name }), { class: 'btn advanced', 'aria-label': 'Stage scene ' + name });
    const close = el => { const d = el.closest('details'); if (d) d.open = false; };
    const more = App.el('details', { class: 'sc-more edit-only' }, App.el('summary', { 'aria-label': 'Edit ' + name }, 'Edit'),
      App.el('div', { class: 'sc-more-body' },
        button('Fade and transition', event => { close(event.target); editFade(name); }, { 'aria-label': 'Fade and transition of ' + name }),
        button('Rename', event => { close(event.target); renameScene(name); }, { 'aria-label': 'Rename ' + name }),
        button('Update from screen', event => { close(event.target); updateScene(scene); },
          { 'aria-label': 'Overwrite ' + name + ' with what is on screen now', title: 'Overwrite this scene with what is on screen now' }),
        button('Duplicate', event => { close(event.target); duplicateScene(name); }, { 'aria-label': 'Duplicate ' + name }),
        button('Add to cue list', event => { close(event.target); setCues([...App.state.show.cues, name]); }, { 'aria-label': 'Add ' + name + ' to the cue list' }),
        button('Delete', event => { close(event.target); deleteScene(name); }, { class: 'btn bad', 'aria-label': 'Delete ' + name })));
    const card = App.el('article', { class: 'sc-card', 'data-scene': name }, thumb,
      App.el('div', { class: 'sc-body' },
        App.el('div', { class: 'sc-title' }, name), missing,
        App.el('div', { class: 'sc-meta' },
          App.el('span', { class: 'chip', title: fade ? `Comes in over ${fade} s` : 'Switches immediately' }, SceneLogic.fadeLabel(fade, transition)), where, cost),
        App.el('div', { class: 'sc-acts' }, launch, stage), more));
    return { card, launch, where, cost, missing };
  }

  /* How a scene comes in, changed where it is: nothing is launched and nothing is typed again. */
  function editFade(name) {
    const scene = App.state.show.scenes.find(s => s.name === name);
    if (!scene) return;
    const fade = App.el('input', { type: 'number', min: 0, max: 15, step: .5, value: scene.fade, 'aria-label': 'Fade (s)', oninput: () => paint() });
    const chips = FADES.map(([text, seconds]) => button(text, () => { fade.value = seconds; paint(); },
      { 'aria-label': 'Fade ' + (seconds ? text : 'none (cut)') }));
    const paint = () => chips.forEach((chip, i) => {
      chip.classList.toggle('on', fade.valueAsNumber === FADES[i][1]);
      chip.setAttribute('aria-pressed', String(fade.valueAsNumber === FADES[i][1]));
    });
    const style = App.el('select', { 'aria-label': 'Transition style' },
      SceneLogic.TRANSITIONS.map(([value, text]) => App.el('option', { value }, text)));
    style.value = scene.transition || SceneLogic.TRANSITIONS[0][0];
    const all = App.el('input', { type: 'checkbox' });
    const dialog = App.el('dialog', { class: 'dlg sc-edit', 'aria-labelledby': 'sc-edit-title' },
      App.el('h2', { id: 'sc-edit-title' }, 'How “' + name + '” comes in'),
      App.el('form', { novalidate: true, onsubmit: event => { event.preventDefault(); apply(); } },
        App.el('div', { class: 'sc-field' }, App.el('span', {}, 'Fade'), App.el('div', { class: 'sc-chips', role: 'group', 'aria-label': 'Fade presets' }, chips)),
        App.el('label', {}, 'Fade (s)', fade), App.el('label', {}, 'Transition', style),
        App.el('label', { class: 'sc-check' }, all, 'Use for all scenes'),
        App.el('div', { class: 'dlg-actions' }, button('Cancel', () => dialog.close()), App.el('button', { type: 'submit', class: 'btn pri' }, 'Apply'))));
    async function apply() {
      const seconds = fade.valueAsNumber;
      if (!(seconds >= 0 && seconds <= 15)) { App.toast('The fade must be between 0 and 15 seconds', 'bad'); return; }
      const targets = App.state.show.scenes.filter(s => all.checked || s.name === name);
      const before = Object.fromEntries(targets.map(s => [s.name, { fade: s.fade, transition: s.transition || SceneLogic.TRANSITIONS[0][0] }]));
      const wanted = Object.fromEntries(targets.map(s => [s.name, { fade: seconds, transition: style.value }]));
      dialog.close();
      if (!await command('fade', { scenes: wanted })) return;
      App.toast(`${all.checked ? targets.length + ' scenes' : '“' + name + '”'}: ${SceneLogic.fadeLabel(seconds, style.value)}`, 'ok',
        { ms: 8000, action: { label: 'Undo', run: () => command('fade', { scenes: before }) } });
    }
    dialog.addEventListener('close', () => dialog.remove());
    document.body.append(dialog);
    paint();
    dialog.showModal();
  }

  async function renameScene(name) {
    const taken = new Set(App.state.show.scenes.map(s => s.name));
    const next = await askName('New name for "' + name + '"', name, text => {
      if (!text) return 'Type a name.';
      if (text.length > 64) return 'Use at most 64 characters.';
      if (text !== name && taken.has(text)) return 'There is already a scene with that name.';
      return '';
    });
    const clean = (next || '').trim();
    if (!clean || clean === name) return;
    if (await command('rename', { name, new_name: clean })) App.toast(`Renamed to "${clean}"`, 'ok');
  }

  async function updateScene(scene) {
    if (!await ask(`Overwrite "${scene.name}" with what is on the output right now? Its fade (${SceneLogic.fadeLabel(scene.fade, scene.transition)}) and place in the cue list stay.`,
      { ok: 'Overwrite', danger: true, title: 'Update scene?' })) return;
    if (await command('save', { name: scene.name, fade: scene.fade })) App.toast(`Scene "${scene.name}" updated`, 'ok');
  }

  async function duplicateScene(name) {
    const copy = SceneLogic.copyName(App.state.show.scenes, name);
    if (await command('duplicate', { name, new_name: copy })) App.toast(`Created "${copy}"`, 'ok');
  }

  async function deleteScene(name) {
    const used = SceneLogic.cuePositions(App.state.show.cues)[name];
    const extra = used ? ' It is also removed from the cue list.' : '';
    if (await ask(`Delete the scene "${name}"?${extra}`, { danger: true, ok: 'Delete', title: 'Delete scene?' })) {
      command('delete', { name });
    }
  }

  function drawCards(scenes) {
    const key = JSON.stringify([scenes.map(c => [c.name, c.shader, c.fade, c.transition, c.base?.deckA, c.base?.deckB]), App.schema?.deckA?.option_labels, catalog.size]);
    if (key !== cardsKey) {
      cardsKey = key;
      cards = new Map();
      cardsBox.replaceChildren(...(scenes.length
        ? scenes.map(scene => { const c = sceneCard(scene); cards.set(scene.name, c); return c.card; })
        : [App.el('p', { class: 'sc-empty' }, 'No scenes yet.',
          App.el('span', { class: 'edit-only' }, ' Set up a look on the Desk, then press “Save this look” above.'))]));
    }
  }

  /* ---- cue list ---- */
  function cueRow(name, i, cues) {
    const scene = App.state.show.scenes.find(s => s.name === name);
    const tag = App.el('span', { class: 'sc-tag', hidden: true });
    const play = button(name, () => command('launch', { index: i }), {
      class: 'btn sc-cuename', 'aria-label': `Launch cue ${i + 1}: ${name}`, 'aria-pressed': 'false' },
    );
    if (scene) play.append(App.el('small', {}, SceneLogic.fadeLabel(scene.fade, scene.transition)));
    const grip = button('⋮⋮', null, { class: 'btn sc-grip edit-only', 'aria-label': `Drag to move cue ${i + 1}`, title: 'Drag to reorder' });
    grip.addEventListener('pointerdown', event => startDrag(event, li, i));
    const number = button(String(i + 1), () => moveTo(i), { class: 'btn sc-numbtn edit-only',
      'aria-label': `Move cue ${i + 1} to another place`, title: 'Move to another place' });
    const missing = App.el('div', { class: 'sc-miss' });
    const li = App.el('li', { class: 'sc-cue' }, grip, number, App.el('span', { class: 'sc-num locked-only' }, String(i + 1)), play, tag, missing,
      App.el('div', { class: 'sc-cuebtns' },
        button('Stage', () => command('stage', { index: i }), { class: 'btn sc-mini advanced', 'aria-label': `Stage cue ${i + 1} ${name}` }),
        button('↑', () => setCues(SceneLogic.move(cues, i, i - 1)), { class: 'btn sc-mini edit-only', 'aria-label': `Move cue ${i + 1} up`, disabled: i === 0 }),
        button('↓', () => setCues(SceneLogic.move(cues, i, i + 1)), { class: 'btn sc-mini edit-only', 'aria-label': `Move cue ${i + 1} down`, disabled: i === cues.length - 1 }),
        button('×', () => setCues(cues.filter((_, k) => k !== i)), { class: 'btn sc-mini edit-only', 'aria-label': `Remove cue ${i + 1}`, title: 'Remove from the cue list (the scene stays)' })));
    return { li, play, tag, missing, name };
  }

  /* A far move with one choice, for a phone: ten taps on an arrow otherwise. */
  function moveTo(from) {
    const cues = App.state.show.cues;
    const place = App.el('select', { 'aria-label': 'New position' },
      cues.map((name, i) => App.el('option', { value: i }, i === from ? `${i + 1} (where it is)` : `${i + 1} (now: ${name})`)));
    place.value = from;
    const dialog = App.el('dialog', { class: 'dlg sc-edit', 'aria-labelledby': 'sc-move-title' },
      App.el('h2', { id: 'sc-move-title' }, 'Move “' + cues[from] + '”'),
      App.el('form', { onsubmit: event => {
        event.preventDefault();
        dialog.close();
        if (Number(place.value) !== from) setCues(SceneLogic.move(cues, from, Number(place.value)));
      } }, App.el('label', {}, 'To position', place),
      App.el('div', { class: 'dlg-actions' }, button('Cancel', () => dialog.close()), App.el('button', { type: 'submit', class: 'btn pri' }, 'Move'))));
    dialog.addEventListener('close', () => dialog.remove());
    document.body.append(dialog);
    dialog.showModal();
  }

  function drawCues(cues) {
    const key = JSON.stringify([cues, App.state.show.scenes.map(s => [s.name, s.fade, s.transition])]);
    if (key === cueKey || dragging) return;
    cueKey = key;
    cueRows = cues.map((name, i) => cueRow(name, i, cues));
    cueBox.replaceChildren(...(cueRows.length ? cueRows.map(r => r.li)
      : [App.el('li', { class: 'sc-empty' }, 'No cues yet. Saved scenes join the cue list automatically; Go and Next then step through it in order.')]));
  }

  /* Reorder by pointer (mouse, pen or touch): the grip follows the pointer, the other rows slide out of the way. */
  function startDrag(event, li, from) {
    if (App.live.active || (event.pointerType === 'mouse' && event.button !== 0)) return;
    event.preventDefault();
    const handle = event.currentTarget;
    const rows = cueRows.map(r => r.li);
    const rects = rows.map(r => r.getBoundingClientRect());
    const centers = rects.map(r => r.top + r.height / 2);
    const startY = event.clientY;
    const step = rects.length > 1 ? rects[1].top - rects[0].top : rects[0].height;
    let target = from;
    dragging = true;
    li.classList.add('drag');
    rows.forEach(r => r !== li && r.classList.add('settle'));
    handle.setPointerCapture(event.pointerId);
    // Near the top or the bottom of the panel the list scrolls by itself, and the rows' places move with it.
    const scroller = li.closest('#main'), startScroll = scroller.scrollTop;
    let pointer = startY, frame = 0;
    const place = y => {
      pointer = y;
      const dy = y - startY + scroller.scrollTop - startScroll;
      li.style.transform = `translateY(${dy}px)`;
      target = SceneLogic.dropIndex(centers, from, centers[from] + dy);
      rows.forEach((r, i) => {
        if (r === li) return;
        const shift = from < target && i > from && i <= target ? -step : from > target && i >= target && i < from ? step : 0;
        r.style.transform = shift ? `translateY(${shift}px)` : '';
      });
    };
    const scroll = () => {
      const box = scroller.getBoundingClientRect(), edge = 80;      // the chip of shell_chip.js covers the lowest 60 px
      const list = cueBox.getBoundingClientRect();        // no further than the end of the list
      const speed = pointer < box.top + edge && list.top < box.top + edge ? pointer - box.top - edge
        : pointer > box.bottom - edge && list.bottom > box.bottom - edge ? pointer - box.bottom + edge : 0;
      if (speed) {
        const at = scroller.scrollTop;
        scroller.scrollTop = at + Math.max(-14, Math.min(14, speed / 4));
        if (scroller.scrollTop !== at) place(pointer);
      }
      frame = requestAnimationFrame(scroll);
    };
    frame = requestAnimationFrame(scroll);
    const move = e => place(e.clientY);
    const finish = commit => {
      cancelAnimationFrame(frame);
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      handle.removeEventListener('pointercancel', cancel);
      rows.forEach(r => { r.style.transform = ''; r.classList.remove('drag', 'settle'); });
      dragging = false;
      if (commit && target !== from) {
        const cues = App.state.show.cues;
        cueKey = null;
        setCues(SceneLogic.move(cues, from, target));
      }
    };
    const up = () => finish(true);
    const cancel = () => finish(false);
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
    handle.addEventListener('pointercancel', cancel);
  }

  function paintMissing(node, files) {
    const text = files ? '⚠ Missing ' + files.join(', ') : '';
    if (node.textContent !== text) node.textContent = text;
  }

  function render(state) {
    nav.render(state);
    renderAuto(state);
    const { scenes, cues } = state.show;
    const { current, cue, left, staged } = state.scene;
    const positions = SceneLogic.cuePositions(cues);
    drawCards(scenes);
    drawCues(cues);

    // live state, updated in place
    const estimates = App.cost.scenes(state);
    for (const [name, c] of cards) {
      App.cost.paint(c.cost, estimates.get(name));
      paintMissing(c.missing, state.missing?.[name]);
      App.prepare?.picture(c.card.firstChild, name);      // the picture of the scene itself (prepare.js)
      const on = name === current;
      c.card.classList.toggle('on', on);
      if (c.launch.getAttribute('aria-pressed') !== String(on)) c.launch.setAttribute('aria-pressed', String(on));
      const text = positions[name] ? 'Cue ' + positions[name].join(', ') : 'Not in cue list';
      if (c.where.textContent !== text) c.where.textContent = text;
    }
    const nextIndex = SceneLogic.nextCue(cue, cues.length, left);
    layout.classList.toggle('has-cues', cues.length > 0);
    cueRows.forEach((row, i) => {
      paintMissing(row.missing, state.missing?.[row.name]);
      const live = i === cue, next = i === nextIndex, isStaged = staged && staged.cue === i;
      row.li.classList.toggle('on', live);
      row.li.classList.toggle('next', next && !live);
      if (row.play.getAttribute('aria-pressed') !== String(live)) row.play.setAttribute('aria-pressed', String(live));
      const label = live ? 'Live' : isStaged ? 'Staged' : next ? 'Next' : '';
      if (row.tag.textContent !== label) {
        row.tag.textContent = label;
        row.tag.hidden = !label;
        row.tag.className = 'sc-tag ' + (live ? 'live' : isStaged ? 'staged' : 'next');
      }
    });
    const nextName = nextIndex == null ? null : cues[nextIndex];
    goButton.disabled = nextName == null;
    goButton.hidden = !cues.length;   // an empty list has nothing to go to: the empty-state line below says what to do
    const goLabel = nextName == null ? (cues.length ? 'End of the list' : 'No cues') : 'Go';
    if (goButton.dataset.k !== goLabel + nextName) {
      goButton.dataset.k = goLabel + nextName;
      goButton.replaceChildren(goLabel + (nextName == null ? '' : ' ›'), ...(nextName == null ? [] : [App.el('br'), App.el('span', {}, nextName)]));
      goButton.setAttribute('aria-label', nextName == null ? goLabel : 'Go to ' + nextName);
    }
    const hint = cues.length
      ? `${cues.length} cue${cues.length === 1 ? '' : 's'}. Go launches the one marked Next; tap any cue to jump to it.`
      : 'The running order of your show.';
    if (cueHint.textContent !== hint) cueHint.textContent = hint;

    // suggested name for the next save, unless the user is typing
    if (!nameTouched && document.activeElement !== nameInput) {
      const suggestion = SceneLogic.suggestName(scenes);
      if (nameInput.value !== suggestion) { nameInput.value = suggestion; syncSaveLabel(); }
    }
  }

  App.panel({ id: 'scenes', title: 'Scenes', order: 15, init, render });
})();
