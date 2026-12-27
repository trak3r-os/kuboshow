/* panel_timeline.js — track editor with keyframes (canvas, adaptive ruler, zoom/pan). New animations come from
   the "Animate" dialog (animate_dialog.js); keys can still be edited by hand, with mouse or touch. */
(() => {
  const C = {                                             // canvas colours, from the current style
    get bg() { return App.ink('panel'); }, get grid() { return App.ink('line-soft'); }, get acc() { return App.ink('accent'); },
    get mag() { return App.ink('magenta'); }, get txt() { return App.ink('dim'); }, get strong() { return App.ink('text'); },
  };
  const RH = 28, STEPS = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];
  const DURATIONS = [[30, '30 s'], [60, '1 min'], [180, '3 min']];
  const narrow = window.matchMedia('(max-width: 720px)');
  let H = 96, otherSig = '', otherEl, noneEl;
  let bar, board, rowsEl, emptyEl, clockEl, playBtn, loopBtn, recBtn, gridSel, durIn, durChips, songChip, rulerCv, panIn, keyBar, keyText, editBtn, root;
  let view = { t0: 0, span: 60, fit: true }, sel = null, drag = null, local = null, rows = [], listSig = '', keySig = '', raf = 0, lastSeek = 0;
  let editMode = false, songInfo = null, songReq = '';

  App.addCSS(`
    .tl-wrap{display:flex;flex-direction:column;gap:12px}
    .tl-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
    .tl-bar2{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
    .tl-clock{font:600 var(--t20) var(--mono);margin:0 8px;min-width:150px;text-align:center}
    .tl-bar input[type=number],.tl-bar2 input[type=number]{width:84px;min-height:var(--touch)}
    .tl-zoom{display:flex;gap:6px;align-items:center;margin-left:auto}
    .tl-bar select{min-height:var(--touch)}
    .tl-durs{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
    .tl-board{border:1px solid var(--line);border-radius:var(--r);overflow:hidden;background:var(--panel);user-select:none;-webkit-user-select:none}
    .tl-row{display:flex;border-bottom:1px solid var(--line)}.tl-row:last-child{border-bottom:0}
    .tl-head{width:176px;flex:none;padding:6px 10px;display:flex;flex-direction:column;justify-content:center;gap:4px;border-right:1px solid var(--line);font-size:var(--t12);min-width:0}
    .tl-name{display:flex;flex-direction:column;min-width:0}
    .tl-name b{font-weight:700;font-size:var(--t13);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .tl-name small{color:var(--dim);font-size:var(--t11);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .tl-val{font:var(--t11) var(--mono);color:var(--dim);font-style:normal;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .tl-acts{display:flex;gap:6px}
    .tl-acts .btn{padding:3px 10px}
    .tl-cv{flex:1;min-width:0;display:block;cursor:crosshair;touch-action:pan-y}
    .tl-edit .tl-lane{touch-action:none}
    .tl-other{border:1px solid var(--accent-d);border-radius:var(--r);padding:16px}
    .tl-empty{padding:30px 18px;text-align:center;color:var(--dim);display:flex;flex-direction:column;align-items:center;gap:10px}
    .tl-empty h3{margin:0;color:var(--text);font-size:var(--t17)}
    .tl-empty p{margin:0;max-width:46ch}
    .tl-hint{font-size:var(--t13);color:var(--dim);line-height:1.5}
    .tl-hint-touch,.tl-touchonly{display:none}
    .tl-keybar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:8px 12px;border:1px solid var(--accent);border-radius:var(--r-sm);background:var(--on-bg)}
    .tl-keybar span{font:var(--t13) var(--mono);margin-right:auto}
    .tl-pan{width:100%;min-height:var(--touch);accent-color:var(--accent)}
    @media (pointer:coarse){.tl-hint-touch{display:block}.tl-hint-mouse{display:none}.tl-touchonly{display:inline-flex}}
    @media (max-width:720px){
      .tl-clock{margin:0;min-width:0;flex:1 1 100%;order:-1;font-size:var(--t18)}
      .tl-row{flex-direction:column}
      .tl-rhead{display:none}
      .tl-head{width:auto;flex-direction:row;align-items:center;justify-content:space-between;border-right:0;border-bottom:1px solid var(--line-soft);padding:4px 8px;gap:8px}
      .tl-head .tl-name{flex:1}
      .tl-head .tl-val{order:3}
    }
  `);

  const dur = () => doc().duration;
  const doc = () => local || App.state.show;
  const t2x = (cv, t) => (t - view.t0) / view.span * cv.clientWidth;
  const x2t = (cv, x) => view.t0 + x / cv.clientWidth * view.span;
  const edit = fn => { const d = App.show(); fn(d); return App.configure(d); };
  const fit = (cv, h) => {
    const dpr = window.devicePixelRatio || 1, w = cv.clientWidth;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    if (cv.style.height !== h + 'px') cv.style.height = h + 'px';
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); return g;
  };
  const v2y = (sp, v) => {
    let f = .5;
    if (sp.type === 'number') f = (v - sp.min) / ((sp.max - sp.min) || 1);
    else if (sp.type === 'enum') f = Math.max(0, sp.options.indexOf(v)) / Math.max(1, sp.options.length - 1);
    else if (sp.type === 'bool') f = v ? 1 : 0;
    return H - 9 - App.clamp(f, 0, 1) * (H - 18);
  };
  const y2v = (sp, y, old) => {
    const f = App.clamp((H - 9 - y) / (H - 18), 0, 1);
    if (sp.type === 'number') return +(sp.min + f * (sp.max - sp.min)).toFixed(3);
    if (sp.type === 'enum') return sp.options[Math.round(f * (sp.options.length - 1))];
    if (sp.type === 'bool') return f > .5;
    return old;
  };
  const optLabel = (sp, v) => sp.type === 'bool' ? (v ? 'ON' : 'OFF') : ((sp.option_labels && sp.option_labels[v]) || String(v));
  const fmtV = (sp, v) => sp.type === 'number' ? App.fmtValue(+v, sp.min, sp.max, sp.step) : optLabel(sp, v).slice(0, 14);
  const step = W => STEPS.find(s => s / view.span * W >= 70) || STEPS[STEPS.length - 1];
  const fmtTick = (t, s) => s < 1 ? t.toFixed(2).replace(/0$/, '') + 's' : Math.floor(t / 60) + ':' + String(Math.round(t % 60)).padStart(2, '0');

  function drawRuler(pos) {
    const W = rulerCv.clientWidth, g = fit(rulerCv, RH), s = step(W);
    g.fillStyle = App.ink('field'); g.fillRect(0, 0, W, RH);
    g.font = '11px ui-monospace,monospace'; g.textBaseline = 'top'; g.fillStyle = C.txt; g.strokeStyle = C.grid;
    for (let t = Math.floor(view.t0 / (s / 5)) * (s / 5); t <= view.t0 + view.span; t += s / 5) {
      const x = Math.round(t2x(rulerCv, t)) + .5, major = Math.abs(t / s - Math.round(t / s)) < 1e-6;
      g.beginPath(); g.moveTo(x, major ? 4 : RH - 7); g.lineTo(x, RH); g.stroke();
      if (major) g.fillText(fmtTick(t, s), x + 4, 4);
    }
    playhead(g, rulerCv, pos, RH, true);
  }
  function playhead(g, cv, pos, h, tri) {
    const x = Math.round(t2x(cv, pos)) + .5; if (x < -2 || x > cv.clientWidth + 2) return;
    g.strokeStyle = C.mag; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); g.lineWidth = 1;
    if (tri) { g.fillStyle = C.mag; g.beginPath(); g.moveTo(x - 5, 0); g.lineTo(x + 5, 0); g.lineTo(x, 8); g.fill(); }
  }
  function drawTrack(r, pos, W, s) {
    const { cv, tr, sp } = r, g = fit(cv, H), ks = tr.keys;
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    if (!ks.length) { g.fillStyle = C.txt; g.font = '12px system-ui'; g.fillText('No keys. Use Animate… or add keys by hand.', 10, H / 2); return; }
    g.strokeStyle = C.grid; g.fillStyle = C.grid;
    for (let t = Math.ceil(view.t0 / s) * s; t <= view.t0 + view.span; t += s) g.fillRect(Math.round(t2x(cv, t)), 0, 1, H);
    for (let i = 1; i < 4; i++) g.fillRect(0, Math.round(H * i / 4), W, 1);
    const pts = ks.map(k => [t2x(cv, k.t), v2y(sp, k.value)]);
    if (sp.type === 'number') {
      g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) { if (ks[i - 1].curve === 'hold') g.lineTo(pts[i][0], pts[i - 1][1]); g.lineTo(pts[i][0], pts[i][1]); }
      g.lineTo(Math.max(W, pts[pts.length - 1][0]), pts[pts.length - 1][1]);
      g.strokeStyle = C.acc; g.lineWidth = 2; g.stroke(); g.lineWidth = 1;
      g.lineTo(Math.max(W, pts[pts.length - 1][0]), H); g.lineTo(pts[0][0], H); g.closePath();
      const gr = g.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, App.ink('accent', .28)); gr.addColorStop(1, App.ink('accent', 0)); g.fillStyle = gr; g.fill();
    } else {
      g.font = '11px ui-monospace,monospace'; g.textBaseline = 'middle';
      ks.forEach((k, i) => {
        const x0 = pts[i][0], x1 = i + 1 < ks.length ? pts[i + 1][0] : W + 1;
        g.fillStyle = App.ink(i % 2 ? 'magenta' : 'accent', .22); g.fillRect(x0, 14, Math.max(1, x1 - x0 - 1), H - 28);
        g.save(); g.beginPath(); g.rect(x0, 14, Math.max(1, x1 - x0 - 1), H - 28); g.clip(); g.fillStyle = C.strong; g.fillText(fmtV(sp, k.value), x0 + 14, H / 2); g.restore();
      });
    }
    ks.forEach((k, i) => {
      const on = sel && sel.p === tr.param && sel.i === i, [x, y] = pts[i], y2 = sp.type === 'number' || sp.type === 'bool' || sp.type === 'enum' ? y : H / 2;
      if (x < -8 || x > W + 8) return;
      g.fillStyle = on ? C.mag : C.strong; g.strokeStyle = on ? C.strong : C.acc; g.lineWidth = 2;
      g.beginPath(); if (k.curve === 'hold') g.rect(x - 5, y2 - 5, 10, 10); else g.arc(x, y2, 5, 0, 7); g.fill(); g.stroke(); g.lineWidth = 1;
      if (on) { g.fillStyle = C.strong; g.font = '11px ui-monospace,monospace'; g.textBaseline = 'alphabetic'; g.fillText(fmtV(sp, k.value) + '  @' + k.t.toFixed(2) + 's', Math.min(x + 9, W - 110), y2 < 22 ? y2 + 18 : y2 - 9); }
    });
    playhead(g, cv, pos, H, false);
    const cur = fmtV(sp, App.state.values[tr.param]); if (r.val.textContent !== cur) r.val.textContent = cur;
  }
  function draw() {
    raf = 0; if (!App.state || !rowsEl || !board.offsetParent) return;
    const pos = App.state.position, W = rulerCv.clientWidth, s = step(W);
    clockEl.textContent = App.fmtTime(pos) + ' / ' + App.fmtTime(dur());
    drawRuler(pos); rows.forEach(r => { r.tr = (doc().tracks.find(t => t.param === r.param) || r.tr); drawTrack(r, pos, W, s); });
  }
  const schedule = () => { if (!raf) raf = requestAnimationFrame(draw); };

  /* ---- interaction ---- */
  const seek = (cv, x, final) => {
    const t = App.clamp(x2t(cv, x), 0, dur()), n = performance.now();
    if (final || n - lastSeek > 60) { lastSeek = n; App.transport('seek', { position: t }); }
    App.state.position = t; schedule();
  };
  const hit = (r, x, y, touch) => {
    let best = -1, bd = touch ? 18 : 11;
    r.tr.keys.forEach((k, i) => { const d = Math.hypot(t2x(r.cv, k.t) - x, v2y(r.sp, k.value) - y); if (d < bd) { bd = d; best = i; } });
    return best;
  };
  const delKey = (p, i) => { sel = null; edit(d => { const T = d.tracks.find(t => t.param === p); if (!T) return; if (T.keys.length <= 1) d.tracks = d.tracks.filter(t => t !== T); else T.keys.splice(i, 1); }); };
  const toggleCurve = (p, i) => edit(d => { const k = d.tracks.find(t => t.param === p).keys[i]; k.curve = k.curve === 'hold' ? 'linear' : 'hold'; });
  const flush = App.debounce(() => { if (local) App.configure(local); }, 120);
  /* adds a key to the local copy of the show; returns its index, or the index of a key already at that time */
  function addKeyLocal(r, x, y) {
    const T = local.tracks.find(q => q.param === r.param), t = +App.clamp(x2t(r.cv, x), 0, dur()).toFixed(3);
    const near = T.keys.findIndex(k => Math.abs(k.t - t) < .01);
    if (near >= 0) return near;
    if (T.keys.length >= 256) { App.toast('A track holds at most 256 keys.', 'bad'); return -1; }
    T.keys.push({ t, value: y2v(r.sp, y, App.state.values[r.param]), curve: 'linear' }); T.keys.sort((a, b) => a.t - b.t);
    return T.keys.findIndex(k => k.t === t);
  }
  function bindTrack(r) {
    const cv = r.cv, pos = e => { const b = cv.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    cv.addEventListener('pointerdown', e => {
      if (e.button !== 0) return; const [x, y] = pos(e), touch = e.pointerType === 'touch', i = hit(r, x, y, touch); cv.setPointerCapture(e.pointerId);
      const keysMode = !touch || editMode;      // a touch outside Edit mode only moves the playhead (and lets the page scroll)
      if (keysMode && i >= 0) {
        sel = { p: r.param, i };
        if (e.shiftKey || e.altKey) { drag = null; toggleCurve(r.param, i); }
        else { local = App.show(); drag = { p: r.param, i }; }
      } else if (editMode && !e.shiftKey) {
        local = App.show(); const n = addKeyLocal(r, x, y);
        if (n < 0) { local = null; drag = null; } else { sel = { p: r.param, i: n }; drag = { p: r.param, i: n }; }
      } else { sel = null; drag = { seek: true }; seek(cv, x); }
      schedule();
    });
    cv.addEventListener('pointermove', e => {
      if (!drag) return; const [x, y] = pos(e);
      if (drag.seek) return seek(cv, x);
      const ks = local.tracks.find(t => t.param === drag.p).keys, k = ks[drag.i], lo = drag.i ? ks[drag.i - 1].t + .01 : 0, hi = drag.i + 1 < ks.length ? ks[drag.i + 1].t - .01 : dur();
      k.t = +App.clamp(x2t(cv, x), lo, Math.max(lo, hi)).toFixed(3); k.value = y2v(r.sp, y, k.value); flush(); schedule();
    });
    const up = e => {
      if (!drag) return; const d = drag; drag = null;
      if (d.seek) seek(cv, pos(e)[0], true);
      else if (local) { const l = local; App.configure(l).then(() => { if (local === l) local = null; }); }
    };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('dblclick', e => {
      const [x, y] = pos(e), t = +App.clamp(x2t(cv, x), 0, dur()).toFixed(3);
      if (hit(r, x, y) >= 0 || r.tr.keys.length >= 256 || r.tr.keys.some(k => Math.abs(k.t - t) < .01)) return;
      edit(d => { const T = d.tracks.find(q => q.param === r.param); T.keys.push({ t, value: y2v(r.sp, y, App.state.values[r.param]), curve: 'linear' }); T.keys.sort((a, b) => a.t - b.t); });
    });
    cv.addEventListener('contextmenu', e => { e.preventDefault(); const [x, y] = pos(e), i = hit(r, x, y); if (i >= 0) delKey(r.param, i); });
  }

  const animate = param => { if (App.animate) App.animate.open(param); };
  function buildRows(d) {
    rows = d.tracks.filter(t => App.schema[t.param]).map(tr => {
      const sp = App.schema[tr.param], cv = App.el('canvas', { class: 'tl-cv tl-lane', 'aria-label': (sp.label || tr.param) + ' keys' }), val = App.el('i', { class: 'tl-val' });
      const name = sp.label || tr.param;
      const head = App.el('div', { class: 'tl-head' },
        App.el('div', { class: 'tl-name', title: (sp.group ? sp.group + ' › ' : '') + name }, App.el('b', {}, name), sp.group ? App.el('small', {}, sp.group) : null),
        val,
        App.el('div', { class: 'tl-acts' },
          App.el('button', { class: 'btn sm', type: 'button', title: 'Apply an animation to ' + name, 'aria-label': 'Animate ' + name, onclick: () => animate(tr.param) }, 'Animate…'),
          App.el('button', { class: 'btn sm bad', type: 'button', title: 'Delete the track of ' + name, 'aria-label': 'Delete track ' + name, onclick: () => { sel = null; edit(q => { q.tracks = q.tracks.filter(t => t.param !== tr.param); }); } }, '✕')));
      const r = { param: tr.param, tr, sp, cv, val, el: App.el('div', { class: 'tl-row' }, head, cv) };
      bindTrack(r); return r;
    });
    rowsEl.replaceChildren(...rows.map(r => r.el));
    emptyEl.style.display = rows.length ? 'none' : '';
  }

  /* ---- duration ---- */
  function setDuration(v) {
    v = App.clamp(v, 1, 86400); let dropped = 0;
    const p = edit(d => { d.outputs = ZoneLogic.stretchOutputs(d.outputs, d.duration, v); d.duration = v; d.tracks.forEach(t => { const n = t.keys.length; t.keys = t.keys.filter(k => k.t <= v); dropped += n - t.keys.length; }); d.tracks = d.tracks.filter(t => t.keys.length); });
    p.then(r => { if (r && dropped) App.toast(dropped + ' key' + (dropped > 1 ? 's' : '') + ' after the new end ' + (dropped > 1 ? 'were' : 'was') + ' removed. Undo brings them back.'); });
  }
  /* Timed things that are edited elsewhere: say what there is and go there. */
  function drawOther(show) {
    const others = LiveLogic.timed(show).filter(item => item.what !== 'tracks');
    const sig = JSON.stringify([others, show.tracks.length > 0]);
    if (sig === otherSig) return;
    otherSig = sig;
    otherEl.hidden = !others.length;
    noneEl.textContent = others.length ? 'No controls are animated here' : 'Nothing moves over time yet';
    const panels = [...new Set(others.map(item => item.panel))];
    const title = { arrangement: 'Arrangement', proj: 'Projection', song: 'Song' };
    otherEl.replaceChildren(App.el('h3', {}, (show.tracks.length ? 'This show also runs on ' : 'This show runs on ')
        + others.map(LiveLogic.counted).join(' and ')),
      App.el('div', { class: 'tl-bar' }, panels.map(id => App.el('button', { class: 'btn pri', type: 'button', onclick: () => App.select(id) },
        'Open ' + title[id]))));
  }
  function loadSong(show) {
    const id = show.song && show.song.id != null ? String(show.song.id) : '';
    if (id === songReq) return; songReq = id; songInfo = null;
    if (!id) return;
    fetch('/api/songs/' + encodeURIComponent(id)).then(r => r.ok ? r.json() : null).then(j => { if (songReq === id && j && j.duration > 0) { songInfo = { id, duration: Math.ceil(j.duration), name: j.name }; listSig = ''; } }).catch(() => {});
  }

  App.panel({
    id: 'timeline', title: 'Timeline', icon: '⏱', order: 40,
    init(el) {
      root = el;
      playBtn = App.el('button', { class: 'btn', 'aria-label': 'Play', onclick: () => App.transport(App.state.playing ? 'pause' : 'play') }, '▶');
      loopBtn = App.el('button', { class: 'btn', title: 'Loop', 'aria-label': 'Loop', onclick: () => edit(d => { d.loop = !d.loop; }) }, '🔁');
      clockEl = App.el('div', { class: 'tl-clock' }, '00:00.0 / 00:00.0');
      recBtn = App.el('button', { class: 'btn', title: 'Record knob and slider movements while playing (requires play). When stopped, tracks are created or completed.', onclick: () => {
        if (App.state.recording && App.state.recording.active) App.post('/api/record', { action: 'stop', grid: parseFloat(gridSel.value) || 0 });
        else App.post('/api/record', { action: 'start' });
      } }, '⏺ Record');
      gridSel = App.el('select', { 'aria-label': 'Quantize recording', title: 'Quantize to tempo when stopping (requires the musical clock to be active)' },
        [['0', 'No grid'], ['0.25', '1/16'], ['0.5', '1/8'], ['1', '1/4 (beat)'], ['2', '1/2'], ['4', 'Bar']].map(([v, l]) => App.el('option', { value: v }, l)));
      durIn = App.el('input', { type: 'number', min: 1, max: 86400, step: 'any', 'aria-label': 'Show duration in seconds', onchange: () => setDuration(parseFloat(durIn.value) || 1) });
      durChips = DURATIONS.map(([s, text]) => App.el('button', { class: 'btn sm', type: 'button', 'data-dur': s, title: 'Make the show ' + text + ' long', onclick: () => setDuration(s) }, text));
      songChip = App.el('button', { class: 'btn sm', type: 'button', hidden: true, onclick: () => songInfo && setDuration(songInfo.duration) });
      const zoom = f => { const d = dur(), W = rulerCv.clientWidth, c = view.t0 + view.span / 2; view.span = App.clamp(view.span * f, d / 64, d); view.fit = view.span >= d - 1e-6; view.t0 = App.clamp(c - view.span / 2, 0, d - view.span); schedule(); };
      editBtn = App.el('button', { class: 'btn tl-touchonly', type: 'button', 'aria-pressed': 'false', title: 'Touch editing: tap a lane to add a key, drag a key to move it', onclick: () => {
        editMode = !editMode; editBtn.setAttribute('aria-pressed', String(editMode)); editBtn.classList.toggle('on', editMode); root.classList.toggle('tl-edit', editMode); schedule();
      } }, '✎ Edit keys');
      const addBtn = App.el('button', { class: 'btn pri', type: 'button', onclick: () => animate() }, '+ Animation');
      bar = App.el('div', { class: 'tl-bar card' },
        App.el('button', { class: 'btn', title: 'Stop', 'aria-label': 'Stop', onclick: () => App.transport('stop') }, '⏮'), playBtn, loopBtn, clockEl, recBtn, gridSel, App.el('span', { class: 'sp' }), addBtn);
      const bar2 = App.el('div', { class: 'tl-bar2' },
        App.el('span', { class: 'dim' }, 'Show length (s)'), durIn, App.el('div', { class: 'tl-durs' }, ...durChips, songChip),
        App.el('div', { class: 'tl-zoom' }, editBtn,
          App.el('button', { class: 'btn sm', type: 'button', 'aria-label': 'Zoom out', title: 'Zoom out', onclick: () => zoom(1.5) }, '−'),
          App.el('button', { class: 'btn sm', type: 'button', 'aria-label': 'Zoom in', title: 'Zoom in', onclick: () => zoom(1 / 1.5) }, '+'),
          App.el('button', { class: 'btn sm', type: 'button', title: 'Show the whole show', onclick: () => { view.fit = true; schedule(); } }, 'Fit')));
      rulerCv = App.el('canvas', { class: 'tl-cv', 'aria-label': 'Time ruler' });
      otherEl = App.el('div', { class: 'tl-empty tl-other', hidden: true });
      noneEl = App.el('h3', {}, 'Nothing moves over time yet');
      emptyEl = App.el('div', { class: 'tl-empty' },
        noneEl,
        App.el('p', {}, 'Make any control change by itself: a fade, a pulse, a slow wave or a pattern of steps. Pick a style, see the curve, press Apply.'),
        App.el('button', { class: 'btn pri', type: 'button', onclick: () => animate() }, 'Add an animation…'),
        App.el('p', {}, 'Or press ⏺ Record, play the show and move any control: your movements are captured as animations.'));
      rowsEl = App.el('div', {});
      board = App.el('div', { class: 'tl-board' }, App.el('div', { class: 'tl-row' }, App.el('div', { class: 'tl-head tl-rhead' }, App.el('i', { class: 'tl-val' }, 'time')), rulerCv), rowsEl, emptyEl);
      panIn = App.el('input', { type: 'range', class: 'tl-pan', min: 0, max: 1, step: 'any', value: 0, hidden: true, 'aria-label': 'Scroll the timeline', oninput: () => { view.t0 = parseFloat(panIn.value) || 0; schedule(); } });
      keyText = App.el('span', {});
      keyBar = App.el('div', { class: 'tl-keybar', hidden: true, role: 'group', 'aria-label': 'Selected key' }, keyText,
        App.el('button', { class: 'btn sm', type: 'button', 'data-act': 'curve', onclick: () => sel && toggleCurve(sel.p, sel.i) }, 'Step / smooth'),
        App.el('button', { class: 'btn sm bad', type: 'button', 'data-act': 'del', onclick: () => sel && delKey(sel.p, sel.i) }, 'Delete key'),
        App.el('button', { class: 'btn sm', type: 'button', 'aria-label': 'Deselect key', onclick: () => { sel = null; schedule(); } }, '✕'));
      root.append(App.el('div', { class: 'tl-wrap' }, bar, bar2, otherEl, board, panIn, keyBar,
        App.el('div', { class: 'tl-hint tl-hint-mouse' }, 'Double-click a lane to add a key · drag a key to move it · right-click or Del deletes it · Shift+click switches smooth/step · Ctrl+wheel zooms · click the ruler to move the playhead.'),
        App.el('div', { class: 'tl-hint tl-hint-touch' }, 'Tap a lane to move the playhead. Press ✎ Edit keys, then tap a lane to add a key and drag a key to move it. A selected key can be deleted or switched between smooth and step.')));
      rulerCv.addEventListener('pointerdown', e => { rulerCv.setPointerCapture(e.pointerId); drag = { seek: true }; seek(rulerCv, e.clientX - rulerCv.getBoundingClientRect().left); });
      rulerCv.addEventListener('pointermove', e => { if (drag && drag.seek) seek(rulerCv, e.clientX - rulerCv.getBoundingClientRect().left); });
      rulerCv.addEventListener('pointerup', e => { if (drag && drag.seek) { drag = null; seek(rulerCv, e.clientX - rulerCv.getBoundingClientRect().left, true); } });
      board.addEventListener('wheel', e => {
        const d = dur(), W = rulerCv.clientWidth;
        if (e.ctrlKey) {
          e.preventDefault(); const x = e.clientX - rulerCv.getBoundingClientRect().left, at = view.t0 + x / W * view.span;
          view.span = App.clamp(view.span * (e.deltaY > 0 ? 1.25 : .8), d / 64, d); view.fit = view.span >= d - 1e-6; view.t0 = App.clamp(at - x / W * view.span, 0, d - view.span);
        } else if (view.span < d - 1e-6) { e.preventDefault(); view.t0 = App.clamp(view.t0 + e.deltaY / W * view.span, 0, d - view.span); }
        schedule();
      }, { passive: false });
      document.addEventListener('keydown', e => {
        if ((e.key === 'Delete' || e.key === 'Backspace') && sel && board.offsetParent && !/INPUT|SELECT|TEXTAREA|BUTTON/.test((e.target || {}).tagName)) { e.preventDefault(); delKey(sel.p, sel.i); }
      });
      new ResizeObserver(schedule).observe(board);
      narrow.addEventListener('change', () => { H = narrow.matches ? 72 : 96; schedule(); });
      H = narrow.matches ? 72 : 96;
    },
    render(state) {
      if (!board) return; const d = doc();
      loadSong(state.show);
      if (view.fit || view.span > d.duration) { view.span = d.duration; view.t0 = 0; }
      view.t0 = App.clamp(view.t0, 0, Math.max(0, d.duration - view.span));
      const ls = d.tracks.map(t => t.param).join(',') + '|' + Object.keys(App.schema).length + '|' + (songInfo ? songInfo.duration : '');
      if (ls !== listSig && !drag) {
        listSig = ls; buildRows(d);
        songChip.hidden = !songInfo; if (songInfo) { songChip.textContent = 'Song ' + App.fmtTime(songInfo.duration).replace(/\.\d$/, ''); songChip.title = 'Make the show as long as the song' + (songInfo.name ? ' (' + songInfo.name + ')' : ''); }
      }
      drawOther(state.show);
      durChips.forEach(b => b.classList.toggle('on', Math.abs(+b.dataset.dur - d.duration) < 1e-6));
      songChip.classList.toggle('on', !!songInfo && Math.abs(songInfo.duration - d.duration) < 1e-6);
      const zoomed = view.span < d.duration - 1e-6;
      if (panIn.hidden === zoomed) panIn.hidden = !zoomed;
      if (zoomed) { panIn.max = d.duration - view.span; if (document.activeElement !== panIn) panIn.value = view.t0; }
      playBtn.textContent = state.playing ? '⏸' : '▶'; playBtn.setAttribute('aria-label', state.playing ? 'Pause' : 'Play'); loopBtn.classList.toggle('on', !!d.loop);
      const rec = state.recording && state.recording.active; recBtn.classList.toggle('bad', !!rec); recBtn.textContent = rec ? '⏹ Stop recording' : '⏺ Record';
      if (document.activeElement !== durIn) durIn.value = d.duration;
      const T = sel && d.tracks.find(t => t.param === sel.p), key = T && T.keys[sel.i];
      if (sel && !key && !drag) sel = null;
      const sg = key && sel ? sel.p + sel.i + key.t + key.curve + key.value : '';
      if (sg !== keySig) {
        keySig = sg; keyBar.hidden = !key;
        if (key) { const sp = App.schema[sel.p]; keyText.textContent = (sp.label || sel.p) + ': ' + fmtV(sp, key.value) + ' at ' + key.t.toFixed(2) + ' s (' + (key.curve === 'hold' ? 'step' : 'smooth') + ')'; }
      }
      schedule();
    }
  });
})();
