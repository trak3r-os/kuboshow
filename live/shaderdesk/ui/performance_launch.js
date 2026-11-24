(() => {
  const { barPosition, button, config, effects, field, gridControl, id, location, options, queue, save } = App.music;
  const el = App.el;

  function padEditor() {
    let files = [], signature;
    const existing = el('select', { onchange: fill });
    const name = el('input', { maxLength: 64 });
    const clip = el('input', { required: true, maxLength: 128, list: 'music-media-files' });
    const library = el('datalist', { id: 'music-media-files' });
    const measures = el('input', { type: 'number', min: 0, max: 128, step: 'any', value: 0 });
    const vin = el('input', { type: 'number', min: 0, max: 1, step: 'any', value: 0 });
    const vout = el('input', { type: 'number', min: 0, max: 1, step: 'any', value: 1 });
    const mode = el('select', {});
    options(mode, [['restart', 'Restart at launch'], ['phase', 'Join current clock phase']]);
    const layer = el('select', {});
    const remove = button('Remove pad', async () => {
      const selected = existing.value;
      if (!selected) return;
      if (await save(cfg => {
        cfg.pads = cfg.pads.filter(pad => pad.id !== selected);
        for (const event of cfg.events || []) if (event.pad === selected) event.pad = null;
      })) { existing.value = ''; fill(); }
    });
    const form = el('form', { class: 'music-stack', onsubmit: async event => {
      event.preventDefault();
      const pad = {
        id: existing.value || id('pad'), name: name.value.trim() || clip.value.trim(),
        clip: clip.value.trim(), beats: measures.valueAsNumber * App.state.musical.barLength,
        vin: vin.valueAsNumber, vout: vout.valueAsNumber, mode: mode.value, layer: layer.value || null
      };
      if (await save(cfg => {
        const pads = cfg.pads ||= [];
        const index = pads.findIndex(p => p.id === pad.id);
        if (index < 0) pads.push(pad); else pads[index] = pad;
      })) { render(App.state); existing.value = pad.id; fill(); }
    } },
    el('div', { class: 'music-grid' }, field('Clip pad', existing), field('Pad name', name),
      field('Library clip', clip), field('Loop length in bars (0 = native)', measures),
      field('Loop in (0–100)', vin), field('Loop out (0–100)', vout),
      field('Launch phase', mode), field('Destination', layer)),
    el('div', { class: 'music-actions' }, el('button', { class: 'btn pri', type: 'submit' }, 'Save pad'), remove), library);

    function fill() {
      const pad = (config(App.state).pads || []).find(item => item.id === existing.value);
      name.value = pad?.name || '';
      clip.value = pad?.clip || '';
      measures.value = (pad?.beats || 0) / App.state.musical.barLength;
      vin.value = pad?.vin ?? 0;
      vout.value = pad?.vout ?? 1;
      mode.value = pad?.mode || 'restart';
      if (pad?.layer && ![...layer.options].some(option => option.value === pad.layer)) {
        layer.append(el('option', { value: pad.layer }, pad.layer));
      }
      layer.value = pad?.layer || '';
      remove.disabled = !pad;
    }

    let refreshAt = -Infinity;
    function render(state) {
      if (performance.now() - refreshAt > 20000) {
        refreshAt = performance.now();
        fetch('/api/escaletas').then(response => response.json()).then(data => {
          files = Array.isArray(data.clips) ? data.clips : [];
          library.replaceChildren(...files.map(file => el('option', { value: file })));
        }).catch(() => {});
      }
      const pads = config(state).pads || [];
      const destinations = (state.activeLayers || []).filter(item => item.source === 'live');
      const next = JSON.stringify([pads, destinations.map(item => [item.id, item.name]), state.musical.barLength]);
      if (next === signature) return;
      signature = next;
      options(existing, [['', 'New clip pad'], ...pads.map(pad => [pad.id, pad.name])]);
      options(layer, [['', 'Deck A / full program'], ...destinations.map(item => [item.id, item.name])]);
      fill();
    }
    return { root: form, render };
  }

  function effectForm() {
    const param = el('select', { onchange: updateBounds });
    const value = el('input', { type: 'number', required: true });
    options(param, effects.map(key => [key, App.state.schema[key].label]));
    function updateBounds() {
      const spec = App.state.schema[param.value];
      Object.assign(value, { min: spec.min, max: spec.max, step: spec.step, value: App.state.values[param.value] });
    }
    updateBounds();
    return el('form', { class: 'music-row', onsubmit: event => {
      event.preventDefault();
      queue('effect', { param: param.value, value: value.valueAsNumber });
    } }, field('Effect', param), field('Value', value), el('button', { type: 'submit', class: 'btn' }, 'Launch effect'));
  }

  App.clipLauncher = ({ edit = false } = {}) => {
    const padsEl = el('div', { class: 'music-pads' });
    const pendingEl = el('div', { class: 'music-queue' });
    const errors = el('p', { class: 'music-error', role: 'status', hidden: true });
    const destination = el('select', { 'aria-label': 'Beat repeat destination' });
    const repeat = el('div', { class: 'music-row', hidden: true }, field('Beat repeat', destination),
      ...[['1/16', .25], ['1/8', .5], ['1/4', 1], ['Release repeat', 0]].map(([name, beats]) =>
        button(name, () => App.post('/api/performance', {
          action: 'stutter', beats, layer: destination.value === 'deckA' ? null : destination.value
        }))));
    repeat.append(button('Stop clip', () => App.post('/api/performance', {
      action: 'stop_clip', layer: destination.value === 'deckA' ? null : destination.value
    })));
    const grid = gridControl();
    const editor = edit ? padEditor() : null;
    const root = el('div', { class: 'music-stack' }, grid.root, padsEl, repeat, pendingEl, errors,
      editor && el('details', { class: 'edit-only' }, el('summary', {}, 'Edit clip pads'), editor.root),
      edit && effectForm());
    let previous;
    return { root, render(state) {
      grid.render(state);
      editor?.render(state);
      const pads = config(state).pads || [];
      const { activeClips, pending, error, barLength } = state.musical;
      const next = JSON.stringify([pads, activeClips, pending, error, barLength]);
      if (next === previous) return;
      previous = next;
      const active = new Set(Object.values(activeClips));
      const queued = new Set(pending.filter(item => item.kind === 'clip').map(item => item.payload.id));
      padsEl.replaceChildren(...pads.map(pad => el('button', {
        type: 'button', class: 'btn music-pad' + (active.has(pad.id) ? ' on' : '') + (queued.has(pad.id) ? ' queued' : ''),
        onclick: () => queue('clip', { id: pad.id }), 'aria-pressed': String(active.has(pad.id))
      }, el('strong', {}, pad.name), el('small', { class: 'dim' }, pad.beats ? pad.beats / barLength + ' bars' : 'Native speed'))));
      if (!pads.length) padsEl.append(el('p', { class: 'dim' }, 'No clip pads configured.'));
      const names = Object.fromEntries(pads.map(pad => [pad.id, pad.name]));
      options(destination, Object.entries(activeClips).map(([key, ident]) => [key, names[ident] || ident]));
      repeat.hidden = !destination.options.length;
      pendingEl.replaceChildren(...pending.map(item => {
        const label = item.payload.name || names[item.payload.id] || state.schema[item.payload.param]?.label || item.kind;
        return el('div', { class: 'music-queue-row' }, el('strong', {}, label),
          el('span', { class: 'dim' }, location(item.at, state)),
          button('Cancel', () => App.post('/api/performance', { action: 'cancel', id: item.id })));
      }));
      errors.hidden = !error;
      errors.textContent = error || '';
    } };
  };

  let panel;
  App.panel({
    id: 'clips', title: 'Clips', order: 30,
    init(root) { panel = App.clipLauncher({ edit: true }); root.append(el('section', { class: 'card music-panel' }, panel.root)); },
    render(state) { panel.render(state); }
  });
})();
