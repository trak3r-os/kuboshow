// Outline settings: a gallery of named looks, the few parameters that matter up front, the rest under "More".
// Used for outline zones and for outline acts; change(settings) receives the changed outline keys.
(() => {
  'use strict';
  const defaults = {style: 'solid', width: 3, halo: 0, glow: .55, pulse: 1, speed: .5, length: .18, phase: 0, count: 8, hold: .1};
  const neon = {...defaults, style: 'chase', width: 4, halo: 20, glow: .65, pulse: .9, speed: .45, length: .22};
  const styles = {solid: 'Solid', chase: 'Chase (comet)', draw: 'Draw and erase', dashes: 'Marching dashes',
    lightning: 'Lightning', echo: 'Echo rings', sparkle: 'Sparkle', rainbow: 'Rainbow', trace: 'Contour loop (draw, hold, restart)',
    breathe: 'Breathing'};
  // Looks with names a person would use. Each one is a complete outline (the colour stays the zone's own).
  const presets = [
    {id: 'neon', label: 'Neon chase', hint: 'A glowing comet runs around the edge.', settings: neon},
    {id: 'trace', label: 'Contour loop', hint: 'A pen draws the whole outline, holds it lit, then starts again.',
      settings: {...defaults, style: 'trace', width: 3, halo: 14, glow: .55, speed: .35, hold: .3}},
    {id: 'solid', label: 'Steady line', hint: 'A calm, constant line with a soft glow.',
      settings: {...defaults, style: 'solid', width: 3, halo: 12, glow: .5, pulse: 0}},
    {id: 'breathe', label: 'Breathing', hint: 'The whole line fades up and down, like breathing.',
      settings: {...defaults, style: 'breathe', width: 3, halo: 16, glow: .6, pulse: .85, speed: .3}},
    {id: 'draw', label: 'Draw and erase', hint: 'Draws the outline, holds it, then wipes it away.',
      settings: {...defaults, style: 'draw', width: 3, halo: 12, glow: .5, speed: .3, hold: .25}},
    {id: 'dashes', label: 'Marching dashes', hint: 'Dashes travel along the edge.',
      settings: {...defaults, style: 'dashes', width: 3, halo: 8, glow: .5, speed: .3, length: .5, count: 12}},
    {id: 'lightning', label: 'Lightning', hint: 'The line jitters like an electric arc.',
      settings: {...defaults, style: 'lightning', width: 2.5, halo: 8, glow: .5, speed: .8}},
    {id: 'echo', label: 'Echo rings', hint: 'Rings leave the edge and travel inwards.',
      settings: {...defaults, style: 'echo', width: 3, halo: 10, glow: .5, speed: .3, count: 4}},
    {id: 'sparkle', label: 'Sparkle', hint: 'Sparks flare at random along the edge.',
      settings: {...defaults, style: 'sparkle', width: 3, halo: 14, glow: .6, speed: .4, count: 10}},
    {id: 'rainbow', label: 'Rainbow', hint: 'The colour cycles around the edge (ignores the zone colour).',
      settings: {...defaults, style: 'rainbow', width: 4, halo: 12, glow: .55, speed: .2, count: 2}},
  ];
  // Tiny pictures of each style (static SVG, 48 x 32).
  const frame = 'x="6" y="6" width="36" height="20" rx="2"';
  const icons = {
    neon: `<rect ${frame} stroke-opacity=".25"/><path d="M6 26V6h26" stroke-width="3" stroke-linecap="round"/>`,
    trace: `<rect ${frame} stroke-opacity=".25"/><path d="M42 6H6v20h36V14" stroke-width="3" stroke-linecap="round"/><circle cx="42" cy="14" r="2.5" fill="currentColor"/>`,
    solid: `<rect ${frame} stroke-width="3"/>`,
    breathe: `<rect ${frame} stroke-width="10" stroke-opacity=".18"/><rect ${frame} stroke-width="6" stroke-opacity=".3"/><rect ${frame} stroke-width="2.4"/>`,
    draw: `<rect ${frame} stroke-opacity=".25"/><path d="M6 26V6h36v12" stroke-width="3" stroke-linecap="round"/>`,
    dashes: `<rect ${frame} stroke-width="3" stroke-dasharray="6 4"/>`,
    lightning: `<path d="M6 8l5 -2 4 3 5-3 5 3 5-3 5 3 6-1 1 6 -3 3 3 4 -1 6 -6 -2 -5 3 -5-3 -5 3 -5-3 -5 3 -4-2 1-5 -3-3 3-4z" stroke-width="1.6" fill="none"/>`,
    echo: `<rect ${frame} stroke-width="2.4"/><rect x="11" y="10" width="26" height="12" rx="1" stroke-opacity=".6"/><rect x="16" y="14" width="16" height="4" stroke-opacity=".3"/>`,
    sparkle: `<rect ${frame} stroke-opacity=".3"/><path d="M12 6v0M24 6v0M38 10v0M42 20v0M30 26v0M14 26v0M6 16v0" stroke-width="4" stroke-linecap="round"/>`,
    rainbow: `<defs><linearGradient id="zo-rb"><stop offset="0" stop-color="#ff4f6d"/><stop offset=".35" stop-color="#ffd24f"/><stop offset=".65" stop-color="#4fe39b"/><stop offset="1" stop-color="#4f9dff"/></linearGradient></defs><rect ${frame} stroke="url(#zo-rb)" stroke-width="3.5"/>`,
  };
  let galleries = 0;          // each gallery needs its own gradient id: one inside a hidden gallery paints nothing
  const icon = (id, gallery) => {
    const holder = document.createElement('span');
    holder.className = 'zo-icon';
    const art = icons[id].replace(/zo-rb/g, 'zo-rb' + gallery);
    holder.innerHTML = `<svg viewBox="0 0 48 32" width="48" height="32" fill="none" stroke="currentColor" aria-hidden="true">${art}</svg>`;
    return holder;
  };
  // Parameters up front (sliders) and under "More" (numbers). `styles` limits a parameter to the styles that read it.
  const front = {
    width: ['Line width (px)', .5, 36, .5, 1, 16],
    speed: ['Speed (loops/s)', -4, 4, .05, -2, 2],
    hold: ['Hold lit (0–90)', 0, .9, .01, 0, .9, ['draw', 'trace']],
  };
  const more = {
    halo: ['Halo (px)', 0, 100],
    glow: ['Halo glow (0–100)', 0, 1],
    pulse: ['Motion depth (0–100)', 0, 1],
    length: ['Length (2–95)', .02, .95, ['chase', 'dashes']],
    count: ['Count (1–32)', 1, 32, ['dashes', 'echo', 'sparkle', 'rainbow']],
    phase: ['Start offset (0–100)', 0, 1],
  };

  App.addCSS(`
    .zo{display:grid;gap:10px}
    .zo-gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:6px}
    .zo-card{display:grid;justify-items:center;gap:2px;padding:6px 4px;border:1px solid var(--line);border-radius:var(--r-sm);
      background:var(--panel2);color:var(--dim);font:inherit;font-size:var(--t12);cursor:pointer;min-height:var(--touch,44px);text-align:center}
    .zo-card:hover{border-color:var(--line-soft)}
    .zo-card.on{border-color:var(--accent);color:var(--accent);background:var(--on-bg)}
    .zo-icon{display:block;line-height:0}
    .zo-hint{color:var(--dim);font-size:var(--t12);margin:0}
    .zo-sl{display:grid;grid-template-columns:130px minmax(0,1fr) 46px;gap:8px;align-items:center;min-height:32px}
    .zo-sl label{color:var(--dim);font-size:var(--t12)}
    .zo-sl output{font-size:var(--t11);text-align:right}
    .zo-more>summary{cursor:pointer;color:var(--dim);font-size:var(--t12)}
    .zo-more .pz-fields{margin-top:8px}
    .zo [hidden]{display:none}
    @media(max-width:520px){.zo-sl{grid-template-columns:96px minmax(0,1fr) 40px}}
  `);

  let moreOpen = false;      // remembered, because the act editor rebuilds its controls after every change

  window.ZoneOutline = {
    defaults,
    neon,
    presets,
    styles,
    create(change, label = 'Outline look') {
      const el = App.el;
      const galleryId = ++galleries;
      const hint = el('p', {class: 'zo-hint'});
      const cards = presets.map(preset => {
        const card = el('button', {type: 'button', class: 'zo-card', title: preset.hint, 'aria-pressed': 'false',
          onclick: () => change({...preset.settings})}, icon(preset.id, galleryId), el('span', {}, preset.label));
        return {preset, card};
      });
      const gallery = el('div', {class: 'zo-gal', role: 'group', 'aria-label': label}, cards.map(item => item.card));
      const rows = {}, numbers = {};
      for (const [key, [caption, min, max, step, lo, hi, only]] of Object.entries(front)) {
        const input = el('input', {type: 'range', min: lo, max: hi, step, 'aria-label': caption,
          oninput: () => { read.textContent = App.fmtValue(+input.value, lo, hi, step); },
          onchange: () => change({[key]: App.clamp(input.valueAsNumber, min, max)})});
        const read = el('output', {class: 'mono'});
        rows[key] = {input, read, only, lo, hi, step, row: el('div', {class: 'zo-sl'}, el('label', {}, caption), input, read)};
      }
      const moreFields = Object.entries(more).map(([key, [caption, min, max, only]]) => {
        const input = el('input', {type: 'number', min, max, step: 'any', onchange: () => {
          if (Number.isFinite(input.valueAsNumber)) change({[key]: App.clamp(input.valueAsNumber, min, max)});
        }});
        const field = el('label', {class: 'pz-field'}, el('span', {}, caption), input);
        numbers[key] = {input, only, field};
        return field;
      });
      // Every style stays reachable by name too (the select keeps what the gallery summarises).
      const style = el('select', {onchange: () => change({style: style.value})},
        Object.entries(styles).map(([value, caption]) => el('option', {value}, caption)));
      const details = el('details', {class: 'zo-more', open: moreOpen, ontoggle: () => { moreOpen = details.open; }}, el('summary', {}, 'More options'),
        el('div', {class: 'pz-fields'}, el('label', {class: 'pz-field'}, el('span', {}, 'Outline style'), style)),
        el('div', {class: 'pz-fields'}, moreFields));
      const root = el('div', {class: 'zo'}, gallery, hint, ...Object.values(rows).map(item => item.row), details);
      return {
        el: root,
        render(settings) {
          const value = {...defaults, ...settings};
          for (const {preset, card} of cards) {
            const on = preset.settings.style === value.style;
            card.classList.toggle('on', on);
            card.setAttribute('aria-pressed', String(on));
            if (on && hint.textContent !== preset.hint) hint.textContent = preset.hint;
          }
          for (const [key, row] of Object.entries(rows)) {
            row.row.hidden = !!row.only && !row.only.includes(value.style);
            if (document.activeElement !== row.input) {
              row.input.value = value[key];
              row.read.textContent = App.fmtValue(+row.input.value, row.lo, row.hi, row.step);
            }
          }
          for (const [key, item] of Object.entries(numbers)) {
            item.field.hidden = !!item.only && !item.only.includes(value.style);
            if (document.activeElement !== item.input) item.input.value = value[key];
          }
          if (document.activeElement !== style) style.value = value.style;
        },
      };
    },
  };
})();
