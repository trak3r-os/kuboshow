/* panel_timeline.js — editor de pistas con keyframes (canvas, regla adaptativa, zoom/desplazamiento) */
(() => {
  const C = { bg: '#0f141c', grid: '#1e2733', acc: '#2ee6c5', mag: '#ff3d9a', warn: '#ffb454', txt: '#8b98a9' };
  const H = 64, RH = 28, STEPS = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];
  let bar, board, rowsEl, emptyEl, clockEl, playBtn, loopBtn, recBtn, gridSel, durIn, addSel, addBtn, rulerCv, headSp;
  let view = { t0: 0, span: 60, fit: true }, sel = null, drag = null, local = null, rows = [], listSig = '', selSig = '', raf = 0, lastSeek = 0;

  App.addCSS(`
    .tl-wrap{display:flex;flex-direction:column;gap:12px}
    .tl-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
    .tl-clock{font:600 20px var(--mono);margin:0 8px;min-width:180px;text-align:center}
    .tl-bar input[type=number]{width:70px}
    .tl-board{border:1px solid var(--line);border-radius:var(--r);overflow:hidden;background:var(--panel);user-select:none}
    .tl-row{display:flex;border-bottom:1px solid var(--line)}.tl-row:last-child{border-bottom:0}
    .tl-head{width:150px;flex:none;padding:6px 10px;display:flex;flex-direction:column;justify-content:center;gap:3px;border-right:1px solid var(--line);font-size:12px}
    .tl-head b{display:flex;justify-content:space-between;align-items:center;gap:6px;font-weight:600}
    .tl-head i{font:11px var(--mono);color:var(--dim);font-style:normal;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .tl-cv{flex:1;min-width:0;display:block;cursor:crosshair}
    .tl-empty{padding:34px;text-align:center;color:var(--dim)}
    .tl-hint{font-size:12px;color:var(--dim)}
  `);

  const dur = () => doc().duration;
  const doc = () => local || App.state.show;
  const t2x = (cv, t) => (t - view.t0) / view.span * cv.clientWidth;
  const x2t = (cv, x) => view.t0 + x / cv.clientWidth * view.span;
  const edit = fn => { const d = App.show(); fn(d); return App.configure(d); };
  const fit = (cv, h) => {
    const dpr = window.devicePixelRatio || 1, w = cv.clientWidth;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.height = h + 'px'; }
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
  const fmtV = (sp, v) => sp.type === 'number' ? App.fmtValue(+v, sp.min, sp.max, sp.step) : sp.type === 'bool' ? (v ? 'ON' : 'OFF') : String(v).slice(0, 14);
  const step = W => STEPS.find(s => s / view.span * W >= 70) || STEPS[STEPS.length - 1];
  const fmtTick = (t, s) => s < 1 ? t.toFixed(2).replace(/0$/, '') + 's' : Math.floor(t / 60) + ':' + String(Math.round(t % 60)).padStart(2, '0');

  function drawRuler(pos) {
    const W = rulerCv.clientWidth, g = fit(rulerCv, RH), s = step(W);
    g.fillStyle = '#0b1017'; g.fillRect(0, 0, W, RH);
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
      const gr = g.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, 'rgba(46,230,197,.28)'); gr.addColorStop(1, 'rgba(46,230,197,0)'); g.fillStyle = gr; g.fill();
    } else {
      g.font = '11px ui-monospace,monospace'; g.textBaseline = 'middle';
      ks.forEach((k, i) => {
        const x0 = pts[i][0], x1 = i + 1 < ks.length ? pts[i + 1][0] : W + 1;
        g.fillStyle = i % 2 ? 'rgba(255,61,154,.22)' : 'rgba(46,230,197,.22)'; g.fillRect(x0, 14, Math.max(1, x1 - x0 - 1), H - 28);
        g.save(); g.beginPath(); g.rect(x0, 14, Math.max(1, x1 - x0 - 1), H - 28); g.clip(); g.fillStyle = '#e8eef5'; g.fillText(fmtV(sp, k.value), x0 + 14, H / 2); g.restore();
      });
    }
    ks.forEach((k, i) => {
      const on = sel && sel.p === tr.param && sel.i === i, [x, y] = pts[i], y2 = sp.type === 'number' || sp.type === 'bool' || sp.type === 'enum' ? y : H / 2;
      g.fillStyle = on ? C.mag : '#fff'; g.strokeStyle = on ? '#fff' : C.acc; g.lineWidth = 2;
      g.beginPath(); if (k.curve === 'hold') g.rect(x - 5, y2 - 5, 10, 10); else g.arc(x, y2, 5, 0, 7); g.fill(); g.stroke(); g.lineWidth = 1;
      if (on) { g.fillStyle = '#e8eef5'; g.font = '11px ui-monospace,monospace'; g.textBaseline = 'alphabetic'; g.fillText(fmtV(sp, k.value) + '  @' + k.t.toFixed(2) + 's', Math.min(x + 9, W - 110), y2 < 22 ? y2 + 18 : y2 - 9); }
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

  /* ---- interacción ---- */
  const seek = (cv, x, final) => {
    const t = App.clamp(x2t(cv, x), 0, dur()), n = performance.now();
    if (final || n - lastSeek > 60) { lastSeek = n; App.transport('seek', { position: t }); }
    App.state.position = t; schedule();
  };
  const hit = (r, x, y) => {
    let best = -1, bd = 11;
    r.tr.keys.forEach((k, i) => { const d = Math.hypot(t2x(r.cv, k.t) - x, v2y(r.sp, k.value) - y); if (d < bd) { bd = d; best = i; } });
    return best;
  };
  const delKey = (p, i) => { sel = null; edit(d => { const T = d.tracks.find(t => t.param === p); if (!T) return; if (T.keys.length <= 1) d.tracks = d.tracks.filter(t => t !== T); else T.keys.splice(i, 1); }); };
  const flush = App.debounce(() => { if (local) App.configure(local); }, 120);
  function bindTrack(r) {
    const cv = r.cv, pos = e => { const b = cv.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    cv.addEventListener('pointerdown', e => {
      if (e.button !== 0) return; const [x, y] = pos(e), i = hit(r, x, y); cv.setPointerCapture(e.pointerId);
      if (i >= 0) {
        sel = { p: r.param, i };
        if (e.shiftKey || e.altKey) { drag = null; edit(d => { const k = d.tracks.find(t => t.param === r.param).keys[i]; k.curve = k.curve === 'hold' ? 'linear' : 'hold'; }); }
        else { local = App.show(); drag = { p: r.param, i }; }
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
  function buildRows(d) {
    rows = d.tracks.filter(t => App.schema[t.param]).map(tr => {
      const sp = App.schema[tr.param], cv = App.el('canvas', { class: 'tl-cv' }), val = App.el('i', {});
      const x = App.el('button', { class: 'btn sm bad', title: 'Eliminar pista', onclick: () => { sel = null; edit(q => { q.tracks = q.tracks.filter(t => t.param !== tr.param); }); } }, '✕');
      const r = { param: tr.param, tr, sp, cv, val, el: App.el('div', { class: 'tl-row' }, App.el('div', { class: 'tl-head' }, App.el('b', {}, App.el('span', {}, sp.label || tr.param), x), val), cv) };
      bindTrack(r); return r;
    });
    rowsEl.replaceChildren(...rows.map(r => r.el));
    emptyEl.style.display = rows.length ? 'none' : '';
    const free = Object.keys(App.schema).filter(k => k !== 'blackout' && !d.tracks.some(t => t.param === k));
    addSel.replaceChildren(...free.map(k => App.el('option', { value: k }, App.schema[k].label || k)));
    addBtn.disabled = !free.length;
  }

  App.panel({
    id: 'timeline', title: 'Timeline', icon: '⏱', order: 40,
    init(root) {
      playBtn = App.el('button', { class: 'btn', onclick: () => App.transport(App.state.playing ? 'pause' : 'play') }, '▶');
      loopBtn = App.el('button', { class: 'btn', title: 'Bucle', onclick: () => edit(d => { d.loop = !d.loop; }) }, '🔁');
      clockEl = App.el('div', { class: 'tl-clock' }, '00:00.0 / 00:00.0');
      recBtn = App.el('button', { class: 'btn', title: 'Grabar los movimientos de mandos y deslizadores mientras suena (necesita play). Al parar se crean o completan las pistas.', onclick: () => {
        if (App.state.recording && App.state.recording.active) App.post('/api/record', { action: 'stop', grid: parseFloat(gridSel.value) || 0 });
        else App.post('/api/record', { action: 'start' });
      } }, '⏺ Grabar');
      gridSel = App.el('select', { title: 'Cuantizar al tempo al parar (necesita el reloj musical activo)' },
        [['0', 'Sin rejilla'], ['0.25', '1/16'], ['0.5', '1/8'], ['1', '1/4 (pulso)'], ['2', '1/2'], ['4', 'Compás']].map(([v, l]) => App.el('option', { value: v }, l)));
      durIn = App.el('input', { type: 'number', min: 1, max: 86400, step: 1, onchange: () => { const v = App.clamp(parseFloat(durIn.value) || 1, 1, 86400); edit(d => { d.duration = v; d.tracks.forEach(t => { t.keys = t.keys.filter(k => k.t <= v); }); d.tracks = d.tracks.filter(t => t.keys.length); }); } });
      addSel = App.el('select', {});
      addBtn = App.el('button', { class: 'btn pri', onclick: () => { const p = addSel.value; if (!p) return; edit(d => d.tracks.push({ param: p, keys: [{ t: 0, value: App.state.values[p], curve: 'linear' }] })); } }, '+ Pista');
      bar = App.el('div', { class: 'tl-bar card' }, App.el('button', { class: 'btn', title: 'Parar', onclick: () => App.transport('stop') }, '⏮'), playBtn, loopBtn, recBtn, gridSel, clockEl,
        App.el('span', { class: 'dim' }, 'Duración (s)'), durIn, App.el('span', { class: 'sp' }), addSel, addBtn);
      rulerCv = App.el('canvas', { class: 'tl-cv' });
      emptyEl = App.el('div', { class: 'tl-empty' }, 'Sin pistas — elige un parámetro y pulsa «+ Pista» para animarlo en el tiempo.');
      rowsEl = App.el('div', {});
      board = App.el('div', { class: 'tl-board' }, App.el('div', { class: 'tl-row' }, App.el('div', { class: 'tl-head' }, App.el('i', {}, 'tiempo')), rulerCv), rowsEl, emptyEl);
      root.append(App.el('div', { class: 'tl-wrap' }, bar, board, App.el('div', { class: 'tl-hint' }, 'Doble clic: nueva key · Arrastrar: mover · Clic derecho / Supr: borrar · Mayús/Alt+clic: lineal ↔ escalón · Ctrl+rueda: zoom · rueda: desplazar · clic en la regla: mover cabezal')));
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
        if ((e.key === 'Delete' || e.key === 'Backspace') && sel && board.offsetParent && !/INPUT|SELECT|TEXTAREA/.test((e.target || {}).tagName)) { e.preventDefault(); delKey(sel.p, sel.i); }
      });
      new ResizeObserver(schedule).observe(board);
    },
    render(state) {
      if (!board) return; const d = doc();
      if (view.fit || view.span > d.duration) { view.span = d.duration; view.t0 = 0; }
      view.t0 = App.clamp(view.t0, 0, Math.max(0, d.duration - view.span));
      const ls = d.tracks.map(t => t.param).join(',') + '|' + Object.keys(App.schema).length;
      if (ls !== listSig && !drag) { listSig = ls; buildRows(d); }
      playBtn.textContent = state.playing ? '⏸' : '▶'; loopBtn.classList.toggle('on', !!d.loop);
      const rec = state.recording && state.recording.active; recBtn.classList.toggle('bad', !!rec); recBtn.textContent = rec ? '⏹ Parar grabación' : '⏺ Grabar';
      if (document.activeElement !== durIn) durIn.value = d.duration;
      schedule();
    }
  });
})();
