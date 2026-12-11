/* Quick controls: the few knobs that matter most for the starter shows, shown above the full list. */
App.starterControls = () => {
  App.addCSS(`
    .starter { margin-bottom: .9rem; }
    .starter h2 { margin: 0 0 .1rem; color: var(--amber); }
    .starter-hint { margin: 0 0 .4rem; color: var(--dim); font-size: .78rem; }
    .starter-row { display: grid; grid-template-columns: minmax(80px, .5fr) minmax(0, 2fr) 4ch; gap: .6rem; align-items: center; min-height: var(--touch); }
    .starter-row label { color: var(--dim); font-size: .85rem; }
    .starter-row input[type=range] { height: var(--touch); margin: 0; }
    .starter-value { text-align: right; font: .75rem var(--mono); }
  `);
  const root = App.el('div', { class: 'card starter' });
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
      if (!root.hidden) root.hidden = true;
      return;
    }
    root.hidden = false;
    if (current !== name) {
      current = name;
      root.replaceChildren(App.el('h2', {}, 'Quick controls'),
        App.el('p', { class: 'starter-hint' }, 'The main knobs for this show. The full list is below.'));
      sliders.clear();
      for (const [label, param] of presets[name]) {
        const spec = App.spec(param);
        if (!spec) continue;
        const id = 'quick-' + param;
        const value = App.el('span', { class: 'starter-value', 'aria-hidden': 'true' });
        const input = App.el('input', { type: 'range', id, min: spec.min, max: spec.max, step: spec.step });
        input.addEventListener('input', () => {
          value.textContent = App.fmtValue(Number(input.value), spec.min, spec.max, spec.step);
          App.set({ [param]: Number(input.value) });
        });
        root.append(App.el('div', { class: 'starter-row' }, App.el('label', { for: id }, label), input, value));
        sliders.set(param, { input, value, spec });
      }
    }
    for (const [param, { input, value, spec }] of sliders) {
      if (document.activeElement === input) continue;
      const v = state.values && state.values[param];
      if (v === undefined) continue;
      input.value = v;
      const text = App.fmtValue(v, spec.min, spec.max, spec.step);
      if (value.textContent !== text) value.textContent = text;
    }
  }

  return { root, render };
};
