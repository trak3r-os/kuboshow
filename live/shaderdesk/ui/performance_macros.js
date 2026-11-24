(() => {
  const { button, config, field, id, numericSpecs, options, save, sources } = App.music;
  const el = App.el;

  function allControls(state, localOnly = false) {
    const local = Object.entries(state.musical.bindingSchema);
    return localOnly ? local : [...numericSpecs(state), ...local.filter(([key]) => !key.startsWith('macros.'))];
  }

  function macroEditor() {
    const selection = el('select', { onchange: fill });
    const name = el('input', { maxLength: 64 });
    const initial = el('input', { type: 'number', min: 0, max: 1, step: .01, value: .5 });
    const targets = el('div', { class: 'music-stack' });
    let rows = [], signature;

    function targetRow(existing) {
      const param = el('select', {});
      const low = el('input', { type: 'number', required: true });
      const high = el('input', { type: 'number', required: true });
      const entries = allControls(App.state);
      if (existing && !entries.some(([key]) => key === existing.param)) {
        const subkey = existing.param.split('.').at(-1);
        const spec = App.state.schema[subkey] || { min: 0, max: 1, step: .01 };
        entries.push([existing.param, { ...spec, label: existing.param }]);
      }
      const specs = Object.fromEntries(entries);
      options(param, entries.map(([key, spec]) => [key, spec.label]), existing?.param || 'hue');
      function bounds(useSaved) {
        const spec = specs[param.value];
        for (const input of [low, high]) Object.assign(input, { min: spec.min, max: spec.max, step: 'any' });
        low.value = useSaved ? existing.low : spec.min;
        high.value = useSaved ? existing.high : spec.max;
      }
      bounds(Boolean(existing));
      param.addEventListener('change', () => bounds(false));
      const row = el('div', { class: 'music-row' }, field('Controlled parameter', param),
        field('At 0', low), field('At 1', high), button('Remove target', () => {
          if (rows.length === 1) return;
          rows = rows.filter(item => item.root !== row);
          row.remove();
        }));
      rows.push({ root: row, value: () => ({ param: param.value, low: low.valueAsNumber, high: high.valueAsNumber }) });
      targets.append(row);
    }

    function fill() {
      const macro = (config(App.state).macros || []).find(item => item.id === selection.value);
      name.value = macro?.name || '';
      initial.value = macro?.value ?? .5;
      rows = [];
      targets.replaceChildren();
      for (const target of macro?.targets || [null]) targetRow(target);
      remove.disabled = !macro;
    }

    const remove = button('Remove macro', async () => {
      const selected = selection.value;
      if (!selected) return;
      if (await save((cfg, doc) => {
        cfg.macros = cfg.macros.filter(item => item.id !== selected);
        doc.bindings = doc.bindings.filter(binding => binding.param !== 'macros.' + selected);
        for (const scene of doc.scenes) {
          if (scene.bindings) scene.bindings = scene.bindings.filter(binding => binding.param !== 'macros.' + selected);
        }
      })) { selection.value = ''; fill(); }
    });
    const form = el('form', { class: 'music-stack', onsubmit: async event => {
      event.preventDefault();
      const macro = { id: selection.value || id('macro'), name: name.value.trim() || 'Macro',
        value: initial.valueAsNumber, targets: rows.map(row => row.value()) };
      if (await save(cfg => {
        const macros = cfg.macros ||= [];
        const index = macros.findIndex(item => item.id === macro.id);
        if (index < 0) macros.push(macro); else macros[index] = macro;
      })) { render(App.state); selection.value = macro.id; fill(); }
    } }, el('div', { class: 'music-grid' }, field('Macro', selection), field('Macro name', name),
      field('Default level', initial)), targets,
    el('div', { class: 'music-actions' }, button('Add target', () => { if (rows.length < 8) targetRow(null); }),
      el('button', { type: 'submit', class: 'btn pri' }, 'Save macro'), remove));

    function render(state) {
      const macros = config(state).macros || [];
      const next = JSON.stringify([macros, Object.keys(state.musical.bindingSchema)]);
      if (next === signature) return;
      signature = next;
      options(selection, [['', 'New macro'], ...macros.map(macro => [macro.id, macro.name])]);
      fill();
    }
    return { root: form, render };
  }

  function bindings() {
    const source = el('input', { list: 'music-binding-sources', required: true });
    const suggestions = el('datalist', { id: 'music-binding-sources' });
    const target = el('select', {});
    let signature;
    const root = el('form', { class: 'music-row', onsubmit: async event => {
      event.preventDefault();
      const spec = App.spec(target.value);
      if (spec && await App.bind(source.value.trim(), target.value, spec.min, spec.max)) {
        App.toast('Input linked', 'ok');
      }
    } }, field('Input source', source), field('Layer or macro', target),
    el('button', { type: 'submit', class: 'btn' }, 'Bind input'), suggestions);
    return { root, render(state) {
      const entries = allControls(state, true);
      const inputs = sources(state);
      const next = JSON.stringify([entries, inputs]);
      if (next === signature) return;
      signature = next;
      options(target, entries.map(([key, spec]) => [key, spec.label]));
      suggestions.replaceChildren(...inputs.map(value => el('option', { value })));
    } };
  }

  App.macroControls = ({ edit = false } = {}) => {
    const list = el('div', { class: 'music-grid' });
    const editor = edit ? macroEditor() : null;
    const links = edit ? bindings() : null;
    const root = el('div', { class: 'music-stack' }, list, editor && el('details', { class: 'edit-only' },
      el('summary', {}, 'Edit macros and input links'), editor.root, links.root));
    const sliders = new Map();
    let signature;
    function makeMacro(macro, state) {
      const current = state.musical.macros[macro.id] ?? macro.value;
      const range = el('input', { type: 'range', min: 0, max: 1, step: .001, value: current });
      const readout = el('output', {}, App.fmtValue(Number(current), 0, 1, .01));
      let timer = 0;
      range.addEventListener('input', () => {
        readout.value = App.fmtValue(Number(range.value), 0, 1, .01);
        clearTimeout(timer);
        timer = setTimeout(() => App.post('/api/performance', {
          action: 'macro', id: macro.id, value: range.valueAsNumber
        }), 32);
      });
      sliders.set(macro.id, { range, readout });
      return el('div', { class: 'card' }, field(macro.name, range), readout);
    }
    return { root, render(state) {
      const macros = config(state).macros || [];
      const next = JSON.stringify(macros);
      if (signature !== next) {
        signature = next;
        sliders.clear();
        list.replaceChildren(...macros.map(macro => makeMacro(macro, state)));
        if (!macros.length) list.append(el('p', { class: 'dim' }, 'No macros configured.'));
      }
      for (const [key, control] of sliders) {
        if (document.activeElement === control.range) continue;
        control.range.value = state.musical.macros[key];
        control.readout.value = App.fmtValue(Number(control.range.value), 0, 1, .01);
      }
      editor?.render(state);
      links?.render(state);
    } };
  };

  let panel;
  App.panel({
    id: 'macros', title: 'Macros', order: 33,
    init(root) { panel = App.macroControls({ edit: true }); root.append(el('section', { class: 'card music-panel' }, panel.root)); },
    render(state) { panel.render(state); }
  });
})();
