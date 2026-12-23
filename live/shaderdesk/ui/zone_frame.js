// The "Frame" section of the zone inspector: one button to frame a surface, its look, and the same frame on several
// zones at once. Every change goes through commit(zones), so it is a single undo step.
(() => {
  'use strict';
  App.addCSS(`
    .pz-fr{display:grid;gap:8px;min-width:0;padding-top:10px;border-top:1px solid var(--line)}
    .pz-fr>.pz-sub{margin:0}
    .pz-fr-body,.pz-fr-body>div,.pz-fr-many>div{display:grid;gap:10px;min-width:0}
    .pz-fr .pz-fields>.btn{margin-left:auto}
    .pz-fr .pz-field input[type=color]{width:64px;height:var(--touch)}
    .pz-fr .pz-field select,.pz-fr .pz-field input[type=number],.pz-fr summary{min-height:var(--touch)}
    .pz-fr input[type=range]{min-height:var(--touch)}
    .pz-fr summary{line-height:var(--touch)}
    .pz-fr .pz-details{padding-block:0}
    .pz-fr .pz-details[open]{padding-bottom:8px}
    .pz-fr .pz-details[open]>summary{margin:0 0 4px}
    .pz-fr .zo-more>summary{font-size:var(--t12)}
    .pz-fr .zo-gal{grid-template-columns:repeat(auto-fill,minmax(96px,1fr))}
    .pz-fr-chips{display:flex;flex-wrap:wrap;gap:6px}
    .pz-fr-chip{display:flex;align-items:center;gap:8px;min-height:var(--touch);max-width:100%;padding:0 12px;cursor:pointer;
      border:1px solid var(--line);border-radius:99px;background:var(--panel2);font-size:var(--t13)}
    .pz-fr-chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .pz-fr-chip input{flex:none;width:18px;height:18px;margin:0;accent-color:var(--accent)}
    .pz-fr-chip:has(input:checked){border-color:var(--accent);background:var(--on-bg)}
    .pz-fr p{margin:0}
  `);

  window.ZoneFrame = {
    // context(): {zones, selection, duration, aspect}. commit(zones) returns false when editing is refused.
    create({commit, context, offerUndo}) {
      const el = App.el;
      const button = (text, fn, cls = '') => el('button', {type: 'button', class: 'btn sm ' + cls, onclick: fn}, text);
      const field = (text, control) => el('label', {class: 'pz-field'}, el('span', {}, text), control);
      // Polling renders often: leave the text nodes alone unless they change.
      const say = (node, text) => { if (node.textContent !== text) node.textContent = text; };
      const current = () => { const {zones, selection} = context(); return zones[selection]; };
      const replace = zone => {
        const {zones, selection} = context();
        if (!commit(zones.map((old, i) => i === selection ? zone : old))) render();
      };
      const patch = change => { const zone = current(); if (zone?.frame) replace({...zone, frame: {...zone.frame, ...change}}); };

      // ---- the selected zone ----
      const add = button('＋ Add frame', () => {
        const zone = current();
        if (zone) replace({...zone, frame: FrameLogic.defaultFrame(zone)});
      }, 'pri');
      const empty = el('div', {}, add, el('p', {class: 'pj-note'}, 'An animated line around this surface.'));

      const color = el('input', {type: 'color', onchange: () => patch({color: color.value})});
      const remove = button('Remove frame', () => {
        const zone = current();
        if (!zone?.frame) return;
        const {frame, ...rest} = zone;
        replace(rest);
      }, 'bad');
      // The gallery is built on first use: its controls must not double those of an outline zone while unused.
      let look = null;
      const lookHome = el('div', {});
      function slider(caption, label, min, max, step, text, change) {
        const input = el('input', {type: 'range', min, max, step, 'aria-label': label,
          oninput: () => { read.textContent = text(+input.value); }, onchange: () => change(+input.value)});
        const read = el('output', {class: 'mono'});
        return {input, read, text, row: el('div', {class: 'pz-range'}, el('label', {}, caption), input, read)};
      }
      const offset = slider('Distance from edge (px)', 'Distance from edge (px)', -64, 64, 1,
        value => (value > 0 ? '+' : '') + value, value => patch({offset: value}));
      const level = slider('Brightness', 'Frame brightness', 0, 1, .01,
        value => App.fmtValue(value, 0, 1, .01), value => patch({level: value}));
      const timed = el('p', {class: 'pj-note'});
      const controls = el('div', {},
        el('div', {class: 'pz-fields'}, field('Frame color', color), remove), lookHome, offset.row, level.row, timed);

      // ---- several zones ----
      const chosen = new Map();                  // zone name -> ticked; until touched, the enabled zones are
      const ticked = zone => chosen.get(zone.name) ?? zone.enabled !== false;
      const targets = () => context().zones.flatMap((zone, index) => ticked(zone) ? [index] : []);
      const chips = el('div', {class: 'pz-fr-chips', role: 'group', 'aria-label': 'Zones to frame'});
      let chipSignature = '';
      const all = value => () => { for (const zone of context().zones) chosen.set(zone.name, value); render(); };
      const order = el('select', {onchange: () => render()},
        ...FrameLogic.LIGHT_ORDERS.map(item => el('option', {value: item.id}, item.label)));
      const delay = el('input', {type: 'number', min: 0, max: 60, step: .05, value: .5});
      const delayField = field('Delay (s)', delay);
      const apply = button('', () => {
        const {zones, selection, duration, aspect} = context();
        const result = FrameLogic.applyFrames(zones, {source: selection, targets: targets(), order: order.value,
          delay: delay.valueAsNumber, duration, aspect});
        if (result.error) return App.toast(result.error, 'bad');
        if (!commit(result.zones)) return;
        const apart = delayField.hidden ? '' : `, ${delay.valueAsNumber} s apart`;
        App.toast(`Frame on ${plural(result.count)}: ${order.selectedOptions[0].textContent.toLowerCase()}${apart}.` +
          (result.breathing ? ' A steady line does not move, so it now breathes.' : ''));
      }, 'pri');
      const clear = button('Remove frames', () => {
        const result = FrameLogic.removeFrames(context().zones, targets());
        if (result.count && commit(result.zones)) offerUndo(`Frames removed from ${plural(result.count)}.`);
      }, 'bad');
      const source = el('p', {class: 'pj-note'});
      const many = el('details', {class: 'pz-details pz-fr-many'}, el('summary', {}, 'Frame several zones'),
        el('div', {}, source, chips,
          el('div', {class: 'pz-actions'}, button('All', all(true)), button('None', all(false))),
          el('div', {class: 'pz-fields'}, field('Light up', order), delayField),
          el('div', {class: 'pz-actions'}, apply, el('span', {class: 'sp'}), clear)));
      const plural = n => `${n} zone${n === 1 ? '' : 's'}`;

      const body = el('div', {class: 'pz-fr-body'});
      const root = el('div', {class: 'pz-fr'}, el('h3', {class: 'pz-sub'}, 'Frame'), body, many);

      function render() {
        const {zones} = context();
        const zone = current();
        if (!zone) return;
        const frame = zone.frame;
        const view = frame ? controls : empty;
        if (body.firstChild !== view) body.replaceChildren(view);
        if (frame) {
          if (!look) {
            look = ZoneOutline.create(settings => patch({outline: {...ZoneOutline.defaults, ...current().frame.outline, ...settings}}),
              'Frame look');
            lookHome.append(look.el);
          }
          look.render(frame.outline);
          if (document.activeElement !== color) color.value = frame.color;
          for (const [item, value] of [[offset, frame.offset], [level, frame.level]]) {
            if (document.activeElement === item.input) continue;
            item.input.value = value;
            item.read.textContent = item.text(value);
          }
          const count = (frame.times || []).length;
          timed.hidden = !count;
          say(timed, `Lit only during ${count === 1 ? 'one stretch' : count + ' stretches'} of the show. ` +
            'Change the times in Animate.');
        }
        many.hidden = zones.length < 2;
        const signature = JSON.stringify(zones.map(item => [item.name, item.enabled !== false]));
        if (signature !== chipSignature) {
          chipSignature = signature;
          chips.replaceChildren(...zones.map(item => {
            const box = el('input', {type: 'checkbox', onchange: () => { chosen.set(item.name, box.checked); render(); }});
            return el('label', {class: 'pz-fr-chip'}, box, el('span', {}, item.name + (item.enabled !== false ? '' : ' (hidden)')));
          }));
        }
        [...chips.children].forEach((chip, index) => { chip.firstChild.checked = ticked(zones[index]); });
        const picked = targets();
        delayField.hidden = !['left', 'centre'].includes(order.value);
        say(source, frame ? `Copies the frame of “${zone.name}” to the ticked zones.` :
          `“${zone.name}” has no frame yet: the ticked zones get the default one.`);
        say(apply, `Apply to ${plural(picked.length)}`);
        apply.disabled = !picked.length;
        clear.disabled = !picked.some(index => zones[index].frame);
      }

      return {el: root, render};
    },
  };
})();
