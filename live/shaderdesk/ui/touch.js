// The phone page at /touch: fingers on the pad go to POST /api/touch, about 20 times a second, and the looks that
// answer to them can be put on the wall with one tap. The rules and texts are in ui/touch_logic.js.
(() => {
  'use strict';
  const L = TouchLogic;
  const $ = id => document.getElementById(id);
  const pad = $('pad'), canvas = $('trail'), ink = canvas.getContext('2d');

  function read(store, key) { try { return window[store].getItem(key); } catch (_) { return null; } }
  function write(store, key, value) { try { window[store].setItem(key, value); } catch (_) { /* private mode */ } }

  // This phone: a name of its own for as long as the tab lives, and a colour it keeps.
  const who = read('sessionStorage', 'touch.who') || Math.random().toString(36).slice(2, 10);
  write('sessionStorage', 'touch.who', who);
  let chosen = Number(read('localStorage', 'touch.colour') ?? Math.floor(Math.random() * L.COLOURS.length));

  const hand = L.fingers();
  const trails = new Map();        // pointer -> [{x, y, at, css}] in pad fractions
  let info = null, connected = true, notice = null, sentAt = 0, sending = false, timer = 0, drawing = 0;

  // ---- the desk ----
  async function request(path, body, keepalive) {
    const abort = new AbortController(), give = setTimeout(() => abort.abort(), 4000);
    try {
      const response = await fetch(path, body === undefined ? { signal: abort.signal }
        : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: abort.signal, keepalive });
      if (response.status === 401) { OperatorAccess.guard(); return null; }
      const data = await response.json().catch(() => null);
      say(true);
      return response.ok ? data : null;
    } catch (_) {
      say(false);
      return null;
    } finally { clearTimeout(give); }
  }
  const message = extra => ({ who, hue: L.colour(chosen).hue, ...extra });

  /* One message at a time: what moved meanwhile goes in the next one. */
  async function pump() {
    if (sending || !L.due(hand, performance.now() - sentAt)) return;
    sending = true;
    sentAt = performance.now();
    await request('/api/touch', message({ points: hand.take() }));
    sending = false;
  }
  function beat() {
    pump();
    if (!hand.waiting) { clearInterval(timer); timer = 0; }
  }
  function send() {
    if (!timer) timer = setInterval(beat, 15);
    pump();
  }
  function letGo() {
    hand.liftAll();
    if (!hand.waiting) return;
    // The page may be going away: both halves of a tap at once, in requests that outlive it.
    for (let n = 0; n < 2 && hand.waiting; n++) request('/api/touch', message({ points: hand.take() }), true);
  }

  // ---- the pad ----
  const where = event => {
    const box = pad.getBoundingClientRect();
    return [(event.clientX - box.left - 1) / (box.width - 2), (event.clientY - box.top - 1) / (box.height - 2)];
  };
  function mark(pointer, [x, y]) {
    let trail = trails.get(pointer);
    if (!trail) trails.set(pointer, trail = []);
    trail.push({ x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)), at: performance.now(), css: L.colour(chosen).css });
    if (!drawing) drawing = requestAnimationFrame(paint);
  }
  pad.addEventListener('pointerdown', event => {
    event.preventDefault();
    if (event.button || !OperatorAccess.guard()) return;
    const at = where(event);
    if (!hand.press(event.pointerId, ...at)) return;
    try { pad.setPointerCapture(event.pointerId); } catch (_) { /* a synthetic event */ }
    pad.classList.add('used');
    trails.delete(event.pointerId);
    mark(event.pointerId, at);
    send();
  });
  pad.addEventListener('pointermove', event => {
    if (!hand.down.some(f => f.pointer === event.pointerId)) return;
    const at = where(event);
    hand.move(event.pointerId, ...at);
    mark(event.pointerId, at);
    send();
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture'])
    pad.addEventListener(type, event => { hand.lift(event.pointerId); send(); });
  // Nothing under a drawing finger may scroll, zoom, select or open a menu.
  for (const type of ['contextmenu', 'selectstart', 'gesturestart', 'dblclick'])
    document.addEventListener(type, event => { if (!event.target.closest('dialog')) event.preventDefault(); });
  pad.addEventListener('touchstart', event => event.preventDefault(), { passive: false });
  addEventListener('blur', letGo);
  addEventListener('pagehide', letGo);
  document.addEventListener('visibilitychange', () => { if (document.hidden) letGo(); else look(); });

  /* The trail under the finger, at once: the wall follows a moment later. */
  function paint() {
    const now = performance.now(), width = canvas.width, height = canvas.height;
    ink.clearRect(0, 0, width, height);
    ink.lineCap = ink.lineJoin = 'round';
    for (const [pointer, trail] of trails) {
      const held = hand.down.some(f => f.pointer === pointer);
      let points = L.trim(trail, now);
      if (held && !points.length) points = trail.slice(-1);        // a resting finger keeps its mark
      trails.set(pointer, points);
      if (!points.length) { trails.delete(pointer); continue; }
      const thick = Math.max(6, height * .03);
      for (let i = 1; i < points.length; i++) {
        const a = points[i - 1], b = points[i];
        ink.globalAlpha = Math.max(0, 1 - (now - b.at) / L.TRAIL);
        ink.strokeStyle = b.css;
        ink.lineWidth = thick;
        ink.beginPath(); ink.moveTo(a.x * width, a.y * height); ink.lineTo(b.x * width, b.y * height); ink.stroke();
      }
      if (held) {
        const tip = points[points.length - 1];
        ink.globalAlpha = 1;
        ink.fillStyle = tip.css;
        ink.beginPath(); ink.arc(tip.x * width, tip.y * height, thick * 1.1, 0, 7); ink.fill();
        ink.strokeStyle = '#fff'; ink.lineWidth = 2; ink.stroke();
      }
    }
    ink.globalAlpha = 1;
    drawing = trails.size ? requestAnimationFrame(paint) : 0;
  }

  function size() {
    const stage = $('stage'), style = getComputedStyle(stage);
    const width = stage.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - 4;
    const height = stage.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom) - 4;
    const box = L.fit(width, height, info ? info.aspect : 16 / 9);
    if (pad.style.width === box.width + 'px' && pad.style.height === box.height + 'px') return;
    pad.style.width = box.width + 'px';
    pad.style.height = box.height + 'px';
    const scale = Math.min(2, devicePixelRatio || 1);
    canvas.width = Math.round(box.width * scale);
    canvas.height = Math.round(box.height * scale);
  }
  new ResizeObserver(size).observe($('stage'));

  // ---- what is on the wall ----
  function say(ok) {
    if (ok !== undefined) connected = ok;
    const state = L.status(info, connected);
    const shown = connected && notice ? { tone: 'ok', text: notice.text, button: 'Undo', press: notice.press }
      : { ...state, button: state.offer && 'Put ' + state.offer.name + ' on the wall', press: state.offer && (() => put(state.offer)) };
    $('say').className = shown.tone;
    if ($('line').textContent !== shown.text) $('line').textContent = shown.text;
    const offer = $('offer');
    offer.hidden = !shown.button;
    if (shown.button && offer.textContent !== shown.button) offer.textContent = shown.button;
    offer.onclick = shown.press || null;
  }

  async function look() {
    const data = await request('/api/touch');
    if (!data) return;
    info = data;
    size();
    say();
    const nav = $('looks');
    if (!nav.childElementCount) {
      nav.replaceChildren(...info.looks.map(row => {
        const button = document.createElement('button'), name = document.createElement('span');
        button.type = 'button';
        button.dataset.look = row.id;
        button.style.backgroundImage = 'url("/assets/thumbs/look_' + row.id + '.jpg")';
        name.textContent = row.name;
        button.append(name);
        button.addEventListener('click', () => put(row));
        return button;
      }));
      size();
    }
    for (const button of nav.children) button.setAttribute('aria-pressed', String(button.dataset.look === info.look));
  }

  async function put(row) {
    if (!OperatorAccess.guard()) return;
    if (info && info.look === row.id) return;
    const before = info && info.look;
    if (!await request('/api/play', { action: 'look', id: row.id })) return;
    const mine = notice = { text: row.name + ' is on the wall.', press: async () => {
      notice = null;
      await request('/api/play', L.undo(before));
      look();
    } };
    setTimeout(() => { if (notice === mine) { notice = null; say(); } }, 6000);
    await look();
  }

  // ---- the two buttons ----
  function paintColour() {
    const colour = L.colour(chosen);
    document.documentElement.style.setProperty('--mine', colour.css);
    $('colour').setAttribute('aria-label', 'Your colour is ' + colour.name + '. Tap to change it.');
    $('colour').dataset.colour = colour.name;
  }
  $('colour').addEventListener('click', () => {
    chosen = (chosen + 1) % L.COLOURS.length;
    write('localStorage', 'touch.colour', chosen);
    paintColour();
  });
  $('clear').addEventListener('click', async () => {
    if (!OperatorAccess.guard()) return;
    hand.liftAll();
    hand.take();
    trails.clear();
    ink.clearRect(0, 0, canvas.width, canvas.height);
    pad.classList.remove('used');
    await request('/api/touch', message({ clear: true }));
  });

  paintColour();
  size();
  OperatorAccess.init().then(look);
  setInterval(() => { if (!document.hidden) look(); }, 1500);
})();
