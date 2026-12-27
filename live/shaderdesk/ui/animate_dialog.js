/* animate_dialog.js — "Animate a control": pick a preset, a range and a stretch of time, see the curve, apply.
   Contract for other panels:
     App.animate.open(param?, opts?)   param: a control id from App.schema (omit it to start with a control picker)
                                       opts: {preset, from: 'start'|'playhead', length: seconds}
     App.animate.presets               array of preset ids (see AnimPresets.PRESETS for labels)
     App.animate.close()
     App.animate.lfo(doc, wave, beats)  the oscillator source ('lfo.N') to link to, added to the tempo of `doc`
   The pure maths lives in anim_presets.js (global AnimPresets). Apply writes the track with ONE App.configure call. */
(() => {
  const lib = () => window.AnimPresets;
  const r3 = t => Math.round(t * 1000) / 1000;
  const MAX_DURATION = 86400, PREVIEW_SECONDS = 8;
  const WAVES = [['sine', 'Sine'], ['triangle', 'Triangle'], ['ramp', 'Ramp'], ['random', 'Random']];
  const LFO_BEATS = [1, 2, 4, 8, 16, 32];
  const C = {                                             // canvas colours, from the current style
    get bg() { return App.ink('field'); }, get grid() { return App.ink('line-soft'); }, get acc() { return App.ink('accent'); },
    get old() { return App.ink('dim', .6); }, get mag() { return App.ink('magenta'); }, get txt() { return App.ink('dim'); },
  };

  App.addCSS(`
    dialog.an-dlg{width:min(680px,calc(100vw - 20px));max-width:min(680px,calc(100vw - 20px));min-width:0;max-height:calc(100dvh - 20px);overflow:auto;box-sizing:border-box;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:var(--r);padding:16px}
    dialog.an-dlg::backdrop{background:var(--scrim,#000b)}
    .an-head{display:flex;align-items:flex-start;gap:10px;margin-bottom:10px}
    .an-head h3{margin:0;font-size:var(--t17)}
    .an-head p{margin:2px 0 0;font-size:var(--t12);color:var(--dim)}
    .an-x{margin-left:auto;flex:none}
    .an-body{display:flex;flex-direction:column;gap:14px}
    .an-sec{display:flex;flex-direction:column;gap:6px}
    .an-lab{font-size:var(--t12);font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:var(--dim)}
    .an-tabs{display:flex;gap:6px;flex-wrap:wrap}
    .an-search{width:100%;min-height:var(--touch);padding:6px 10px;font:inherit;background:var(--bg2);color:var(--text);border:1px solid var(--line);border-radius:var(--r-sm)}
    .an-list{display:flex;flex-direction:column;gap:2px;max-height:52dvh;overflow:auto}
    .an-grp{margin:10px 0 2px;font-size:var(--t11);font-weight:700;letter-spacing:1px;text-transform:uppercase;color:var(--dim)}
    .an-item{display:flex;justify-content:space-between;gap:10px;align-items:center;min-height:var(--touch);padding:4px 10px;text-align:left;font:inherit;color:var(--text);background:var(--panel2);border:1px solid var(--line-soft);border-radius:var(--r-sm);cursor:pointer}
    .an-item:hover{border-color:var(--accent)}
    .an-item small{color:var(--dim);font:var(--t12) var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:45%}
    .an-presets{display:grid;grid-template-columns:repeat(auto-fill,minmax(88px,1fr));gap:6px}
    .an-chip{display:flex;flex-direction:column;align-items:center;gap:3px;min-height:calc(58px*(.4 + .6*var(--sp)));padding:6px 4px;font:inherit;font-size:var(--t12);color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:var(--r-sm);cursor:pointer}
    .an-chip:hover{border-color:var(--line-soft);background:var(--hover)}
    .an-chip[aria-pressed=true]{border-color:var(--accent);color:var(--accent);background:var(--on-bg)}
    .an-chip canvas{width:56px;height:26px;display:block}
    .an-hint{margin:0;font-size:var(--t12);color:var(--dim)}
    .an-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}
    .an-fields.wide{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
    .an-fields.small{grid-template-columns:repeat(auto-fit,minmax(96px,1fr))}
    .an-back{margin:6px 0 0;min-height:var(--touch-s);padding:2px 8px}
    .an-field{display:flex;flex-direction:column;gap:4px;font-size:var(--t12);color:var(--dim)}
    .an-field input,.an-field select{min-height:var(--touch);padding:4px 8px;font:inherit;font-size:var(--t14);color:var(--text);background:var(--bg2);border:1px solid var(--line);border-radius:var(--r-sm);width:100%;min-width:0}
    .an-field.chk{flex-direction:row;align-items:center;gap:8px;min-height:var(--touch);color:var(--text)}
    .an-field.chk input{width:22px;min-height:22px;height:22px;accent-color:var(--accent)}
    .an-len{display:flex;gap:6px}.an-len input{flex:1}.an-len select{flex:1}
    .an-radio{display:flex;flex-direction:column;gap:4px}
    .an-radio label{display:flex;gap:8px;align-items:center;min-height:var(--touch);font-size:var(--t13)}
    .an-radio input{width:20px;height:20px;accent-color:var(--accent)}
    .an-prev{width:100%;height:116px;display:block;border:1px solid var(--line);border-radius:var(--r-sm);background:var(--bg2)}
    .an-note{margin:0;padding:8px 10px;font-size:var(--t13);border:1px solid var(--line);border-left:3px solid var(--amber);border-radius:var(--r-sm);background:var(--panel2)}
    .an-note.bad{border-left-color:var(--bad);color:var(--bad)}
    .an-foot{display:flex;gap:8px;justify-content:flex-end;margin-top:4px;position:sticky;bottom:-16px;padding:10px 0 2px;background:linear-gradient(transparent,var(--panel) 30%)}
    .an-foot .sp{flex:1}
    @media (max-width:520px){.an-foot .btn{flex:1}dialog.an-dlg{padding:12px}.an-foot{bottom:-12px}}
  `);

  let dlg, body, titleEl, subEl, S = null, drawn = null, preview = null;
  const iconCache = {};

  /* ---- helpers ---- */
  const spec = () => App.schema[S.param];
  const kind = () => lib().kindOf(spec());
  const label = p => (App.schema[p] && App.schema[p].label) || p;
  const optLabel = (sp, v) => sp.type === 'bool' ? (v ? 'On' : 'Off') : ((sp.option_labels && sp.option_labels[v]) || String(v));
  const fmtV = (sp, v) => sp.type === 'number' ? App.fmtValue(+v, sp.min, sp.max, sp.step) : optLabel(sp, v);
  const tempoInfo = () => {
    const t = App.state && App.state.tempo;
    return t && t.enabled && t.bpm > 0 ? { bpm: t.bpm, beatsPerBar: (App.state.musical && App.state.musical.barLength) || 4 } : null;
  };
  const doc = () => App.state.show;
  const LIVE_ONLY = ['blackout', 'freeze'];   // operator switches: never on the timeline
  const existingTrack = () => doc().tracks.find(t => t.param === S.param) || null;
  const animatable = () => Object.entries(App.schema).filter(([p, sp]) => !LIVE_ONLY.includes(p) && lib().kindOf(sp));
  const presetOf = () => lib().byId[S.preset];

  function seconds(n) { return lib().fmtLength(n); }

  function setDefaults(keepRange) {
    const sp = spec(), p = presetOf(), cur = App.state.values[S.param];
    if (!keepRange) {
      const r = lib().defaultRange(sp, cur, S.preset);
      const swapped = S.preset === 'fadeOut';
      S.a = swapped ? r.high : r.low; S.b = swapped ? r.low : r.high;
    }
    S.repeats = p.defaults.repeats; S.levels = p.defaults.levels || 5; S.points = p.defaults.points || 8;
  }

  /* what we would write, or an error message */
  function compute() {
    const sp = spec(), p = presetOf(), tempo = tempoInfo();
    const d = doc(), start = S.from === 'playhead' ? r3(Math.min(App.state.position || 0, MAX_DURATION - 1)) : 0;
    const length = lib().toSeconds(S.lengthVal, S.unit, tempo);
    if (!(length > 0)) return { error: 'Enter a length greater than zero.' };
    const needed = r3(start + length);
    if (needed > MAX_DURATION) return { error: 'That is longer than the longest show (24 hours).' };
    const extend = needed > d.duration + 1e-6 && S.extend;
    const duration = extend ? Math.min(MAX_DURATION, Math.ceil(needed)) : d.duration;
    const swapped = S.preset === 'fadeOut';
    let res;
    try {
      res = lib().generate({ preset: S.preset, spec: sp, low: swapped ? S.b : S.a, high: swapped ? S.a : S.b, start, length, repeats: S.repeats, levels: S.levels, points: S.points, smooth: S.smooth, seed: S.seed, duration });
    } catch (e) { return { error: e.message }; }
    const old = existingTrack();
    const merged = lib().merge(old ? old.keys : [], res.keys, { mode: old ? S.mode : 'replace', start: res.start, end: res.end });
    if (merged.error) return { error: merged.error };
    return { res, merged: merged.keys, start, length, needed, duration, extend, overflow: needed > d.duration + 1e-6, p };
  }

  /* ---- drawing ---- */
  function fit(cv, h) {
    const dpr = window.devicePixelRatio || 1, w = cv.clientWidth || 300;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); return [g, w];
  }
  function icon(cv, id) {
    const [g, W] = fit(cv, 26), H = 26;
    const sh = iconCache[id] || (iconCache[id] = lib().iconShape(id));
    const pts = lib().curvePoints(sh.keys, sh.spec, 0, 1);
    g.clearRect(0, 0, W, H); g.strokeStyle = 'currentColor'; g.lineWidth = 1.8; g.lineJoin = 'round'; g.beginPath();
    pts.forEach(([x, y], i) => { const px = 3 + x * (W - 6), py = H - 3 - y * (H - 6); i ? g.lineTo(px, py) : g.moveTo(px, py); });
    g.stroke();
  }
  function drawPreview() {
    const cv = body.querySelector('.an-prev'); if (!cv) return;
    const H = 116, [g, W] = fit(cv, H), sp = spec(), PAD = 34, PB = 18;
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    const out = drawn;
    if (!out || out.error) { g.fillStyle = C.txt; g.font = '12px system-ui'; g.fillText(out ? 'No preview' : '', 12, 20); return; }
    const total = Math.max(out.duration, out.needed), X = t => PAD + t / total * (W - PAD - 8), Y = f => H - PB - f * (H - PB - 10);
    g.strokeStyle = C.grid; g.lineWidth = 1; g.fillStyle = C.txt; g.font = '11px ui-monospace,monospace';
    for (let i = 0; i <= 4; i++) { const y = Math.round(Y(i / 4)) + .5; g.beginPath(); g.moveTo(PAD, y); g.lineTo(W - 8, y); g.stroke(); }
    if (sp.type === 'number') { g.textBaseline = 'top'; g.fillText(fmtV(sp, sp.max), 2, 6); g.textBaseline = 'bottom'; g.fillText(fmtV(sp, sp.min), 2, H - PB + 2); }
    else if (lib().optionsOf(sp).length <= 8) { const o = lib().optionsOf(sp); g.textBaseline = 'middle'; o.forEach((v, i) => g.fillText(optLabel(sp, v).slice(0, 4), 2, Y(o.length > 1 ? i / (o.length - 1) : .5))); }
    g.textBaseline = 'top'; g.fillText('0:00', PAD, H - PB + 4);
    const endTxt = lib().fmtLength(total); g.fillText(endTxt, W - 8 - g.measureText(endTxt).width, H - PB + 4);
    const line = (keys, color, w, dash) => {
      const pts = lib().curvePoints(keys, sp, 0, total); if (pts.length < 2) return;
      g.strokeStyle = color; g.lineWidth = w; g.setLineDash(dash || []); g.beginPath();
      pts.forEach(([x, y], i) => i ? g.lineTo(X(x * total), Y(y)) : g.moveTo(X(x * total), Y(y))); g.stroke(); g.setLineDash([]);
    };
    const old = existingTrack();
    if (S.tab === 'time' && old && old.keys.length) line(old.keys, C.old, 1.5, [4, 3]);
    g.fillStyle = App.ink('accent', .08); g.fillRect(X(out.res.start), 4, Math.max(1, X(out.res.end) - X(out.res.start)), H - PB - 4);
    line(out.res.keys, C.acc, 2.5);
    if (out.start > 0) { const x = X(out.start); g.strokeStyle = C.mag; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H - PB); g.stroke(); }
  }

  /* ---- try it on the output ---- */
  function stopPreview() {
    if (!preview) return;
    clearInterval(preview.timer); const p = preview; preview = null;
    App.set({ [p.param]: p.orig });
    const b = body && body.querySelector('.an-try'); if (b) b.textContent = 'Try it on the output';
  }
  function startPreview() {
    if (preview) return stopPreview();
    if (!drawn || drawn.error) return;
    const keys = drawn.res.keys, t0 = keys[0].t, t1 = keys[keys.length - 1].t, run = Math.min(PREVIEW_SECONDS, Math.max(1, t1 - t0)), speed = (t1 - t0) / run;
    const param = S.param, orig = App.state.values[param], began = performance.now(); let last;
    preview = { param, orig, timer: setInterval(() => {
      const el = (performance.now() - began) / 1000;
      if (el >= run) return stopPreview();
      const v = lib().valueAt(keys, t0 + el * speed);
      if (v !== null && v !== last) { last = v; App.set({ [param]: v }); }
    }, 66) };
    body.querySelector('.an-try').textContent = 'Stop preview';
  }

  /* ---- views ---- */
  function el(tag, attrs, ...kids) { return App.el(tag, attrs, ...kids); }

  function head(title, sub, back) {
    return el('div', { class: 'an-head' }, el('div', {}, el('h3', { id: 'an-title' }, title), sub ? el('p', {}, sub) : null, back ? el('button', { class: 'btn sm an-back', type: 'button', onclick: () => showPicker() }, '← Other control') : null),
      el('button', { class: 'btn sm an-x', type: 'button', 'aria-label': 'Close', onclick: () => close() }, '✕'));
  }

  function showPicker() {
    stopPreview(); S.view = 'pick';
    const search = el('input', { class: 'an-search', type: 'search', placeholder: 'Search controls (hue, speed, zoom…)', 'aria-label': 'Find a control to animate' });
    const list = el('div', { class: 'an-list', role: 'list' });
    const groups = {};
    for (const [p, sp] of animatable()) (groups[sp.group || 'Other'] ||= []).push([p, sp]);
    const rows = [];
    for (const [g, items] of Object.entries(groups)) {
      const h = el('div', { class: 'an-grp' }, g); list.append(h);
      const mine = items.map(([p, sp]) => {
        const cur = App.state.values[p];
        const b = el('button', { class: 'an-item', type: 'button', role: 'listitem', onclick: () => choose(p) }, el('span', {}, sp.label || p), el('small', {}, cur === undefined ? '' : fmtV(sp, cur)));
        b.dataset.q = ((sp.label || '') + ' ' + p + ' ' + g).toLowerCase(); list.append(b); return b;
      });
      rows.push({ h, mine });
    }
    const empty = el('p', { class: 'an-hint', hidden: true }, 'No control matches that search.');
    search.addEventListener('input', () => {
      const q = search.value.trim().toLowerCase(); let any = false;
      for (const { h, mine } of rows) { let n = 0; for (const b of mine) { const on = !q || b.dataset.q.includes(q); b.hidden = !on; if (on) n++; } h.hidden = !n; any ||= n > 0; }
      empty.hidden = any;
    });
    body.replaceChildren(head('Animate a control', 'Choose what should change over time.'), el('div', { class: 'an-body' }, search, list, empty,
      el('div', { class: 'an-foot' }, el('span', { class: 'sp' }), el('button', { class: 'btn', type: 'button', onclick: () => close() }, 'Cancel'))));
    search.focus();
  }

  function choose(param, opts = {}) {
    stopPreview();
    const sp = App.schema[param], k = lib().kindOf(sp);
    S = { view: 'edit', param, canPick: !opts.fixed, tab: 'time', smooth: true, seed: 1, extend: true, mode: 'range', touched: false };
    const presets = lib().presetsFor(sp);
    const want = opts.preset && presets.find(p => p.id === opts.preset);
    S.preset = (want || presets.find(p => p.id === (k === 'number' ? 'wave' : 'cycle')) || presets[0]).id;
    setDefaults(false);
    const d = doc(), pos = App.state.position || 0;
    S.from = opts.from === 'playhead' || (opts.from == null && pos > 0.05 && pos < d.duration - 1) ? 'playhead' : 'start';
    const start = S.from === 'playhead' ? pos : 0, remaining = d.duration - start;
    S.unit = 's';
    S.lengthVal = opts.length > 0 ? opts.length : (remaining >= 8 ? Math.floor(remaining * 10) / 10 : 16);
    S.lfoWave = 'sine'; S.lfoBeats = 4;
    const old = existingTrack(); S.mode = old ? 'range' : 'replace';
    if (old && opts.from == null && S.from === 'start' && S.lengthVal >= d.duration - 1e-6) S.mode = 'replace';
    buildEditor();
    const first = body.querySelector('.an-chip[aria-pressed=true]'); if (first) first.focus();
  }

  const lenSec = () => lib().toSeconds(S.lengthVal, S.unit, tempoInfo());

  function field(text, input, cls) { return el('label', { class: 'an-field' + (cls ? ' ' + cls : '') }, text, input); }

  function valueInput(which) {                       // which: 'a' | 'b'
    const sp = spec();
    let inp;
    if (sp.type === 'number') {
      inp = el('input', { type: 'number', min: sp.min, max: sp.max, step: sp.step || 'any' });
      inp.value = S[which];
      inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (Number.isFinite(v)) { S[which] = Math.min(sp.max, Math.max(sp.min, v)); S.touched = true; update(false); } });
    } else {
      const opts = lib().optionsOf(sp);
      inp = el('select', {}, opts.map((o, i) => el('option', { value: String(i) }, optLabel(sp, o))));
      inp.value = String(Math.max(0, opts.indexOf(S[which])));
      inp.addEventListener('change', () => { S[which] = opts[+inp.value]; S.touched = true; update(false); });
    }
    return inp;
  }

  function buildEditor() {
    const sp = spec(), k = kind(), old = existingTrack();
    const subtitle = (sp.group ? sp.group + ' · ' : '') + 'now ' + fmtV(sp, App.state.values[S.param]);
    const tabRow = k === 'number' ? el('div', { class: 'an-tabs', role: 'tablist', 'aria-label': 'Kind of animation' },
      [['time', 'On the timeline'], ['lfo', 'Continuous (no timeline)']].map(([id, text]) => el('button', { class: 'btn sm' + (S.tab === id ? ' on' : ''), type: 'button', role: 'tab', 'aria-selected': String(S.tab === id), 'data-tab': id, onclick: () => { S.tab = id; stopPreview(); buildEditor(); } }, text))) : null;

    const sections = [];
    if (tabRow) sections.push(tabRow);
    if (S.tab === 'lfo') sections.push(...lfoSections());
    else sections.push(...timeSections(old));

    const foot = el('div', { class: 'an-foot' },
      el('span', { class: 'sp' }),
      el('button', { class: 'btn', type: 'button', onclick: () => close() }, 'Cancel'),
      el('button', { class: 'btn pri an-apply', type: 'button', onclick: () => apply() }, S.tab === 'lfo' ? 'Start moving' : 'Apply'));
    body.replaceChildren(head('Animate: ' + (sp.label || S.param), subtitle, S.canPick), el('div', { class: 'an-body' }, ...sections, foot));
    update(true);
  }

  function timeSections(old) {
    const sp = spec(), k = kind(), presets = lib().presetsFor(sp);
    const chips = el('div', { class: 'an-presets', role: 'group', 'aria-label': 'Animation style' }, presets.map(p => {
      const cv = el('canvas', { 'aria-hidden': 'true' });
      const b = el('button', { class: 'an-chip', type: 'button', 'data-preset': p.id, 'aria-pressed': String(S.preset === p.id), title: p.hint, onclick: () => { stopPreview(); S.preset = p.id; setDefaults(S.touched); relabel(); update(true); } }, cv, p.label);
      b._cv = cv; return b;
    }));
    const a = valueInput('a'), b = valueInput('b');
    a.setAttribute('aria-label', 'First value'); b.setAttribute('aria-label', 'Second value');
    const fa = field('', a, 'an-fa'), fb = field('', b, 'an-fb');
    const lenIn = el('input', { type: 'number', min: 0.1, step: 'any', 'aria-label': 'Length' });
    lenIn.value = S.lengthVal;
    lenIn.addEventListener('input', () => { const v = parseFloat(lenIn.value); S.lengthVal = Number.isFinite(v) ? v : 0; update(false); });
    const tempo = tempoInfo();
    const unitSel = el('select', { 'aria-label': 'Length unit' }, [['s', 'seconds'], ...(tempo ? [['beats', 'beats'], ['bars', 'bars']] : [])].map(([v, t]) => el('option', { value: v }, t)));
    unitSel.value = S.unit;
    unitSel.addEventListener('change', () => {          // keep the same real length when the unit changes
      const secs = lenSec(); S.unit = unitSel.value;
      const per = lib().toSeconds(1, S.unit, tempoInfo());
      S.lengthVal = +(secs / per).toFixed(3); lenIn.value = S.lengthVal; update(false);
    });
    const fromSel = el('select', { 'aria-label': 'Start at' }, [['start', 'The start of the show'], ['playhead', 'The playhead (' + App.fmtTime(App.state.position || 0) + ')']].map(([v, t]) => el('option', { value: v }, t)));
    fromSel.value = S.from;
    fromSel.addEventListener('change', () => { S.from = fromSel.value; update(false); });
    const rest = el('button', { class: 'btn sm', type: 'button', title: 'Use all the time left in the show', onclick: () => {
      const start = S.from === 'playhead' ? (App.state.position || 0) : 0, left = doc().duration - start; if (left < 0.5) return;
      S.lengthVal = +(left / lib().toSeconds(1, S.unit, tempoInfo())).toFixed(3); lenIn.value = S.lengthVal; update(false);
    } }, 'Rest of the show');
    const rep = el('input', { type: 'number', min: 1, step: 1, 'aria-label': 'Repeats' }); rep.value = S.repeats;
    rep.addEventListener('input', () => { const v = parseInt(rep.value, 10); if (v >= 1) { S.repeats = Math.min(500, v); update(false); } });
    const lev = el('input', { type: 'number', min: 2, max: 64, step: 1, 'aria-label': 'Levels' }); lev.value = S.levels;
    lev.addEventListener('input', () => { const v = parseInt(lev.value, 10); if (v >= 2) { S.levels = Math.min(64, v); update(false); } });
    const pts = el('input', { type: 'number', min: 2, max: 255, step: 1, 'aria-label': 'Changes' }); pts.value = S.points;
    pts.addEventListener('input', () => { const v = parseInt(pts.value, 10); if (v >= 1) { S.points = Math.min(255, v); update(false); } });
    const smooth = el('input', { type: 'checkbox', 'aria-label': 'Glide between values' }); smooth.checked = S.smooth;
    smooth.addEventListener('change', () => { S.smooth = smooth.checked; update(false); });
    const dice = el('button', { class: 'btn sm', type: 'button', onclick: () => { S.seed = 1 + Math.floor(Math.random() * 1e6); update(false); } }, 'New random pattern');
    const radios = old && old.keys.length ? el('div', { class: 'an-sec an-merge' }, el('div', { class: 'an-lab' }, 'This control already has an animation'),
      el('div', { class: 'an-radio', role: 'radiogroup' }, [['range', 'Replace only this stretch (keep the rest)'], ['replace', 'Replace the whole animation of this control']].map(([v, t]) => {
        const r = el('input', { type: 'radio', name: 'an-merge', value: v }); r.checked = S.mode === v;
        r.addEventListener('change', () => { S.mode = v; update(false); });
        return el('label', {}, r, t);
      }))) : null;
    const ext = el('input', { type: 'checkbox', 'aria-label': 'Extend the show' }); ext.checked = S.extend;
    ext.addEventListener('change', () => { S.extend = ext.checked; update(false); });
    const extRow = el('div', { class: 'an-sec an-extend', hidden: true }, el('p', { class: 'an-note an-ext-text' }), el('label', { class: 'an-field chk' }, ext, el('span', { class: 'an-ext-label' })));

    return [
      el('div', { class: 'an-sec' }, el('div', { class: 'an-lab' }, 'Style'), chips, el('p', { class: 'an-hint an-phint' })),
      el('div', { class: 'an-sec' }, el('div', { class: 'an-lab' }, 'Values'), el('div', { class: 'an-fields' }, fa, fb), el('p', { class: 'an-hint an-rhint' })),
      el('div', { class: 'an-sec' }, el('div', { class: 'an-lab' }, 'When'),
        el('div', { class: 'an-fields wide' }, field('Starts at', fromSel), field('Lasts', el('div', { class: 'an-len' }, lenIn, unitSel))),
        el('div', { class: 'an-fields small' },
          field('Repeats', rep, 'an-frep'), field('Levels', lev, 'an-flev'), field('Changes', pts, 'an-fpts'),
          el('label', { class: 'an-field chk an-fsm' }, smooth, 'Glide between values'), el('div', { class: 'an-field an-fdice' }, dice, el('span', { class: 'an-seed' }))),
        el('div', {}, rest), el('p', { class: 'an-hint an-cycle' })),
      extRow,
      radios,
      el('div', { class: 'an-sec' }, el('div', { class: 'an-lab' }, 'Preview'), el('canvas', { class: 'an-prev', role: 'img', 'aria-label': 'Preview of the animation over the show' }),
        el('p', { class: 'an-hint' }, 'Grey dashes: what is there now. Teal: the new animation.'),
        el('div', {}, el('button', { class: 'btn an-try', type: 'button', onclick: () => startPreview(), title: 'Plays this animation on the output now, without saving it' }, 'Try it on the output'))),
      el('p', { class: 'an-note bad an-err', hidden: true, role: 'alert' }),
    ];
  }

  /* labels and visibility that depend on the style */
  function relabel() {
    const sp = spec(), p = presetOf(), k = kind(), q = s => body.querySelector(s);
    body.querySelectorAll('.an-chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.preset === S.preset)));
    const L = (() => {
      if (S.preset === 'hold') return ['Value', null];
      if (S.preset === 'blink') return k === 'number' ? ['Low', 'High'] : ['Value A', 'Value B'];
      if (['fadeIn', 'fadeOut', 'ramp'].includes(S.preset) || k === 'discrete') return ['From', 'To'];
      return ['Low', 'High'];
    })();
    const fa = q('.an-fa'), fb = q('.an-fb');
    fa.firstChild.textContent = L[0]; fb.firstChild.textContent = L[1] || '';
    fb.hidden = !L[1];
    // keep the pickers in step with the state (switching preset can swap the values)
    const sync = (f, which) => { const i = f.querySelector('input,select'); if (!i) return; if (sp.type === 'number') i.value = S[which]; else i.value = String(Math.max(0, lib().optionsOf(sp).indexOf(S[which]))); };
    sync(fa, 'a'); sync(fb, 'b');
    q('.an-phint').textContent = p.hint;
    q('.an-rhint').textContent = S.preset === 'random' && k === 'number' ? 'Values stay between the two limits.' : '';
    q('.an-frep').hidden = !p.cyclic; q('.an-flev').hidden = p.extra !== 'levels'; q('.an-fpts').hidden = p.extra !== 'points';
    q('.an-fsm').hidden = !(S.preset === 'random' && k === 'number'); q('.an-fdice').hidden = S.preset !== 'random';
    q('.an-frep input').value = S.repeats; q('.an-flev input').value = S.levels; q('.an-fpts input').value = S.points;
    body.querySelectorAll('.an-chip').forEach(c => icon(c._cv, c.dataset.preset));
  }

  /* recompute everything that depends on the inputs */
  function update(full) {
    if (!S || S.view !== 'edit') return;
    if (S.tab === 'lfo') return updateLfo();
    if (full) relabel();
    drawn = compute();
    const err = body.querySelector('.an-err'), apply = body.querySelector('.an-apply'), ext = body.querySelector('.an-extend');
    if (drawn.error) { err.textContent = drawn.error; err.hidden = false; apply.disabled = true; ext.hidden = true; drawPreview(); return; }
    err.hidden = true; apply.disabled = false;
    const d = doc(), over = drawn.overflow;
    ext.hidden = !over;
    if (over) {
      const newLen = Math.min(MAX_DURATION, Math.ceil(drawn.needed));
      ext.querySelector('.an-ext-text').textContent = 'The show is only ' + seconds(d.duration) + ' long and this animation needs ' + seconds(drawn.needed) + '.';
      ext.querySelector('.an-ext-label').textContent = 'Make the show ' + seconds(newLen) + ' long so it all fits' + (S.extend ? '' : ' (otherwise it is cut at ' + seconds(d.duration) + ')');
    }
    const p = presetOf(), cyc = body.querySelector('.an-cycle');
    const tail = (drawn.res.warnings || []).join(' · ');
    cyc.textContent = (p.cyclic && drawn.res.repeats > 1 ? 'Each cycle lasts ' + seconds(drawn.length / drawn.res.repeats) + '. ' : '') + 'Ends at ' + App.fmtTime(drawn.res.end) + '.' + (tail ? ' ' + tail + '.' : '');
    const seed = body.querySelector('.an-seed'); if (seed) seed.textContent = S.preset === 'random' ? 'Pattern #' + S.seed : '';
    drawPreview();
  }

  /* ---- continuous (LFO) tab ---- */
  function lfoKeys() {
    const sp = spec(), common = { spec: sp, low: S.a, high: S.b, start: 0, length: 2 };
    const m = { sine: { preset: 'wave', repeats: 2 }, triangle: { preset: 'bounce', repeats: 2 }, ramp: { preset: 'sawtooth', repeats: 2 }, random: { preset: 'random', points: 6, smooth: false, seed: 4 } }[S.lfoWave];
    return lib().generate(Object.assign({}, common, m)).keys;
  }
  function lfoSections() {
    const sp = spec(), tempo = App.state.tempo || {}, bpm = tempo.bpm || (doc().tempo && doc().tempo.bpm) || 120;
    S.a = Math.min(sp.max, Math.max(sp.min, S.a)); S.b = Math.min(sp.max, Math.max(sp.min, S.b));
    if (!S.touched) { const r = lib().defaultRange(sp, App.state.values[S.param], 'wave'); S.a = r.low; S.b = r.high; }
    const a = valueInput('a'), b = valueInput('b'); a.setAttribute('aria-label', 'Low'); b.setAttribute('aria-label', 'High');
    const wave = el('select', { 'aria-label': 'Shape' }, WAVES.map(([v, t]) => el('option', { value: v }, t))); wave.value = S.lfoWave;
    wave.addEventListener('change', () => { S.lfoWave = wave.value; update(false); });
    const beats = el('select', { 'aria-label': 'Beats per cycle' }, LFO_BEATS.map(n => el('option', { value: String(n) }, n === 1 ? 'every beat' : 'every ' + n + ' beats'))); beats.value = String(S.lfoBeats);
    beats.addEventListener('change', () => { S.lfoBeats = +beats.value; update(false); });
    const bound = App.bindingFor(S.param);
    return [
      el('p', { class: 'an-hint' }, 'The control keeps swinging by itself, in time with the tempo clock. Nothing is added to the timeline; it is saved with the show.'),
      el('div', { class: 'an-fields' }, field('Shape', wave), field('Speed', beats), field('Low', a), field('High', b)),
      el('p', { class: 'an-hint an-lfo-info' }),
      bound ? el('p', { class: 'an-note' }, 'This control already moves (' +
        EffectLogic.linkName(App.state, bound.source, InputsLogic.describe).short.toLowerCase() + '). Starting this replaces that.') : null,
      el('div', { class: 'an-sec' }, el('div', { class: 'an-lab' }, 'Preview (two cycles)'), el('canvas', { class: 'an-prev', role: 'img', 'aria-label': 'Preview of the oscillation' })),
      el('p', { class: 'an-note an-err', hidden: true, role: 'alert' }),
      el('p', { class: 'an-hint' }, (tempo.enabled ? '' : 'The tempo clock is off; it will be switched on. ') + 'Tempo: ' + Math.round(bpm) + ' BPM, so one cycle is ' + seconds(S.lfoBeats * 60 / bpm) + '.'),
    ];
  }
  function updateLfo() {
    const bpm = (App.state.tempo && App.state.tempo.bpm) || 120, info = body.querySelector('.an-lfo-info');
    if (info) info.textContent = 'One cycle every ' + seconds(S.lfoBeats * 60 / bpm) + ' at ' + Math.round(bpm) + ' BPM.';
    try { const keys = lfoKeys(); drawn = { res: { keys, start: 0, end: 2 }, start: 0, needed: 2, duration: 2 }; } catch (e) { drawn = { error: e.message }; }
    drawPreview();
  }

  /* ---- apply ---- */
  async function apply() {
    if (App.live.active) return refuse();
    if (S.tab === 'lfo') return applyLfo();
    if (!drawn || drawn.error) return;
    stopPreview();
    const d = App.show(), out = drawn, sp = spec();
    if (out.extend && Math.ceil(out.needed) > d.duration) d.duration = out.duration;
    let track = d.tracks.find(t => t.param === S.param);
    if (track) track.keys = out.merged; else d.tracks.push({ param: S.param, keys: out.merged });
    const btn = body.querySelector('.an-apply'); btn.disabled = true;
    const res = await App.configure(d);
    if (!res) { btn.disabled = false; return; }
    const r = out.res.end - out.res.start;
    App.toast(lib().summary(sp.label || S.param, S.preset, r, out.res.repeats) + (out.overflow && out.extend ? ' (show now ' + seconds(d.duration) + ')' : ''));
    close();
  }

  /* The oscillator of that shape and speed as a link source ('lfo.N'), taken from `doc` (a copy of the show) or added
     to it; the tempo clock is switched on. null when the four are taken. */
  function oscillator(doc, wave, beats) {
    const tempo = doc.tempo || (doc.tempo = { enabled: false, mode: 'manual', bpm: 120, lfos: [], timecode: { enabled: false, offset: 0 } });
    const lfos = tempo.lfos || [];
    let lfo = lfos.find(l => l.wave === wave && l.beats === beats);
    if (!lfo) {
      const id = [1, 2, 3, 4].find(n => !lfos.some(l => l.id === n));
      if (!id) { App.toast('All four oscillators are in use. Change one in Tempo first.', 'bad'); return null; }
      lfo = { id, wave, beats }; tempo.lfos = lfos.concat([lfo]);
    }
    tempo.enabled = true;
    return 'lfo.' + lfo.id;
  }

  async function applyLfo() {
    const doc = App.show(), source = oscillator(doc, S.lfoWave, S.lfoBeats);
    if (!source) return;
    doc.bindings = (doc.bindings || []).filter(b => b.param !== S.param).concat([{ source, param: S.param, low: S.a, high: S.b }]);
    const btn = body.querySelector('.an-apply'); btn.disabled = true;
    if (!await App.configure(doc)) { btn.disabled = false; return; }      // one undo step
    App.toast(label(S.param) + (S.lfoBeats === 1 ? ' now jumps on every beat' : ' now moves by itself, every ' + S.lfoBeats + ' beats'));
    close();
  }

  function refuse() { App.toast('Animations cannot be edited in Perform mode. Leave Perform first.', 'bad'); }

  /* ---- open / close ---- */
  function build() {
    if (dlg) return;
    body = el('div', {});
    dlg = el('dialog', { class: 'dlg an-dlg', 'aria-labelledby': 'an-title' }, body);
    dlg.addEventListener('close', () => { stopPreview(); S = null; });
    dlg.addEventListener('click', e => { if (e.target === dlg) close(); });
    document.body.append(dlg);
    window.addEventListener('resize', App.debounce(() => { if (dlg.open && S && S.view === 'edit') { drawPreview(); body.querySelectorAll('.an-chip').forEach(c => icon(c._cv, c.dataset.preset)); } }, 120));
  }

  function open(param, opts) {
    if (!window.AnimPresets) { App.toast('Animation presets are not loaded.', 'bad'); return false; }
    if (App.live.active) { refuse(); return false; }
    if (!App.state) return false;
    build();
    if (param != null && !(App.schema[param] && !LIVE_ONLY.includes(param) && lib().kindOf(App.schema[param]))) {
      App.toast((label(param) || 'That control') + ' cannot be animated over time.', 'bad'); return false;
    }
    stopPreview(); S = null;
    if (!dlg.open) dlg.showModal();
    if (param == null) { S = { view: 'pick' }; showPicker(); } else choose(param, Object.assign({ fixed: true }, opts));
    return true;
  }
  function close() { stopPreview(); if (dlg && dlg.open) dlg.close(); }

  App.animate = {
    open, close,
    lfo: oscillator,
    get presets() { return window.AnimPresets ? window.AnimPresets.PRESETS.map(p => p.id) : []; },
    get isOpen() { return !!(dlg && dlg.open); },
  };
})();
