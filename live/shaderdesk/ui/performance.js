(() => {
  const el = App.el;
  const grids = [
    ['off', 'Immediate'], ['eighth', 'Next eighth note'], ['beat', 'Next quarter note'],
    ['half', 'Next half note'], ['bar', 'Next bar'],
    ...[2, 4, 8, 16].map(bars => [bars + 'bars', 'Next ' + bars + '-bar phrase'])
  ];
  const excluded = new Set(['left', 'right', 'top', 'bottom', 'gamma', 'keystone', 'cropStart', 'cropEnd']);
  const effects = ['bloom', 'aberration', 'feedback', 'feedback_warp', 'kaleidoscope', 'pixelate',
    'slit_scan', 'grain', 'vignette', 'ink_edges', 'screen_print', 'stipple', 'crosshatch',
    'duotone', 'thermal', 'pixel_sort', 'mirror', 'swirl', 'ripple', 'fluted', 'glitch', 'vhs', 'crt', 'led_wall',
    'neon_edges', 'blueprint', 'posterize', 'one_bit', 'night_vision', 'solarize', 'hologram', 'strobe'];
  const config = state => state?.show?.performance || {};
  const field = (label, input) => {
    if (!input.hasAttribute('aria-label')) input.setAttribute('aria-label', label);
    return el('label', { class: 'music-field' }, label, input);
  };
  const button = (label, onclick, cls = 'btn') => el('button', { class: cls, type: 'button', onclick }, label);
  const options = (select, rows, preferred = select.value) => {
    select.replaceChildren(...rows.map(([value, label]) => el('option', { value }, label)));
    if (rows.some(([value]) => String(value) === String(preferred))) select.value = preferred;
  };
  const save = mutate => {
    const doc = App.show();
    const cfg = doc.performance ||= {};
    mutate(cfg, doc);
    return App.configure(doc);
  };
  const queue = (kind, payload, grid = config(App.state).grid || 'off') =>
    App.post('/api/performance', { action: 'queue', kind, payload, grid });
  const id = prefix => prefix + '-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);
  const barPosition = (phase, state) => {
    const meter = config(state).meter || { beats: 4, unit: 4 };
    const length = meter.beats * 4 / meter.unit;
    const bars = Math.floor(phase / length + 1e-8);
    return [bars + 1, 1 + Math.max(0, phase - bars * length) * meter.unit / 4];
  };
  const location = (phase, state) => {
    const [bar, beat] = barPosition(phase, state);
    return 'Bar ' + bar + ' · beat ' + Number(beat.toFixed(2));
  };
  const numericSpecs = state => Object.entries(state.schema).filter(([key, spec]) =>
    spec.type === 'number' && !excluded.has(key));
  const sources = state => [...new Set([
    'audio.rms', 'audio.bass', 'audio.mid', 'audio.high', 'audio.beat', 'clock.beat', 'clock.bar',
    'clock.running', 'clock.bpm', ...[1, 2, 4, 8, 16].map(n => 'clock.phase.' + n),
    ...[1, 2, 3, 4].map(n => 'lfo.' + n), ...Object.keys(state.inputs || {})
  ])].sort();
  const gridControl = () => {
    const select = el('select', { onchange: () => App.post('/api/performance', { action: 'grid', grid: select.value }) });
    options(select, grids);
    return { root: field('Launch timing', select), render(state) { select.value = config(state).grid || 'off'; } };
  };

  App.music = { button, config, effects, field, gridControl, id, location, barPosition,
    numericSpecs, options, queue, save, sources };

  App.addCSS(`
    .music-panel,.music-stack{display:grid;gap:.85rem}
    .music-panel{max-width:1100px;margin-inline:auto}
    .music-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:.65rem}
    .music-row{display:flex;flex-wrap:wrap;align-items:end;gap:.55rem}
    .music-field{display:grid;gap:.3rem;color:var(--dim);min-width:0}
    .music-field :is(input,select){min-width:0;width:100%}
    .music-field input[type=checkbox]{width:auto;justify-self:start}
    .music-pads{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.55rem}
    .music-pad{min-height:72px;min-width:0;flex-direction:column;align-items:start;justify-content:center;text-align:left;overflow-wrap:anywhere}
    .music-pad.on{border-color:var(--accent);box-shadow:inset 3px 0 var(--accent)}
    .music-pad.queued{border-color:var(--warn)}
    .music-queue{display:grid;gap:.4rem}
    .music-queue-row{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap;justify-content:space-between}
    .music-queue-row .btn{margin-left:auto}
    .music-actions{display:flex;flex-wrap:wrap;gap:.5rem}
    .music-error{color:var(--bad)}
    .music-workspace{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:start;gap:.85rem}
    .music-monitor{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}
    .music-monitor img{display:block;width:100%;aspect-ratio:16 / 9;object-fit:contain;background:#050609;border-radius:var(--r-sm)}
    @media(max-width:760px){.music-workspace{grid-template-columns:1fr}.music-pads{grid-template-columns:repeat(2,minmax(0,1fr))}}
  `);
})();
