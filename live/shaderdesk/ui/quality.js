(() => {
  App.addCSS(`
    .quality-panel { margin-block-end: 1rem; }
    .quality-panel summary { cursor: pointer; min-height: var(--touch-m); display: flex; align-items: center; }
    .quality-form { display: grid; gap: .55rem; margin-block-start: .7rem; max-width: 450px; }
    .quality-form label { display: grid; grid-template-columns: 1fr 1fr; gap: .5rem; align-items: center; }
    .quality-form select, .quality-form input { min-height: var(--touch); }
    .quality-status { margin-block: .6rem 0; }
    .quality-help { margin: .6rem 0 0; font-size: .85rem; }
    #performance { color: var(--dim); font: .8rem var(--mono); }
  `);

  const select = options => App.el('select', {}, options.map(([value, label]) => App.el('option', { value }, label)));
  const field = (label, input) => App.el('label', {}, label, input);

  App.qualityControls = () => {
    const root = App.el('details', { class: 'card quality-panel edit-only' },
      App.el('summary', {}, 'Performance'));
    const mode = select([['manual', 'Manual'], ['auto', 'Automatic']]);
    const scale = select([1, .85, .67, .5].map(i => [i, Math.round(i * 100) + '%']));
    const msaa = select([['', 'Default'], [0, 'Off'], [2, '2×'], [4, '4×']]);
    const depth = App.el('input', { type: 'number', min: 25, max: 100, step: 'any', required: true });
    const status = App.el('p', { class: 'quality-status dim', role: 'status' });
    const form = App.el('form', { class: 'quality-form', onsubmit: event => {
      event.preventDefault();
      App.post('/api/quality', {
        mode: mode.value, scale: Number(scale.value), msaa: msaa.value === '' ? null : Number(msaa.value),
        textDepth: depth.valueAsNumber / 100
      });
    }},
    field('Quality mode', mode), field('Internal resolution', scale),
    field('MSAA (edge smoothing)', msaa), field('Text depth (%)', depth),
    App.el('button', { type: 'submit', class: 'btn pri' }, 'Apply quality'));
    root.append(App.el('p', { class: 'dim quality-help' },
      'If the output stutters, lower the internal resolution, or choose Automatic and let the desk do it.'), form, status);
    let signature;
    return {
      root,
      render(state) {
        const config = state.show.quality;
        const next = JSON.stringify(config);
        if (signature !== next) {
          signature = next;
          mode.value = config.mode;
          scale.value = config.scale;
          msaa.value = config.msaa ?? '';
          depth.value = config.textDepth * 100;
        }
        const p = state.performance;
        const msg = p
          ? `${p.width} × ${p.height} · MSAA ${p.msaa ?? 'default'} · text depth ${Math.round(p.textDepth * 100)}%`
          : 'Waiting for signal';
        if (status.textContent !== msg) status.textContent = msg;
      }
    };
  };
})();
