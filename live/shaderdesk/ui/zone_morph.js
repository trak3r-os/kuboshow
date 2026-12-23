// The "Morph" section of the zone inspector: the outline turns into other shapes and moves. Every change goes through
// commit(zones), so it is a single undo step.
(() => {
  'use strict';
  App.addCSS(`
    .pz-mo{display:grid;gap:10px;min-width:0;padding-top:10px;border-top:1px solid var(--line)}
    .pz-mo>.pz-sub,.pz-mo p{margin:0}
    .pz-mo-body,.pz-mo-body>div{display:grid;gap:10px;min-width:0}
    .pz-mo .pz-field select,.pz-mo .pz-field input,.pz-mo summary{min-height:var(--touch)}
    .pz-mo summary{line-height:var(--touch)}
    .pz-mo input[type=range]{min-height:var(--touch)}
    .pz-mo-row{display:flex;flex-wrap:wrap;gap:6px}
    .pz-mo-stop,.pz-mo-add{display:flex;align-items:center;gap:6px;min-height:var(--touch);padding:0 10px;font:inherit;font-size:var(--t13);
      border:1px solid var(--line);border-radius:99px;background:var(--panel2);color:var(--text)}
    .pz-mo-stop{padding-right:2px}
    .pz-mo-stop.own{padding-right:12px;color:var(--dim)}
    .pz-mo-stop button{min-width:36px;min-height:var(--touch);border:0;background:none;color:var(--dim);font:inherit;cursor:pointer}
    .pz-mo-add{cursor:pointer}
    .pz-mo-add:hover,.pz-mo-stop button:hover{border-color:var(--accent);color:var(--accent)}
    .pz-mo-add:disabled{opacity:.4;cursor:default}
    .pz-mo svg{width:22px;height:22px;flex:none;fill:none;stroke:var(--accent);stroke-width:2;stroke-linejoin:round}
  `);

  const SVG = 'http://www.w3.org/2000/svg';
  function picture(points) {
    const svg = document.createElementNS(SVG, 'svg'), line = document.createElementNS(SVG, 'polygon');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    line.setAttribute('points', points.map(([x, y]) => `${2 + 20 * x},${2 + 20 * y}`).join(' '));
    svg.append(line);
    return svg;
  }

  window.ZoneMorph = {
    // context(): {zones, selection, aspect}. commit(zones) returns false when editing is refused.
    create({commit, context, offerUndo}) {
      const el = App.el;
      const button = (text, fn, cls = '') => el('button', {type: 'button', class: 'btn sm ' + cls, onclick: fn}, text);
      const field = (text, control) => {
        control.setAttribute('aria-label', text);              // or the options of a select become part of its name
        return el('label', {class: 'pz-field'}, el('span', {}, text), control);
      };
      const current = () => { const {zones, selection} = context(); return zones[selection]; };
      const replace = zone => {
        const {zones, selection} = context();
        if (!commit(zones.map((old, i) => i === selection ? zone : old))) render();
      };
      const patch = change => { const zone = current(); if (zone?.morph) replace({...zone, morph: {...zone.morph, ...change}}); };
      const addShape = shape => {
        const {shapes} = current().morph;
        if (shapes.length < MorphLogic.MAX_SHAPES) patch({shapes: [...shapes, shape]});
      };

      const empty = el('div', {}, el('div', {class: 'pz-actions'},
        button('＋ Morph the outline', () => {
          const zone = current();
          if (zone) replace({...zone, morph: MorphLogic.defaultMorph(zone, context().aspect)});
        }, 'pri'), button('Surprise me', surprise)),
        el('p', {class: 'pj-note'}, 'The outline turns into other shapes, breathes, ripples or spins. Its content stays still behind it.'));
      function surprise() {
        const zone = current();
        if (zone) replace({...zone, morph: MorphLogic.surprise(zone, context().aspect)});
      }

      const stops = el('div', {class: 'pz-mo-row', role: 'list', 'aria-label': 'Shapes the outline visits'});
      const library = MorphLogic.SHAPES.map(shape => el('button', {type: 'button', class: 'pz-mo-add',
        'aria-label': `Add ${shape.label.toLowerCase()}`,
        onclick: () => addShape(MorphLogic.libraryShape(shape.id, MorphLogic.ratioOf(current(), context().aspect)))},
        picture(shape.points), shape.label));
      const other = el('select', {onchange: () => {
        const zone = context().zones.find(item => item.name === other.value);
        other.value = '';
        if (zone) addShape(MorphLogic.zoneShape(zone));
      }});
      const otherField = field('Outline of another zone', other);
      let stopSignature = '', otherSignature = '';

      const motions = MorphLogic.MOTIONS.map(item => el('button', {type: 'button', class: 'pz-card', 'aria-pressed': 'false',
        onclick: () => patch(MorphLogic.withMotion(current().morph, item.id))}, item.label, el('small', {}, item.hint)));

      const sliders = {};
      function slider(key, caption, min, max, step, text, shown = () => true) {
        const input = el('input', {type: 'range', min, max, step, 'aria-label': caption,
          oninput: () => { read.textContent = text(+input.value); }, onchange: () => patch({[key]: +input.value})});
        const read = el('output', {class: 'mono'});
        const row = el('div', {class: 'pz-range'}, el('label', {}, caption), input, read);
        sliders[key] = {input, read, row, text, shown};
        return row;
      }
      const percent = value => String(Math.round(value * 100)), seconds = value => value + ' s';
      const tours = morph => morph.shapes.length > 0, moves = morph => morph.motion !== 'none';
      const choice = (key, options) => el('select', {onchange: event => patch({[key]: event.target.value})},
        ...options.map(([value, label]) => el('option', {value}, label)));
      const ease = choice('ease', [['smooth', 'Smooth'], ['elastic', 'Elastic'], ['snap', 'Snap'], ['linear', 'Even']]);
      const order = choice('order', [['loop', 'Round and round'], ['bounce', 'There and back']]);
      const tourFields = el('div', {class: 'pz-fields'}, field('Change', ease), field('Path', order));

      const spread = el('select', {}, ...MorphLogic.ORDERS.map(item => el('option', {value: item.id}, item.label)));
      const share = el('details', {class: 'pz-details'}, el('summary', {}, 'Same morph on every zone'),
        el('div', {class: 'pz-fields'}, field('Timing', spread), button('Copy to all zones', () => {
          const {zones, selection, aspect} = context();
          const result = MorphLogic.applyMorph(zones, selection, spread.value, aspect);
          if (result.error) return App.toast(result.error, 'bad');
          if (commit(result.zones)) offerUndo(`Morph on ${result.count} zones.`);
        }, 'pri')));
      const remove = button('Remove morph', () => {
        const zone = current();
        if (!zone?.morph) return;
        const {morph, ...rest} = zone;
        replace(rest);
      }, 'bad');

      const controls = el('div', {},
        el('div', {class: 'pz-actions'}, button('Surprise me', surprise), el('span', {class: 'sp'}), remove), stops,
        el('div', {class: 'pz-mo-row', role: 'group', 'aria-label': 'Add a shape'}, ...library), otherField,
        slider('period', 'Full tour', 1, 60, .5, seconds, tours),
        slider('hold', 'Rest in each shape', 0, .95, .05, percent, tours), tourFields,
        el('div', {class: 'pz-cards', role: 'group', 'aria-label': 'Motion'}, ...motions),
        slider('amount', 'Strength', 0, 1, .01, percent, morph => moves(morph) && morph.motion !== 'spin'),
        slider('speed', 'Motion speed', -2, 2, .05, value => String(value), moves),
        slider('count', 'Waves', 1, 12, 1, value => String(value), morph => morph.motion === 'wave'),
        slider('react', 'Follow the bass', 0, 1, .05, percent, morph => moves(morph) && morph.motion !== 'spin'), share);
      const body = el('div', {class: 'pz-mo-body'});
      const root = el('div', {class: 'pz-mo'}, el('h3', {class: 'pz-sub'}, 'Morph'), body);

      function render() {
        const {zones, selection} = context();
        const zone = zones[selection];
        if (!zone) return;
        const morph = zone.morph && {...MorphLogic.DEFAULTS, ...zone.morph};
        const view = morph ? controls : empty;
        if (body.firstChild !== view) body.replaceChildren(view);
        if (!morph) return;
        const signature = JSON.stringify([selection, morph.shapes]);
        if (signature !== stopSignature) {
          stopSignature = signature;
          stops.replaceChildren(el('span', {class: 'pz-mo-stop own', role: 'listitem'}, 'Own outline'),
            ...morph.shapes.map((shape, index) => el('span', {class: 'pz-mo-stop', role: 'listitem'},
              picture(shape.points), shape.name,
              el('button', {type: 'button', 'aria-label': `Remove ${shape.name.toLowerCase()}`,
                onclick: () => patch({shapes: current().morph.shapes.filter((_, i) => i !== index)})}, '✕'))));
        }
        const full = morph.shapes.length >= MorphLogic.MAX_SHAPES;
        for (const add of library) add.disabled = full;
        const names = zones.filter((_, index) => index !== selection).map(item => item.name);
        otherField.hidden = !names.length || full;
        if (names.join('\n') !== otherSignature) {
          otherSignature = names.join('\n');
          other.replaceChildren(el('option', {value: ''}, 'Choose…'), ...names.map(name => el('option', {value: name}, name)));
        }
        motions.forEach((card, index) => card.setAttribute('aria-pressed', String(MorphLogic.MOTIONS[index].id === morph.motion)));
        for (const [key, item] of Object.entries(sliders)) {
          item.row.hidden = !item.shown(morph);
          if (document.activeElement === item.input) continue;
          item.input.value = morph[key];
          item.read.textContent = item.text(morph[key]);
        }
        tourFields.hidden = !tours(morph);
        for (const [select, key] of [[ease, 'ease'], [order, 'order']]) if (document.activeElement !== select) select.value = morph[key];
        share.hidden = zones.length < 2;
      }

      return {el: root, render};
    },
  };
})();
