// The controls that move every traced shape at once: arrows, turn, smaller and bigger, small or big steps, and one
// corner. The phone page at /facade and "Move all" in the desk's Zones view both use them; what a press means is in
// ui/facade_logic.js and what the desk does with it in facade_kits.adjust.
(() => {
  'use strict';
  const L = FacadeLogic;
  const CORNERS = [[0, '\u2196 Top left'], [1, 'Top right \u2197'], [3, '\u2199 Bottom left'], [2, 'Bottom right \u2198']];

  window.FacadePad = {
    /* `el` makes elements, `send(nudge, gesture)` resolves to true when the desk took it, and `redraw` puts the
       controls on screen again after a choice between them. */
    create({el, send, redraw}) {
      let corner = null;                  // corner mode: 0..3, or null to move everything
      let stepSize = 'fine', gestures = 0, hold = null;
      const button = (text, onclick, cls = '', attrs = {}) =>
        el('button', {type: 'button', class: 'btn ' + cls, onclick, ...attrs}, text);
      const newGesture = () => 'facade-' + Date.now().toString(36) + '-' + (++gestures);
      const sender = L.createSender({
        now: () => performance.now(),
        wait: ms => new Promise(resolve => setTimeout(resolve, ms)),
        async send(nudge, gesture) {
          const took = await send(nudge, gesture);
          if (!took) stop();
          return took;
        },
      });
      function stop() {
        if (!hold) return;
        clearTimeout(hold.timer);
        hold = null;
      }
      function press(name) {
        stop();
        const nudge = L.nudge(name, stepSize, corner);
        if (!nudge) return;
        const gesture = newGesture();
        sender.push(nudge, gesture);
        const again = () => { sender.push(nudge, gesture); hold.timer = setTimeout(again, 110); };
        hold = {timer: setTimeout(again, 400)};
      }
      function padButton(name, symbol, label) {
        return el('button', {type: 'button', class: 'btn', 'aria-label': label,
          onpointerdown: event => {
            if (event.button) return;
            event.preventDefault();
            event.currentTarget.setPointerCapture(event.pointerId);
            press(name);
          },
          onpointerup: stop, onpointercancel: stop, onlostpointercapture: stop,
          oncontextmenu: event => event.preventDefault(),
          onclick: event => { if (!event.detail) { press(name); stop(); } },      // keyboard and screen readers
        }, symbol, el('small', {'aria-hidden': 'true'}, label));
      }
      function pad() {
        const whole = corner === null;
        const blank = () => el('span');
        const size = button(stepSize === 'fine' ? 'Small steps' : 'Big steps', () => {
          stepSize = stepSize === 'fine' ? 'big' : 'fine';
          redraw();
        }, 'size' + (stepSize === 'big' ? ' on' : ''), {'aria-pressed': String(stepSize === 'big')});
        return el('div', {class: 'pad'},
          whole ? padButton('left-turn', '\u21ba', 'Turn left') : blank(), padButton('up', '\u25b2', 'Up'),
          whole ? padButton('right-turn', '\u21bb', 'Turn right') : blank(),
          padButton('left', '\u25c0', 'Left'), size, padButton('right', '\u25b6', 'Right'),
          whole ? padButton('smaller', '\u2212', 'Smaller') : blank(), padButton('down', '\u25bc', 'Down'),
          whole ? padButton('bigger', '+', 'Bigger') : blank());
      }
      const choose = value => () => { corner = value; redraw(); };
      const pressed = on => ({'aria-pressed': String(on)});
      function controls() {
        return [
          el('div', {class: 'seg', role: 'group', 'aria-label': 'What to move'},
            button('Everything', choose(null), corner === null ? 'on' : '', pressed(corner === null)),
            button('One corner', choose(0), corner !== null ? 'on' : '', pressed(corner !== null))),
          corner !== null && el('div', {class: 'corners', role: 'group', 'aria-label': 'Which corner'},
            CORNERS.map(([i, text]) => button(text, choose(i), corner === i ? 'on' : '', pressed(corner === i)))),
          pad(),
          el('p', {class: 'hint'}, 'Keep a button pressed to move further.'),
        ];
      }
      return {controls, stop, newGesture, idle: () => sender.idle()};
    },
  };
})();
