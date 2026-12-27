// "Move all" under the zones canvas: the pad of the /facade page (ui/facade_pad.js) for every zone of the projector,
// for the night the projector gets bumped. The desk does the moving (facade_kits.adjust): one undo step per press.
(() => {
  'use strict';
  App.addCSS(`
    .pz-move{display:grid;gap:8px;margin-top:8px}
    .pz-move .seg,.pz-move .corners{display:grid;grid-template-columns:1fr 1fr;gap:6px}
    .pz-move .pad{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;width:100%;max-width:320px;margin:0 auto}
    .pz-move .pad .btn{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-height:54px;
      padding:4px;font-size:calc(22px*var(--fs));line-height:1;touch-action:none;user-select:none;-webkit-user-select:none;
      -webkit-touch-callout:none}
    .pz-move .pad small{font-size:var(--t11);color:var(--dim)}
    .pz-move .pad .size{font-size:var(--t13);line-height:1.2}
    .pz-move .hint{margin:0;color:var(--dim);font-size:var(--t12);text-align:center}
  `);
  window.ZoneMove = {
    // Whether there is anything to move: a full-picture background stays where it is.
    movable: zones => (zones || []).some(zone => !(zone.points.length === 4 &&
      zone.points.every(point => point.every(value => value === 0 || value === 1)))),
    // `send(body)` resolves to true when the desk moved the zones; `output()` is the projector being edited.
    create({send, output}) {
      const panel = App.el('div', {class: 'pz-move', role: 'group', 'aria-label': 'Move all zones', hidden: true});
      const pad = FacadePad.create({el: App.el, redraw: draw,
        send: (nudge, gesture) => send({...FacadeLogic.adjustBody(nudge, gesture), index: output()})});
      function draw() { panel.replaceChildren(...pad.controls().filter(Boolean)); }
      window.addEventListener('blur', pad.stop);
      return {
        panel,
        get open() { return !panel.hidden; },
        show(open) {
          if (open === !panel.hidden) return;
          pad.stop();
          panel.hidden = !open;
          if (open) draw();
        },
      };
    },
  };
})();
