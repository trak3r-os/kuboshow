// The phone page at /game. It only says where the thumb is (or that it tapped) and shows what the desk answers;
// the wall is the screen. Nothing about the person is kept: a random number to get the same colour back.
(() => {
  'use strict';
  const L = GameLogic;
  const words = L.WORDS[L.language(navigator.language)];
  const $ = id => document.getElementById(id);
  const STORE = 'game.player';
  const recall = () => { try { return localStorage.getItem(STORE); } catch (_) { return null; } };
  const keep = id => { try { localStorage.setItem(STORE, id); } catch (_) { /* private mode */ } };

  let id = recall(), joined = false, reply = null, value = .5, taps = 0, sent = { value: null, taps: 0 };
  let inflight = false, timer = 0, last = 0, moved = -1e9, fails = 0, buzz = null, pointer = null, axis = '';

  document.documentElement.lang = L.language(navigator.language);
  for (const node of document.querySelectorAll('[data-say]')) node.textContent = words[node.dataset.say];
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };

  function draw() {
    const screen = L.screen(joined, reply);
    for (const name of ['join', 'wait', 'play']) $(name).hidden = name !== screen;
    $('lost').hidden = fails < 3;
    if (screen === 'wait') {
      text($('wait-title'), reply && reply.full ? words.full : words.waiting);
      text($('wait-note'), reply && reply.full ? words.fullNote : words.waitingNote);
    }
    if (screen !== 'play') return;
    document.documentElement.style.setProperty('--you', reply.c);
    text($('game-name'), reply.title);
    text($('colour'), words.you[reply.c] || '');
    text($('side'), reply.side ? words[reply.side] : words.number(reply.n));
    text($('score'), L.score(words, reply));
    if (axis !== reply.axis) {
      axis = reply.axis;
      pointer = null;
      value = .5;
      $('pad').className = axis;
      $('pad').style.setProperty('--at', value);
      $('hit').hidden = axis !== 'tap';
    }
    const locked = reply.axis === 'tap' && reply.locked;
    $('hit').classList.toggle('locked', locked || reply.wait);
    text($('hit'), locked ? words.soon : words.tap);
    text($('hint'), reply.wait ? words.next : reply.phase === 'ready' ? words.look : words.hint[reply.axis]);
    if (buzz !== null && reply.buzz > buzz) feel();
    buzz = reply.buzz;
  }

  function feel() {
    if (navigator.vibrate) navigator.vibrate(35);
    $('play').classList.remove('buzz');
    void $('play').offsetWidth;            // the same animation again
    $('play').classList.add('buzz');
  }

  // ---- talking to the desk: one message at a time ----
  async function post(path, body) {
    const abort = new AbortController(), limit = setTimeout(() => abort.abort(), 3000);
    try {
      const response = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body), signal: abort.signal });
      return { status: response.status, data: await response.json() };
    } catch (_) {
      return { status: 0, data: null };
    } finally { clearTimeout(limit); }
  }

  function take(answer) {
    if (answer.status === 200) {
      fails = 0;
      reply = answer.data;
      if (reply.id) { id = reply.id; keep(id); }
    } else if (answer.status === 409) {
      fails = 0;
      reply = { on: false, full: true };
    } else if (answer.status === 404) {
      reply = null;                        // the desk forgot us: join again
    } else if (answer.status === 401) {
      OperatorAccess.guard();
    } else fails++;
  }

  async function talk() {
    if (inflight || !joined || document.hidden) return;
    inflight = true;
    last = performance.now();
    if (!reply || reply.full || !reply.on) {
      take(await post('/api/game/join', id ? { id } : {}));
    } else {
      const message = { id, p: Math.round(value * 1000) / 1000, t: taps };
      sent = { value, taps };
      take(await post('/api/game/input', message));
    }
    inflight = false;
    draw();
    schedule();
  }

  function schedule() {
    clearTimeout(timer);
    if (!joined || document.hidden || inflight) return;
    const dirty = value !== sent.value || taps !== sent.taps;
    const wait = fails ? Math.min(3000, 300 * fails)
      : L.pause({ on: reply && reply.on, every: reply && reply.every, dirty, sinceMove: performance.now() - moved });
    timer = setTimeout(talk, Math.max(0, last + wait - performance.now()));
  }

  // ---- the thumb ----
  const pad = $('pad');
  function move(event) {
    value = L.at(axis, event.clientX, event.clientY, pad.getBoundingClientRect());
    pad.style.setProperty('--at', value);
    moved = performance.now();
    schedule();
  }
  pad.addEventListener('pointerdown', event => {
    event.preventDefault();
    if (axis === 'tap') {
      if (event.target !== $('hit')) return;
      taps++;
      $('hit').classList.add('down');
      if (navigator.vibrate) navigator.vibrate(8);
      clearTimeout(timer);
      if (!inflight) talk();
      return;
    }
    pointer = event.pointerId;
    try { pad.setPointerCapture(pointer); } catch (_) { /* a pointer that is already gone */ }
    move(event);
  });
  pad.addEventListener('pointermove', event => { if (event.pointerId === pointer) move(event); });
  for (const name of ['pointerup', 'pointercancel', 'lostpointercapture'])
    pad.addEventListener(name, () => { pointer = null; $('hit').classList.remove('down'); });
  // Without a finger: the arrows of a keyboard.
  addEventListener('keydown', event => {
    const step = { ArrowLeft: -.08, ArrowUp: -.08, ArrowRight: .08, ArrowDown: .08 }[event.key];
    if (axis === 'tap' && event.key === ' ') { taps++; schedule(); }
    if (!step || axis === 'tap') return;
    value = Math.max(0, Math.min(1, value + step));
    pad.style.setProperty('--at', value);
    moved = performance.now();
    schedule();
  });
  for (const name of ['gesturestart', 'contextmenu', 'dblclick'])
    addEventListener(name, event => event.preventDefault());

  // ---- coming and going ----
  function join() {
    joined = true;
    $('go').textContent = words.joining;
    talk();
  }
  $('go').addEventListener('click', join);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { clearTimeout(timer); return; }
    reply = null;                          // the phone slept: take the place back
    buzz = null;
    talk();
  });
  addEventListener('pageshow', event => { if (event.persisted) { inflight = false; talk(); } });
  addEventListener('pagehide', () => {
    if (joined && id && navigator.sendBeacon)
      navigator.sendBeacon('/api/game/leave', new Blob([JSON.stringify({ id })], { type: 'application/json' }));
  });

  OperatorAccess.init();
  draw();
})();
