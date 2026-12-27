/* touch_logic.js — pure rules of the /touch page (touch.js): the fingers on the pad and what is sent about them, the
   colours, the size of the pad and what the line above it says. Tested in ui/test/touch_logic.test.js. */
const TouchLogic = (() => {
  const MAX = 8;
  const GAP = 50;          // ms between messages while fingers move: 20 a second
  const BEAT = 250;        // ms between messages while they rest: the desk releases a silent finger after 1 s

  /* Hues as the shaders read them, so hsl(hue) on the phone is the colour on the wall. */
  const COLOURS = [['pink', .92], ['red', .99], ['orange', .07], ['yellow', .15], ['green', .33], ['turquoise', .47],
    ['blue', .6], ['violet', .77]].map(([name, hue]) => ({ name, hue, css: 'hsl(' + Math.round(hue * 360) + ' 100% 55%)' }));
  const colour = index => COLOURS[((Math.trunc(index) || 0) % COLOURS.length + COLOURS.length) % COLOURS.length];

  const clamp = v => Math.round(Math.max(0, Math.min(1, v)) * 1000) / 1000;

  /* The fingers on the pad, by the pointer that makes them. take() gives the points of the next message and keeps
     what the desk still has to hear: a tap shorter than a message is sent down first and lifted in the next one. */
  function fingers() {
    const all = new Map();      // id -> finger
    const live = pointer => [...all.values()].find(f => f.pointer === pointer && !f.lifted);
    const api = {
      changed: false,
      press(pointer, x, y) {
        if (live(pointer) || [...all.values()].filter(f => !f.lifted).length >= MAX) return false;
        let id = 0;
        while (all.has(id)) id++;
        all.set(id, { id, pointer, x: clamp(x), y: clamp(y), told: false, lifted: false });
        api.changed = true;
        return true;
      },
      move(pointer, x, y) {
        const finger = live(pointer);
        if (!finger || (finger.x === clamp(x) && finger.y === clamp(y))) return;
        finger.x = clamp(x); finger.y = clamp(y);
        api.changed = true;
      },
      lift(pointer) {
        const finger = live(pointer);
        if (finger) { finger.lifted = true; api.changed = true; }
      },
      liftAll() { [...all.values()].forEach(f => { if (!f.lifted) api.lift(f.pointer); }); },
      take() {
        const points = [];
        api.changed = false;
        for (const f of all.values()) {
          const down = !(f.lifted && f.told);
          points.push({ id: f.id, x: f.x, y: f.y, down });
          if (!down) all.delete(f.id);
          else { f.told = true; if (f.lifted) api.changed = true; }
        }
        return points.slice(0, MAX);
      },
      get waiting() { return all.size > 0; },
      get down() { return [...all.values()].filter(f => !f.lifted); },
    };
    return api;
  }

  /* Whether it is time to send, `since` ms after the last message. */
  const due = (hand, since) => hand.waiting && since >= (hand.changed ? GAP : BEAT);

  /* The biggest pad with the shape of the picture inside a box. */
  const fit = (boxWidth, boxHeight, aspect) => {
    const shape = aspect > 0 ? aspect : 16 / 9;
    const width = Math.floor(Math.min(boxWidth, boxHeight * shape));
    return { width, height: Math.floor(width / shape) };
  };

  /* The line above the pad, from GET /api/touch: {tone: 'ok' | 'warn' | 'bad', text, offer: a look or null}. */
  function status(info, connected) {
    if (!connected) return { tone: 'bad', text: 'No connection to the desk. Check the Wi-Fi.', offer: null };
    if (!info) return { tone: 'ok', text: 'Looking at the wall…', offer: null };
    const what = info.name ? '“' + info.name + '”' : 'The picture on the wall';
    if (info.dark) return { tone: 'warn', text: 'The wall is dark: blackout is on.', offer: null };
    if (info.frozen) return { tone: 'warn', text: 'The picture is frozen: it will not move.', offer: null };
    if (!info.answers) return { tone: 'warn', text: what + ' does not answer to touch.', offer: info.looks[0] || null };
    return { tone: 'ok', text: info.name ? 'Draw: it is on ' + what + '.' : 'Draw with your finger.', offer: null };
  }

  /* The command that puts back what was on the wall before a look was chosen here. */
  const undo = before => before ? { action: 'look', id: before } : { action: 'back' };

  /* The trail under a finger lasts this long. */
  const TRAIL = 900;
  const trim = (trail, now) => trail.filter(p => now - p.at < TRAIL);

  return { MAX, GAP, BEAT, TRAIL, COLOURS, colour, fingers, due, fit, status, undo, trim };
})();
if (typeof module !== 'undefined') module.exports = TouchLogic;
