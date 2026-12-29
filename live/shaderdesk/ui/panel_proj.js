// Projection Panel: multi-projector with region, crop, overlap (edge-blend), color, corners (exact homography),
// keystone and Catmull-Rom deformation mesh (warp). The canvas drawing replicates the math of proyeccion.py.
(() => {
  const COL = ['#2ee6c5', '#ff4fa3', '#ffb347', '#6ea8ff'];
  const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
  const cl = App.clamp;
  const pct = v => Math.round(v * 100) + '%';
  const dec = v => v.toFixed(2);
  const PAD = 18, DEFAULT_ASPECT = 16 / 9, CORNER_MAX = 0.3, WARP_MAX = 0.5, WARP_MIN_N = 3, WARP_MAX_N = 9;

  let sel = 0, local = null, editUntil = 0;
  let cv, ctx, cw = 0, ch = 0, chips, pane, ovInput, btnAdd, btnDel;
  let venueSel, venueLoad;
  let mappingControls;
  let aspect = DEFAULT_ASPECT, projectorAspect = DEFAULT_ASPECT;
  let outs = [], drag = null;
  const render = {};
  const ctl = [];            // controls that synchronize with the selected output
  let nameIn, enChk, tpBtn, cornerIn = [];
  let touchHit = false;                              // the last pointer on the canvas was a finger
  const coarse = () => !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  let mode = 'corners', selH = null, ks = 0;       // edit mode, selected handle (keyboard) and global keystone
  let colsIn, rowsIn, meshBtn, modeBtns = {}, copyBox, copyLbl, meshInfo;
  let calibSel, calibFinish;
  let zonedNote, zonedCorners, zonedMove;        // the output has zones, which corners, keystone and mesh do not move
  let right, zonesEditor, zonesOpen = false, zonesBtn, canvasBtn, projectorTools, leftCard;
  let chartBar, chartLabel, chartSends = Promise.resolve(), layoutHistory;

  const cur = () => outs[Math.min(sel, outs.length - 1)];

  // ---- sending (throttle with final queue) and optimistic editing ----
  let pend = {}, gestures = {}, timer = null, lastSend = 0;       // gestures: the drag each pending edit is part of
  let zoneSends = Promise.resolve();
  let zoneRequests = 0;
  const outputRequests = new Set();
  const flush = () => {
    clearTimeout(timer);
    timer = null; const todo = pend, dragged = gestures; pend = {}; gestures = {}; lastSend = Date.now();
    Object.keys(todo).forEach(index => {
      const command = { action: 'set', index: +index, patch: todo[index], gesture: dragged[index] };
      if ('zones' in command.patch) {
        zoneRequests++;
        zoneSends = zoneSends.then(() => App.output(command)).finally(() => { zoneRequests--; });
      } else {
        const request = App.output(command);
        outputRequests.add(request);
        request.finally(() => outputRequests.delete(request));
      }
    });
  };
  function edit(patch, index = sel, gesture) {
    gestures[index] = gesture;
    if (!local) local = JSON.parse(JSON.stringify(outs));
    Object.assign(local[index], JSON.parse(JSON.stringify(patch)));
    outs = local; editUntil = Date.now() + 600;
    pend[index] = { ...(pend[index] || {}), ...JSON.parse(JSON.stringify(patch)) };
    const wait = Math.max(0, 50 - (Date.now() - lastSend));
    if (!timer) timer = setTimeout(flush, wait);
    draw();
  }
  const sub = (key, k, v) => edit({ [key]: { ...cur()[key], [k]: v } });
  const calib = () => cur().calibrationPattern || 'off';

  // ---- UI helpers ----
  function slider(label, get, set, min, max, step, def, fmt) {
    const rg = App.el('input', { type: 'range', min, max, step, value: def });
    const ro = App.el('span', { class: 'pj-ro mono' });
    const lb = App.el('label', { class: 'pj-lb', title: 'Double click: default value' }, label);
    rg.setAttribute('aria-label', label);
    const apply = v => { ro.textContent = fmt(v); };
    rg.addEventListener('input', () => { const v = +rg.value; apply(v); set(v); });
    lb.addEventListener('dblclick', () => { rg.value = def; apply(def); set(def); });
    const c = { el: App.el('div', { class: 'pj-sl' }, lb, rg, ro),
      sync(o) { if (document.activeElement === rg && Date.now() < editUntil) return; const v = get(o); rg.value = v; apply(+rg.value); } };
    ctl.push(c); return c.el;
  }
  // Collapsible settings section: title + one-line summary when closed, Reset on the right.
  const sections = [], sectionOpen = {};
  function section(id, title, opts, ...kids) {
    const body = App.el('div', { class: 'pj-sb', id: 'pj-sb-' + id }, ...kids);
    const sum = App.el('span', { class: 'pj-ss' });
    const chev = App.el('span', { class: 'pj-chev', 'aria-hidden': 'true' }, '▸');
    const toggle = App.el('button', { type: 'button', class: 'pj-st', 'aria-controls': body.id, 'aria-label': title,
      onclick: () => setOpen(!sectionOpen[id]) }, chev, App.el('span', { class: 'pj-stt' }, title), sum);
    const head = App.el('div', { class: 'pj-sh' }, toggle);
    if (opts.reset) head.append(App.el('button', { type: 'button', class: 'btn sm pj-sr', 'aria-label': 'Reset ' + title.toLowerCase(),
      onclick: () => { if (!App.live.active) opts.reset(); } }, '↺ Reset'));
    const el = App.el('div', { class: 'pj-g pj-sec' + (opts.advanced ? ' advanced' : '') }, head, body);
    function setOpen(open) {
      sectionOpen[id] = open;
      body.hidden = !open;
      toggle.setAttribute('aria-expanded', String(open));
      chev.textContent = open ? '▾' : '▸';
      sum.hidden = open;
    }
    setOpen(sectionOpen[id] ?? !!opts.open);
    sections.push({ sum, summary: opts.summary });
    return el;
  }

  const regionSet = (k, v) => {
    const r = { ...cur().region, [k]: v };
    if (k === 'w') r.w = Math.min(r.w, 1 - r.x); if (k === 'h') r.h = Math.min(r.h, 1 - r.y);
    if (k === 'x') r.x = Math.min(r.x, 1 - r.w); if (k === 'y') r.y = Math.min(r.y, 1 - r.h);
    edit({ region: r }); syncAll();
  };

  function autoBlend() {
    const L = outs.map((o, i) => ({ o: JSON.parse(JSON.stringify(o)), i })).filter(e => e.o.enabled);
    L.forEach(e => { e.o.blend = { l: 0, r: 0, t: 0, b: 0 }; });
    const ov = (a0, a1, b0, b1) => Math.min(a1, b1) - Math.max(a0, b0);
    for (const A of L) for (const B of L) {
      if (A === B) continue;
      const a = A.o.region, b = B.o.region;
      if (ov(a.y, a.y + a.h, b.y, b.y + b.h) > 0.05 && a.x < b.x && a.x + a.w > b.x) {
        const o = Math.min(a.x + a.w, b.x + b.w) - b.x;
        A.o.blend.r = cl(o / a.w, 0, 0.5); B.o.blend.l = cl(o / b.w, 0, 0.5);
      }
      if (ov(a.x, a.x + a.w, b.x, b.x + b.w) > 0.05 && a.y < b.y && a.y + a.h > b.y) {
        const o = Math.min(a.y + a.h, b.y + b.h) - b.y;
        A.o.blend.b = cl(o / a.h, 0, 0.5); B.o.blend.t = cl(o / b.h, 0, 0.5);
      }
    }
    L.forEach(e => edit({ blend: e.o.blend }, e.i)); syncAll();
    App.toast('Overlaps calculated from the regions');
  }
  function spread() {
    const n = outs.length, ov = cl((+ovInput.value || 0) / 100, 0, 0.45);
    const w = 1 / (1 + (n - 1) * (1 - ov));
    outs.forEach((o, i) => edit({ region: { x: Math.min(i * w * (1 - ov), 1 - w), y: 0, w, h: 1 } }, i));
    autoBlend();
  }

  // ---- projection math (replica of proyeccion.py, for drawing only) ----
  const ZERO4 = () => [[0, 0], [0, 0], [0, 0], [0, 0]];
  // Keystone k>0: narrows the top edge; k<0: the bottom. Added to the corners.
  const keyOff = (k, v) => {
    const c = k.map(p => p.slice());
    if (v > 0) { c[0][0] += v / 2; c[1][0] -= v / 2; } else if (v < 0) { c[3][0] -= v / 2; c[2][0] += v / 2; }
    return c;
  };
  const quadN = (k, v) => { const c = keyOff(k, v); return [[c[0][0], c[0][1]], [1 + c[1][0], c[1][1]], [1 + c[2][0], 1 + c[2][1]], [c[3][0], 1 + c[3][1]]]; };
  const convex = q => {
    let sg = 0;
    for (let i = 0; i < 4; i++) {
      const a = q[i], b = q[(i + 1) % 4], c = q[(i + 2) % 4];
      const z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
      if (Math.abs(z) < 1e-9) return false;
      if (!sg) sg = Math.sign(z); else if (Math.sign(z) !== sg) return false;
    }
    return true;
  };
  // Homography unit square -> quadrilateral (Heckbert), TL,TR,BR,BL.
  const sqToQuad = q => {
    const [x0, y0] = q[0], [x1, y1] = q[1], [x2, y2] = q[2], [x3, y3] = q[3];
    const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
    let g = 0, h = 0;
    if (Math.abs(dx3) > 1e-12 || Math.abs(dy3) > 1e-12) {
      const den = dx1 * dy2 - dx2 * dy1; g = (dx3 * dy2 - dx2 * dy3) / den; h = (dx1 * dy3 - dx3 * dy1) / den;
    }
    const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3, d = y1 - y0 + g * y1, e = y3 - y0 + h * y3;
    return (u, v) => { const w = g * u + h * v + 1; return [(a * u + b * v + x0) / w, (d * u + e * v + y0) / w]; };
  };
  const crm = (p0, p1, p2, p3, t) => 0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t);
  const warpOn = wp => !!(wp && wp.points && wp.points.some(d => d[0] !== 0 || d[1] !== 0));
  // Bicubic Catmull-Rom displacement in (u,v) (coordinates 0..1 of the crop).
  function disp(wp, u, v) {
    const { cols, rows, points: P } = wp;
    u = cl(u, 0, 1); v = cl(v, 0, 1);
    const pu = u * (cols - 1), pv = v * (rows - 1);
    const iu = Math.min(Math.floor(pu), cols - 2), jv = Math.min(Math.floor(pv), rows - 2), tu = pu - iu, tv = pv - jv;
    const at = (i, j) => P[cl(j, 0, rows - 1) * cols + cl(i, 0, cols - 1)];
    const fila = (j, ax) => crm(at(iu - 1, j)[ax], at(iu, j)[ax], at(iu + 1, j)[ax], at(iu + 2, j)[ax], tu);
    return [0, 1].map(ax => crm(fila(jv - 1, ax), fila(jv, ax), fila(jv + 1, ax), fila(jv + 2, ax), tv));
  }
  const neutra = (cols, rows) => ({ cols, rows, points: Array.from({ length: cols * rows }, () => [0, 0]) });
  // Resamples a mesh to another grid preserving the shape (matching nodes are preserved).
  function remuestrear(wp, cols, rows) {
    const out = neutra(cols, rows);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const d = disp(wp, i / (cols - 1), j / (rows - 1));
      out.points[j * cols + i] = [cl(d[0], -WARP_MAX, WARP_MAX), cl(d[1], -WARP_MAX, WARP_MAX)];
    }
    return out;
  }

  // ---- canvas ----
  const geom = o => {
    const R = o.region, C = o.crop;
    const rx = PAD + R.x * cw, ry = PAD + R.y * ch, rw = R.w * cw, rh = R.h * ch;
    const x0 = rx + C.l * rw, y0 = ry + C.t * rh, w = rw * (1 - C.l - C.r), h = rh * (1 - C.t - C.b);
    const base = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]];
    const qn = quadN(o.corners, ks), valid = convex(qn), wp = o.warp && o.warp.points ? o.warp : null;
    const px = p => [x0 + p[0] * w, y0 + p[1] * h];
    const hom = valid ? sqToQuad(qn) : (u, v) => [u, v];
    const act = warpOn(wp);
    // Content (a,b) -> screen: homography and then the mesh (s = u + D(u)).
    const f = (a, b) => { const u = hom(a, b); if (!act) return px(u); const d = disp(wp, u[0], u[1]); return px([u[0] + d[0], u[1] + d[1]]); };
    const line = (a0, b0, a1, b1, n = 28) => Array.from({ length: n + 1 }, (_, i) => f(a0 + (a1 - a0) * i / n, b0 + (b1 - b0) * i / n));
    const outline = [...line(0, 0, 1, 0), ...line(1, 0, 1, 1), ...line(1, 1, 0, 1), ...line(0, 1, 0, 0)];
    const q = qn.map(px);                                   // vertices of the homography (handles of the corners)
    const nodes = wp ? wp.points.map((d, n) => px([(n % wp.cols) / (wp.cols - 1) + d[0], Math.floor(n / wp.cols) / (wp.rows - 1) + d[1]])) : [];
    const mesh = wp ? [] : null;                            // mesh grid, Catmull-Rom curves
    if (wp) {
      const N = 24;
      for (let i = 0; i < wp.cols; i++) mesh.push(Array.from({ length: N + 1 }, (_, t) => { const u = i / (wp.cols - 1), v = t / N, d = disp(wp, u, v); return px([u + d[0], v + d[1]]); }));
      for (let j = 0; j < wp.rows; j++) mesh.push(Array.from({ length: N + 1 }, (_, t) => { const v = j / (wp.rows - 1), u = t / N, d = disp(wp, u, v); return px([u + d[0], v + d[1]]); }));
    }
    return { rx, ry, rw, rh, x0, y0, w, h, base, q, qn, valid, outline, line, nodes, mesh, act };
  };
  const path = q => { ctx.beginPath(); q.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); ctx.closePath(); };
  const poly = pts => { ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]); };

  function draw() {
    if (!ctx || !cw) return;
    ctx.clearRect(0, 0, cv.clientWidth, cv.clientHeight);
    ctx.fillStyle = '#0a0f15'; ctx.fillRect(PAD, PAD, cw, ch);
    ctx.strokeStyle = '#1d2733'; ctx.lineWidth = 1; ctx.beginPath();
    for (let i = 1; i < 4; i++) { ctx.moveTo(PAD + cw * i / 4, PAD); ctx.lineTo(PAD + cw * i / 4, PAD + ch); ctx.moveTo(PAD, PAD + ch * i / 4); ctx.lineTo(PAD + cw, PAD + ch * i / 4); }
    ctx.stroke(); ctx.strokeStyle = '#2a384a'; ctx.strokeRect(PAD + .5, PAD + .5, cw - 1, ch - 1);
    const order = outs.map((_, i) => i).sort((a, b) => (a === sel) - (b === sel));
    for (const i of order) {
      const o = outs[i], g = geom(o), c = COL[i % 4], s = i === sel;
      ctx.save();
      ctx.globalAlpha = o.enabled ? 1 : .35;
      ctx.setLineDash(o.enabled ? [] : [5, 4]);
      ctx.fillStyle = rgba(c, s ? .13 : .07); ctx.fillRect(g.rx, g.ry, g.rw, g.rh);
      // clipped zones
      ctx.fillStyle = 'rgba(0,0,0,.55)';
      ctx.fillRect(g.rx, g.ry, g.rw, g.y0 - g.ry); ctx.fillRect(g.rx, g.y0 + g.h, g.rw, g.ry + g.rh - g.y0 - g.h);
      ctx.fillRect(g.rx, g.y0, g.x0 - g.rx, g.h); ctx.fillRect(g.x0 + g.w, g.y0, g.rx + g.rw - g.x0 - g.w, g.h);
      // image (quadrilateral with corners) and overlap gradients
      ctx.save(); path(g.outline); ctx.clip();
      ctx.fillStyle = rgba(c, .22); ctx.fillRect(g.rx - 40, g.ry - 40, g.rw + 80, g.rh + 80);
      const B = o.blend;
      const grad = (x1, y1, x2, y2) => { const gr = ctx.createLinearGradient(x1, y1, x2, y2); gr.addColorStop(0, rgba(c, .75)); gr.addColorStop(1, rgba(c, 0)); return gr; };
      if (B.l > 0) { ctx.fillStyle = grad(g.x0, 0, g.x0 + B.l * g.w, 0); ctx.fillRect(g.x0, g.y0, B.l * g.w, g.h); }
      if (B.r > 0) { ctx.fillStyle = grad(g.x0 + g.w, 0, g.x0 + g.w - B.r * g.w, 0); ctx.fillRect(g.x0 + g.w - B.r * g.w, g.y0, B.r * g.w, g.h); }
      if (B.t > 0) { ctx.fillStyle = grad(0, g.y0, 0, g.y0 + B.t * g.h); ctx.fillRect(g.x0, g.y0, g.w, B.t * g.h); }
      if (B.b > 0) { ctx.fillStyle = grad(0, g.y0 + g.h, 0, g.y0 + g.h - B.b * g.h); ctx.fillRect(g.x0, g.y0 + g.h - B.b * g.h, g.w, B.b * g.h); }
      if (o.testPattern) {
        ctx.strokeStyle = rgba(c, .5); ctx.lineWidth = 1; ctx.beginPath();
        for (let k = 1; k < 8; k++) poly(g.line(k / 8, 0, k / 8, 1));      // the card follows the deformation
        for (let k = 1; k < 5; k++) poly(g.line(0, k / 5, 1, k / 5));
        ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = g.valid ? c : '#ff5470'; ctx.lineWidth = s ? 2.2 : 1.2; path(g.outline); ctx.stroke();
      if (s && g.act) {                                  // with mesh: the homography alone remains as a guide
        ctx.setLineDash([4, 4]); ctx.lineWidth = 1; ctx.strokeStyle = rgba(c, .55); path(g.q); ctx.stroke(); ctx.setLineDash([]);
      }
      if (s && g.mesh && mode === 'mesh') {
        ctx.strokeStyle = rgba(c, .8); ctx.lineWidth = 1; ctx.beginPath(); g.mesh.forEach(poly); ctx.stroke();
      }
      ctx.setLineDash([3, 3]); ctx.lineWidth = 1; ctx.strokeStyle = rgba(c, .5); ctx.strokeRect(g.rx + .5, g.ry + .5, g.rw - 1, g.rh - 1);
      ctx.setLineDash([]);
      ctx.fillStyle = c; ctx.font = '600 11px system-ui,sans-serif'; ctx.textBaseline = 'top';
      ctx.fillText((i + 1) + ' · ' + o.name + (o.testPattern ? ' ▦' : '') + (o.warp ? ' ⌗' : '') + (g.valid ? '' : '  ⚠ crossed corners'), g.rx + 6, g.ry + 5);
      if (s) {
        ctx.strokeStyle = c; ctx.lineWidth = 2;
        const hot = (kind, id) => selH && selH.kind === kind && selH[kind === 'corner' ? 'k' : 'n'] === id;
        if (mode === 'corners') {
          const big = coarse() ? 4 : 0;
          g.q.forEach((p, k) => { ctx.fillStyle = hot('corner', k) ? c : '#fff'; ctx.beginPath(); ctx.arc(p[0], p[1], (hot('corner', k) ? 7 : 6) + big, 0, 7); ctx.fill(); ctx.stroke(); });
          ctx.fillStyle = rgba(c, .9); g.nodes.forEach(p => { ctx.beginPath(); ctx.arc(p[0], p[1], 2, 0, 7); ctx.fill(); });
        } else {
          g.nodes.forEach((p, n) => { ctx.fillStyle = hot('node', n) ? '#fff' : c; ctx.beginPath(); ctx.arc(p[0], p[1], (hot('node', n) ? 6 : 4.5) + (coarse() ? 3 : 0), 0, 7); ctx.fill(); ctx.stroke(); });
        }
        const grip = coarse() ? 14 : 9;
        ctx.fillStyle = c; ctx.fillRect(g.rx + g.rw - grip, g.ry + g.rh - grip, grip, grip);
      }
      ctx.restore();
    }
  }

  function resize() {
    if (!cv) return;
    const w = cv.parentElement.clientWidth; if (!w) return;
    const dpr = window.devicePixelRatio || 1;
    cw = w - PAD * 2; ch = cw / aspect;
    const H = ch + PAD * 2;
    cv.style.height = H + 'px'; cv.width = Math.round(w * dpr); cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); draw();
  }

  // ---- mouse ----
  const pos = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  function hit(px, py) {
    const o = cur(), g = geom(o);
    const reach = touchHit ? 2 : 1;                       // fingers need a bigger target than a mouse
    if (mode === 'corners') { for (let k = 0; k < 4; k++) if (Math.hypot(g.q[k][0] - px, g.q[k][1] - py) < 11 * reach) return { kind: 'corner', k, i: sel }; }
    else { let best = null, bd = 12 * reach; g.nodes.forEach((p, n) => { const d = Math.hypot(p[0] - px, p[1] - py); if (d < bd) { bd = d; best = n; } }); if (best != null) return { kind: 'node', n: best, i: sel }; }
    if (Math.abs(g.rx + g.rw - 4 - px) < 9 * reach && Math.abs(g.ry + g.rh - 4 - py) < 9 * reach) return { kind: 'size', i: sel };
    for (let i = outs.length - 1; i >= 0; i--) {
      if (i === sel) continue;
      const q = geom(outs[i]);
      if (px >= q.rx && px <= q.rx + q.rw && py >= q.ry && py <= q.ry + q.rh) return { kind: 'move', i };
    }
    if (px >= g.rx && px <= g.rx + g.rw && py >= g.ry && py <= g.ry + g.rh) return { kind: 'move', i: sel };
    for (let i = outs.length - 1; i >= 0; i--) {
      const q = geom(outs[i]);
      if (px >= q.rx && px <= q.rx + q.rw && py >= q.ry && py <= q.ry + q.rh) return { kind: 'move', i };
    }
    return null;
  }
  function snap(v, w, others, thr) {
    let best = null;
    for (const c of others) for (const [e, off] of [[v, 0], [v + w, w]]) { const d = c - e; if (Math.abs(d) < thr && (!best || Math.abs(d) < Math.abs(best))) best = d; }
    return best == null ? v : v + best;
  }
  function onDown(e) {
    touchHit = e.pointerType === 'touch';
    const [px, py] = pos(e), h = hit(px, py); if (!h) return;
    if (h.i !== sel) select(h.i);
    drag = { ...h, px, py, o: JSON.parse(JSON.stringify(cur())), gesture: `layout ${Date.now()} ${Math.random()}` };   // one undo step
    if (h.kind === 'corner') selH = { kind: 'corner', k: h.k }; else if (h.kind === 'node') selH = { kind: 'node', n: h.n };
    cv.focus(); cv.setPointerCapture(e.pointerId); e.preventDefault(); draw();
  }
  function onMove(e) {
    const [px, py] = pos(e);
    if (!drag) { const h = hit(px, py); cv.style.cursor = !h ? 'default' : (h.kind === 'corner' || h.kind === 'node') ? 'crosshair' : h.kind === 'size' ? 'nwse-resize' : 'move'; return; }
    const o = drag.o, dx = (px - drag.px) / cw, dy = (py - drag.py) / ch;
    if (drag.kind === 'move') {
      let x = cl(o.region.x + dx, 0, 1 - o.region.w), y = cl(o.region.y + dy, 0, 1 - o.region.h);
      if (!e.altKey) {
        const oth = outs.filter((_, i) => i !== sel);
        x = cl(snap(x, o.region.w, [0, 1, ...oth.flatMap(p => [p.region.x, p.region.x + p.region.w])], 0.012), 0, 1 - o.region.w);
        y = cl(snap(y, o.region.h, [0, 1, ...oth.flatMap(p => [p.region.y, p.region.y + p.region.h])], 0.012), 0, 1 - o.region.h);
      }
      edit({ region: { ...o.region, x, y } }, sel, drag.gesture);
    } else if (drag.kind === 'size') {
      edit({ region: { ...o.region, w: cl(o.region.w + dx, 0.05, 1 - o.region.x), h: cl(o.region.h + dy, 0.05, 1 - o.region.y) } }, sel, drag.gesture);
    } else if (drag.kind === 'node') {
      const g = geom(o), wp = JSON.parse(JSON.stringify(outs[sel].warp)), n = drag.n;
      const gx = (n % wp.cols) / (wp.cols - 1), gy = Math.floor(n / wp.cols) / (wp.rows - 1);
      wp.points[n] = [cl((px - (g.x0 + gx * g.w)) / g.w, -WARP_MAX, WARP_MAX), cl((py - (g.y0 + gy * g.h)) / g.h, -WARP_MAX, WARP_MAX)];
      edit({ warp: wp }, sel, drag.gesture);
    } else {
      const g = geom(o), k = drag.k, off = keyOff(ZERO4(), ks)[k];          // the keystone already shifts the corner
      const c = outs[sel].corners.map(v => v.slice());
      c[k] = [cl((px - g.base[k][0]) / g.w - off[0], -CORNER_MAX, CORNER_MAX), cl((py - g.base[k][1]) / g.h - off[1], -CORNER_MAX, CORNER_MAX)];
      edit({ corners: c }, sel, drag.gesture);
    }
    syncAll();
  }
  const onUp = () => { drag = null; flush(); };
  // Keyboard over the canvas: arrows = 1 px of the projector (Shift: 10 px) for the corner or the selected node.
  function onKey(e) {
    const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], o = cur();
    if (!d || !selH || !o) return;
    const st = e.shiftKey ? 10 : 1, dx = d[0] * st / 640, dy = d[1] * st / 360;
    if (selH.kind === 'corner') {
      const c = o.corners.map(v => v.slice()), k = selH.k;
      c[k] = [cl(c[k][0] + dx, -CORNER_MAX, CORNER_MAX), cl(c[k][1] + dy, -CORNER_MAX, CORNER_MAX)]; edit({ corners: c });
    } else if (o.warp) {
      const wp = JSON.parse(JSON.stringify(o.warp)), n = selH.n;
      wp.points[n] = [cl(wp.points[n][0] + dx, -WARP_MAX, WARP_MAX), cl(wp.points[n][1] + dy, -WARP_MAX, WARP_MAX)]; edit({ warp: wp });
    } else return;
    e.preventDefault(); syncAll();
  }

  // ---- deformation mesh ----
  const gridSize = () => [cl(Math.round(+colsIn.value || 5), WARP_MIN_N, WARP_MAX_N), cl(Math.round(+rowsIn.value || 4), WARP_MIN_N, WARP_MAX_N)];
  function setMode(m) { mode = m; if (m === 'mesh' && selH && selH.kind !== 'node') selH = null; if (m === 'corners' && selH && selH.kind !== 'corner') selH = null; syncAll(); draw(); }
  function meshToggle() {
    const o = cur(); if (!o) return;
    if (o.warp) { edit({ warp: null }); selH = selH && selH.kind === 'node' ? null : selH; if (mode === 'mesh') mode = 'corners'; }
    else { const [c, r] = gridSize(); edit({ warp: neutra(c, r) }); mode = 'mesh'; }
    flush(); syncAll(); draw();
  }
  function meshResize() {
    const o = cur(); if (!o || !o.warp) return;
    const [c, r] = gridSize(); if (c === o.warp.cols && r === o.warp.rows) return;
    edit({ warp: remuestrear(o.warp, c, r) }); selH = null; flush(); syncAll();
  }
  function meshZero() { const o = cur(); if (o && o.warp) { edit({ warp: neutra(o.warp.cols, o.warp.rows) }); flush(); syncAll(); } }
  function meshSmooth() {
    const o = cur(); if (!o || !o.warp) return;
    const wp = JSON.parse(JSON.stringify(o.warp)), { cols, rows } = wp, P = o.warp.points;
    const at = (i, j) => P[cl(j, 0, rows - 1) * cols + cl(i, 0, cols - 1)];
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const a = at(i - 1, j), b = at(i + 1, j), c = at(i, j - 1), d = at(i, j + 1), p = at(i, j);
      wp.points[j * cols + i] = [0, 1].map(ax => cl(0.5 * p[ax] + 0.125 * (a[ax] + b[ax] + c[ax] + d[ax]), -WARP_MAX, WARP_MAX));
    }
    edit({ warp: wp }); flush(); syncAll();
  }
  function copyTo(i) {
    const o = cur(); if (!o || !outs[i]) return;
    edit({ corners: o.corners.map(v => v.slice()), warp: o.warp ? JSON.parse(JSON.stringify(o.warp)) : null }, i);
    flush(); App.toast('Corners and mesh copied to output ' + (i + 1)); draw();
  }

  // ---- selection and sync ----
  function select(i) {
    if (i !== sel) zonesEditor.close();
    sel = i; buildChips(); syncAll(); draw();
  }
  function selectView(open) {
    zonesOpen = open;
    if (!open) zonesEditor.close();
    syncAll();
    if (!open) resize();
  }
  function afterZoneEdits(action) {
    zonesEditor.close();
    flush();
    const pending = zoneRequests ? [zoneSends, ...outputRequests] : [...outputRequests];
    return Promise.all(pending).then(action);
  }
  function projectZoneChart(zone) {
    if (App.live.active) return;
    const index = sel;
    flush();
    const pending = [zoneSends, ...outputRequests];
    chartSends = chartSends.then(async () => {
      await Promise.all(pending);
      if (App.live.active) return;
      const state = await App.output({action: 'calibrate', index, zone});
      if (zone !== null && App.live.active) await App.output({action: 'calibrate', zone: null});
      return state;
    });
    return chartSends;
  }
  function createMappingControls() {
    const el = App.el;
    const name = el('input', { type: 'text', maxLength: 64, placeholder: 'e.g. Main stage', 'aria-label': 'Mapping name' });
    const list = el('select', { 'aria-label': 'Saved mapping' });
    let names = [], busy = false;
    const save = el('button', { class: 'btn sm', type: 'submit' }, 'Save mapping');
    const apply = el('button', { class: 'btn sm', type: 'button', onclick: () => request('apply-mapping', list.value) }, 'Apply mapping');
    const form = el('form', { class: 'pj-row', onsubmit: event => {
      event.preventDefault();
      request('save-mapping', name.value.trim());
    } }, name, save);
    const box = el('details', { class: 'pz-details pj-mappings advanced' }, el('summary', {}, 'Mapping templates'),
      el('p', { class: 'pj-note' }, 'Reuse projector calibration and contours. Existing zones keep their acts. New surfaces start disabled.'),
      form, el('div', { class: 'pj-row' }, list, apply));
    function sync() {
      const update = names.includes(name.value.trim());
      save.textContent = update ? 'Update mapping' : 'Save mapping';
      save.disabled = busy || !name.value.trim();
      apply.disabled = busy || !list.value;
      name.disabled = list.disabled = busy;
    }
    function render(next) {
      if (next.length !== names.length || next.some((item, index) => item !== names[index])) {
        names = next;
        const keep = list.value;
        list.replaceChildren(el('option', { value: '' }, 'Select mapping'),
          ...names.map(item => el('option', { value: item }, item)));
        list.value = names.includes(keep) ? keep : '';
      }
      sync();
    }
    async function request(action, selected) {
      if (!selected || busy || App.live.active) return;
      const focused = document.activeElement;
      const pendingChart = chartSends;
      busy = true;
      pane.inert = true;
      sync();
      try {
        const next = await afterZoneEdits(async edits => {
          await pendingChart;
          if (App.live.active) return;
          if (edits.some(receipt => !receipt)) {
            App.toast('Resolve the pending projection edits, then try the mapping again.', 'bad');
            return;
          }
          return App.post('/api/venue', { action, name: selected });
        });
        if (!next) return;
        render(next.mappingTemplates || []);
        list.value = selected;
        if (action === 'save-mapping') {
          App.toast('Mapping saved');
        } else {
          local = outs = JSON.parse(JSON.stringify(next.show.outputs));
          editUntil = Date.now() + 600;
          select(Math.min(sel, outs.length - 1));
          const {matched, added, kept} = next.mappingResult;
          App.toast(`Mapping applied. ${matched} matched, ${added} added, ${kept} kept.`);
        }
      } finally {
        busy = false;
        pane.inert = false;
        sync();
        if (!App.live.active && document.activeElement === document.body && pane.contains(focused)) {
          focused.focus({preventScroll: true});
        }
      }
    }
    name.addEventListener('input', sync);
    list.addEventListener('change', sync);
    list.append(el('option', { value: '' }, 'Select mapping'));
    sync();
    return {box, render};
  }
  function buildChips() {
    chips.replaceChildren(...outs.map((o, i) => App.el('button', {
      class: 'pj-chip' + (i === sel ? ' on' : '') + (o.enabled ? '' : ' off'),
      style: '--c:' + COL[i % 4], onclick: () => select(i), title: 'Select output ' + (i + 1),
    }, App.el('i'), (i + 1) + ' ' + o.name)));
    btnAdd.disabled = outs.length >= 4; btnDel.disabled = outs.length <= 1;
    copyLbl.hidden = outs.length < 2;
    copyBox.replaceChildren(...outs.map((o, i) => i === sel ? null : App.el('button', { class: 'btn sm', title: 'Copies corners and mesh from this output to the ' + (i + 1), onclick: () => copyTo(i) }, '→ ' + (i + 1))).filter(Boolean));
  }
  function syncAll() {
    const o = cur(); if (!o) return;
    ctl.forEach(c => c.sync(o));
    for (const item of sections) { const text = item.summary(o); if (item.sum.textContent !== text) item.sum.textContent = text; }
    calibSel.value = calib();
    calibFinish.hidden = calib() === 'off';
    if (document.activeElement !== nameIn) nameIn.value = o.name;
    enChk.checked = o.enabled; tpBtn.classList.toggle('on', o.testPattern);
    Object.entries(modeBtns).forEach(([m, b]) => b.classList.toggle('on', mode === m));
    meshBtn.textContent = o.warp ? '✕ Remove mesh' : '＋ Create mesh';
    modeBtns.mesh.disabled = !o.warp;
    if (o.warp) { if (document.activeElement !== colsIn) colsIn.value = o.warp.cols; if (document.activeElement !== rowsIn) rowsIn.value = o.warp.rows; }
    meshInfo.textContent = !o.warp ? 'No mesh: output uses only corners + keystone (zero cost).'
      : (warpOn(o.warp) ? 'Active mesh ' + o.warp.cols + '×' + o.warp.rows + ' (Catmull-Rom). Each node ±50 %.' : 'Neutral mesh: nothing costs until moving a node.');
    cornerIn.forEach(([a, b], k) => {
      if (document.activeElement !== a) a.value = o.corners[k][0].toFixed(3);
      if (document.activeElement !== b) b.value = o.corners[k][1].toFixed(3);
    });
    zonedNote.hidden = zonedCorners.hidden = !o.zones?.length;
    zonedMove.hidden = !ZoneMove.movable(o.zones);
    canvasBtn.classList.toggle('on', !zonesOpen);
    zonesBtn.classList.toggle('on', zonesOpen);
    canvasBtn.setAttribute('aria-pressed', String(!zonesOpen));
    zonesBtn.setAttribute('aria-pressed', String(zonesOpen));
    projectorTools.hidden = zonesOpen;
    layoutHistory.root.hidden = zonesOpen;
    layoutHistory.render(App.state);
    leftCard.classList.toggle('pj-zones-open', zonesOpen);
    pane.classList.toggle('pj-wide', zonesOpen);
    right.hidden = zonesOpen;
    const chart = App.state?.zoneCalibration;
    chartBar.hidden = !chart;
    if (chart) {
      const label = 'Output ' + (chart.output + 1) + ' · ' + chart.name +
        (App.state.values.blackout ? ' · Blackout' : '');
      if (chartLabel.textContent !== label) chartLabel.textContent = label;
    }
    zonesEditor.render(o.zones || [], zonesOpen, projectorAspect, o.testPattern,
      chart?.output === sel ? chart : null, o.enabled, sel);
  }

  App.addCSS(`
    .pj{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(300px,1fr);gap:16px;align-items:start}
    @media(min-width:1001px){.pj>.card:first-child{position:sticky;top:8px}}   /* the canvas doesn't move when editing below */
    .pj>.card.pj-zones-open{position:static}
    @media(max-width:1000px){.pj{grid-template-columns:1fr}}
    .pj.pj-wide{grid-template-columns:minmax(0,1fr)}
    .pj-cv{position:relative;width:100%}.pj-cv canvas{display:block;width:100%;touch-action:none;border-radius:var(--r-sm)}
    .pj-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:10px 0 0}
    .pj-zoned{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 10px;padding:8px 10px;border:1px solid var(--amber);border-radius:var(--r-sm)}
    .pj-zoned p{flex:1 1 200px;margin:0;color:var(--amber);font-size:var(--t13)}
    .pj-chip{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:99px;border:1px solid var(--line);background:var(--panel);color:var(--text);cursor:pointer;font:inherit;font-size:var(--t12)}
    .pj-chip i{width:9px;height:9px;border-radius:50%;background:var(--c)}
    .pj-chip.on{border-color:var(--c);box-shadow:0 0 10px color-mix(in srgb,var(--c) 35%,transparent)}.pj-chip.off{opacity:.5}
    .pj-hint{color:var(--dim);font-size:var(--t11);margin-top:8px}
    .pj-g{padding:10px 0;border-top:1px solid var(--line)}.pj-g:first-child{border-top:0;padding-top:0}
    .pj-sec{padding:4px 0}
    .pj-sh{display:flex;align-items:center;gap:6px}
    .pj-st{flex:1;min-width:0;display:flex;align-items:baseline;gap:8px;min-height:var(--touch,44px);padding:0 4px;border:0;background:none;
      color:var(--text);font:inherit;text-align:left;cursor:pointer}
    .pj-stt{font-size:var(--t11);letter-spacing:1.4px;text-transform:uppercase;color:var(--accent);font-weight:700;white-space:nowrap}
    .pj-ss{color:var(--dim);font-size:var(--t12);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
    .pj-chev{color:var(--dim);width:12px}
    .pj-sb{padding:2px 4px 8px}
    .pj-st:focus-visible{outline:2px solid var(--accent);outline-offset:-2px;border-radius:var(--r-xs)}
    .pj-gt{font-size:var(--t10);letter-spacing:1.6px;text-transform:uppercase;color:var(--accent);margin-bottom:6px;font-weight:700}
    .pj-sl{display:grid;grid-template-columns:62px 1fr 44px;gap:8px;align-items:center;height:26px}
    .pj-lb{color:var(--dim);font-size:var(--t12);cursor:default}.pj-ro{font-size:var(--t11);text-align:right;color:var(--text)}
    .pj-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px}.pj-top input[type=text]{flex:1;min-width:90px}
    .pj-cn{display:grid;grid-template-columns:34px 1fr 1fr;gap:6px;align-items:center;margin-top:4px}.pj-cn input{width:100%;padding:3px 6px;font:var(--t12) var(--mono)}
    .pj-cn span{color:var(--dim);font-size:var(--t11)}
    .pj button:disabled{opacity:.4;cursor:default}
    .pj-cv canvas:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    .pj-seg{display:inline-flex;gap:0}.pj-seg .btn{border-radius:0}.pj-seg .btn:first-child{border-radius:var(--r-xs) 0 0 6px}.pj-seg .btn:last-child{border-radius:0 6px 6px 0}
    .pj-row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:6px}
    .pj-row input[type=number]{width:52px;padding:3px 6px}
    .pj-note{color:var(--dim);font-size:var(--t11);margin-top:6px}
    .pj-views{margin:12px 0}
    .pj-viewbar{display:flex;align-items:center;justify-content:space-between;gap:8px}
    .pj-chart{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;
      padding:8px 10px;margin-bottom:10px;border:1px solid var(--accent);border-radius:var(--r-sm)}
    .pj-chart[hidden]{display:none}
    .pz-root[hidden],.pz-root [hidden]{display:none}
    .pz-toolbar,.pz-list{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
    .pz-frame{margin-top:10px;border:1px solid var(--line);border-radius:var(--r-sm);background:#090d16}
    .pz-canvas{display:block;width:100%;height:auto;border-radius:var(--r-sm);touch-action:pan-y}
    .pz-canvas:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    .pz-transport{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:10px;margin:12px 0}
    .pz-swatch{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
    .pz-inspector{display:grid;gap:12px;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)}
    .pz-fields{display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap}
    .pz-field{display:grid;gap:4px;color:var(--dim);font-size:var(--t12);min-width:0}
    .pz-field input[type=number]{width:76px;padding:4px 6px}
    .pz-field input[type=text]{width:160px;max-width:100%;padding:4px 6px}
    .pz-field input[type=color]{width:48px;height:28px;padding:1px}
    .pz-field input[type=checkbox]{width:22px;height:24px;margin:0}
    .pz-details{border:1px solid var(--line);border-radius:var(--r-sm);padding:8px}
    .pz-details summary{color:var(--text);cursor:pointer}
    .pz-details[open] summary{margin-bottom:8px}
    .pz-details>.btn{margin:8px 0}
    .pz-key{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-end;margin-top:6px}
    .pj-mappings{margin-top:10px}.pj-mappings input,.pj-mappings select{flex:1;min-width:8em;padding:5px 7px}
  `);

  // For other panels (the Create event wizard): open the Zones view of the Projection panel.
  App.projection = {
    openZones() { selectView(true); zonesEditor.showAnimate(false); App.select('proj'); },
    openAnimate() { selectView(true); zonesEditor.showAnimate(true); App.select('proj'); },
  };

  App.panel({
    id: 'proj', title: 'Projection', icon: '📽', order: 20,
    init(root) {
      cv = App.el('canvas', { tabindex: 0, 'aria-label': 'Projection canvas: drag corners or nodes, arrows for fine-tuning' }); ctx = cv.getContext('2d');
      cv.addEventListener('keydown', onKey);
      chips = App.el('div', { class: 'row', style: { flexWrap: 'wrap', gap: '6px' } });
      btnAdd = App.el('button', { class: 'btn sm', onclick: () => App.output({ action: 'add' }).then(j => { if (j) { outs = j.show.outputs; select(outs.length - 1); } }) }, '＋ Output');
      btnDel = App.el('button', { class: 'btn sm bad', onclick: () => {
        const i = sel;
        afterZoneEdits(() => App.output({ action: 'remove', index: i })).then(j => {
          if (j) { local = null; outs = j.show.outputs; select(Math.max(0, i - 1)); }
        });
      } }, '✕ Remove');
      ovInput = App.el('input', { type: 'number', min: 0, max: 45, step: 1, value: 15, style: { width: '58px', padding: '3px 6px' }, title: '% overlap between adjacent projectors' });
      const bar = App.el('div', { class: 'pj-bar' }, chips, App.el('span', { class: 'sp' }), btnAdd, btnDel,
        App.el('button', { class: 'btn sm', onclick: () => afterZoneEdits(() => App.output({ action: 'reset' })).then(j => {
          if (j) { local = null; outs = j.show.outputs; select(0); }
        }) }, '↺ Reset'));
      const bar2 = App.el('div', { class: 'pj-bar' },
        App.el('button', { class: 'btn sm', onclick: spread, title: 'Distributes the outputs in a row with the indicated overlap and calculates the overlaps' }, '⇔ Distribute in row'),
        ovInput, App.el('span', { class: 'dim', style: { fontSize: 'var(--t12)' } }, '% overlap'),
        App.el('button', { class: 'btn sm', onclick: autoBlend, title: 'Calculates blend l/r/t/b from the real overlap of the regions' }, '◐ Auto-overlap'));
      const hint = App.el('div', { class: 'pj-hint' }, 'Drag the circles to fit the picture to the wall. Drag inside to move this projector, the small square to resize it. Arrow keys nudge a selected circle (Shift: 10 px).');
      canvasBtn = App.el('button', { class: 'btn sm', type: 'button', onclick: () => selectView(false) }, 'Projector layout');
      zonesBtn = App.el('button', { class: 'btn sm', type: 'button', onclick: () => selectView(true),
        title: 'Draw zones over real surfaces, give them content and animate them' }, 'Zones');
      zonesEditor = ProjectionZones.create({
        update: (zones, gesture) => { if (!App.live.active) edit({ zones }, sel, gesture); },
        test: () => { if (!App.live.active) { edit({ testPattern: !cur().testPattern }); syncAll(); } },
        calibrate: projectZoneChart,
        playhead: () => App.state?.position || 0,
        // `patch` may be a function of the document, read after the pending zone edits have arrived.
        // Every zone moved by the desk, once what was still being sent has arrived.
        async adjust(body) {
          flush();
          await Promise.all([zoneSends, ...outputRequests]);
          const reply = await App.post('/api/facade', body);
          if (reply) await App.refresh();
          return !!reply;
        },
        timelineSettings: patch => afterZoneEdits(async () => {
          const doc = App.show();
          const next = await App.configure({...doc, ...(typeof patch === 'function' ? patch(doc) : patch)});
          if (next) { local = null; outs = next.show.outputs; syncAll(); }
          return next;
        }),
      });
      zonedNote = App.el('div', { class: 'pj-zoned', role: 'note', hidden: true },
        App.el('p', {}, 'This output has zones: the corners, keystone and mesh here do not move them.'),
        zonedMove = App.el('button', { class: 'btn sm', type: 'button',
          onclick: () => { selectView(true); zonesEditor.openMove(); } }, 'Move all zones'));
      projectorTools = App.el('div', {}, zonedNote, App.el('div', { class: 'pj-cv' }, cv), bar2, hint);
      mappingControls = createMappingControls();
      layoutHistory = App.historyControls();                  // the Zones view has its own, next to its tabs
      chartLabel = App.el('span', {role: 'status'});
      chartBar = App.el('div', {class: 'pj-chart', hidden: true}, chartLabel,
        App.el('button', {type: 'button', class: 'btn sm', onclick: () => projectZoneChart(null)}, 'Finish zone chart'));
      leftCard = App.el('div', { class: 'card' }, bar, mappingControls.box,
        App.el('div', { class: 'pj-views pj-viewbar' }, App.el('div', { class: 'pj-seg' }, canvasBtn, zonesBtn), layoutHistory.root),
        chartBar, projectorTools, zonesEditor.el);

      nameIn = App.el('input', { type: 'text', maxLength: 24, onchange: () => { const v = nameIn.value.trim(); if (v) { edit({ name: v }); flush(); buildChips(); } } });
      enChk = App.el('input', { type: 'checkbox', onchange: () => { edit({ enabled: enChk.checked }); flush(); buildChips(); } });
      tpBtn = App.el('button', { class: 'btn sm', title: 'Project a test grid on this output to align it', 'aria-label': 'Test pattern',
        onclick: () => { edit({ testPattern: !cur().testPattern }); flush(); syncAll(); } }, '▦ Test');
      const top = App.el('div', { class: 'pj-top' }, nameIn, App.el('label', { class: 'row dim', style: { gap: '5px', fontSize: 'var(--t12)' } }, enChk, 'Activate'), tpBtn);

      const rg = (k, l) => slider(l, o => o.region[k], v => regionSet(k, v), 0, 1, 0.005, k === 'w' || k === 'h' ? 1 : 0, pct);
      const bl = (k, l) => slider(l, o => o.blend[k], v => sub('blend', k, v), 0, 0.5, 0.005, 0, pct);
      const cr = (k, l) => slider(l, o => o.crop[k], v => sub('crop', k, v), 0, 0.5, 0.005, 0, pct);
      const names = ['↖', '↗', '↘', '↙'];
      const cn = names.map((n, k) => {
        const mk = ax => App.el('input', { type: 'number', min: -CORNER_MAX, max: CORNER_MAX, step: 0.005, onchange: function () {
          const c = cur().corners.map(v => v.slice()); c[k][ax] = cl(+this.value || 0, -CORNER_MAX, CORNER_MAX); edit({ corners: c }); flush(); syncAll(); } });
        const a = mk(0), b = mk(1); cornerIn.push([a, b]);
        return App.el('div', { class: 'pj-cn' }, App.el('span', {}, n), a, b);
      });
      calibSel = App.el('select', { 'aria-label': 'Calibration card', onchange: () => {
        edit({ calibrationPattern: calibSel.value }); flush(); syncAll(); draw();
      } }, App.el('option', { value: 'off' }, 'No card'), App.el('option', { value: 'black' }, 'Black'), App.el('option', { value: 'gray' }, 'Gray'), App.el('option', { value: 'rgb' }, 'RGB'));
      calibFinish = App.el('button', { class: 'btn sm', onclick: () => { edit({ calibrationPattern: 'off' }); flush(); syncAll(); draw(); } }, 'Finish calibration');
      const calibBtn = App.el('button', { class: 'btn sm', onclick: () => {
        edit({ calibrationPattern: 'black' }); flush(); syncAll(); draw();
      } }, 'Calibrate color');
      const calibGroup = [
        App.el('div', { class: 'pj-row', style: { marginTop: 0 } }, calibBtn, calibSel, calibFinish),
        App.el('div', { class: 'pj-note' }, 'Equalize the black level inside and outside the overlap. Use Grayscale to equalize brightness and mid-tones, and RGB to check each channel.'),
        slider('Black R', o => o.blackLevel.r, v => sub('blackLevel', 'r', v), 0, 0.25, 0.005, 0, pct),
        slider('Black G', o => o.blackLevel.g, v => sub('blackLevel', 'g', v), 0, 0.25, 0.005, 0, pct),
        slider('Black B', o => o.blackLevel.b, v => sub('blackLevel', 'b', v), 0, 0.25, 0.005, 0, pct),
        slider('Gamma R', o => o.gammaRGB.r, v => sub('gammaRGB', 'r', v), 0.5, 2.5, 0.05, 1, dec),
        slider('Gamma G', o => o.gammaRGB.g, v => sub('gammaRGB', 'g', v), 0.5, 2.5, 0.05, 1, dec),
        slider('Gamma B', o => o.gammaRGB.b, v => sub('gammaRGB', 'b', v), 0.5, 2.5, 0.05, 1, dec)];
      const venueName = App.el('input', { type: 'text', maxLength: 24, 'aria-label': 'Venue profile name', placeholder: 'e.g. Town hall' });
      venueSel = App.el('select', { 'aria-label': 'Venue profile loaded' });
      const venueSave = App.el('button', { class: 'btn sm', onclick: () => {
        const name = venueName.value.trim();
        if (!name) return;
        afterZoneEdits(() => App.post('/api/venue', { action: 'save', name })).then(j => { if (j) App.toast('Profile saved'); });
      } }, 'Save');
      venueLoad = App.el('button', { class: 'btn sm', onclick: () => {
        const name = venueSel.value;
        if (!name) return;
        afterZoneEdits(() => App.post('/api/venue', { action: 'load', name })).then(j => {
          if (j) { local = null; outs = j.show.outputs; select(Math.min(sel, outs.length - 1)); App.toast('Profile loaded'); }
        });
      } }, 'Load');
      const venueGroup = [
        App.el('div', { class: 'pj-row', style: { marginTop: 0 } }, venueName, venueSave),
        App.el('div', { class: 'pj-row' }, venueSel, venueLoad)];
      const zero4 = c => c.every(p => p[0] === 0 && p[1] === 0);
      const allZero = o => Object.values(o).every(v => v === 0);
      const sides = (o, names) => ['l', 'r', 't', 'b'].filter(k => o[k]).map(k => names[k] + ' ' + pct(o[k])).join(', ');
      const SIDE = { l: 'Left', r: 'Right', t: 'Top', b: 'Bottom' };
      right = App.el('div', { class: 'card' }, top,
        section('corners', 'Corners and keystone', { open: true,
          summary: o => (zero4(o.corners) && !ks ? 'Default' : 'Adjusted') + (calib() === 'off' ? '' : ' · card showing'),
          reset: () => { edit({ corners: ZERO4() }); ks = 0; App.set({ keystone: 0 }); flush(); syncAll(); } },
          zonedCorners = App.el('p', { class: 'pj-note', hidden: true }, 'Not applied to the zones of this output.'),
          App.el('div', { class: 'pj-row', style: { marginTop: 0, marginBottom: '6px' } },
            App.el('span', { class: 'pj-seg' }, modeBtns.corners = App.el('button', { class: 'btn sm', onclick: () => setMode('corners') }, '◢ Corners'),
              modeBtns.mesh = App.el('button', { class: 'btn sm', onclick: () => setMode('mesh') }, '⌗ Mesh'))),
          slider('Keystone', () => ks, v => { ks = v; editUntil = Date.now() + 600; App.set({ keystone: v }); draw(); }, -0.6, 0.6, 0.01, 0, v => (v > 0 ? '+' : '') + v.toFixed(2)),
          ...cn,
          App.el('div', { class: 'pj-note' }, 'dx, dy as a fraction of the image. The keystone is global (all outputs).')),
        section('region', 'Region on canvas', { summary: o => (o.region.x || o.region.y || o.region.w < 1 || o.region.h < 1)
            ? `${pct(o.region.w)} × ${pct(o.region.h)} at ${pct(o.region.x)}, ${pct(o.region.y)}` : 'Whole canvas',
          reset: () => { edit({ region: { x: 0, y: 0, w: 1, h: 1 } }); syncAll(); } },
          rg('x', 'X'), rg('y', 'Y'), rg('w', 'Width'), rg('h', 'Height')),
        section('crop', 'Crop (black)', { summary: o => allZero(o.crop) ? 'None' : sides(o.crop, SIDE),
          reset: () => { edit({ crop: { l: 0, r: 0, t: 0, b: 0 } }); syncAll(); } },
          cr('l', 'Left'), cr('r', 'Right'), cr('t', 'Top'), cr('b', 'Bottom')),
        section('blend', 'Edge-blend', { summary: o => allZero(o.blend) ? 'None' : sides(o.blend, SIDE),
          reset: () => { edit({ blend: { l: 0, r: 0, t: 0, b: 0 }, blendGamma: 1, blendPower: 1 }); syncAll(); } },
          bl('l', 'Left'), bl('r', 'Right'), bl('t', 'Top'), bl('b', 'Bottom'),
          slider('Curve', o => o.blendGamma, v => edit({ blendGamma: v }), 1, 3, 0.05, 1, dec),
          slider('Power', o => o.blendPower, v => edit({ blendPower: v }), 0.5, 4, 0.05, 1, dec)),
        section('color', 'Color', { summary: o => (o.gamma === 1 && o.brightness === 1) ? 'Default' : `Gamma ${dec(o.gamma)} · Brightness ${pct(o.brightness)}`,
          reset: () => { edit({ gamma: 1, brightness: 1 }); syncAll(); } },
          slider('Gamma', o => o.gamma, v => edit({ gamma: v }), 0.5, 2.5, 0.05, 1, dec),
          slider('Brightness', o => o.brightness, v => edit({ brightness: v }), 0, 1.5, 0.01, 1, pct)),
        section('calibration', 'Color calibration', { advanced: true,
          summary: o => (allZero(o.blackLevel) && Object.values(o.gammaRGB).every(v => v === 1)) ? 'Default' : 'Adjusted',
          reset: () => { edit({ blackLevel: { r: 0, g: 0, b: 0 }, gammaRGB: { r: 1, g: 1, b: 1 }, calibrationPattern: 'off' }); flush(); syncAll(); } },
          ...calibGroup),
        section('mesh', 'Deformation mesh', { advanced: true,
          summary: o => !o.warp ? 'Off' : o.warp.cols + '×' + o.warp.rows + (warpOn(o.warp) ? ' · active' : ' · neutral'),
          reset: () => { const o = cur(); if (o && o.warp) { edit({ warp: null }); if (mode === 'mesh') mode = 'corners'; selH = null; flush(); syncAll(); draw(); } } },
          App.el('div', { class: 'pj-row', style: { marginTop: 0 } },
          colsIn = App.el('input', { type: 'number', min: WARP_MIN_N, max: WARP_MAX_N, step: 1, value: 5, title: 'Horizontal nodes (3..9)', 'aria-label': 'Mesh columns', onchange: meshResize }),
          App.el('span', { class: 'dim' }, '×'),
          rowsIn = App.el('input', { type: 'number', min: WARP_MIN_N, max: WARP_MAX_N, step: 1, value: 4, title: 'Vertical nodes (3..9)', 'aria-label': 'Mesh rows', onchange: meshResize }),
          meshBtn = App.el('button', { class: 'btn sm', onclick: meshToggle }, '＋ Create mesh')),
          App.el('div', { class: 'pj-row' },
            App.el('button', { class: 'btn sm', onclick: meshSmooth, title: 'Average each node with its neighbors' }, '≈ Smooth'),
            App.el('button', { class: 'btn sm', onclick: meshZero, title: 'Leaves all nodes in place (neutral mesh)' }, '↺ Neutral'),
            App.el('span', { class: 'sp' }), copyLbl = App.el('span', { class: 'dim', style: { fontSize: 'var(--t12)' } }, 'Copy to'), copyBox = App.el('span', { class: 'pj-row', style: { margin: 0 } })),
          meshInfo = App.el('div', { class: 'pj-note' })),
        section('venue', 'Venue profiles', { advanced: true, summary: () => (App.state.venues || []).length + ' saved' }, ...venueGroup));

      App.on('history', sending => {
        flush();
        sending.push(zoneSends, ...outputRequests);
        editUntil = 0;                             // undo shows at once, not after the edit's grace time
      });
      pane = App.el('div', { class: 'pj' }, leftCard, right);
      root.append(pane);
      cv.addEventListener('pointerdown', onDown); cv.addEventListener('pointermove', onMove);
      cv.addEventListener('pointerup', onUp); cv.addEventListener('pointercancel', onUp);
      new ResizeObserver(() => requestAnimationFrame(resize)).observe(cv.parentElement);
    },
    render(state) {
      const fresh = state.show.outputs || [];
      if (Date.now() >= editUntil && !drag && !zoneRequests) { local = null; outs = fresh; ks = +((state.values || {}).keystone || 0); }
      else if (!local) outs = fresh;
      if (!outs.length) return;
      if (sel >= outs.length) sel = outs.length - 1;
      const sig = outs.map(o => o.name + (o.enabled ? 1 : 0)).join('|');
      if (sig !== render.sig) { render.sig = sig; buildChips(); }
      const { canvasWidth, canvasHeight, projectionWidth, projectionHeight } = state.performance || {};
      const nextAspect = canvasWidth && canvasHeight ? canvasWidth / canvasHeight : DEFAULT_ASPECT;
      const aspectChanged = nextAspect !== aspect;
      aspect = nextAspect;
      projectorAspect = projectionWidth && projectionHeight ? projectionWidth / projectionHeight : aspect;
      if (!drag) syncAll();
      mappingControls.render(state.mappingTemplates || []);
      const venues = state.venues || [];
      const vsig = venues.join('|');
      if (vsig !== render.vsig) {
        render.vsig = vsig;
        const keep = venueSel.value;
        venueSel.replaceChildren(App.el('option', { value: '' }, '—'));
        for (const v of venues) venueSel.append(App.el('option', { value: v }, v));
        if (keep && venues.includes(keep)) venueSel.value = keep;
      }
      venueSel.onchange = () => { venueLoad.disabled = !venueSel.value; };
      venueLoad.disabled = !venueSel.value;
      if (!zonesOpen) {
        if (!cw || aspectChanged) resize(); else draw();
      }
    },
  });
})();
