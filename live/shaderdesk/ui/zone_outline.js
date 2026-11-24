(() => {
  'use strict';
  const defaults = {style: 'solid', width: 3, halo: 0, glow: .55, pulse: 1, speed: .5, length: .18, phase: 0, count: 8, hold: .1};
  const neon = {...defaults, style: 'chase', width: 4, halo: 20, glow: .65, pulse: .9, speed: .45, length: .22};
  const styles = {solid: 'Solid', chase: 'Chase (comet)', draw: 'Draw and erase', dashes: 'Marching dashes',
    lightning: 'Lightning', echo: 'Echo rings', sparkle: 'Sparkle', rainbow: 'Rainbow', trace: 'Contour loop (draw, hold, restart)'};
  const fields = {
    width: ['Line width (px)', .5, 36], halo: ['Halo (px)', 0, 100], glow: ['Halo glow (0–1)', 0, 1],
    pulse: ['Motion depth (0–1)', 0, 1], speed: ['Speed (loops/s)', -4, 4], length: ['Length (0.02–0.95)', .02, .95],
    phase: ['Start offset (0–1)', 0, 1], count: ['Count (1–32)', 1, 32], hold: ['Hold closed (0–0.9, draw/loop)', 0, .9],
  };

  window.ZoneOutline = {
    defaults,
    neon,
    create(change) {
      const el = App.el;
      const label = (caption, input) => el('label', {class: 'pz-field'}, el('span', {}, caption), input);
      const style = el('select', {onchange: () => change({style: style.value})},
        Object.entries(styles).map(([value, caption]) => el('option', {value}, caption)));
      const inputs = {};
      const root = el('div', {class: 'pz-fields'}, label('Outline style', style),
        Object.entries(fields).map(([key, [caption, min, max]]) => {
          const input = el('input', {type: 'number', min, max, step: 'any', onchange: () => {
            if (Number.isFinite(input.valueAsNumber)) change({[key]: App.clamp(input.valueAsNumber, min, max)});
          }});
          inputs[key] = input;
          return label(caption, input);
        }), el('button', {type: 'button', class: 'btn sm', onclick: () => change(neon, '#4eeaff')}, 'Neon chase preset'));
      return {
        el: root,
        render(settings) {
          const value = {...defaults, ...settings};
          if (document.activeElement !== style) style.value = value.style;
          for (const [key, input] of Object.entries(inputs)) {
            if (document.activeElement !== input) input.value = value[key];
          }
        },
      };
    },
  };
})();
