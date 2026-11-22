App.starterControls = () => {
  const root = App.el('div', { class: 'card' });
  let current;
  const sliders = new Map();

  const presets = {
    'Song Visualizer': [['Energy', 'level'], ['Color', 'hue'], ['Motion', 'speed']],
    'Live Camera Remix': [['Color', 'hue'], ['Trails', 'feedback']],
    'Event Rundown': [['Color', 'hue'], ['Motion', 'speed']]
  };

  function render(state) {
    const name = state.show && state.show.name;
    if (!name || !presets[name]) {
      root.style.display = 'none';
      return;
    }
    root.style.display = '';
    if (current !== name) {
      current = name;
      root.innerHTML = '';
      sliders.clear();
      for (const [label, param] of presets[name]) {
        const spec = App.spec(param);
        if (!spec) continue;
        const row = App.el('div', { class: 'row' });
        const lbl = App.el('label', {}, label);
        const input = App.el('input', {
          type: 'range',
          min: spec.min,
          max: spec.max,
          step: spec.step
        });
        input.addEventListener('input', () => {
          App.set({ [param]: Number(input.value) });
        });
        row.appendChild(lbl);
        lbl.appendChild(input);
        root.appendChild(row);
        sliders.set(param, input);
      }
    }
    for (const [param, input] of sliders) {
      if (document.activeElement === input) continue;
      const v = state.values && state.values[param];
      if (v !== undefined) input.value = v;
    }
  }

  return { root, render };
};
