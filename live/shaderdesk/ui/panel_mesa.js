(() => {
  const ID = 'mesa';
  const CSS = `
    .p-${ID} .group { min-width: 0; }
    .p-${ID} .group-title { margin-bottom: .75rem; color: var(--amber); }
    .p-${ID} .control {
      display: grid; grid-template-columns: minmax(96px, .65fr) minmax(82px, 1.5fr) auto auto;
      gap: .5rem; align-items: center; min-height: var(--touch);
    }
    .p-${ID} .control + .control { border-top: 1px solid var(--line-soft); }
    .p-${ID} .control-label { color: var(--dim); font-size: .8rem; }
    .p-${ID} .control-input { width: 100%; margin: 0; }
    .p-${ID} .control-input.row { gap: .3rem; flex-wrap: wrap; }
    .p-${ID} .control-value { text-align: right; min-width: 3ch; font: .75rem var(--mono); }
    .p-${ID} input[type=range] { height: var(--touch); cursor: ew-resize; }
    .p-${ID} .learn-btn {
      min-width: 32px; min-height: 32px; background: var(--panel2); color: var(--text);
      border: 1px solid var(--line); border-radius: var(--r-sm); cursor: pointer;
    }
    .p-${ID} .learn-btn.active { color: var(--amber); border-color: var(--amber); }
    .p-${ID} .binding-chip, .p-${ID} .auto-chip, .p-${ID} .meter { grid-column: 2 / -1; }
    .p-${ID} .mesa-preview { margin-bottom: 1rem; }
    .p-${ID} .mesa-staged-preview { margin-bottom: 1rem; }
    .p-${ID} .mesa-staged-header { display: flex; align-items: center; gap: .5rem; margin-bottom: .25rem; }
    @media (min-width: 760px) {
      .p-${ID} .mesa-preview-row { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
    }
    .p-${ID} .mesa-preview-stage {
      position: relative; width: 100%; max-width: 640px; aspect-ratio: 16/9;
      background: #000; border: 1px solid var(--line); border-radius: 8px;
      overflow: hidden; margin-top: .5rem;
    }
    .p-${ID} .mesa-preview-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
    .p-${ID} .mesa-preview-status { position: absolute; top: 50%; width: 100%; text-align: center; }
    .p-${ID} .mesa-tools, .p-${ID} .preview-controls {
      display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1rem; margin-bottom: .8rem;
    }
    .p-${ID} .mesa-tools .transport, .p-${ID} .mesa-tools .cue-bar, .p-${ID} .mesa-tools .tempo-toolbar { margin: 0; }
    .p-${ID} .preview-controls { justify-content: space-between; margin-bottom: 0; }
    @media (max-width: 760px) { .p-${ID} .mesa-tools .transport { flex: 1 1 100%; } }
    .p-${ID} .transport { display: flex; align-items: center; gap: .5rem; margin-bottom: 1rem; }
    .p-${ID} .show-name { font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .p-${ID} .mesa-clock { display: none; font: .72rem var(--mono); color: var(--dim); margin-left: auto; }
    @media (max-width: 430px) { .p-${ID} .mesa-clock { display: inline; } }
    .p-${ID} .shader-select { margin-bottom: .75rem; max-width: 100%; min-height: var(--touch); }
    .p-${ID} .render-status { margin-bottom: .75rem; font: .75rem var(--mono); color: var(--dim); }
    .p-${ID} .render-status.err { color: var(--bad); }
    @media (max-width: 480px) {
      .p-${ID} .control { grid-template-columns: minmax(76px, .6fr) minmax(55px, 1.3fr) auto auto; }
      .p-${ID} .learn-btn { min-height: var(--touch); min-width: var(--touch); }
    }
  `;

  let root, fields, controls = {}, shaders = [], lastSignature = '';

  let preview, stagedPreview, cues, projectionCues, tapTempo, quality, performance, history, avOutput, starterControls;

  function initPreview(root) {
    const toggle = App.el('button', {
      class: 'btn', type: 'button', 'aria-pressed': 'false',
      onclick: async () => {
        toggle.disabled = true;
        await App.post('/api/preview', { enabled: !App.state.preview.enabled });
        toggle.disabled = false;
      }
    }, 'Monitor de salida');
    const image = App.el('img', { class: 'mesa-preview-img', alt: 'Salida de proyección', hidden: true });
    const status = App.el('div', { class: 'mesa-preview-status', role: 'status' });
    const stage = App.el('div', { class: 'mesa-preview-stage', hidden: true }, image, status);
    preview = { toggle, image, status, stage, version: 0 };
    stagedPreview = initStagedPreview();
    image.addEventListener('load', () => {
      if (preview.version && !stage.hidden) {
        image.hidden = false;
        status.textContent = '';
      }
    });
    image.addEventListener('error', () => {
      if (!stage.hidden) status.textContent = 'Error al cargar la salida';
    });
    root.append(App.el('div', { class: 'mesa-preview' },
      App.el('div', { class: 'preview-controls' }, toggle, history.root),
      App.el('div', { class: 'mesa-preview-row' }, stage, stagedPreview.wrap)));
  }

  function renderPreview(state) {
    const { enabled, version, error } = state.preview;
    const { toggle, image, status, stage } = preview;
    toggle.setAttribute('aria-pressed', String(enabled));
    toggle.classList.toggle('on', enabled);
    stage.hidden = !enabled;
    if (!enabled || !version || error) {
      image.hidden = true;
      image.removeAttribute('src');
      preview.version = 0;
      const message = !enabled ? '' : error ? 'Error al leer la salida' : 'Esperando señal…';
      if (status.textContent !== message) status.textContent = message;
      return;
    }
    if (version !== preview.version && (!image.hasAttribute('src') || image.complete)) {
      preview.version = version;
      image.src = '/preview.jpg?v=' + version;
    }
  }

  function initStagedPreview() {
    const header = App.el('div', { class: 'mesa-staged-header' });
    const nameEl = App.el('span', { class: 'show-name' });
    const statusEl = App.el('div', { class: 'mesa-preview-status', role: 'status' });
    const image = App.el('img', { class: 'mesa-preview-img', alt: 'Staged preview', hidden: true });
    const stage = App.el('div', { class: 'mesa-preview-stage', hidden: true }, image, statusEl);
    header.append(nameEl);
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
    if (!staged) {
      wrap.hidden = true;
      stage.hidden = true;
      image.hidden = true;
      image.removeAttribute('src');
      stagedPreview.revision = 0;
      stagedPreview.version = 0;
      return;
    }
    wrap.hidden = false;
    nameEl.textContent = staged.name || '';
    const guest = OperatorAccess.guest;
    if (guest) {
      stage.hidden = true;
      image.hidden = true;
      image.removeAttribute('src');
      stagedPreview.revision = 0;
      stagedPreview.version = 0;
      const msg = 'Staged preview unavailable for guest';
      if (statusEl.textContent !== msg) statusEl.textContent = msg;
      return;
    }
    if (!sp || sp.error) {
      stage.hidden = false;
      image.hidden = true;
      image.removeAttribute('src');
      stagedPreview.revision = 0;
      stagedPreview.version = 0;
      const msg = sp && sp.error ? 'Error loading staged preview' : 'Waiting for staged preview…';
      if (statusEl.textContent !== msg) statusEl.textContent = msg;
      return;
    }
    if (sp.revision !== staged.revision || !sp.version) {
      stage.hidden = false;
      image.hidden = true;
      image.removeAttribute('src');
      stagedPreview.revision = 0;
      stagedPreview.version = 0;
      const msg = 'Waiting for staged preview…';
      if (statusEl.textContent !== msg) statusEl.textContent = msg;
      return;
    }
    stage.hidden = false;
    if (sp.revision !== stagedPreview.revision) {
      image.hidden = true;
      image.removeAttribute('src');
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

  const init = (r) => {
    root = r;
    App.addCSS(CSS);

    // Fetch shaders once
    fetch('/api/shaders').then(res => res.json()).then(data => {
      shaders = data.shaders || [];
      render(App.state);
    }).catch(() => {});

    // Transport controls
    const transport = App.el('div', { class: 'transport', role: 'group', 'aria-label': 'Transporte' },
      App.el('button', { class: 'btn pri transport-btn', 'aria-label': 'Reproducir o pausar', onclick: () => App.transport(App.state.playing ? 'pause' : 'play') }, App.state.playing ? '⏸' : '▶'),
      App.el('button', { class: 'btn transport-btn', 'aria-label': 'Parar', onclick: () => App.transport('stop') }, '■'),
      App.el('button', { class: 'btn transport-btn edit-only', 'aria-label': 'Bucle', onclick: () => {
        const doc = App.show();
        doc.loop = !doc.loop;
        App.configure(doc);
      }}, '↻'),
      App.el('span', { class: 'show-name' }, App.state.show.name),
      App.el('span', { class: 'mesa-clock', 'aria-label': 'Tiempo transcurrido' })
    );
    cues = App.cueControls();
    projectionCues = ZoneCues.create();
    tapTempo = App.tempoTap();
    quality = App.qualityControls();
    history = App.historyControls();
    // Hidden in the basic view: the Live/Staged cue bar, zone cues, tap tempo, recording, export and render quality.
    for (const part of [cues.root, projectionCues.root, tapTempo.root, quality.root]) part.classList.add('advanced');
    root.append(App.el('div', { class: 'mesa-tools' }, transport, cues.root, tapTempo.root));
    root.append(projectionCues.root);
    initPreview(root);
    starterControls = App.starterControls();
    root.append(starterControls.root);
    avOutput = App.avOutput();
    const avExport = App.avExport();
    avOutput.root.classList.add('advanced');
    avExport.root.classList.add('advanced');
    root.append(avOutput.root, avExport.root);

    // Shader selector
    const shaderSelect = App.el('select', { class: 'shader-select edit-only', 'aria-label': 'Shader', onchange: (e) => App.shader(e.target.value) });
    root.append(shaderSelect);
    performance = App.el('span', { id: 'performance' });
    root.append(App.el('div', { class: 'render-status row' },
      App.el('span', { class: 'deck-status' }), performance), quality.root);

    fields = App.el('div', { class: 'mesa-controls' });
    root.append(fields);
  };

  const render = (state) => {
    renderPreview(state);
    renderStagedPreview(state);
    starterControls.render(state);
    avOutput.render();
    cues.render(state);
    projectionCues.render(state);
    tapTempo.render(state);
    quality.render(state);
    history.render(state);
    const perf = state.performance;
    const rate = perf?.fps ? `${perf.fps.toFixed(1)} fps · ${perf.ms.toFixed(1)} ms` : '';
    if (performance.textContent !== rate) performance.textContent = rate;
    const clock = root.querySelector('.mesa-clock');
    const position = App.fmtTime(state.position);
    if (clock.textContent !== position) clock.textContent = position;
    // Update transport
    const playBtn = root.querySelector('.transport-btn');
    if (playBtn) playBtn.textContent = state.playing ? '⏸' : '▶';

    // Update loop button
    const loopBtn = root.querySelector('.transport-btn:nth-child(3)');
    if (loopBtn) loopBtn.classList.toggle('on', state.show.loop);

    // Update show name
    const showName = root.querySelector('.show-name');
    if (showName) showName.textContent = state.show.name;

    // Update shader selector
    const shaderSelect = root.querySelector('.shader-select');
    if (shaderSelect) {
      const currentSignature = JSON.stringify(shaders.map(s => s.id));
      if (shaderSelect.dataset.signature !== currentSignature) {
        shaderSelect.replaceChildren(App.el('option', { value: 'neon' }, 'Neón'));
        shaders.forEach(s => {
          shaderSelect.append(App.el('option', { value: s.id, selected: s.id === state.shader }, s.title));
        });
        shaderSelect.dataset.signature = currentSignature;
      }
      shaderSelect.value = state.shader;
    }

    // Report active sources and shader compilation errors.
    const rs = root.querySelector('.deck-status');
    if (rs) {
      const r = state.render;
      let sourceStatus = '';
      if (r?.modo === 'layers') {
        const layers = state.activeLayers || [];
        sourceStatus = layers.filter(layer => r.decks[layer.id]?.renderiza).map(layer => layer.name).join(' · ');
        if (!sourceStatus) sourceStatus = 'All layers hidden';
      } else if (r?.decks) {
        const deck = slot => {
          const source = r.decks[slot];
          return slot + ': ' + (source?.activa || '–') + (source?.renderiza ? '' : ' (off)');
        };
        sourceStatus = [deck('A'), deck('B')].join(' · ');
      }
      rs.textContent = sourceStatus + (r?.error ? ' · ⚠ ' + r.error : '');
      rs.classList.toggle('err', !!r?.error);
    }

    // Build controls if schema changed
    const signature = JSON.stringify(Object.keys(state.schema).filter(k => k !== 'blackout'));
    if (signature !== lastSignature) {
      lastSignature = signature;
      const groups = {};
      Object.entries(state.schema).forEach(([k, v]) => {
        if (k === 'blackout') return;
        groups[v.group] ||= [];
        groups[v.group].push({ key: k, ...v });
      });

      // Clear existing controls
      const existingGroups = fields.querySelectorAll('.group');
      existingGroups.forEach(g => g.remove());

      // Create new groups
      Object.entries(groups).forEach(([group, params]) => {
        const live = params.some(p => p.live);
        const groupEl = App.el('section', { class: 'group card' + (live ? '' : ' edit-only'), 'data-group': group },
          App.el('h2', { class: 'group-title' }, group)
        );
        params.forEach(p => {
          const control = createControl(p, state);
          groupEl.append(control);
          controls[p.key] = control;
        });
        fields.append(groupEl);
      });
    }

    // Update control values
    Object.entries(controls).forEach(([key, control]) => {
      if (!control.dataset.dragging && !control.dataset.focused) {
        updateControlValue(control, key, state);
      }
    });
  };

  const createControl = (param, state) => {
    const { key, type, label, min, max, step, options, default: def, max_len } = param;
    const value = state.values[key] ?? def;

    const control = App.el('div', { class: 'control' + (param.live ? '' : ' edit-only'), 'data-key': key });

    const labelEl = App.el('label', { class: 'control-label', for: `ctrl-${key}`, id: `label-${key}` }, label);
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
          valueEl.textContent = App.fmtValue(v, min, max, step);
          App.set({ [key]: v });
        },
        onpointerdown: () => control.dataset.dragging = 'true',
        onpointerup: () => control.dataset.dragging = 'false',
        onpointercancel: () => control.dataset.dragging = 'false',
        onblur: () => control.dataset.dragging = 'false',
        ondblclick: () => {
          App.set({ [key]: def });
          inputEl.value = def;
          valueEl.textContent = App.fmtValue(def, min, max, step);
        }
      });

      valueEl = App.el('span', { class: 'control-value' }, App.fmtValue(value, min, max, step));
    }
    else if (type === 'bool') {
      inputEl = App.el('button', {
        class: `btn control-input ${value ? 'on' : ''}`,
        onclick: () => {
          const newValue = !App.state.values[key];
          App.set({ [key]: newValue });
          inputEl.classList.toggle('on', newValue);
        }
      }, value ? 'ON' : 'OFF');
    }
    else if (type === 'enum') {
      if (options.length <= 5) {
        inputEl = App.el('div', { class: 'row control-input', role: 'group', 'aria-labelledby': `label-${key}` });
        options.forEach(opt => {
          inputEl.append(App.el('button', {
            class: `btn sm ${value === opt ? 'on' : ''}`, 'data-option': opt,
            onclick: () => {
              App.set({ [key]: opt });
              inputEl.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.option === opt));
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

    // Learn button
    const learnBtn = App.el('button', {
      class: 'learn-btn edit-only',
      title: 'Asignar MIDI',
      onclick: () => {
        if (App.learn.active) {
          App.learn.cancel();
        } else {
          App.learn.start(source => {
            App.bind(source, key);
            learnBtn.classList.remove('active');
          });
          learnBtn.classList.add('active');
        }
      }
    }, '⚡');
    control.append(learnBtn);

    // Binding chip
    const binding = App.bindingFor(key);
    if (binding) {
      const bindingChip = App.el('span', { class: 'chip binding-chip' },
        binding.source,
        App.el('button', {
          class: 'btn sm edit-only',
          onclick: (e) => {
            e.stopPropagation();
            App.unbind(key);
            bindingChip.remove();
          }
        }, '✕')
      );
      control.append(bindingChip);

      // Meter for input value
      const meter = App.el('div', { class: 'meter' }, App.el('i', { style: { width: '0%' } }));
      control.append(meter);
    }

    // Auto chip if automated
    const track = state.show.tracks?.find(t => t.param === key);
    if (track) {
      control.append(App.el('span', { class: 'chip auto-chip' }, '▦ auto'));
    }

    // Listen for learn events
    App.on('learn', active => {
      learnBtn.classList.toggle('active', active);
      learnBtn.textContent = active ? 'mueve un mando…' : '⚡';
    });

    return control;
  };

  const updateControlValue = (control, key, state) => {
    const param = state.schema[key];
    const value = state.values[key] ?? param.default;
    const inputEl = control.querySelector('.control-input');
    const valueEl = control.querySelector('.control-value');

    if (param.type === 'number') {
      inputEl.value = value;
      if (valueEl) valueEl.textContent = App.fmtValue(value, param.min, param.max, param.step);
    }
    else if (param.type === 'bool') {
      inputEl.classList.toggle('on', value);
      inputEl.textContent = value ? 'ON' : 'OFF';
    }
    else if (param.type === 'enum') {
      if (param.options.length <= 5) {
        inputEl.querySelectorAll('button').forEach(b => {
          b.classList.toggle('on', b.dataset.option === value);
        });
      } else {
        inputEl.value = value;
      }
    }
    else if (param.type === 'text') {
      inputEl.value = value;
    }

    // Update binding meter
    const binding = App.bindingFor(key);
    if (binding) {
      const meter = control.querySelector('.meter i');
      if (meter) {
        const inputValue = state.inputs[binding.source] || 0;
        meter.style.width = `${inputValue * 100}%`;
      }
    }
  };

  App.panel({
    id: ID,
    title: 'Mesa',
    icon: '🎛',
    order: 10,
    init,
    render
  });
})();
