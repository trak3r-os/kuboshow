/* ui/panel_inputs.js - "Inputs" panel: quick links, learn, the list of links (bindings), live sources, simulator.
   The idea in one line: a source (a knob, the bass, the beat, a slow wave) moves a control. */
(() => {
  'use strict';

  const P = 'pin'; // unique panel prefix
  const L = InputsLogic;
  const LEARN_SECONDS = 20;

  const clamp = App.clamp;
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : d; };
  const pct = v => (clamp(v || 0, 0, 1) * 100).toFixed(1) + '%';
  const pctText = v => Math.round(clamp(v || 0, 0, 1) * 100) + '%';
  const same = (a, b) => Math.abs(num(a, NaN) - num(b, NaN)) < 1e-6;
  const confirmAsk = (msg, opts) => (App.confirm ? App.confirm(msg, opts) : Promise.resolve(confirm(msg)));

  /* ---- controls that can be linked ---- */
  function bindableParams() {
    const out = [];
    const add = (spec) => {
      if (!spec) return;
      for (const k of Object.keys(spec)) {
        if (k === 'blackout') continue;
        const t = spec[k].type;
        if (t === 'number' || t === 'enum' || t === 'bool') out.push(k);
      }
    };
    add(App.state && App.state.schema);
    add(App.state && App.state.outputSchema);
    return out.concat(Object.keys((App.state && App.state.musical && App.state.musical.bindingSchema) || {}));
  }
  const labelOf = p => { const sp = App.spec(p); return sp ? sp.label : p; };
  const groupOfParam = p => { const sp = App.spec(p); return (sp && sp.group) || (p.startsWith('outputs.') ? 'Projector outputs' : 'Other'); };
  const groupedParams = params => {
    const groups = new Map();
    for (const p of params) { const g = groupOfParam(p); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(p); }
    return groups;
  };

  function undoToast(msg, undo) {
    const t = App.el('div', { class: 'toast ok' }, msg + ' ',
      App.el('button', { class: 'btn sm', type: 'button', onclick: () => { t.remove(); undo(); } }, 'Undo'));
    document.getElementById('toasts').append(t);
    setTimeout(() => t.remove(), 7000);
  }

  /* ---- writing bindings ---- */
  async function setBinding(b, note) {
    const d = App.show();
    const had = (d.bindings || []).find(x => x.param === b.param);
    d.bindings = (d.bindings || []).filter(x => x.param !== b.param);
    d.bindings.push(b);
    const ok = await App.configure(d);
    if (!ok) return null;
    const from = L.describe(b.source).label;
    App.toast((note || 'Linked') + ': ' + from + ' → ' + labelOf(b.param) +
      (had && had.source !== b.source ? ' (replaced ' + L.describe(had.source).label + ')' : ''), 'ok');
    return ok;
  }
  async function removeBinding(b) {
    const d = App.show();
    const had = (d.bindings || []).find(x => x.source === b.source && x.param === b.param);
    d.bindings = (d.bindings || []).filter(x => !(x.source === b.source && x.param === b.param));
    if (!(await App.configure(d))) return;
    if (had) undoToast('Link removed', () => setBinding(had, 'Restored'));
  }
  function editBinding(cur, mutate) {
    const d = App.show();
    const t = (d.bindings || []).find(x => x.source === cur.source && x.param === cur.param);
    if (!t) return null;
    mutate(t);
    return App.configure(d);
  }

  /* ---- range editor (two fields; percent for 0..1 controls through App.percent) ---- */
  function makeRangeEditor(b, label, onCommit) {
    const sp = App.spec(b.param);
    const wrap = App.el('div', { class: P + '-range' });
    if (!sp) { wrap.append(App.el('span', { class: 'dim' }, 'This control no longer exists')); return { wrap }; }
    const fraction = sp.type === 'number' && sp.min >= 0 && sp.max <= 1;
    let lowEl, highEl;
    if (sp.type === 'number') {
      const mk = (name, val) => App.el('input', {
        type: 'number', class: P + '-num', min: sp.min, max: sp.max, step: sp.step || 'any', value: val,
        'aria-label': label + ' range ' + name,
      });
      lowEl = mk('from', b.low); highEl = mk('to', b.high);
      const commit = () => {
        const lo = clamp(num(lowEl.value, sp.min), sp.min, sp.max);
        const hi = clamp(num(highEl.value, sp.max), sp.min, sp.max);
        onCommit({ low: lo, high: hi });
      };
      let timer = null;   // typing then pausing counts, like leaving the field; never both
      const run = () => { clearTimeout(timer); commit(); };
      [lowEl, highEl].forEach(el => { el.addEventListener('change', run); el.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 600); }); });
      wrap.append(App.el('span', { class: P + '-lbl' }, 'From'), lowEl, App.el('span', { class: P + '-lbl' }, 'to'), highEl,
        App.el('span', { class: P + '-unit dim' }, fraction ? '%' : ''));
    } else {
      const options = sp.type === 'enum' ? sp.options.map(o => [o, o]) : [['true', 'On'], ['false', 'Off']];
      const mk = (name, val) => {
        const s = App.el('select', { class: P + '-sel', 'aria-label': label + ' range ' + name });
        options.forEach(([v, t]) => s.append(App.el('option', { value: v }, t)));
        s.value = String(val);
        return s;
      };
      const conv = v => (sp.type === 'bool' ? v === 'true' : v);
      lowEl = mk('from', b.low); highEl = mk('to', b.high);
      const commit = () => onCommit({ low: conv(lowEl.value), high: conv(highEl.value) });
      lowEl.addEventListener('change', commit); highEl.addEventListener('change', commit);
      wrap.append(App.el('span', { class: P + '-lbl' }, 'Off at'), lowEl, App.el('span', { class: P + '-lbl' }, 'full at'), highEl);
    }
    return { wrap, lowEl, highEl, spec: sp };
  }

  function makeBindingRow(b0) {
    let cur = b0;
    const sp = App.spec(b0.param);
    const label = sp ? sp.label : b0.param;
    const d = L.describe(b0.source);
    const row = App.el('div', { class: P + '-brow' });

    // sentence
    const head = App.el('div', { class: P + '-bhead' });
    const from = App.el('div', { class: P + '-bsrc' },
      App.el('span', { class: P + '-bname' }, d.label),
      App.el('span', { class: P + '-bsub' }, d.familyLabel + ' · ', App.el('code', { class: P + '-raw mono' }, b0.source)));
    const to = App.el('div', { class: P + '-bdst' },
      App.el('span', { class: P + '-bname' }, label),
      App.el('span', { class: P + '-bsub' }, sp ? (sp.group || '') : 'unknown control'));
    const delBtn = App.el('button', { class: 'btn sm bad ' + P + '-del', type: 'button', title: 'Remove this link', 'aria-label': 'Remove link ' + d.label + ' to ' + label }, 'Remove');
    delBtn.addEventListener('click', () => removeBinding(cur));
    head.append(from, App.el('span', { class: P + '-arrow', 'aria-hidden': 'true' }, '→'), to, delBtn);

    // live meters: what the source is doing now and what the control receives
    const mkMeter = (name) => {
      const bar = App.el('i'); const val = App.el('span', { class: P + '-mval mono' }, '—');
      const meter = App.el('div', { class: 'meter ' + P + '-mini' }, bar);
      return { el: App.el('div', { class: P + '-mrow' }, App.el('span', { class: P + '-mname dim' }, name), meter, val), bar, val };
    };
    const srcM = mkMeter('Source'), outM = mkMeter('Result');
    const meters = App.el('div', { class: P + '-bmeters' }, srcM.el, outM.el);

    // range
    const commitRange = patch => {
      if (same(patch.low, cur.low) && same(patch.high, cur.high)) return;   // nothing changed: do not rewrite the show
      if (patch.low === cur.low && patch.high === cur.high) return;
      editBinding(cur, t => { t.low = patch.low; t.high = patch.high; });
    };
    const re = makeRangeEditor(b0, label, commitRange);
    const invBtn = App.el('button', { class: 'btn sm ' + P + '-inv', type: 'button', 'aria-pressed': 'false', title: 'Swap the two ends: the control goes down when the source goes up' }, '⇅ Invert');
    invBtn.addEventListener('click', () => editBinding(cur, t => { const x = t.low; t.low = t.high; t.high = x; }));
    const rbar = App.el('div', { class: P + '-rbar', 'aria-hidden': 'true' }, App.el('i', { class: P + '-rfill' }), App.el('b', { class: P + '-rmark' }));
    const ctl = App.el('div', { class: P + '-bctl' }, re.wrap, invBtn);

    // smoothing
    const smooth = App.el('select', { class: P + '-sel', 'aria-label': 'Smoothing for ' + label });
    L.SMOOTHING.forEach(s => smooth.append(App.el('option', { value: s.id }, s.label)));
    smooth.append(App.el('option', { value: 'custom' }, 'Custom'));
    smooth.addEventListener('change', () => {
      const s = L.SMOOTHING.find(x => x.id === smooth.value);
      if (!s) return;
      editBinding(cur, t => {
        const r = L.makeResponse({ threshold: (t.response || {}).threshold, curve: (t.response || {}).curve, attack: s.attack, release: s.release });
        if (Object.keys(r).length) t.response = r; else delete t.response;
      });
    });

    // fine tune (advanced)
    const resp = b0.response || {};
    const thInput = App.el('input', { type: 'number', min: '0', max: '1', step: '0.01', value: resp.threshold || 0, class: P + '-num', 'aria-label': 'Gate for ' + label });
    const atkInput = App.el('input', { type: 'number', min: '0', max: '5000', step: '1', value: resp.attack || 0, class: P + '-num', 'aria-label': 'Attack for ' + label });
    const relInput = App.el('input', { type: 'number', min: '0', max: '5000', step: '1', value: resp.release || 0, class: P + '-num', 'aria-label': 'Release for ' + label });
    const curveSel = App.el('select', { class: P + '-sel', 'aria-label': 'Curve for ' + label },
      App.el('option', { value: 'linear' }, 'Straight'), App.el('option', { value: 'smoothstep' }, 'Smooth'), App.el('option', { value: 'square' }, 'Square'));
    curveSel.value = resp.curve || 'linear';
    const commitResp = App.debounce(() => editBinding(cur, t => {
      const r = L.makeResponse({ threshold: parseFloat(thInput.value), attack: parseFloat(atkInput.value), release: parseFloat(relInput.value), curve: curveSel.value });
      if (Object.keys(r).length) t.response = r; else delete t.response;
    }), 250);
    [thInput, atkInput, relInput].forEach(el => { el.addEventListener('change', commitResp); el.addEventListener('input', commitResp); });
    curveSel.addEventListener('change', commitResp);
    const saveBtn = App.el('button', { class: 'btn sm', type: 'button', title: 'Keep a copy of this link in the current scene' }, 'Save to current scene');
    saveBtn.addEventListener('click', async () => {
      const doc = App.show();
      const sceneName = App.state.scene && App.state.scene.current;
      if (!sceneName) { App.toast('Launch a scene first, then save the link into it', 'warn'); return; }
      const scene = (doc.scenes || []).find(s => s.name === sceneName);
      if (!scene) { App.toast('Scene not found: ' + sceneName, 'warn'); return; }
      scene.bindings = scene.bindings || [];
      const copy = { source: cur.source, param: cur.param, low: cur.low, high: cur.high };
      if (cur.response) copy.response = Object.assign({}, cur.response);
      const idx = scene.bindings.findIndex(x => x.param === cur.param);
      if (idx >= 0) scene.bindings[idx] = copy; else scene.bindings.push(copy);
      if (await App.configure(doc)) App.toast('Link saved in scene ' + sceneName, 'ok');
    });
    const field = (name, ctrl, unit) => App.el('label', { class: P + '-ffield' }, App.el('span', { class: 'dim' }, name), ctrl, unit ? App.el('span', { class: 'dim' }, unit) : null);
    const fine = App.el('details', { class: P + '-fine advanced' },
      App.el('summary', {}, 'Fine tune'),
      App.el('div', { class: P + '-fgrid' },
        field('Ignore below', thInput, '%'), field('Rise time', atkInput, 'ms'), field('Fall time', relInput, 'ms'), field('Curve', curveSel),
        b0.param.startsWith('outputs.') ? null : saveBtn));

    const smoothWrap = App.el('label', { class: P + '-smooth' }, App.el('span', { class: 'dim' }, 'Smoothing'), smooth);
    ctl.append(smoothWrap);
    row.append(head, meters, ctl, re.spec && re.spec.type === 'number' ? rbar : null, fine);

    const enumText = v => (typeof v === 'boolean' ? (v ? 'On' : 'Off') : String(v));
    function update(b, st) {
      cur = b;
      const v = st.inputs ? st.inputs[b.source] : undefined;
      srcM.bar.style.width = v == null ? '0%' : pct(v);
      srcM.val.textContent = v == null ? 'no signal' : pctText(v);
      row.classList.toggle('nosig', v == null);
      const out = b.param.startsWith('outputs.') ? (st.outputValues || {})[b.param] : (st.values || {})[b.param];
      const spec = re.spec;
      if (out == null || !spec) { outM.bar.style.width = '0%'; outM.val.textContent = '—'; }
      else if (spec.type === 'number') {
        outM.bar.style.width = pct(L.norm(out, spec));
        outM.val.textContent = spec.min >= 0 && spec.max <= 1 ? Math.round(out * 100) + '%' : App.fmtValue(out, spec.min, spec.max, spec.step);
        rbar.querySelector('.' + P + '-rmark').style.left = pct(L.norm(out, spec));
      } else { outM.bar.style.width = '0%'; outM.val.textContent = enumText(out); }
      if (spec && spec.type === 'number') {
        const a = L.norm(b.low, spec), z = L.norm(b.high, spec);
        const fill = rbar.querySelector('.' + P + '-rfill');
        fill.style.left = (Math.min(a, z) * 100) + '%'; fill.style.width = (Math.abs(z - a) * 100) + '%';
      }
      invBtn.setAttribute('aria-pressed', String(L.isInverted(b)));
      invBtn.classList.toggle('on', L.isInverted(b));
      const ae = document.activeElement;
      const setIf = (el, val, isNum) => {
        if (!el || el === ae) return;
        if (isNum ? !same(el.value, val) : String(el.value) !== String(val)) el.value = val;
      };
      if (re.lowEl && !row.querySelector('.' + P + '-range').contains(ae)) {
        const n = spec && spec.type === 'number';
        setIf(re.lowEl, n ? b.low : String(b.low), n); setIf(re.highEl, n ? b.high : String(b.high), n);
      }
      const r = b.response || {};
      if (!fine.contains(ae)) {
        setIf(thInput, r.threshold || 0, true); setIf(atkInput, r.attack || 0, true); setIf(relInput, r.release || 0, true);
        setIf(curveSel, r.curve || 'linear');
      }
      setIf(smooth, L.smoothingOf(r));
    }
    return { row, update };
  }

  /* ---- live source card ---- */
  function makeSourceCard(id, onLink) {
    const d = L.describe(id);
    const card = App.el('div', { class: P + '-card' });
    const bar = App.el('i');
    const valEl = App.el('span', { class: P + '-val mono' }, '');
    const link = App.el('button', { class: 'btn sm ' + P + '-link', type: 'button', 'aria-label': 'Link ' + d.label + ' to a control' }, 'Link to…');
    link.addEventListener('click', () => onLink(id));
    card.append(
      App.el('div', { class: P + '-cardhead' },
        App.el('div', { class: P + '-cname' }, App.el('span', {}, d.label), App.el('code', { class: P + '-raw mono' }, id)), valEl),
      App.el('div', { class: 'meter ' + P + '-meter' }, bar),
      link);
    return { card, bar, valEl };
  }

  function emptyState(title, sub, ...buttons) {
    return App.el('div', { class: P + '-empty' },
      App.el('div', { class: P + '-emptyt' }, title),
      sub ? App.el('div', { class: P + '-emptysub dim' }, sub) : null,
      buttons.length ? App.el('div', { class: P + '-emptybtns' }, ...buttons) : null);
  }

  App.addCSS(`
  .${P}-panel{display:flex;flex-direction:column;gap:14px;max-width:1100px}
  .${P}-intro{font-size:calc(13.5px*var(--fs));color:var(--dim);line-height:1.5;margin:0}
  .${P}-intro b{color:var(--text);font-weight:600}
  .${P}-card-h{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .${P}-card-h .${P}-title{font-weight:700}
  .${P}-count{margin-left:auto;font-size:var(--t12);color:var(--dim)}
  .${P}-note{font-size:calc(12.5px*var(--fs));color:var(--dim);margin:2px 0 10px;line-height:1.45}
  .${P}-wait{display:none;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 14px;border-radius:var(--r);background:color-mix(in srgb,var(--accent) 10%,var(--panel2));border:1px solid var(--accent);box-shadow:0 0 24px -8px var(--accent)}
  .${P}-wait.on{display:flex}
  .${P}-wait .${P}-waitmsg{flex:1;min-width:200px;font-weight:600;display:flex;align-items:center;gap:10px}
  .${P}-spin{width:16px;height:16px;border-radius:50%;border:2px solid var(--line);border-top-color:var(--accent);display:inline-block;flex:none;animation:${P}-spin .8s linear infinite}
  @keyframes ${P}-spin{to{transform:rotate(360deg)}}
  .${P}-recipes{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px}
  .${P}-rec{display:flex;flex-direction:column;align-items:flex-start;gap:3px;text-align:left;padding:10px 12px;min-height:var(--touch);border-radius:var(--r-sm);background:var(--panel);border:1px solid var(--line);color:var(--text);cursor:pointer;font:inherit}
  .${P}-rec:hover{border-color:var(--line-soft);background:var(--hover)}
  .${P}-rec .${P}-rect{font-weight:600;display:flex;align-items:center;gap:8px;width:100%}
  .${P}-rec .${P}-rect em{margin-left:auto;font-style:normal;font-size:var(--t11);padding:1px 8px;border-radius:99px;border:1px solid var(--line);color:var(--dim)}
  .${P}-rec .${P}-rech{font-size:calc(11.5px*var(--fs));color:var(--dim);line-height:1.35}
  .${P}-rec.on{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,var(--panel))}
  .${P}-rec.on .${P}-rect em{color:var(--accent);border-color:var(--accent)}
  .${P}-rec.nosrc .${P}-rech::after{content:' (no signal yet)';color:var(--warn)}
  .${P}-learn{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
  .${P}-learn label{display:flex;align-items:center;gap:8px;font-size:calc(12.5px*var(--fs));color:var(--dim)}
  .${P}-sel{font-size:var(--t13);padding:6px 8px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px);min-height:var(--touch);max-width:100%}
  .${P}-learn .${P}-sel{min-width:170px}
  .${P}-bwrap{display:flex;flex-direction:column;gap:10px}
  .${P}-brow{display:flex;flex-direction:column;gap:9px;padding:11px 12px;background:var(--panel2);border:1px solid var(--line);border-radius:var(--r)}
  .${P}-brow.nosig{border-color:var(--line-soft)}
  .${P}-bhead{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .${P}-bsrc,.${P}-bdst{display:flex;flex-direction:column;min-width:0}
  .${P}-bname{font-size:var(--t15);font-weight:700}
  .${P}-bsub{font-size:calc(11.5px*var(--fs));color:var(--dim)}
  .${P}-raw{font-size:var(--t11);color:var(--dim);opacity:.85;word-break:break-all}
  .${P}-arrow{color:var(--accent);font-size:var(--t20)}
  .${P}-del{margin-left:auto}
  .${P}-bmeters{display:flex;flex-direction:column;gap:5px}
  .${P}-mrow{display:grid;grid-template-columns:54px 1fr 64px;align-items:center;gap:8px;font-size:var(--t12)}
  .${P}-mini{height:7px}
  .${P}-mval{text-align:right;color:var(--accent);font-size:var(--t12)}
  .${P}-brow.nosig .${P}-mrow:first-child .${P}-mval{color:var(--warn)}
  .${P}-bctl{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .${P}-range{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
  .${P}-lbl{font-size:var(--t12);color:var(--dim)}
  .${P}-num{width:78px;font-size:var(--t13);padding:6px 8px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px);min-height:var(--touch)}
  .${P}-rbar{position:relative;height:6px;border-radius:4px;background:var(--field);border:1px solid var(--line-soft);margin:1px 0}
  .${P}-rfill{position:absolute;top:0;bottom:0;background:color-mix(in srgb,var(--accent) 38%,transparent);border-radius:3px}
  .${P}-rmark{position:absolute;top:-3px;width:3px;height:12px;margin-left:-1px;border-radius:2px;background:var(--amber)}
  .${P}-smooth{display:flex;align-items:center;gap:8px;font-size:calc(12.5px*var(--fs))}
  .${P}-fine summary{cursor:pointer;font-size:calc(12.5px*var(--fs));color:var(--dim);padding:6px 0;min-height:32px}
  .${P}-fgrid{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;padding:4px 0}
  .${P}-ffield{display:flex;align-items:center;gap:7px;font-size:calc(12.5px*var(--fs))}
  .${P}-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
  .${P}-fam{border:1px solid var(--line-soft);border-radius:var(--r);padding:0 12px 12px;background:var(--bg2)}
  .${P}-fam>summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px;padding:10px 0;min-height:var(--touch);font-weight:600}
  .${P}-fam>summary::-webkit-details-marker{display:none}
  .${P}-fam>summary::before{content:'\\25B8';color:var(--dim);font-size:var(--t11);transition:transform .15s}
  .${P}-fam[open]>summary::before{transform:rotate(90deg)}
  .${P}-fam>summary small{font-weight:400;color:var(--dim)}
  .${P}-card{background:var(--panel2);border:1px solid var(--line);border-radius:var(--r);padding:10px 12px;display:flex;flex-direction:column;gap:8px;position:relative;overflow:hidden}
  .${P}-card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:linear-gradient(var(--accent),var(--magenta));opacity:.55}
  .${P}-cardhead{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
  .${P}-cname{display:flex;flex-direction:column;min-width:0;font-size:calc(13.5px*var(--fs));font-weight:600}
  .${P}-val{font-size:var(--t12);color:var(--accent)}
  .${P}-meter{height:8px}
  .${P}-link{align-self:flex-start}
  .${P}-empty{display:flex;flex-direction:column;align-items:center;text-align:center;gap:8px;padding:26px 20px;border:1px dashed var(--line);border-radius:var(--r);background:var(--panel2)}
  .${P}-emptyt{font-size:var(--t15);font-weight:600}
  .${P}-emptysub{font-size:calc(12.5px*var(--fs));max-width:460px;line-height:1.5}
  .${P}-emptybtns{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin-top:4px}
  .${P}-simbody{display:flex;flex-direction:column;gap:12px;padding-top:8px}
  .${P}-simrow{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
  .${P}-simrow input[type=text]{flex:1;min-width:200px;font-family:var(--mono);font-size:var(--t13);padding:8px 10px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px);min-height:var(--touch)}
  .${P}-simrow input[type=text].bad{border-color:var(--bad);box-shadow:0 0 0 1px var(--bad)}
  .${P}-simrow input[type=range]{flex:1;min-width:160px;accent-color:var(--accent);min-height:var(--touch)}
  .${P}-simval{font-family:var(--mono);font-size:var(--t13);color:var(--accent);min-width:44px;text-align:right}
  .${P}-hint{font-size:var(--t12);color:var(--dim)}
  .${P}-det>summary{cursor:pointer;font-weight:600;min-height:var(--touch);display:flex;align-items:center;gap:8px;list-style:none}
  .${P}-det>summary::-webkit-details-marker{display:none}
  .${P}-det>summary::before{content:'\\25B8';color:var(--dim);font-size:var(--t11);transition:transform .15s}
  .${P}-det[open]>summary::before{transform:rotate(90deg)}
  dialog.${P}-dlg{width:min(520px,calc(100vw - 24px));max-height:min(80vh,640px);padding:16px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
  dialog.${P}-dlg[open]{display:flex;flex-direction:column;gap:10px}
  dialog.${P}-dlg::backdrop{background:var(--scrim,#000b)}
  .${P}-dlgh{display:flex;align-items:center;gap:10px}
  .${P}-dlgh h3{margin:0;font-size:var(--t16);flex:1}
  .${P}-search{width:100%;min-height:var(--touch);font-size:var(--t14);padding:8px 10px}
  .${P}-plist{overflow:auto;display:flex;flex-direction:column;gap:3px;min-height:120px}
  .${P}-pgroup{font-size:var(--t11);letter-spacing:.12em;text-transform:uppercase;color:var(--dim);margin:10px 0 4px}
  .${P}-pitem{display:flex;align-items:center;gap:8px;text-align:left;padding:8px 10px;min-height:var(--touch);border-radius:var(--r-sm);border:1px solid transparent;background:var(--panel2);color:var(--text);font:inherit;cursor:pointer}
  .${P}-pitem:hover,.${P}-pitem:focus-visible{border-color:var(--accent)}
  .${P}-pitem small{margin-left:auto;color:var(--dim)}
  @media (max-width:760px){
    .${P}-grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}
    .${P}-recipes{grid-template-columns:1fr}
    .${P}-del{margin-left:0}
    .${P}-arrow{transform:rotate(90deg)}
    .${P}-bhead{flex-direction:column;align-items:flex-start;gap:4px}
    .${P}-bhead .${P}-del{align-self:flex-end;margin-top:-34px}
    .${P}-mrow{grid-template-columns:50px 1fr 58px}
  }
  `);

  App.panel({
    id: 'inputs',
    title: 'Inputs',
    icon: '🎚',
    order: 30,

    init(root) {
      const rootEl = App.el('div', { class: P + '-panel' });
      const S = { rows: new Map(), cards: new Map(), fams: new Map(), famOpen: new Map(), learn: null, recipes: new Map(), bsig: null, ssig: null };

      rootEl.append(App.el('p', { class: P + '-intro' },
        App.el('b', {}, 'A source moves a control. '),
        'A source is a knob, the bass of the music, the beat or a slow wave; a control is something like Level or Hue. Pick a quick link, or use Learn and move a knob.'));

      // ---- waiting banner (shared by Learn and the knob mapping) ----
      const waitMsg = App.el('span', { class: P + '-waitmsg', role: 'status' });
      const waitCancel = App.el('button', { class: 'btn sm', type: 'button' }, 'Cancel');
      const wait = App.el('div', { class: P + '-wait' }, waitMsg, waitCancel);

      // ---- quick links ----
      const recCard = App.el('div', { class: 'card' });
      const recGrid = App.el('div', { class: P + '-recipes' });
      const knobBtn = App.el('button', { class: P + '-rec', type: 'button' },
        App.el('span', { class: P + '-rect' }, 'Knobs 1–4', App.el('em', {}, 'Learn')),
        App.el('span', { class: P + '-rech' }, 'Move four MIDI knobs, one after the other, to control Knob 1 to Knob 4.'));
      recCard.append(
        App.el('div', { class: P + '-card-h' }, App.el('span', { class: P + '-title' }, 'Quick links')),
        App.el('div', { class: P + '-note' }, 'One tap links a source to a control. Tap again to remove it.'),
        recGrid);

      // ---- learn ----
      const learnCard = App.el('div', { class: 'card' });
      const learnSel = App.el('select', { class: P + '-sel ' + P + '-learnsel', 'aria-label': 'Control to learn' });
      const listenSel = App.el('select', { class: P + '-sel', 'aria-label': 'Listen to' },
        App.el('option', { value: 'any' }, 'Anything'), App.el('option', { value: 'midi' }, 'MIDI and gamepad'), App.el('option', { value: 'audio' }, 'Sound'));
      const learnBtn = App.el('button', { class: 'btn pri', type: 'button' }, '⚡ Learn');
      learnCard.append(
        App.el('div', { class: P + '-card-h' }, App.el('span', { class: P + '-title' }, 'Learn')),
        App.el('div', { class: P + '-note' }, 'Choose the control, press Learn, then move a knob or make a sound: the first thing that moves gets linked to it.'),
        App.el('div', { class: P + '-learn' },
          App.el('label', {}, 'Control', learnSel), App.el('label', {}, 'Listen to', listenSel), learnBtn));

      // ---- links ----
      const bindCard = App.el('div', { class: 'card' });
      const bindCount = App.el('span', { class: P + '-count' }, '');
      const bindBody = App.el('div');
      bindCard.append(App.el('div', { class: P + '-card-h' }, App.el('span', { class: P + '-title' }, 'Active links'), bindCount), bindBody);

      // ---- live sources ----
      const monCard = App.el('div', { class: 'card' });
      const monCount = App.el('span', { class: P + '-count' }, '');
      const monBody = App.el('div', { style: { display: 'flex', flexDirection: 'column', gap: '10px' } });
      monCard.append(
        App.el('div', { class: P + '-card-h' }, App.el('span', { class: P + '-title' }, 'Live sources'), monCount),
        App.el('div', { class: P + '-note' }, 'Everything that is sending a signal right now. Press “Link to…” to move a control with it.'),
        monBody);

      // ---- simulator ----
      const simSel = App.el('select', { class: P + '-sel', 'aria-label': 'Source to simulate' });
      const addGroup = (label, items) => {
        const g = App.el('optgroup', { label });
        items.forEach(([v, t]) => g.append(App.el('option', { value: v }, t)));
        simSel.append(g);
      };
      addGroup('Sound', [['audio.bass', 'Bass'], ['audio.mid', 'Mids'], ['audio.high', 'Treble'], ['audio.beat', 'Beat'], ['audio.rms', 'Volume']]);
      addGroup('MIDI', [1, 2, 3, 4, 5, 6, 7, 8].map(n => ['midi.cc.1.' + n, 'MIDI knob ' + n]).concat([['midi.note.1.36', 'MIDI pad (note 36)']]));
      addGroup('Other', [['osc.fader1', 'OSC fader 1'], ['gpio.3', 'Button on pin 3'], ['pad.a.0', 'Gamepad axis 0'], ['lfo.1', 'Slow wave 1'], ['__other', 'Other (type the id)…']]);
      const simText = App.el('input', { type: 'text', placeholder: 'midi.cc.1.7 · audio.b3 · osc.beat', 'aria-label': 'Source id', spellcheck: false, style: { display: 'none' } });
      const simRange = App.el('input', { type: 'range', min: '0', max: '1', step: '0.01', value: '0', 'aria-label': 'Simulated value' });
      const simVal = App.el('span', { class: P + '-simval' }, '0%');
      const simSendBtn = App.el('button', { class: 'btn sm', type: 'button', title: 'Send the slider value once' }, 'Send');
      const simPulse = App.el('button', { class: 'btn sm', type: 'button', title: 'Send 100% and drop back to 0%' }, 'Pulse');
      const simDet = App.el('details', { class: 'card ' + P + '-det' },
        App.el('summary', {}, 'No hardware? Simulate one'),
        App.el('div', { class: P + '-simbody' },
          App.el('div', { class: P + '-hint' }, 'Pick a source and drag the slider: it appears in Live sources as if it were real, so you can try links and rules without a controller. It stays listed for 10 seconds after the last move.'),
          App.el('div', { class: P + '-simrow' }, simSel, simText),
          App.el('div', { class: P + '-simrow' }, simRange, simVal, simSendBtn, simPulse)));

      // ---- control picker dialog ----
      const pSearch = App.el('input', { type: 'search', class: P + '-search', placeholder: 'Search controls (Level, Hue, Glow...)', 'aria-label': 'Search controls' });
      const pList = App.el('div', { class: P + '-plist' });
      const pTitle = App.el('h3', {}, 'Link to…');
      const pClose = App.el('button', { class: 'btn sm', type: 'button' }, 'Close');
      const dlg = App.el('dialog', { class: 'dlg ' + P + '-dlg', 'aria-label': 'Choose a control' },
        App.el('div', { class: P + '-dlgh' }, pTitle, pClose), pSearch, pList);
      pClose.addEventListener('click', () => dlg.close());
      dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });

      rootEl.append(wait, recCard, learnCard, bindCard, monCard, simDet, dlg);
      root.append(rootEl);

      // ---- picker ----
      let pickSource = null;
      const fillPicker = () => {
        const q = pSearch.value.trim().toLowerCase();
        pList.textContent = '';
        const bindings = (App.state.show && App.state.show.bindings) || [];
        let shown = 0;
        for (const [group, params] of groupedParams(bindableParams())) {
          const items = params.filter(p => !q || labelOf(p).toLowerCase().includes(q) || group.toLowerCase().includes(q) || p.toLowerCase().includes(q));
          if (!items.length) continue;
          pList.append(App.el('div', { class: P + '-pgroup' }, group));
          for (const p of items) {
            const b = bindings.find(x => x.param === p);
            const btn = App.el('button', { class: P + '-pitem', type: 'button', 'data-param': p },
              labelOf(p), b ? App.el('small', {}, b.source === pickSource ? 'linked' : 'now: ' + L.describe(b.source).label) : null);
            btn.addEventListener('click', async () => {
              dlg.close();
              await App.bind(pickSource, p) && App.toast('Linked: ' + L.describe(pickSource).label + ' → ' + labelOf(p), 'ok');
            });
            pList.append(btn); shown++;
          }
        }
        if (!shown) pList.append(App.el('div', { class: P + '-hint' }, 'No control matches “' + pSearch.value + '”.'));
      };
      pSearch.addEventListener('input', fillPicker);
      const openPicker = src => {
        pickSource = src;
        pTitle.textContent = 'Link “' + L.describe(src).label + '” to…';
        pSearch.value = '';
        fillPicker();
        dlg.showModal();
        pSearch.focus();
      };

      // ---- learn ----
      const stopLearn = () => {
        if (S.learn) { clearInterval(S.learn.timer); S.learn = null; }
        wait.classList.remove('on'); learnBtn.disabled = false; knobBtn.disabled = false;
      };
      const accepts = (filter, src) => filter === 'any' || (filter === 'midi' && (src.startsWith('midi.') || src.startsWith('pad.')))
        || (filter === 'audio' && src.startsWith('audio.')) || (filter === 'knob' && src.startsWith('midi.cc.'));
      const showWait = () => {
        waitMsg.textContent = '';
        waitMsg.append(App.el('span', { class: P + '-spin' }), S.learn.text + ' ');
        S.learn.left = App.el('span', { class: 'dim' }, '');
        waitMsg.append(S.learn.left);
        wait.classList.add('on'); learnBtn.disabled = true; knobBtn.disabled = true;
      };
      /* Start waiting for a source: onSource(src) runs when an accepted one moves. */
      const beginLearn = (text, filter, onSource) => {
        if (S.learn) { clearInterval(S.learn.timer); }
        S.learn = { text, filter, start: Date.now(), starting: true };
        const me = S.learn;
        const tick = () => {
          const left = Math.max(0, LEARN_SECONDS - Math.floor((Date.now() - me.start) / 1000));
          if (me.left) me.left.textContent = '(' + left + ' s left)';
          if (left <= 0 && S.learn === me) { App.learn.cancel(); stopLearn(); App.toast('Nothing moved: Learn stopped', 'warn'); }
        };
        me.timer = setInterval(tick, 500);
        const arm = () => App.learn.start(src => {
          if (S.learn !== me) return;
          if (!accepts(filter, src)) { me.starting = true; arm(); me.starting = false; return; }
          clearInterval(me.timer); S.learn = null; wait.classList.remove('on'); learnBtn.disabled = false; knobBtn.disabled = false;
          onSource(src);
        });
        arm(); me.starting = false;
        showWait(); tick();
      };
      App.on('learn', on => {
        // Another panel (or a cancel) took the learn slot: drop our banner.
        if (on && S.learn && !S.learn.starting) stopLearn();
      });
      waitCancel.addEventListener('click', () => { App.learn.cancel(); stopLearn(); });

      learnBtn.addEventListener('click', () => {
        const p = learnSel.value; if (!p) { App.toast('Choose a control first', 'bad'); return; }
        beginLearn('Waiting for a control to move… for “' + labelOf(p) + '”.', listenSel.value, src => setBinding({ source: src, param: p, ...rangeOf(p) }, 'Learned'));
      });

      /* The full range of a control, as binding fields. */
      const rangeOf = p => { const b = L.recipeBinding({ source: '', param: p }, App.spec(p)); return { low: b.low, high: b.high }; };

      const mapKnobs = (i, used) => {
        const params = L.KNOB_PARAMS.filter(p => App.spec(p));
        if (i >= params.length) { App.toast('All ' + params.length + ' knobs are linked', 'ok'); return; }
        beginLearn('Knob ' + (i + 1) + ' of ' + params.length + ': move the MIDI knob you want for “' + labelOf(params[i]) + '”.', 'knob', async src => {
          if (used.includes(src)) { App.toast('That knob is already used: move a different one', 'warn'); mapKnobs(i, used); return; }
          await setBinding({ source: src, param: params[i], ...rangeOf(params[i]) }, 'Linked');
          mapKnobs(i + 1, used.concat(src));
        });
      };
      knobBtn.addEventListener('click', () => mapKnobs(0, []));
      if (App.spec('mando1')) recGrid.append(knobBtn);

      // ---- recipes ----
      async function ensureLfo() {
        const t = App.show().tempo || {};
        const lfos = (t.lfos || []).slice();
        if (t.enabled && lfos.some(l => l.id === 1)) return true;
        if (!lfos.some(l => l.id === 1)) lfos.push({ id: 1, wave: 'sine', beats: 8 });
        const r = await App.post('/api/tempo', { action: 'configure', tempo: Object.assign({}, t, { enabled: true, lfos }) });
        if (r) App.toast('Slow wave 1 switched on (tempo clock enabled)', 'ok');
        return !!r;
      }
      async function toggleRecipe(r) {
        if (r.active) {
          const had = ((App.state.show.bindings) || []).find(x => x.param === r.param);
          if (had) removeBinding(had);
          return;
        }
        if (r.needsLfo && !(await ensureLfo())) return;
        setBinding(L.recipeBinding(r, App.spec(r.param)));
      }
      const syncRecipes = (st) => {
        const list = L.recipeStates((st.show && st.show.bindings) || [], p => !!App.spec(p));
        const ids = list.map(r => r.id).join();
        if (S.recipeIds !== ids) {
          S.recipeIds = ids;
          for (const e of S.recipes.values()) e.btn.remove();
          S.recipes.clear();
          for (const r of list) {
            const em = App.el('em', {}, 'Off');
            const btn = App.el('button', { class: P + '-rec', type: 'button', 'aria-pressed': 'false', 'data-recipe': r.id },
              App.el('span', { class: P + '-rect' }, r.title, em), App.el('span', { class: P + '-rech' }, r.hint));
            const entry = { btn, em, r };
            btn.addEventListener('click', () => toggleRecipe(entry.r));
            S.recipes.set(r.id, entry);
            recGrid.insertBefore(btn, knobBtn.parentNode === recGrid ? knobBtn : null);
          }
        }
        for (const r of list) {
          const e = S.recipes.get(r.id); e.r = r;
          e.btn.classList.toggle('on', r.active);
          e.btn.setAttribute('aria-pressed', String(r.active));
          e.btn.classList.toggle('nosrc', !r.active && !r.needsLfo && st.inputs && !(r.source in st.inputs));
          const t = r.active ? 'On' : 'Off';
          if (e.em.textContent !== t) e.em.textContent = t;
          e.btn.title = r.taken ? 'This control is currently moved by ' + L.describe(r.taken).label + '; this link will replace it' : '';
        }
      };

      // ---- simulator ----
      let simSent = 0;
      const simId = () => (simSel.value === '__other' ? simText.value.trim() : simSel.value);
      const simSend = (value, force) => {
        const src = simId();
        if (!L.isSource(src)) { simText.classList.add('bad'); if (force) App.toast('That is not a valid source id', 'bad'); return; }
        simText.classList.remove('bad');
        App.input(src, clamp(value, 0, 1));
      };
      simSel.addEventListener('change', () => { simText.style.display = simSel.value === '__other' ? '' : 'none'; });
      simRange.addEventListener('input', () => {
        const v = num(simRange.value, 0);
        simVal.textContent = Math.round(v * 100) + '%';
        const now = Date.now();
        if (now - simSent > 70) { simSent = now; simSend(v, false); }
      });
      simRange.addEventListener('change', () => simSend(num(simRange.value, 0), true));
      simSendBtn.addEventListener('click', () => simSend(num(simRange.value, 0), true));
      simPulse.addEventListener('click', () => { simSend(1, true); setTimeout(() => simSend(0, false), 180); });

      // ---- render pieces ----
      let paramSig = '';
      const fillLearn = params => {
        const sig = params.map(p => p + '\u0001' + labelOf(p)).join();
        if (sig === paramSig) return;
        paramSig = sig;
        const prev = learnSel.value;
        learnSel.textContent = '';
        for (const [group, list] of groupedParams(params)) {
          const og = App.el('optgroup', { label: group });
          list.forEach(p => og.append(App.el('option', { value: p }, labelOf(p))));
          learnSel.append(og);
        }
        learnSel.value = params.includes(prev) ? prev : (params.includes('level') ? 'level' : params[0]);
      };

      const goDevices = () => App.select('devices');
      const buildEmptySources = () => emptyState('Nothing is sending signals yet',
        'Turn on Sound or MIDI in Devices, or simulate a source to try things out.',
        App.el('button', { class: 'btn pri', type: 'button', onclick: goDevices }, 'Open Devices'),
        App.el('button', { class: 'btn', type: 'button', onclick: () => { simDet.open = true; simDet.scrollIntoView({ block: 'center' }); simRange.focus(); } }, 'Try the simulator'));

      function syncSources(inputs) {
        const ids = Object.keys(inputs);
        const sig = ids.slice().sort().join();
        monCount.textContent = ids.length + (ids.length === 1 ? ' source active' : ' sources active');
        if (sig !== S.ssig) {
          S.ssig = sig;
          for (const id of Array.from(S.cards.keys())) if (!(id in inputs)) { S.cards.get(id).card.remove(); S.cards.delete(id); }
          if (!ids.length) {
            for (const f of S.fams.values()) f.remove();
            S.fams.clear();
            if (!S.empty) { S.empty = buildEmptySources(); monBody.append(S.empty); }
          } else {
            if (S.empty) { S.empty.remove(); S.empty = null; }
            const groups = L.groupSources(ids);
            for (const [fid, el] of Array.from(S.fams)) if (!groups.some(g => g.family.id === fid)) { el.remove(); S.fams.delete(fid); }
            for (const g of groups) {
              let det = S.fams.get(g.family.id);
              if (!det) {
                det = App.el('details', { class: P + '-fam' + (g.family.advanced ? ' advanced' : '') }, App.el('summary', {}), App.el('div', { class: P + '-grid' }));
                det.open = S.famOpen.has(g.family.id) ? S.famOpen.get(g.family.id) : !g.family.advanced;
                det.addEventListener('toggle', () => S.famOpen.set(g.family.id, det.open));
                S.fams.set(g.family.id, det);
              }
              const sum = det.firstChild;
              sum.textContent = '';
              sum.append(g.family.label, App.el('small', {}, g.ids.length + (g.ids.length === 1 ? ' source' : ' sources')));
              const grid = det.lastChild;
              g.ids.forEach((id, i) => {
                let c = S.cards.get(id);
                if (!c) { c = makeSourceCard(id, openPicker); S.cards.set(id, c); }
                if (grid.children[i] !== c.card) grid.insertBefore(c.card, grid.children[i] || null);
              });
              monBody.append(det);   // keeps the family order (re-appending moves the node)
            }
          }
        }
        for (const id of ids) { const c = S.cards.get(id); if (c) { c.bar.style.width = pct(inputs[id]); c.valEl.textContent = pctText(inputs[id]); } }
      }

      function syncBindings(st) {
        const list = (st.show && st.show.bindings) || [];
        bindCount.textContent = list.length + (list.length === 1 ? ' link' : ' links');
        const sig = list.map(b => b.source + '\u0001' + b.param + '\u0001' + labelOf(b.param)).join('\u0002');   // a renamed output rebuilds its row
        if (sig !== S.bsig) {
          S.bsig = sig;
          bindBody.textContent = '';
          S.rows.clear();
          if (!list.length) {
            bindBody.append(emptyState('No links yet', 'Tap a quick link above, press Learn and move a knob, or use “Link to…” on a live source below.'));
          } else {
            const wrap = App.el('div', { class: P + '-bwrap' });
            for (const b of list) { const r = makeBindingRow(b); S.rows.set(b.source + '\u0001' + b.param, r); wrap.append(r.row); }
            bindBody.append(wrap);
          }
        }
        for (const b of list) { const r = S.rows.get(b.source + '\u0001' + b.param); if (r) r.update(b, st); }
      }

      function render(state) {
        if (!state) return;
        fillLearn(bindableParams());
        syncRecipes(state);
        syncBindings(state);
        syncSources(state.inputs || {});
      }

      this.render = render;
      return { render };
    }
  });
})();
