(() => {
  const ID = 'mesa';
  const CSS = `
    .p-${ID} .group { margin-bottom: 1.5rem; }
    .p-${ID} .group-title { margin-bottom: 0.5rem; font-size: 1.1rem; color: var(--accent); }
    .p-${ID} .control { display: flex; align-items: center; margin-bottom: 0.5rem; }
    .p-${ID} .control-label { width: 100px; font-family: var(--mono); font-size: 0.9rem; }
    .p-${ID} .control-input { flex: 1; margin-right: 0.5rem; }
    .p-${ID} .control-value { width: 60px; text-align: right; font-family: var(--mono); font-size: 0.9rem; }
    .p-${ID} .control-btn { margin-left: 0.5rem; }
    .p-${ID} .learn-btn { background: none; border: 1px solid var(--line); border-radius: 3px; padding: 0.2rem 0.4rem; font-size: 0.8rem; }
    .p-${ID} .learn-btn.active { background: var(--magenta); animation: pulse 1s infinite; }
    .p-${ID} .binding-chip { margin-left: 0.5rem; }
    .p-${ID} .mesa-preview { margin-bottom: 1rem; }
    .p-${ID} .mesa-preview-stage {
      position: relative; width: 100%; max-width: 640px; aspect-ratio: 16/9;
      background: #000; border: 1px solid var(--line); border-radius: 8px;
      overflow: hidden; margin-top: .5rem;
    }
    .p-${ID} .mesa-preview-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
    .p-${ID} .mesa-preview-status { position: absolute; top: 50%; width: 100%; text-align: center; }
    .p-${ID} .auto-chip { margin-left: 0.5rem; }
    .p-${ID} .transport { display: flex; align-items: center; margin-bottom: 1rem; }
    .p-${ID} .transport-btn { margin-right: 0.5rem; }
    .p-${ID} .show-name { font-weight: bold; margin-left: 1rem; }
    .p-${ID} .shader-select { margin-bottom: 1rem; width: 100%; }
    .p-${ID} .render-status { margin-bottom: 1rem; font-family: var(--mono); font-size: 0.8rem; color: var(--dim); }
    .p-${ID} .render-status.err { color: var(--bad); }
    @keyframes pulse { 0% { opacity: 0.7; } 50% { opacity: 1; } 100% { opacity: 0.7; } }
    @media (max-width: 760px) {
      .p-${ID} .control { flex-wrap: wrap; }
      .p-${ID} .control-label { width: 100%; margin-bottom: 0.3rem; }
      .p-${ID} .control-input { width: 100%; margin-right: 0; }
      .p-${ID} .control-value { width: auto; margin-left: auto; }
    }
  `;

  let root, controls = {}, shaders = [], lastSignature = '';

  let preview;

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
    image.addEventListener('load', () => {
      if (preview.version && !stage.hidden) {
        image.hidden = false;
        status.textContent = '';
      }
    });
    image.addEventListener('error', () => {
      if (!stage.hidden) status.textContent = 'Error al cargar la salida';
    });
    root.append(App.el('div', { class: 'mesa-preview' }, toggle, stage));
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

  const init = (r) => {
    root = r;
    App.addCSS(CSS);

    // Fetch shaders once
    fetch('/api/shaders').then(res => res.json()).then(data => {
      shaders = data.shaders || [];
      render(App.state);
    }).catch(() => {});

    // Transport controls
    const transport = App.el('div', { class: 'transport' },
      App.el('button', { class: 'btn pri transport-btn', onclick: () => App.transport(App.state.playing ? 'pause' : 'play') }, App.state.playing ? '⏸' : '▶'),
      App.el('button', { class: 'btn transport-btn', onclick: () => App.transport('stop') }, '■'),
      App.el('button', { class: 'btn transport-btn', onclick: () => {
        const doc = App.show();
        doc.loop = !doc.loop;
        App.configure(doc);
      }}, '↻'),
      App.el('span', { class: 'show-name' }, App.state.show.name)
    );
    root.append(transport);
    initPreview(root);

    // Shader selector
    const shaderSelect = App.el('select', { class: 'shader-select', onchange: (e) => App.shader(e.target.value) });
    root.append(shaderSelect);
    root.append(App.el('div', { class: 'render-status' }));

    // Controls will be built in render()
  };

  const render = (state) => {
    renderPreview(state);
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
        shaderSelect.innerHTML = '';
        shaders.forEach(s => {
          shaderSelect.append(App.el('option', { value: s.id, selected: s.id === state.shader }, s.title));
        });
        shaderSelect.dataset.signature = currentSignature;
      }
    }

    // Estado real del render (decks A/B y error de compilacion del shader)
    const rs = root.querySelector('.render-status');
    if (rs) {
      const r = state.render;
      const d = r && r.decks;
      rs.textContent = d
        ? 'A: ' + (d.A.activa || '-') + (d.A.renderiza ? '' : ' (off)') + ' · B: ' + (d.B.activa || '-') + (d.B.renderiza ? '' : ' (off)') + (r.error ? ' · ⚠ ' + r.error : '')
        : '';
      rs.classList.toggle('err', !!(r && r.error));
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
      const existingGroups = root.querySelectorAll('.group');
      existingGroups.forEach(g => g.remove());

      // Create new groups
      Object.entries(groups).forEach(([group, params]) => {
        const groupEl = App.el('div', { class: 'group' },
          App.el('div', { class: 'group-title' }, group)
        );
        params.forEach(p => {
          const control = createControl(p, state);
          groupEl.append(control);
          controls[p.key] = control;
        });
        root.append(groupEl);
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

    const control = App.el('div', { class: 'control', 'data-key': key });

    const labelEl = App.el('label', { class: 'control-label', for: `ctrl-${key}` }, label);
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
          valueEl.textContent = v.toFixed(step < 0.1 ? 2 : 1);
          control.dataset.dragging = 'true';
          App.set({ [key]: v });
        },
        onpointerdown: () => control.dataset.dragging = 'true',
        onpointerup: () => control.dataset.dragging = 'false',
        ondblclick: () => {
          App.set({ [key]: def });
          inputEl.value = def;
          valueEl.textContent = def.toFixed(step < 0.1 ? 2 : 1);
        }
      });

      valueEl = App.el('span', { class: 'control-value' }, value.toFixed(step < 0.1 ? 2 : 1));
    }
    else if (type === 'bool') {
      inputEl = App.el('button', {
        class: `btn control-input ${value ? 'on' : ''}`,
        onclick: () => {
          const newValue = !value;
          App.set({ [key]: newValue });
          inputEl.classList.toggle('on', newValue);
        }
      }, value ? 'ON' : 'OFF');
    }
    else if (type === 'enum') {
      if (options.length <= 5) {
        inputEl = App.el('div', { class: 'row control-input' });
        options.forEach(opt => {
          inputEl.append(App.el('button', {
            class: `btn sm ${value === opt ? 'on' : ''}`,
            onclick: () => {
              App.set({ [key]: opt });
              inputEl.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.textContent === opt));
            }
          }, opt));
        });
      } else {
        inputEl = App.el('select', {
          class: 'control-input',
          onchange: (e) => App.set({ [key]: e.target.value })
        });
        options.forEach(opt => {
          inputEl.append(App.el('option', { value: opt, selected: value === opt }, opt));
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
      class: 'learn-btn',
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
          class: 'btn sm',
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
      if (valueEl) valueEl.textContent = value.toFixed(param.step < 0.1 ? 2 : 1);
    }
    else if (param.type === 'bool') {
      inputEl.classList.toggle('on', value);
      inputEl.textContent = value ? 'ON' : 'OFF';
    }
    else if (param.type === 'enum') {
      if (param.options.length <= 5) {
        inputEl.querySelectorAll('button').forEach(b => {
          b.classList.toggle('on', b.textContent === value);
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
