// The phone page at /draw: choose a body, colour it with a finger, send it to the wall and make it jump.
// Bodies and composing are in ui/draw_shapes.js, the rules in ui/draw_logic.js. Spanish or English by the phone.
(() => {
  'use strict';
  const S = CreatureShapes, L = DrawLogic, SIZE = S.SIZE;
  const $ = id => document.getElementById(id);
  const lang = L.language(navigator.languages || [navigator.language]);
  const t = L.words(lang);
  const recall = key => { try { return localStorage.getItem(key); } catch (_) { return null; } };
  const keep = (key, value) => { try { if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value); } catch (_) {} };
  const SAVED = 'draw.work', SENT = 'draw.sent', POLL = 2500;

  let phone = recall('draw.phone');
  if (!L.validPhone(phone)) keep('draw.phone', phone = L.phoneId(crypto.getRandomValues(new Uint8Array(16))));

  const paint = S.makeCanvas(), art = S.makeCanvas(), ink = paint.getContext('2d', { willReadFrequently: true });
  let kind = null, faces = [], colour = L.COLOURS[0], tool = 'medium', tray = null;
  let undo = [], strokes = new Map(), dragging = null, dirty = true, painted = false;
  let sent = null;                      // {id, kind, state, on} of the drawing that went to the wall
  let busy = false, waitUntil = 0, boost = -1, screen = 'pick';

  // ---- screens ----
  function show(name) {
    screen = name;
    for (const id of ['pick', 'paint', 'done']) $(id).hidden = id !== name;
  }
  function say(text = '') { $('note').textContent = text; $('note').hidden = !text; }

  // ---- 1. choose ----
  const samples = S.ORDER.map(name => {
    const picture = S.makeCanvas(), layer = S.makeCanvas(), g = layer.getContext('2d');
    if (name === 'blank') {             // a splash of paint: your own shape
      g.strokeStyle = '#ffd32a'; g.lineWidth = 120; g.lineCap = g.lineJoin = 'round';
      g.stroke(new Path2D('M 150 300 C 120 150 280 120 300 230 C 330 130 440 220 360 320 C 300 400 200 400 150 300'));
    }
    S.compose(picture, name, layer, name === 'blank' ? [{ type: 'round', x: 215, y: 260, r: 36 }, { type: 'round', x: 305, y: 250, r: 36 }] : S.defaultFaces(name));
    const view = S.makeCanvas(280, 200);
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.kind = name;
    button.append(view, S.KINDS[name].name[lang]);
    button.addEventListener('click', () => choose(name));
    $('bodies').append(button);
    return { name, picture, view };
  });

  function choose(name, work) {
    kind = name;
    faces = work ? work.faces : S.defaultFaces(name);
    undo = []; strokes.clear(); dragging = null; painted = !!work;
    ink.clearRect(0, 0, SIZE, SIZE);
    labels = null;
    tray = null;
    say();
    $('hint').classList.toggle('gone', painted);
    show('paint');
    refresh();
    dirty = true;
  }

  // ---- 2. paint ----
  const board = $('board'), view = board.getContext('2d');
  const snapshot = () => ({ pixels: ink.getImageData(0, 0, SIZE, SIZE), faces: faces.map(f => ({ ...f })) });
  function remember() {
    undo.push(snapshot());
    if (undo.length > 16) undo.shift();
    painted = true;
    $('hint').classList.add('gone');
    $('undo').disabled = false;
  }
  function changed() { dirty = true; saveSoon(); }
  function goBack() {
    const last = undo.pop();
    if (!last) return;
    ink.putImageData(last.pixels, 0, 0);
    faces = last.faces;
    $('undo').disabled = !undo.length;
    changed();
  }

  let saveTimer = 0;
  function saveSoon() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => keep(SAVED, JSON.stringify({ kind, faces, paint: paint.toDataURL() })), 700);
  }
  async function resume() {
    let work = null;
    try { work = JSON.parse(recall(SAVED)); } catch (_) {}
    if (!work || !S.KINDS[work.kind] || !Array.isArray(work.faces)) return;
    const image = new Image();
    image.src = work.paint;
    try { await image.decode(); } catch (_) { return; }
    if (screen !== 'pick') return;
    choose(work.kind, work);
    ink.drawImage(image, 0, 0);
    dirty = true;
  }

  // Which piece of the body each pixel belongs to (the one on top), so that the bucket fills a fin, not the fish.
  let labels = null;
  function piecesMap() {
    if (labels) return labels;
    const c = S.makeCanvas(), g = c.getContext('2d', { willReadFrequently: true });
    const list = S.pieces(kind);
    list.forEach((p, i) => { g.fillStyle = `rgb(${(i + 1) * 16},0,0)`; g.fill(p); });
    const data = g.getImageData(0, 0, SIZE, SIZE).data;
    labels = new Uint8Array(SIZE * SIZE);
    for (let i = 0; i < labels.length; i++) labels[i] = data[i * 4 + 3] > 100 ? Math.round(data[i * 4] / 16) : 0;
    return labels;
  }
  function bucket(x, y) {
    const rgb = [1, 3, 5].map(i => parseInt(colour.slice(i, i + 2), 16));
    let allow = () => true;
    if (kind !== 'blank') {
      const map = piecesMap(), piece = map[Math.round(y) * SIZE + Math.round(x)];
      if (!piece) return;
      allow = i => map[i] === piece;
    }
    remember();
    const image = ink.getImageData(0, 0, SIZE, SIZE);
    if (!L.floodFill(image.data, SIZE, SIZE, x, y, rgb, allow, kind !== 'blank')) { goBack(); return; }
    ink.putImageData(image, 0, 0);
    changed();
  }

  const at = event => {
    const box = board.getBoundingClientRect();
    return [(event.clientX - box.left) / box.width * SIZE, (event.clientY - box.top) / box.height * SIZE];
  };
  function line(from, to, width, colourOfStroke) {
    ink.strokeStyle = ink.fillStyle = colourOfStroke;
    ink.lineWidth = width; ink.lineCap = ink.lineJoin = 'round';
    ink.beginPath();
    ink.moveTo(from[0], from[1]); ink.lineTo(to[0], to[1]);
    ink.stroke();
  }
  board.addEventListener('pointerdown', event => {
    event.preventDefault();
    try { board.setPointerCapture(event.pointerId); } catch (_) {}
    say();
    const [x, y] = at(event), hit = L.stickerAt(faces, x, y);
    if (hit >= 0 && !dragging && !strokes.size && (tray || tool !== 'fill')) {
      remember();
      dragging = { pointer: event.pointerId, face: faces[hit], dx: faces[hit].x - x, dy: faces[hit].y - y };
      return;
    }
    if (tray) closeTray();
    if (tool === 'fill') { bucket(x, y); return; }
    remember();
    const width = L.BRUSHES.find(b => b[0] === tool)[1];
    strokes.set(event.pointerId, { last: [x, y], width, colour });
    line([x, y], [x + .01, y], width, colour);
    changed();
  });
  board.addEventListener('pointermove', event => {
    if (dragging && dragging.pointer === event.pointerId) {
      const [x, y] = at(event);
      dragging.face.x = x + dragging.dx; dragging.face.y = y + dragging.dy;
      dirty = true;
      return;
    }
    const stroke = strokes.get(event.pointerId);
    if (!stroke) return;
    for (const one of event.getCoalescedEvents?.().length ? event.getCoalescedEvents() : [event]) {
      const next = at(one);
      line(stroke.last, next, stroke.width, stroke.colour);
      stroke.last = next;
    }
    dirty = true;
  });
  const release = event => {
    if (dragging && dragging.pointer === event.pointerId) {
      const f = dragging.face;
      if (f.x < 0 || f.y < 0 || f.x > SIZE || f.y > SIZE) faces = faces.filter(other => other !== f);
      dragging = null;
      changed();
    }
    if (strokes.delete(event.pointerId)) changed();
  };
  board.addEventListener('pointerup', release);
  board.addEventListener('pointercancel', release);
  board.addEventListener('lostpointercapture', release);

  // colours, tools and the sticker tray
  for (const value of L.COLOURS) {
    const button = document.createElement('button');
    button.type = 'button';
    button.style.setProperty('--c', value);
    button.setAttribute('aria-label', value);
    button.dataset.colour = value;
    button.addEventListener('click', () => { colour = value; refresh(); });
    $('colours').append(button);
  }
  const ICONS = {
    fill: '<path d="M5 11 12 4l7 7-7 7a2 2 0 0 1-3 0l-4-4a2 2 0 0 1 0-3zM5 12h13"/><path d="M19.5 16s-2 2.4-2 3.7a2 2 0 0 0 4 0c0-1.300-2-3.700-2-3.700z"/>',
    eyes: '<circle cx="8" cy="12" r="5"/><circle cx="17" cy="12" r="4"/><circle cx="9.5" cy="12.5" r="1.6" fill="currentColor"/><circle cx="18" cy="12.5" r="1.3" fill="currentColor"/>',
    mouth: '<path d="M4 9q8 3 16 0-2 10-8 10T4 9z"/><path d="M9 17q3-3 6 0"/>',
  };
  const tools = [...L.BRUSHES.map(([name, width]) => ({ name, width })), { name: 'fill' }, { name: 'eyes' }, { name: 'mouth' }];
  for (const item of tools) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.tool = item.name;
    button.setAttribute('aria-label', t(item.name));
    if (item.width) button.innerHTML = `<i style="width:${Math.round(8 + item.width / 3.4)}px;height:${Math.round(8 + item.width / 3.4)}px"></i>`;
    else {
      button.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[item.name]}</svg><span></span>`;
      button.lastChild.textContent = t(item.name);
    }
    button.addEventListener('click', () => {
      if (item.name === 'eyes' || item.name === 'mouth') {
        const wanted = item.name === 'eyes' ? 'eye' : 'mouth';
        if (tray === wanted) closeTray(); else openTray(wanted);
      } else {
        tool = item.name;
        tray = null;
        refresh();
      }
    });
    $('tools').append(button);
  }
  function openTray(family) {
    tray = family;
    $('stickers').replaceChildren(...S.STICKERS[family].map(type => {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.sticker = type;
      button.setAttribute('aria-label', t(family === 'eye' ? 'eyes' : 'mouth') + ' ' + (S.STICKERS[family].indexOf(type) + 1));
      const c = S.makeCanvas(112), g = c.getContext('2d');
      S.sticker(g, { type, x: 56, y: family === 'eye' ? 58 : 54, r: family === 'eye' ? 34 : 88 });
      button.append(c);
      button.addEventListener('click', () => {
        remember();
        const shape = S.KINDS[kind];
        const home = family === 'eye' ? shape.eyes.map(([x, y, r]) => ({ x, y, r }))
          : [{ x: shape.mouth[0], y: shape.mouth[1], r: shape.mouth[2] }];
        faces = L.applySticker(faces, type, home);
        changed();
      });
      return button;
    }));
    refresh();
  }
  function closeTray() { tray = null; refresh(); }
  function refresh() {
    for (const b of $('colours').children) b.setAttribute('aria-pressed', String(b.dataset.colour === colour));
    for (const b of $('tools').children) {
      const name = b.dataset.tool;
      b.setAttribute('aria-pressed', String(tray ? name === (tray === 'eye' ? 'eyes' : 'mouth') : name === tool));
    }
    $('colours').hidden = !!tray;
    $('tray').hidden = !tray;
    $('undo').disabled = !undo.length;
  }
  $('undo').addEventListener('click', goBack);
  $('back').addEventListener('click', () => { keep(SAVED, null); show('pick'); });

  // ---- sending ----
  async function request(path, body) {
    const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 12000);
    try {
      const response = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body), signal: abort.signal } : { signal: abort.signal, cache: 'no-store' });
      return { status: response.status, body: await response.json().catch(() => null) };
    } catch (_) {
      return { status: 0, body: null };
    } finally { clearTimeout(timer); }
  }

  let afterCode = null;
  function askCode(then) {
    afterCode = then;
    $('code-note').textContent = '';
    if (!$('access').open) $('access').showModal();
  }
  $('access-form').addEventListener('submit', async event => {
    event.preventDefault();
    const reply = await request('/api/login', { token: $('code').value.trim() });
    if (reply.status !== 200) { $('code-note').textContent = t(reply.status ? 'wrong' : 'offline'); return; }
    $('code').value = '';
    $('access').close();
    if (afterCode) afterCode();
  });

  async function send() {
    if (busy || Date.now() < waitUntil) return;
    S.compose(art, kind, paint, faces);
    if (kind === 'blank' && !painted && !faces.length) { say(t('empty')); return; }
    busy = true;
    say();
    const reply = await request('/api/draw/send', { phone, kind, image: S.shrink(art).toDataURL('image/png') });
    busy = false;
    if (reply.status === 200 && reply.body) {
      sent = { id: reply.body.id, kind, state: reply.body.state, on: reply.body.on };
      keep(SAVED, null);
      keep(SENT, JSON.stringify({ ...sent, picture: art.toDataURL() }));
      waitUntil = Date.now() + 15000;
      flyAway();
      picture.getContext('2d').clearRect(0, 0, SIZE, SIZE);
      picture.getContext('2d').drawImage(art, 0, 0);
    } else if (reply.status === 401) {
      askCode(send);
    } else if (!reply.status) {
      say(t('offline'));
    } else {
      const refused = L.refusal(t, reply.status, reply.body);
      if (refused.seconds) waitUntil = Date.now() + refused.seconds * 1000;
      say(refused.text);
    }
  }
  $('send').addEventListener('click', send);

  // The drawing leaps off the top of the phone.
  function flyAway() {
    const flyer = $('flyer'), box = board.getBoundingClientRect();
    flyer.getContext('2d').clearRect(0, 0, SIZE, SIZE);
    flyer.getContext('2d').drawImage(art, 0, 0);
    Object.assign(flyer.style, { left: box.left + 'px', top: box.top + 'px', width: box.width + 'px', height: box.height + 'px' });
    flyer.className = '';
    flyer.hidden = false;
    board.style.visibility = 'hidden';
    requestAnimationFrame(() => requestAnimationFrame(() => flyer.classList.add('away')));
    setTimeout(() => {
      flyer.hidden = true;
      board.style.visibility = '';
      verdict();
      show('done');
      poll();
    }, 900);
  }

  // ---- 3. on the wall ----
  const picture = S.makeCanvas();
  function verdict() {
    const v = L.verdict(sent.state, sent.on);
    $('done-title').textContent = t(v.title);
    $('done-note').textContent = t(v.note);
    $('jump').hidden = !v.jump;
  }
  let polling = 0;
  async function poll() {
    clearTimeout(polling);
    if (screen !== 'done' || !sent) return;
    if (!document.hidden) {
      const reply = await request(`/api/draw/status?phone=${phone}&id=${encodeURIComponent(sent.id)}`);
      if (screen !== 'done') return;
      if (reply.status === 200 && reply.body) {
        sent.state = reply.body.state || sent.state;
        sent.on = reply.body.on;
        verdict();
      } else if (reply.status === 401) askCode(poll);
    }
    polling = setTimeout(poll, POLL);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
  $('jump').addEventListener('click', async () => {
    boost = performance.now();
    const reply = await request('/api/draw/trick', { phone, id: sent.id });
    if (reply.status === 404) { sent.state = 'gone'; verdict(); }
    if (reply.status === 401) askCode(() => {});
  });
  $('another').addEventListener('click', () => { keep(SENT, null); sent = null; say(); show('pick'); });

  // ---- what moves ----
  const little = $('preview').getContext('2d'), big = $('tank').getContext('2d');
  let composed = 0;
  function tick(now) {
    requestAnimationFrame(tick);
    if (document.hidden) return;
    const time = now / 1000;
    if (screen === 'pick') {
      for (const s of samples) S.animate(s.view.getContext('2d'), s.name, s.picture, s.view.width, s.view.height, time + s.name.length);
    } else if (screen === 'paint') {
      if (dirty && now - composed > 30) {
        composed = now; dirty = false;
        S.compose(art, kind, paint, faces);
        view.clearRect(0, 0, SIZE, SIZE);
        view.drawImage(art, 0, 0);
      }
      S.animate(little, kind, art, 208, 128, time);
      const left = Math.ceil((waitUntil - Date.now()) / 1000);
      const label = busy ? t('sending') : left > 0 ? t('wait', { n: left }) : t('send');
      if ($('send').textContent !== label) $('send').textContent = label;
      $('send').disabled = busy || left > 0;
    } else if (sent) {
      const jump = boost < 0 ? 0 : (now - boost) / 1100;
      if (jump >= 1) boost = -1;
      S.animate(big, sent.kind, picture, 720, 560, time, boost < 0 ? 0 : jump);
    }
  }

  // ---- start ----
  document.documentElement.lang = lang;
  document.title = t('title') + ' · KuboShow';
  for (const node of document.querySelectorAll('[data-word]')) node.textContent = t(node.dataset.word);
  $('back').setAttribute('aria-label', t('back'));
  $('undo').setAttribute('aria-label', t('undo'));
  for (const name of ['gesturestart', 'dblclick', 'contextmenu']) document.addEventListener(name, e => e.preventDefault());
  requestAnimationFrame(tick);

  // A page that was closed or thrown away by the phone comes back where it was.
  let before = null;
  try { before = JSON.parse(recall(SENT)); } catch (_) {}
  if (before && S.KINDS[before.kind] && typeof before.id === 'string') {
    sent = before;
    const image = new Image();
    image.onload = () => picture.getContext('2d').drawImage(image, 0, 0);
    image.src = before.picture;
    verdict();
    show('done');
    poll();
  } else resume();
})();
