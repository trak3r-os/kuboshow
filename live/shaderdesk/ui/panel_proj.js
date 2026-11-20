// Panel Proyección: multi-proyector con región, recorte, solape (edge-blend), color y esquinas.
(() => {
  const COL = ['#2ee6c5', '#ff4fa3', '#ffb347', '#6ea8ff'];
  const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
  const cl = App.clamp;
  const pct = v => Math.round(v * 100) + '%';
  const dec = v => v.toFixed(2);
  const PAD = 18, ASPECT = 16 / 9, CORNER_MAX = 0.3;

  let sel = 0, local = null, editUntil = 0;
  let cv, ctx, cw = 0, ch = 0, chips, pane, ovInput, btnAdd, btnDel;
  let outs = [], drag = null;
  const render = {};
  const ctl = [];            // controles que se sincronizan con la salida seleccionada
  let nameIn, enChk, tpBtn, cornerIn = [];

  const cur = () => outs[Math.min(sel, outs.length - 1)];

  // ---- envío (throttle con cola final) y edición optimista ----
  let pend = null, timer = null, lastSend = 0;
  const flush = () => {
    timer = null; if (!pend) return;
    const { index, patch } = pend; pend = null; lastSend = Date.now();
    App.output({ action: 'set', index, patch });
  };
  function edit(patch, index = sel) {
    if (!local) local = JSON.parse(JSON.stringify(outs));
    Object.assign(local[index], JSON.parse(JSON.stringify(patch)));
    outs = local; editUntil = Date.now() + 600;
    pend = { index, patch: { ...(pend && pend.index === index ? pend.patch : {}), ...JSON.parse(JSON.stringify(patch)) } };
    const wait = Math.max(0, 50 - (Date.now() - lastSend));
    if (!timer) timer = setTimeout(flush, wait);
    draw();
  }
  const sub = (key, k, v) => edit({ [key]: { ...cur()[key], [k]: v } });

  // ---- UI helpers ----
  function slider(label, get, set, min, max, step, def, fmt) {
    const rg = App.el('input', { type: 'range', min, max, step, value: def });
    const ro = App.el('span', { class: 'pj-ro mono' });
    const lb = App.el('label', { class: 'pj-lb', title: 'Doble clic: valor por defecto' }, label);
    const apply = v => { ro.textContent = fmt(v); };
    rg.addEventListener('input', () => { const v = +rg.value; apply(v); set(v); });
    lb.addEventListener('dblclick', () => { rg.value = def; apply(def); set(def); });
    const c = { el: App.el('div', { class: 'pj-sl' }, lb, rg, ro),
      sync(o) { if (document.activeElement === rg && Date.now() < editUntil) return; const v = get(o); rg.value = v; apply(+rg.value); } };
    ctl.push(c); return c.el;
  }
  const group = (title, ...kids) => App.el('div', { class: 'pj-g' }, App.el('div', { class: 'pj-gt' }, title), ...kids);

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
    App.toast('Solapes calculados a partir de las regiones');
  }
  function spread() {
    const n = outs.length, ov = cl((+ovInput.value || 0) / 100, 0, 0.45);
    const w = 1 / (1 + (n - 1) * (1 - ov));
    outs.forEach((o, i) => edit({ region: { x: Math.min(i * w * (1 - ov), 1 - w), y: 0, w, h: 1 } }, i));
    autoBlend();
  }

  // ---- canvas ----
  const geom = o => {
    const R = o.region, C = o.crop;
    const rx = PAD + R.x * cw, ry = PAD + R.y * ch, rw = R.w * cw, rh = R.h * ch;
    const x0 = rx + C.l * rw, y0 = ry + C.t * rh, w = rw * (1 - C.l - C.r), h = rh * (1 - C.t - C.b);
    const k = o.corners, base = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]];
    const q = base.map((p, i) => [p[0] + k[i][0] * w, p[1] + k[i][1] * h]);
    return { rx, ry, rw, rh, x0, y0, w, h, base, q };
  };
  const path = q => { ctx.beginPath(); q.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); ctx.closePath(); };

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
      // zonas recortadas
      ctx.fillStyle = 'rgba(0,0,0,.55)';
      ctx.fillRect(g.rx, g.ry, g.rw, g.y0 - g.ry); ctx.fillRect(g.rx, g.y0 + g.h, g.rw, g.ry + g.rh - g.y0 - g.h);
      ctx.fillRect(g.rx, g.y0, g.x0 - g.rx, g.h); ctx.fillRect(g.x0 + g.w, g.y0, g.rx + g.rw - g.x0 - g.w, g.h);
      // imagen (cuadrilátero con esquinas) y gradientes de solape
      ctx.save(); path(g.q); ctx.clip();
      ctx.fillStyle = rgba(c, .22); ctx.fillRect(g.rx - 40, g.ry - 40, g.rw + 80, g.rh + 80);
      const B = o.blend;
      const grad = (x1, y1, x2, y2) => { const gr = ctx.createLinearGradient(x1, y1, x2, y2); gr.addColorStop(0, rgba(c, .75)); gr.addColorStop(1, rgba(c, 0)); return gr; };
      if (B.l > 0) { ctx.fillStyle = grad(g.x0, 0, g.x0 + B.l * g.w, 0); ctx.fillRect(g.x0, g.y0, B.l * g.w, g.h); }
      if (B.r > 0) { ctx.fillStyle = grad(g.x0 + g.w, 0, g.x0 + g.w - B.r * g.w, 0); ctx.fillRect(g.x0 + g.w - B.r * g.w, g.y0, B.r * g.w, g.h); }
      if (B.t > 0) { ctx.fillStyle = grad(0, g.y0, 0, g.y0 + B.t * g.h); ctx.fillRect(g.x0, g.y0, g.w, B.t * g.h); }
      if (B.b > 0) { ctx.fillStyle = grad(0, g.y0 + g.h, 0, g.y0 + g.h - B.b * g.h); ctx.fillRect(g.x0, g.y0 + g.h - B.b * g.h, g.w, B.b * g.h); }
      if (o.testPattern) {
        ctx.strokeStyle = rgba(c, .5); ctx.lineWidth = 1; ctx.beginPath();
        for (let k = 1; k < 8; k++) { ctx.moveTo(g.x0 + g.w * k / 8, g.y0); ctx.lineTo(g.x0 + g.w * k / 8, g.y0 + g.h); }
        for (let k = 1; k < 5; k++) { ctx.moveTo(g.x0, g.y0 + g.h * k / 5); ctx.lineTo(g.x0 + g.w, g.y0 + g.h * k / 5); }
        ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = c; ctx.lineWidth = s ? 2.2 : 1.2; path(g.q); ctx.stroke();
      ctx.setLineDash([3, 3]); ctx.lineWidth = 1; ctx.strokeStyle = rgba(c, .5); ctx.strokeRect(g.rx + .5, g.ry + .5, g.rw - 1, g.rh - 1);
      ctx.setLineDash([]);
      ctx.fillStyle = c; ctx.font = '600 11px system-ui,sans-serif'; ctx.textBaseline = 'top';
      ctx.fillText((i + 1) + ' · ' + o.name + (o.testPattern ? ' ▦' : ''), g.rx + 6, g.ry + 5);
      if (s) {
        ctx.fillStyle = '#fff'; ctx.strokeStyle = c; ctx.lineWidth = 2;
        g.q.forEach(p => { ctx.beginPath(); ctx.arc(p[0], p[1], 6, 0, 7); ctx.fill(); ctx.stroke(); });
        ctx.fillStyle = c; ctx.fillRect(g.rx + g.rw - 9, g.ry + g.rh - 9, 9, 9);
      }
      ctx.restore();
    }
  }

  function resize() {
    if (!cv) return;
    const w = cv.parentElement.clientWidth; if (!w) return;
    const dpr = window.devicePixelRatio || 1;
    cw = w - PAD * 2; ch = cw / ASPECT;
    const H = ch + PAD * 2;
    cv.style.height = H + 'px'; cv.width = Math.round(w * dpr); cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); draw();
  }

  // ---- ratón ----
  const pos = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  function hit(px, py) {
    const o = cur(), g = geom(o);
    for (let k = 0; k < 4; k++) if (Math.hypot(g.q[k][0] - px, g.q[k][1] - py) < 11) return { kind: 'corner', k, i: sel };
    if (Math.abs(g.rx + g.rw - 4 - px) < 9 && Math.abs(g.ry + g.rh - 4 - py) < 9) return { kind: 'size', i: sel };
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
    const [px, py] = pos(e), h = hit(px, py); if (!h) return;
    if (h.i !== sel) select(h.i);
    drag = { ...h, px, py, o: JSON.parse(JSON.stringify(cur())) };
    cv.setPointerCapture(e.pointerId); e.preventDefault();
  }
  function onMove(e) {
    const [px, py] = pos(e);
    if (!drag) { const h = hit(px, py); cv.style.cursor = !h ? 'default' : h.kind === 'corner' ? 'crosshair' : h.kind === 'size' ? 'nwse-resize' : 'move'; return; }
    const o = drag.o, dx = (px - drag.px) / cw, dy = (py - drag.py) / ch;
    if (drag.kind === 'move') {
      let x = cl(o.region.x + dx, 0, 1 - o.region.w), y = cl(o.region.y + dy, 0, 1 - o.region.h);
      if (!e.altKey) {
        const oth = outs.filter((_, i) => i !== sel);
        x = cl(snap(x, o.region.w, [0, 1, ...oth.flatMap(p => [p.region.x, p.region.x + p.region.w])], 0.012), 0, 1 - o.region.w);
        y = cl(snap(y, o.region.h, [0, 1, ...oth.flatMap(p => [p.region.y, p.region.y + p.region.h])], 0.012), 0, 1 - o.region.h);
      }
      edit({ region: { ...o.region, x, y } });
    } else if (drag.kind === 'size') {
      edit({ region: { ...o.region, w: cl(o.region.w + dx, 0.05, 1 - o.region.x), h: cl(o.region.h + dy, 0.05, 1 - o.region.y) } });
    } else {
      const g = geom(o), k = drag.k;
      const c = outs[sel].corners.map(v => v.slice());
      c[k] = [cl((px - g.base[k][0]) / g.w, -CORNER_MAX, CORNER_MAX), cl((py - g.base[k][1]) / g.h, -CORNER_MAX, CORNER_MAX)];
      edit({ corners: c });
    }
    syncAll();
  }
  const onUp = () => { drag = null; };

  // ---- selección y sincronía ----
  function select(i) { sel = i; buildChips(); syncAll(); draw(); }
  function buildChips() {
    chips.replaceChildren(...outs.map((o, i) => App.el('button', {
      class: 'pj-chip' + (i === sel ? ' on' : '') + (o.enabled ? '' : ' off'),
      style: '--c:' + COL[i % 4], onclick: () => select(i), title: 'Seleccionar salida ' + (i + 1),
    }, App.el('i'), (i + 1) + ' ' + o.name)));
    btnAdd.disabled = outs.length >= 4; btnDel.disabled = outs.length <= 1;
  }
  function syncAll() {
    const o = cur(); if (!o) return;
    ctl.forEach(c => c.sync(o));
    if (document.activeElement !== nameIn) nameIn.value = o.name;
    enChk.checked = o.enabled; tpBtn.classList.toggle('on', o.testPattern);
    cornerIn.forEach(([a, b], k) => {
      if (document.activeElement !== a) a.value = o.corners[k][0].toFixed(3);
      if (document.activeElement !== b) b.value = o.corners[k][1].toFixed(3);
    });
  }

  App.addCSS(`
    .pj{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(300px,1fr);gap:16px;align-items:start}
    @media(max-width:1000px){.pj{grid-template-columns:1fr}}
    .pj-cv{position:relative;width:100%}.pj-cv canvas{display:block;width:100%;touch-action:none;border-radius:10px}
    .pj-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:10px 0 0}
    .pj-chip{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:99px;border:1px solid var(--line);background:var(--panel);color:var(--text);cursor:pointer;font:inherit;font-size:12px}
    .pj-chip i{width:9px;height:9px;border-radius:50%;background:var(--c)}
    .pj-chip.on{border-color:var(--c);box-shadow:0 0 10px color-mix(in srgb,var(--c) 35%,transparent)}.pj-chip.off{opacity:.5}
    .pj-hint{color:var(--dim);font-size:11px;margin-top:8px}
    .pj-g{padding:10px 0;border-top:1px solid var(--line)}.pj-g:first-child{border-top:0;padding-top:0}
    .pj-gt{font-size:10px;letter-spacing:1.6px;text-transform:uppercase;color:var(--accent);margin-bottom:6px;font-weight:700}
    .pj-sl{display:grid;grid-template-columns:62px 1fr 44px;gap:8px;align-items:center;height:26px}
    .pj-lb{color:var(--dim);font-size:12px;cursor:default}.pj-ro{font-size:11px;text-align:right;color:var(--text)}
    .pj-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px}.pj-top input[type=text]{flex:1;min-width:90px}
    .pj-cn{display:grid;grid-template-columns:34px 1fr 1fr;gap:6px;align-items:center;margin-top:4px}.pj-cn input{width:100%;padding:3px 6px;font:12px var(--mono)}
    .pj-cn span{color:var(--dim);font-size:11px}
    .pj button:disabled{opacity:.4;cursor:default}
  `);

  App.panel({
    id: 'proj', title: 'Proyección', icon: '📽', order: 20,
    init(root) {
      cv = App.el('canvas'); ctx = cv.getContext('2d');
      chips = App.el('div', { class: 'row', style: { flexWrap: 'wrap', gap: '6px' } });
      btnAdd = App.el('button', { class: 'btn sm', onclick: () => App.output({ action: 'add' }).then(j => { if (j) { outs = j.show.outputs; select(outs.length - 1); } }) }, '＋ Salida');
      btnDel = App.el('button', { class: 'btn sm bad', onclick: () => { const i = sel; sel = Math.max(0, i - 1); App.output({ action: 'remove', index: i }); } }, '✕ Quitar');
      ovInput = App.el('input', { type: 'number', min: 0, max: 45, step: 1, value: 15, style: { width: '58px', padding: '3px 6px' }, title: '% de solape entre proyectores contiguos' });
      const bar = App.el('div', { class: 'pj-bar' }, chips, App.el('span', { class: 'sp' }), btnAdd, btnDel,
        App.el('button', { class: 'btn sm', onclick: () => App.output({ action: 'reset' }).then(() => { sel = 0; }) }, '↺ Reset'));
      const bar2 = App.el('div', { class: 'pj-bar' },
        App.el('button', { class: 'btn sm', onclick: spread, title: 'Reparte las salidas en fila con el solape indicado y calcula los solapes' }, '⇔ Repartir en fila'),
        ovInput, App.el('span', { class: 'dim', style: { fontSize: '12px' } }, '% solape'),
        App.el('button', { class: 'btn sm', onclick: autoBlend, title: 'Calcula blend l/r/t/b a partir del solape real de las regiones' }, '◐ Auto-solape'));
      const hint = App.el('div', { class: 'pj-hint' }, 'Arrastra el cuerpo para mover la región (Alt: sin imán), el cuadro inferior para escalarla y los círculos para deformar las esquinas.');
      const left = App.el('div', { class: 'card' }, App.el('div', { class: 'pj-cv' }, cv), bar, bar2, hint);

      nameIn = App.el('input', { type: 'text', maxLength: 24, onchange: () => { const v = nameIn.value.trim(); if (v) { edit({ name: v }); flush(); buildChips(); } } });
      enChk = App.el('input', { type: 'checkbox', onchange: () => { edit({ enabled: enChk.checked }); flush(); buildChips(); } });
      tpBtn = App.el('button', { class: 'btn sm', onclick: () => { edit({ testPattern: !cur().testPattern }); flush(); syncAll(); } }, '▦ Test');
      const top = App.el('div', { class: 'pj-top' }, nameIn, App.el('label', { class: 'row dim', style: { gap: '5px', fontSize: '12px' } }, enChk, 'Activa'), tpBtn);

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
      const right = App.el('div', { class: 'card' }, top,
        group('Región en el lienzo', rg('x', 'X'), rg('y', 'Y'), rg('w', 'Ancho'), rg('h', 'Alto')),
        group('Recorte (negro)', cr('l', 'Izq'), cr('r', 'Der'), cr('t', 'Arriba'), cr('b', 'Abajo')),
        group('Solape (edge-blend)', bl('l', 'Izq'), bl('r', 'Der'), bl('t', 'Arriba'), bl('b', 'Abajo'),
          slider('Curva', o => o.blendGamma, v => edit({ blendGamma: v }), 1, 3, 0.05, 1, dec),
          slider('Potencia', o => o.blendPower, v => edit({ blendPower: v }), 0.5, 4, 0.05, 1, dec)),
        group('Color', slider('Gamma', o => o.gamma, v => edit({ gamma: v }), 0.5, 2.5, 0.05, 1, dec),
          slider('Brillo', o => o.brightness, v => edit({ brightness: v }), 0, 1.5, 0.01, 1, pct)),
        group('Esquinas (dx, dy)', ...cn,
          App.el('button', { class: 'btn sm', style: { marginTop: '8px' }, onclick: () => { edit({ corners: [[0, 0], [0, 0], [0, 0], [0, 0]] }); flush(); syncAll(); } }, '↺ Esquinas')));

      pane = App.el('div', { class: 'pj' }, left, right);
      root.append(pane);
      cv.addEventListener('pointerdown', onDown); cv.addEventListener('pointermove', onMove);
      cv.addEventListener('pointerup', onUp); cv.addEventListener('pointercancel', onUp);
      new ResizeObserver(() => requestAnimationFrame(resize)).observe(cv.parentElement);
    },
    render(state) {
      const fresh = state.show.outputs || [];
      if (Date.now() >= editUntil && !drag) { local = null; outs = fresh; }
      else if (!local) outs = fresh;
      if (!outs.length) return;
      if (sel >= outs.length) sel = outs.length - 1;
      const sig = outs.map(o => o.name + (o.enabled ? 1 : 0)).join('|');
      if (sig !== render.sig) { render.sig = sig; buildChips(); }
      if (!drag) syncAll();
      if (!cw) resize(); else draw();
    },
  });
})();
