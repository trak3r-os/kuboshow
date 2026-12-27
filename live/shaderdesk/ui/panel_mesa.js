(() => {
  const ID = 'mesa';
  const L = DeskLogic;
  const GROUPS_KEY = 'desk.groups';     // {section: true|false} — sections the user opened or closed by hand
  const MONITOR_KEY = 'desk.monitor';   // '1' when the user left the output monitor on
  const CSS = `
    .p-${ID} .group-summary {
      display: flex; align-items: center; flex-wrap: wrap; gap: .1rem .6rem; min-height: var(--touch); padding: .35rem 0;
      cursor: pointer; list-style: none; user-select: none;
    }
    .p-${ID} .group-summary::-webkit-details-marker { display: none; }
    .p-${ID} .group-summary::before { content: '▸'; color: var(--dim); width: 1em; transition: transform .12s; align-self: center; }
    .p-${ID} details[open] > .group-summary::before { transform: rotate(90deg); }
    .p-${ID} .group { min-width: 0; padding-block: .35rem; }
    .p-${ID} .group-title { margin: 0; color: var(--amber); }
    .p-${ID} .group:not([open]) .group-title { color: var(--dim); }
    .p-${ID} .group-hint { color: var(--dim); font-size: .75rem; flex: 1 1 12rem; }
    .p-${ID} .group-body { padding-bottom: .4rem; }
    .p-${ID} .layers-note {
      display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .8rem; margin-bottom: .4rem; padding: .5rem .7rem;
      background: var(--warn-bg); color: var(--amber); border: 1px solid var(--amber-d); border-radius: var(--r-sm); font-size: var(--t13);
    }
    .p-${ID} .layers-note[hidden] { display: none; }
    .p-${ID} .layers-note span { flex: 1 1 14rem; }
    .p-${ID} .control .control-input:disabled { opacity: .4; }
    .p-${ID} .mesa-controls { align-items: start; }
    .p-${ID} .control {
      display: grid; grid-template-columns: minmax(92px, .65fr) minmax(0, 1.5fr) auto auto;
      gap: .1rem .5rem; align-items: center; min-height: var(--touch);
    }
    .p-${ID} .control + .control { border-top: 1px solid var(--line-soft); }
    .p-${ID} .control-sub { display: block; font-size: .68rem; opacity: .7; line-height: 1.2; }
    .p-${ID} .control.unused .control-label { opacity: .65; }
    .p-${ID} .control-label {
      color: var(--dim); font-size: .8rem; user-select: none; -webkit-touch-callout: none; touch-action: manipulation;
    }
    .p-${ID} .control-input { width: 100%; margin: 0; grid-column: 2; }
    .p-${ID} .control.no-value .control-input { grid-column: 2 / 4; }
    .p-${ID} .control-input.row { gap: .3rem; flex-wrap: wrap; }
    .p-${ID} .control-input.row .btn, .p-${ID} .control button.control-input { min-width: 44px; }
    .p-${ID} .control select.control-input, .p-${ID} .control input[type=text].control-input { min-height: var(--touch-m); }
    .p-${ID} .transport .btn { min-width: 44px; }
    .p-${ID} .control-value { text-align: right; min-width: 4ch; font: .75rem var(--mono); }
    .p-${ID} input[type=range] { height: var(--touch); cursor: ew-resize; }
    .p-${ID} .more-btn {
      min-width: var(--touch-s); min-height: var(--touch-s); padding: 0; background: var(--panel2); color: var(--dim); font-size: 1.1rem; line-height: 1;
      border: 1px solid var(--line-soft); border-radius: var(--r-sm); cursor: pointer; grid-column: 4;
    }
    .p-${ID} .more-btn:hover, .p-${ID} .more-btn[aria-expanded="true"] { color: var(--text); border-color: var(--line); }
    .p-${ID} .more-btn.linked { color: var(--accent); border-color: var(--accent-d); }
    .p-${ID} .more-btn.animated { color: var(--amber); border-color: var(--amber-d); }
    .p-${ID} .more-btn.linked.animated { border-style: dashed; }
    .p-${ID} .control-state { grid-column: 2 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .5rem; padding-bottom: .3rem; }
    .p-${ID} .control-state:empty { display: none; }
    .p-${ID} .control-state .meter { flex: 1 1 60px; min-width: 40px; }
    .p-${ID} .control-state .chip button {
      background: none; border: 0; color: inherit; cursor: pointer; padding: 0 0 0 .3rem; font: inherit; min-width: 24px; min-height: 24px;
    }
    .p-${ID} .control-state .chip.acc { color: var(--accent); }
    .p-${ID} .control-state .chip.warn { color: var(--amber); }
    .desk-menu {
      position: fixed; z-index: 60; min-width: 240px; max-width: min(320px, calc(100vw - 16px)); padding: .3rem;
      background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); box-shadow: 0 10px 34px var(--shade);
    }
    .desk-menu button {
      display: block; width: 100%; min-height: var(--touch); padding: .4rem .7rem; text-align: left; background: none; border: 0;
      border-radius: var(--r-xs); color: var(--text); font: inherit; font-size: var(--t13); cursor: pointer;
    }
    .desk-menu button:hover:not(:disabled), .desk-menu button:focus-visible { background: var(--hover); }
    .desk-menu button:disabled { color: var(--dim); cursor: default; opacity: .6; }
    .desk-menu small { display: block; color: var(--dim); font-size: var(--t11); margin-top: 1px; }
    .desk-learn {
      position: sticky; top: 0; z-index: 9; display: flex; align-items: center; gap: .6rem; flex-wrap: wrap; margin-bottom: .6rem;
      padding: .5rem .8rem; background: var(--warn-bg); color: var(--amber); border: 1px solid var(--amber-d); border-radius: var(--r-sm);
    }
    .desk-learn[hidden] { display: none; }
    .desk-learn span { flex: 1 1 14rem; }

    .p-${ID} .mesa-tools { display: flex; flex-wrap: wrap; align-items: flex-end; gap: .6rem 1.1rem; margin-bottom: .9rem; }
    .p-${ID} .mesa-grp { display: grid; gap: .2rem; min-width: 0; }
    .p-${ID} .mesa-grp-label { color: var(--dim); font-size: var(--t10); letter-spacing: 1.5px; text-transform: uppercase; }
    .p-${ID} .mesa-grp-body { display: flex; align-items: center; gap: .5rem; flex-wrap: wrap; }
    .p-${ID} .mesa-tools .cue-bar, .p-${ID} .mesa-tools .tempo-toolbar { margin: 0; }
    .p-${ID} .transport { display: flex; align-items: center; gap: .5rem; min-width: 0; }
    .p-${ID} .show-name { font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 22ch; }
    .p-${ID} .mesa-clock { display: none; font: .72rem var(--mono); color: var(--dim); margin-left: auto; }
    .p-${ID} .monitor-btn { gap: .5rem; }
    .p-${ID} .monitor-btn::before { content: ''; width: 9px; height: 9px; border-radius: 50%; background: var(--dim); }
    .p-${ID} .monitor-btn.on::before { background: var(--ok); box-shadow: 0 0 6px var(--ok); }
    @media (max-width: 760px) {
      .p-${ID} .mesa-grp-play { flex: 1 1 100%; }
      .p-${ID} .mesa-grp-play .mesa-grp-body, .p-${ID} .mesa-grp-play .transport { width: 100%; }
    }
    @media (max-width: 430px) {
      .p-${ID} .mesa-clock { display: inline; }
      .p-${ID} .mesa-tools { gap: .4rem .7rem; margin-bottom: .6rem; }
      .p-${ID} .show-name { max-width: 14ch; }
    }

    .p-${ID} .mesa-body { display: flex; flex-direction: column; gap: .75rem; }
    .p-${ID} .mesa-main { min-width: 0; order: 0; }
    .p-${ID} .mesa-side { display: contents; }
    .p-${ID} .mesa-side[hidden] { display: none; }
    .p-${ID} .mesa-live {
      position: sticky; top: 0; z-index: 6; order: -2; padding: .35rem 0; background: var(--bg); box-shadow: 0 8px 10px -8px #000;
    }
    .p-${ID} .mesa-live[hidden], .p-${ID} .mesa-staged-preview[hidden] { display: none; }
    .p-${ID} .mesa-staged-preview { order: -1; }
    .p-${ID} .mesa-staged-header { display: flex; align-items: center; gap: .5rem; margin-bottom: .25rem; }
    .p-${ID} .mesa-preview-head { color: var(--dim); font-size: var(--t10); letter-spacing: 1.5px; text-transform: uppercase; }
    .p-${ID} .mesa-preview-stage {
      position: relative; width: calc(22dvh * 16 / 9); max-width: 100%; aspect-ratio: 16/9; margin: .2rem auto 0 0;
      background: #000; border: 1px solid var(--line); border-radius: var(--r-sm); overflow: hidden;
    }
    .p-${ID} .mesa-preview-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
    .p-${ID} .mesa-preview-status { position: absolute; top: 50%; width: 100%; text-align: center; color: var(--dim); font-size: var(--t12); }
    @media (min-width: 1100px) {
      .p-${ID} .mesa-body.has-side { display: grid; grid-template-columns: minmax(0, 1fr) 360px; align-items: start; gap: 1rem; }
      .p-${ID} .mesa-side { display: block; position: sticky; top: 0; order: 2; }
      .p-${ID} .mesa-live { position: static; padding: 0; background: none; box-shadow: none; }
      .p-${ID} .mesa-staged-preview { margin-top: .9rem; }
      .p-${ID} .mesa-preview-stage { width: 100%; max-width: none; }
    }

    .p-${ID} .render-status { margin: 0 0 .75rem; font: .75rem var(--mono); color: var(--dim); align-items: baseline; flex-wrap: wrap; gap: .1rem .8rem; }
    .p-${ID} .render-status.err, .p-${ID} .deck-status.err { color: var(--bad); }
    .p-${ID} .mesa-bottom { display: grid; gap: .6rem; margin-top: 1rem; }
    .p-${ID} .mesa-bottom > h2 { margin: .4rem 0 0; }
    .p-${ID} .mesa-bottom > * { margin: 0 !important; }
    @media (max-width: 480px) {
      .p-${ID} .control { grid-template-columns: minmax(72px, .6fr) minmax(0, 1.3fr) auto auto; }
      .p-${ID} .more-btn { min-height: var(--touch-m); min-width: 40px; }
    }
  `;

  const readJSON = (key, fallback) => {
    try { const v = JSON.parse(localStorage.getItem(key)); return v && typeof v === 'object' ? v : fallback; } catch (_) { return fallback; }
  };
  const save = (key, value) => { try { localStorage.setItem(key, typeof value === 'string' ? value : JSON.stringify(value)); } catch (_) {} };

  let root, fields, controls = {}, groupEls = {}, shaders = [], lastSignature = '', groupSig = '', prefs = {};
  let preview, stagedPreview, cues, projectionCues, tapTempo, quality, history, avOutput, avExport, starterControls, picker, effects;
  let costLine, knobSig = '', learnBanner, learnKey = null, restoredMonitor = false, sideEl, bodyEl;

  /* A small caption above a cluster of header controls. */
  const captioned = (label, cls, ...kids) => App.el('div', { class: 'mesa-grp ' + cls },
    App.el('span', { class: 'mesa-grp-label', 'aria-hidden': 'true' }, label), App.el('div', { class: 'mesa-grp-body' }, ...kids));

  /* ---------------------------------------------------------------- output monitor */
  function initPreview() {
    const toggle = App.el('button', {
      class: 'btn monitor-btn', type: 'button', 'aria-pressed': 'false',
      title: 'See what the projector shows, from this screen. Off by default to save the Raspberry Pi some work; the choice is remembered here.',
      onclick: async () => {
        toggle.disabled = true;
        const enabled = !App.state.preview.enabled;
        const result = await App.post('/api/preview', { enabled });
        if (result) save(MONITOR_KEY, enabled ? '1' : '0');
        toggle.disabled = false;
      }
    }, 'Output monitor');
    const image = App.el('img', { class: 'mesa-preview-img', alt: 'Projection output', hidden: true });
    const status = App.el('div', { class: 'mesa-preview-status', role: 'status' });
    const stage = App.el('div', { class: 'mesa-preview-stage', hidden: true }, image, status);
    const wrap = App.el('div', { class: 'mesa-live', hidden: true },
      App.el('div', { class: 'mesa-preview-head' }, 'Live output'), stage);
    preview = { toggle, image, status, stage, wrap, version: 0 };
    image.addEventListener('load', () => {
      if (preview.version && !stage.hidden) {
        image.hidden = false;
        status.textContent = '';
      }
    });
    image.addEventListener('error', () => {
      if (!stage.hidden) status.textContent = 'Error loading the output';
    });
  }

  function renderPreview(state) {
    const { enabled, version, error } = state.preview;
    const { toggle, image, status, stage, wrap } = preview;
    if (!restoredMonitor) {
      restoredMonitor = true;
      if (!enabled && localStorage.getItem(MONITOR_KEY) === '1') App.post('/api/preview', { enabled: true });
    }
    toggle.setAttribute('aria-pressed', String(enabled));
    toggle.classList.toggle('on', enabled);
    stage.hidden = wrap.hidden = !enabled;
    if (!enabled || !version || error) {
      image.hidden = true;
      image.removeAttribute('src');
      preview.version = 0;
      const message = !enabled ? '' : error ? 'Error reading the output' : 'Waiting for signal…';
      if (status.textContent !== message) status.textContent = message;
      return;
    }
    if (version !== preview.version && (!image.hasAttribute('src') || image.complete)) {
      preview.version = version;
      image.src = '/preview.jpg?v=' + version;
    }
  }

  function initStagedPreview() {
    const nameEl = App.el('span', { class: 'show-name' });
    const header = App.el('div', { class: 'mesa-staged-header' },
      App.el('span', { class: 'mesa-preview-head' }, 'Staged (next)'), nameEl);
    const statusEl = App.el('div', { class: 'mesa-preview-status', role: 'status' });
    const image = App.el('img', { class: 'mesa-preview-img', alt: 'Staged preview', hidden: true });
    const stage = App.el('div', { class: 'mesa-preview-stage', hidden: true }, image, statusEl);
    const wrap = App.el('div', { class: 'mesa-staged-preview' }, header, stage);
    image.addEventListener('load', () => {
      const staged = App.state && App.state.scene && App.state.scene.staged;
      const guest = OperatorAccess.guest;
      if (!guest && staged && stagedPreview.revision === staged.revision) {
        image.hidden = false;
        statusEl.textContent = '';
      }
    });
    image.addEventListener('error', () => {
      if (!stage.hidden) statusEl.textContent = 'Error loading staged preview';
    });
    return { wrap, header, nameEl, image, statusEl, stage, revision: 0, version: 0 };
  }

  function renderStagedPreview(state) {
    if (!stagedPreview) return;
    const { wrap, nameEl, image, statusEl, stage } = stagedPreview;
    const staged = state.scene && state.scene.staged;
    const sp = state.stagedPreview;
    const reset = () => {
      image.hidden = true;
      image.removeAttribute('src');
      stagedPreview.revision = 0;
      stagedPreview.version = 0;
    };
    const say = msg => { if (statusEl.textContent !== msg) statusEl.textContent = msg; };
    if (!staged) {
      wrap.hidden = true;
      stage.hidden = true;
      reset();
      return;
    }
    wrap.hidden = false;
    if (nameEl.textContent !== (staged.name || '')) nameEl.textContent = staged.name || '';
    if (OperatorAccess.guest) {
      stage.hidden = true;
      reset();
      say('Staged preview unavailable for guest');
      return;
    }
    if (!sp || sp.error) {
      stage.hidden = false;
      reset();
      say(sp && sp.error ? 'Error loading staged preview' : 'Waiting for staged preview…');
      return;
    }
    if (sp.revision !== staged.revision || !sp.version) {
      stage.hidden = false;
      reset();
      say('Waiting for staged preview…');
      return;
    }
    stage.hidden = false;
    if (sp.revision !== stagedPreview.revision) {
      reset();
      stagedPreview.revision = sp.revision;
      stagedPreview.version = sp.version;
      image.src = '/staged-preview.jpg?revision=' + sp.revision + '&v=' + sp.version;
      return;
    }
    if (sp.version !== stagedPreview.version) {
      stagedPreview.version = sp.version;
      if (!image.hasAttribute('src') || image.complete) {
        image.src = '/staged-preview.jpg?revision=' + sp.revision + '&v=' + sp.version;
      }
    }
  }

  /* ---------------------------------------------------------------- init */
  const init = (r) => {
    root = r;
    App.addCSS(CSS);
    prefs = readJSON(GROUPS_KEY, {});

    const loadShaders = () => fetch('/api/shaders').then(res => res.json()).then(data => {
      shaders = data.shaders || [];
      picker.setShaders(shaders, data.unmeasured);
      App.cost.setShaders(data);
    }).catch(() => {});
    App.on('shaders', loadShaders);
    loadShaders();

    learnBanner = App.el('div', { class: 'desk-learn', role: 'status', hidden: true },
      App.el('span', {}), App.el('button', { type: 'button', class: 'btn sm', onclick: () => App.learn.cancel() }, 'Cancel'));
    App.on('learn', active => {
      learnBanner.hidden = !active;
      if (!active) { learnKey = null; return; }
      const label = displayLabel(learnKey);
      learnBanner.firstChild.textContent = 'Move a MIDI knob, fader or any input now to link it to “' + label + '”.';
    });

    const transport = App.el('div', { class: 'transport', role: 'group', 'aria-label': 'Transport' },
      App.el('button', { class: 'btn pri transport-btn', type: 'button', 'aria-label': 'Play', title: 'Play / pause the show clock (Space in Perform mode)',
        onclick: () => App.transport(App.state.playing ? 'pause' : 'play') }, '▶'),
      App.el('button', { class: 'btn transport-btn', type: 'button', 'aria-label': 'Stop', title: 'Stop and go back to the start', onclick: () => App.transport('stop') }, '■'),
      App.el('button', { class: 'btn transport-btn edit-only', type: 'button', 'aria-label': 'Loop', 'aria-pressed': 'false', title: 'Loop the show when it reaches the end',
        onclick: () => {
          const doc = App.show();
          doc.loop = !doc.loop;
          App.configure(doc);
        } }, '↻'),
      App.el('span', { class: 'show-name', title: 'Show name' }, App.state.show.name),
      App.el('span', { class: 'mesa-clock', 'aria-label': 'Elapsed time' }));
    cues = App.cueControls();
    projectionCues = ZoneCues.create();
    tapTempo = App.tempoTap();
    quality = App.qualityControls();
    history = App.historyControls();
    picker = App.shaderPicker();
    effects = App.effectTiles();
    initPreview();
    stagedPreview = initStagedPreview();
    starterControls = App.starterControls();
    avOutput = App.avOutput();
    avExport = App.avExport();

    // Hidden in the basic view: the Live/Staged cue bar, zone cues, tap tempo, recording, export and render quality.
    const cueGroup = captioned('Cues', '', cues.root);
    const tempoGroup = captioned('Tempo', '', tapTempo.root);
    projectionCues.root.classList.add('advanced');
    for (const part of [quality.root, avOutput.root, avExport.root]) part.classList.add('advanced');

    const surprise = App.el('button', { type: 'button', class: 'btn', title: 'Try random knobs, hue and effect on this shader. Undo brings the old look back',
      onclick: () => {
        const { show } = App.state;
        const taken = [...(show.bindings || []), ...(show.tracks || [])].map(item => item.param);
        App.set(L.randomLook(App.schema, taken));
        App.toast('New random look. Undo to go back');
      } }, 'Surprise me');

    root.append(learnBanner,
      App.el('div', { class: 'mesa-tools' },
        captioned('Playback', 'mesa-grp-play', transport), captioned('On screen', '', App.overlayButtons()), captioned('Output', '', preview.toggle), captioned('History', 'edit-only', history.root), captioned('Look', 'edit-only', surprise)),
      App.el('div', { class: 'mesa-tools advanced' }, cueGroup, tempoGroup));
    root.append(projectionCues.root, starterControls.root);

    fields = App.el('div', { class: 'mesa-controls' });
    const performance = App.el('span', { id: 'performance', title: 'Frames per second and milliseconds per frame of the output' });
    const status = App.el('div', { class: 'render-status row' }, App.el('span', { class: 'deck-status' }), performance);
    costLine = App.cost.line();
    const bottom = App.el('section', { class: 'mesa-bottom advanced' },
      App.el('h2', {}, 'Output tools'), avOutput.root, avExport.root, quality.root);
    const main = App.el('div', { class: 'mesa-main' }, picker.root, effects.root, status, costLine.root, fields, bottom);
    sideEl = App.el('div', { class: 'mesa-side' }, preview.wrap, stagedPreview.wrap);
    bodyEl = App.el('div', { class: 'mesa-body' }, main, sideEl);
    root.append(bodyEl);
    document.addEventListener('keydown', event => { if (event.key === 'Escape' && learnKey) App.learn.cancel(); });
    if (App.palette && App.palette.register) App.palette.register(knobNameEntries);
  };

  /* ---------------------------------------------------------------- sections */
  function applyGroup(group) {
    const { details, info } = groupEls[group];
    const wanted = prefs[group] !== undefined ? prefs[group] : info.used;
    if (details.open !== wanted) details.open = wanted;
  }

  function updateGroups(state) {
    const used = L.usedSources(state), layers = !!(state.render && state.render.modo === 'layers');
    const sig = JSON.stringify([used, layers]);
    if (sig === groupSig) return;
    groupSig = sig;
    for (const [name, entry] of Object.entries(groupEls)) {
      entry.info = L.groupInfo(name, used, layers);
      entry.details.style.order = String(entry.info.tier);
      entry.details.classList.toggle('advanced', entry.info.advanced);
      if (entry.hintEl.textContent !== entry.info.hint) entry.hintEl.textContent = entry.info.hint;
      applyGroup(name);
    }
  }

  function createGroup(name, params, state) {
    const live = params.some(p => p.live);
    const hintEl = App.el('span', { class: 'group-hint' });
    const summary = App.el('summary', { class: 'group-summary', title: 'Show or hide this section' },
      App.el('h2', { class: 'group-title' }, name), hintEl);
    const details = App.el('details', { class: 'group card' + (live ? '' : ' edit-only'), 'data-group': name }, summary);
    summary.addEventListener('click', event => {
      event.preventDefault();             // we set `open` ourselves so that the choice can be remembered
      const wanted = !details.open;
      details.open = wanted;
      const auto = groupEls[name].info.used;
      if (wanted === auto) delete prefs[name]; else prefs[name] = wanted;
      save(GROUPS_KEY, prefs);
    });
    const body = App.el('div', { class: 'group-body' });
    for (const p of params) {
      const control = createControl(p, state);
      body.append(control);
      controls[p.key] = control;
    }
    details.append(body);
    groupEls[name] = { details, hintEl, info: { used: true } };
    return details;
  }

  /* While layers draw the picture the decks, Mix and blend do nothing: say so, and where the layers come from. */
  const DECK_ONLY = ['deckA', 'deckB', 'mix', 'blend'];
  function paintLayers(state) {
    const decks = groupEls.Decks && groupEls.Decks.details.querySelector('.group-body');
    if (!decks) return;
    const layered = state.render?.modo === 'layers';
    for (const key of DECK_ONLY) {
      const input = controls[key] && controls[key].querySelector('.control-input');
      if (input && input.disabled !== layered) input.disabled = layered;
    }
    let note = decks.querySelector('.layers-note');
    if (!note) {
      if (!layered) return;
      const open = App.el('button', { type: 'button', class: 'btn edit-only', onclick: () => App.select(open.dataset.panel) });
      note = App.el('div', { class: 'layers-note', role: 'status' }, App.el('span', {}), open);
      decks.prepend(note);
    }
    note.hidden = !layered;
    if (!layered) return;
    const scene = state.show.scenes.find(s => s.name === state.scene.current);
    const held = !!(scene && scene.layers);
    const text = (held ? 'Layers of the scene “' + scene.name + '” are' : 'Layers are')
      + ' drawing the picture, so deck A, deck B, Mix and blend do nothing now.';
    const [span, open] = note.children;
    if (span.textContent !== text) span.textContent = text;
    open.dataset.panel = held ? 'scenes' : 'layers';
    const label = held ? 'Open Scenes' : 'Open Layers';
    if (open.textContent !== label) open.textContent = label;
  }

  /* ---------------------------------------------------------------- render */
  const SOURCE_NAME = id => L.SOURCE_LABELS[id] || id;

  const render = (state) => {
    renderPreview(state);
    renderStagedPreview(state);
    const hasSide = state.preview.enabled || !!(state.scene && state.scene.staged);
    sideEl.hidden = !hasSide;
    bodyEl.classList.toggle('has-side', hasSide);
    starterControls.render(state);
    avOutput.render();
    cues.render(state);
    projectionCues.render(state);
    tapTempo.render(state);
    quality.render(state);
    history.render(state);
    picker.render(state);
    effects.render(state);
    costLine.render(state);
    const perf = state.performance;
    const performanceEl = root.querySelector('#performance');
    const rate = perf?.fps ? `${perf.fps.toFixed(1)} fps · ${perf.ms.toFixed(1)} ms` : '';
    if (performanceEl.textContent !== rate) performanceEl.textContent = rate;
    const clock = root.querySelector('.mesa-clock');
    const position = App.fmtTime(state.position);
    if (clock.textContent !== position) clock.textContent = position;

    const playBtn = root.querySelector('.transport-btn');
    const glyph = state.playing ? '⏸' : '▶';
    if (playBtn.textContent !== glyph) {
      playBtn.textContent = glyph;
      playBtn.setAttribute('aria-label', state.playing ? 'Pause' : 'Play');
    }
    const loopBtn = root.querySelector('.transport-btn:nth-child(3)');
    loopBtn.classList.toggle('on', !!state.show.loop);
    loopBtn.setAttribute('aria-pressed', String(!!state.show.loop));
    const showName = root.querySelector('.transport .show-name');
    if (showName.textContent !== state.show.name) showName.textContent = state.show.name;

    // Which sources are on, and shader compilation errors.
    const rs = root.querySelector('.deck-status');
    const r = state.render;
    let sourceStatus = '';
    if (r?.modo === 'layers') {
      const layers = state.activeLayers || [];
      sourceStatus = layers.filter(layer => r.decks[layer.id]?.renderiza).map(layer => layer.name).join(' · ');
      if (!sourceStatus) sourceStatus = 'All layers hidden';
    } else if (r?.decks) {
      const deck = slot => {
        const source = r.decks[slot];
        return 'Deck ' + slot + ': ' + (source?.activa ? SOURCE_NAME(source.activa) : '–') + (source?.renderiza ? '' : ' (hidden)');
      };
      sourceStatus = [deck('A'), deck('B')].join(' · ');
    }
    const notice = r?.fuentes?.live?.aviso;          // e.g. why a loop mode plays as a normal loop
    const text = sourceStatus + (notice ? ' · ' + notice : '') + (r?.error ? ' · ⚠ ' + r.error : '');
    if (rs.textContent !== text) rs.textContent = text;
    rs.classList.toggle('err', !!r?.error);

    // Build controls if the schema changed
    // uploading a logo or font changes the options of model and font
    const signature = JSON.stringify([Object.keys(state.schema).filter(k => k !== 'blackout'),
      state.schema.model?.options, state.schema.font?.options]);
    if (signature !== lastSignature) {
      lastSignature = signature;
      groupSig = '';
      knobSig = '';
      controls = {};
      groupEls = {};
      fields.replaceChildren();
      const groups = {};
      Object.entries(state.schema).forEach(([k, v]) => {
        if (k === 'blackout') return;
        (groups[v.group || 'Other'] ||= []).push({ key: k, ...v });
      });
      Object.entries(groups).forEach(([name, params]) => fields.append(createGroup(name, params, state)));
    }
    updateGroups(state);
    paintKnobs(state);
    paintLayers(state);

    Object.entries(controls).forEach(([key, control]) => {
      if (!control.dataset.dragging && !control.dataset.focused) updateControlValue(control, key, state);
      updateControlState(control, key, state);
    });
  };

  /* ---------------------------------------------------------------- one control */
  /* The name shown for a control: a shader's own name for Knob 1-4, else the schema label. */
  const displayLabel = key => (controls[key] && controls[key].dataset.name) || App.schema[key]?.label || key;

  /* Knob 1-4 take the names the current shader declares ("Rotation speed"), with "Knob 1" as small text. A knob the
     shader does not name keeps its plain name, with a quiet note when the shader names others (else we do not know). */
  function paintKnobs(state) {
    const current = shaders.find(x => x.id === state.shader);
    const names = ShaderRank.knobNames(current);
    const declared = Object.keys(names).length > 0;
    const sig = state.shader + '|' + (current ? JSON.stringify(names) : '-');
    if (sig === knobSig) return;
    knobSig = sig;
    for (const key of ShaderRank.KNOBS) {
      const control = controls[key];
      const plain = state.schema[key]?.label;
      if (!control || !plain) continue;
      const labelEl = control.querySelector('.control-label');
      const main = names[key] || plain;
      control.dataset.name = main;
      control.classList.toggle('unused', declared && !names[key]);
      const sub = names[key] ? plain : declared ? 'not used by this shader' : '';
      labelEl.replaceChildren(main, sub ? App.el('small', { class: 'control-sub' }, sub) : '');
    }
  }
  const knobNameEntries = () => ShaderRank.KNOBS.filter(key => controls[key] && controls[key].dataset.name !== App.schema[key]?.label)
    .map(key => ({ title: controls[key].dataset.name, group: 'Controls', hint: App.schema[key].label, keywords: 'knob shader control',
      disabled: App.live.active, run: () => { App.select('mesa'); App.desk.reveal(key); const c = controls[key]; if (c) { c.scrollIntoView({ block: 'center' }); const f = c.querySelector('input, select, button'); if (f) f.focus({ preventScroll: true }); } } }));

  const shownDefault = param => {
    const d = param.default;
    if (param.type === 'number') return App.fmtValue(d, param.min, param.max, param.step) + L.unitFor(param.key, param);
    if (param.type === 'bool') return d ? 'on' : 'off';
    if (param.type === 'enum') return param.option_labels?.[d] || d;
    return d === '' ? 'empty' : String(d);
  };

  /* A reset also ends whatever keeps moving the control by itself (oscillator, beat, sound); a knob or a button stays
     linked, as it only moves the control when somebody uses it. */
  const movingLink = key => { const link = EffectLogic.linkFor(App.state, key); return link && EffectLogic.selfMoving(link.source) ? link : null; };

  async function resetControl(key) {
    const param = App.schema[key];
    const control = controls[key];
    if (!param || param.default === undefined) return;
    const label = displayLabel(key), link = movingLink(key);
    const text = label + ' reset to ' + shownDefault({ key, ...param });
    if (link) {
      const no = EffectLogic.ended(App.state, link.source);
      if (!(await App.effects.stop({ [key]: param.default })).length) return;
      App.toast(text + '. It no longer ' + no + '.', 'ok', { action: { label: 'Undo', run: () => App.stepHistory('undo') } });
    } else {
      App.set({ [key]: param.default });
      App.toast(text);
    }
    if (control) updateControlValue(control, key, App.state);
  }

  const createControl = (param, state) => {
    const { key, type, label, min, max, step, options, default: def, max_len } = param;
    const unit = L.unitFor(key, param);
    const fmt = v => App.fmtValue(v, min, max, step) + unit;
    const value = state.values[key] ?? def;

    const control = App.el('div', { class: 'control' + (param.live ? '' : ' edit-only') + (type === 'number' ? '' : ' no-value'), 'data-key': key });

    // Double-click (mouse) or long-press (touch) on the name puts the control back to its default.
    let pressTimer = null, pressed = null;
    const stopPress = () => { clearTimeout(pressTimer); pressTimer = null; };
    const labelEl = App.el('label', {
      class: 'control-label', for: `ctrl-${key}`, id: `label-${key}`,
      title: def === undefined ? null : 'Double-click (or long-press) the name to reset to ' + shownDefault({ key, ...param }),
      ondblclick: event => { event.preventDefault(); resetControl(key); },
      onpointerdown: event => {
        if (event.pointerType === 'mouse') return;
        pressed = { x: event.clientX, y: event.clientY };
        stopPress();
        pressTimer = setTimeout(() => { pressTimer = null; resetControl(key); }, 650);
      },
      onpointermove: event => { if (pressTimer && Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y) > 8) stopPress(); },
      onpointerup: stopPress, onpointercancel: stopPress,
      oncontextmenu: event => { if (event.pointerType !== 'mouse') event.preventDefault(); },
    }, label);
    control.append(labelEl);

    let inputEl, valueEl;

    if (type === 'number') {
      inputEl = App.el('input', {
        type: 'range',
        id: `ctrl-${key}`,
        min, max, step,
        value,
        class: 'control-input',
        oninput: (e) => {
          const v = App.clamp(parseFloat(e.target.value), min, max);
          e.target.value = v;
          valueEl.textContent = fmt(v);
          App.set({ [key]: v });
        },
        onpointerdown: () => control.dataset.dragging = 'true',
        onpointerup: () => control.dataset.dragging = 'false',
        onpointercancel: () => control.dataset.dragging = 'false',
        onblur: () => control.dataset.dragging = 'false',
        ondblclick: () => resetControl(key),
      });
      valueEl = App.el('span', { class: 'control-value', 'aria-hidden': 'true' }, fmt(value));
    }
    else if (type === 'bool') {
      inputEl = App.el('button', {
        type: 'button', 'aria-pressed': String(!!value), 'aria-labelledby': `label-${key}`,
        class: `btn control-input ${value ? 'on' : ''}`,
        onclick: () => {
          const newValue = !App.state.values[key];
          App.set({ [key]: newValue });
          inputEl.classList.toggle('on', newValue);
          inputEl.setAttribute('aria-pressed', String(newValue));
          inputEl.textContent = newValue ? 'ON' : 'OFF';
        }
      }, value ? 'ON' : 'OFF');
    }
    else if (type === 'enum') {
      if (options.length <= 5) {
        inputEl = App.el('div', { class: 'row control-input', role: 'group', 'aria-labelledby': `label-${key}` });
        options.forEach(opt => {
          inputEl.append(App.el('button', {
            type: 'button', class: `btn sm ${value === opt ? 'on' : ''}`, 'data-option': opt, 'aria-pressed': String(value === opt),
            onclick: () => {
              App.set({ [key]: opt });
              inputEl.querySelectorAll('button').forEach(b => {
                b.classList.toggle('on', b.dataset.option === opt);
                b.setAttribute('aria-pressed', String(b.dataset.option === opt));
              });
            }
          }, param.option_labels?.[opt] || opt));
        });
      } else {
        inputEl = App.el('select', {
          class: 'control-input', id: `ctrl-${key}`,
          onchange: (e) => App.set({ [key]: e.target.value })
        });
        options.forEach(opt => {
          inputEl.append(App.el('option', { value: opt, selected: value === opt }, param.option_labels?.[opt] || opt));
        });
      }
    }
    else if (type === 'text') {
      inputEl = App.el('input', {
        type: 'text',
        id: `ctrl-${key}`,
        value,
        maxLength: max_len,
        class: 'control-input',
        onfocus: () => control.dataset.focused = 'true',
        onblur: () => control.dataset.focused = 'false',
        oninput: App.debounce((e) => {
          App.set({ [key]: e.target.value });
        }, 300)
      });
    }

    control.append(inputEl);
    if (valueEl) control.append(valueEl);

    const more = App.el('button', {
      type: 'button', class: 'more-btn edit-only', 'aria-haspopup': 'menu', 'aria-expanded': 'false',
      'aria-label': 'Options for ' + label, title: 'Options: link to a knob, animate, reset to default',
      onclick: () => openMenu(key, more),
    }, '⋯');
    control.append(more);
    control._more = more;
    control._state = App.el('div', { class: 'control-state' });
    control.append(control._state);
    return control;
  };

  const updateControlValue = (control, key, state) => {
    const param = state.schema[key];
    if (!param) return;
    const value = state.values[key] ?? param.default;
    const inputEl = control.querySelector('.control-input');
    const valueEl = control.querySelector('.control-value');

    if (param.type === 'number') {
      if (inputEl.value !== String(value)) inputEl.value = value;
      if (valueEl) {
        const text = App.fmtValue(value, param.min, param.max, param.step) + L.unitFor(key, param);
        if (valueEl.textContent !== text) valueEl.textContent = text;
      }
    }
    else if (param.type === 'bool') {
      inputEl.classList.toggle('on', !!value);
      inputEl.setAttribute('aria-pressed', String(!!value));
      const text = value ? 'ON' : 'OFF';
      if (inputEl.textContent !== text) inputEl.textContent = text;
    }
    else if (param.type === 'enum') {
      if (param.options.length <= 5) {
        inputEl.querySelectorAll('button').forEach(b => {
          b.classList.toggle('on', b.dataset.option === value);
          b.setAttribute('aria-pressed', String(b.dataset.option === value));
        });
      } else if (inputEl.value !== value) {
        if (!param.options.includes(value) && param.user_pattern) {     // a logo or font this desk does not have
          inputEl.append(App.el('option', { value }, value + ' (not on this desk)'));
        }
        inputEl.value = value;
      }
    }
    else if (param.type === 'text') {
      if (inputEl.value !== value) inputEl.value = value;
    }
  };

  /* What drives a control besides the user: a link to an input or oscillator, or a timeline track. */
  const updateControlState = (control, key, state) => {
    const binding = EffectLogic.linkFor(state, key);
    const track = (state.show.tracks || []).find(t => t.param === key);
    const name = binding && EffectLogic.linkName(state, binding.source, InputsLogic.describe);
    const held = track && state.held?.params.includes(key) ? state.held.scene : '';
    const sig = (binding ? binding.source + name.short : '') + '|' + (track ? (state.playing ? 'play' : 'stop') + held : '') + '|' + displayLabel(key);
    if (control.dataset.driven !== sig) {
      control.dataset.driven = sig;
      const label = displayLabel(key);
      const chips = [];
      control._meter = null;
      if (binding) {
        const own = EffectLogic.selfMoving(binding.source);
        chips.push(App.el('span', { class: 'chip acc', title: label + ': ' + name.long + '.' },
          '⚡ ' + name.short,
          App.el('button', { type: 'button', class: 'edit-only', 'aria-label': (own ? 'Stop moving ' + label : 'Unlink ' + label),
            title: own ? 'Stop' : 'Unlink', onclick: () => App.unbind(key) }, '✕')));
        control._meter = App.el('i', { style: { width: '0%' } });
        chips.push(App.el('div', { class: 'meter', 'aria-hidden': 'true' }, control._meter));
      }
      if (track) {
        chips.push(App.el('span', { class: 'chip warn', title: 'A timeline track moves ' + label + ' while the show plays. Edit it in Timeline.' },
          held ? '▦ Held by scene ' + held : state.playing ? '▦ Moving with the timeline' : '▦ Animated by the timeline'));
      }
      control._state.replaceChildren(...chips);
      const more = control._more;
      more.classList.toggle('linked', !!binding);
      more.classList.toggle('animated', !!track);
      more.setAttribute('aria-label', 'Options for ' + label + (binding ? ', ' + name.short.toLowerCase() : '') + (track ? ', animated by the timeline' : ''));
    }
    if (control._meter && binding) {
      const width = `${(state.inputs[binding.source] || 0) * 100}%`;
      if (control._meter.style.width !== width) control._meter.style.width = width;
    }
  };

  /* Contract for other panels (command palette): open the section that holds a control so it can be scrolled to.
     The choice is not remembered: it is only there to make the control reachable. */
  App.desk = {
    reveal(key) {
      const control = controls[key];
      const details = control && control.closest('details');
      if (!details) return false;
      if (!details.open) details.open = true;
      return true;
    },
  };

  /* ---------------------------------------------------------------- per-control menu */
  let menu = null, menuButton = null;

  function closeMenu(refocus) {
    if (!menu) return;
    menu.remove();
    menu = null;
    document.removeEventListener('pointerdown', outside, true);
    document.removeEventListener('scroll', closeOnScroll, true);
    if (menuButton) {
      menuButton.setAttribute('aria-expanded', 'false');
      if (refocus) menuButton.focus();
    }
    menuButton = null;
  }
  const outside = event => { if (menu && !menu.contains(event.target) && event.target !== menuButton) closeMenu(false); };
  // Scrolling (also the browser scrolling the focused item into view) moves the menu with its button.
  const closeOnScroll = event => {
    if (!menu || menu.contains(event.target)) return;
    const r = menuButton.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) closeMenu(false); else placeMenu();
  };
  function placeMenu() {
    const r = menuButton.getBoundingClientRect(), m = menu.getBoundingClientRect();
    const left = Math.max(8, Math.min(r.right - m.width, innerWidth - m.width - 8));
    const top = r.bottom + 4 + m.height > innerHeight - 8 ? Math.max(8, r.top - m.height - 4) : r.bottom + 4;
    menu.style.left = left + 'px';
    menu.style.top = top + 'px';
  }

  function startLearn(key) {
    if (App.learn.active) App.learn.cancel();
    learnKey = key;
    App.learn.start(source => { App.bind(source, key); });
  }

  function openMenu(key, button) {
    const reopen = menuButton !== button;
    closeMenu(false);
    if (!reopen) return;
    const param = App.schema[key];
    if (!param) return;
    const binding = EffectLogic.linkFor(App.state, key);
    const track = (App.state.show.tracks || []).find(t => t.param === key);
    const items = [];
    if (binding) {
      items.push({ text: EffectLogic.selfMoving(binding.source) ? EffectLogic.stopText(App.state, binding.source)
        : 'Unlink from ' + InputsLogic.describe(binding.source).label,
        hint: 'The control goes back to manual', run: () => App.unbind(key) });
      items.push({ text: 'Link to a different knob or input…', hint: 'Then move the new MIDI knob or fader', run: () => startLearn(key) });
    } else {
      items.push({ text: 'Link to a knob or input…', hint: 'Then move a MIDI knob, fader or input to assign it', run: () => startLearn(key) });
    }
    // Written by the animation agent; it may load after this file, so check every time.
    if (param.type !== 'text' && key !== 'freeze' && App.animate && typeof App.animate.open === 'function') {
      items.push({ text: track ? 'Edit animation…' : 'Animate…', hint: 'Make it move on its own, over time', run: () => App.animate.open(key) });
    }
    const isDefault = param.default === undefined || (App.state.values[key] === param.default && !movingLink(key));
    items.push({
      text: 'Reset to default' + (param.default === undefined ? '' : ' (' + shownDefault({ key, ...param }) + ')'),
      disabled: isDefault, run: () => resetControl(key),
    });

    menu = App.el('div', { class: 'desk-menu', role: 'menu', 'aria-label': 'Options for ' + displayLabel(key) },
      items.map(item => App.el('button', {
        type: 'button', role: 'menuitem', disabled: item.disabled,
        onclick: () => { closeMenu(true); item.run(); },
      }, item.text, item.hint ? App.el('small', {}, item.hint) : null)));
    menu.addEventListener('keydown', event => {
      const list = [...menu.querySelectorAll('button:not(:disabled)')], i = list.indexOf(document.activeElement);
      if (event.key === 'Escape') { event.preventDefault(); closeMenu(true); }
      else if (event.key === 'Tab') closeMenu(false);
      else if (event.key === 'ArrowDown') { event.preventDefault(); list[(i + 1) % list.length].focus(); }
      else if (event.key === 'ArrowUp') { event.preventDefault(); list[(i - 1 + list.length) % list.length].focus(); }
    });
    document.body.append(menu);
    menuButton = button;
    placeMenu();
    button.setAttribute('aria-expanded', 'true');
    document.addEventListener('pointerdown', outside, true);
    document.addEventListener('scroll', closeOnScroll, true);
    const first = menu.querySelector('button:not(:disabled)');
    if (first) first.focus();
  }

  App.panel({
    id: ID,
    title: 'Desk',
    icon: '🎛',
    order: 10,
    init,
    render
  });
})();
