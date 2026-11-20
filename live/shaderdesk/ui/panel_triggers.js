/* ui/panel_triggers.js — panel "Disparadores" de Shaderdesk */
(() => {
  'use strict';

  const P = 'trg'; // prefijo de clase único del panel

  App.addCSS(`
    .${P}-wrap{display:flex;flex-direction:column;gap:14px;padding:2px}
    .${P}-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    .${P}-title{font-size:15px;font-weight:700;letter-spacing:.02em;display:flex;align-items:center;gap:8px}
    .${P}-title .ic{color:var(--accent);font-size:18px}
    .${P}-count{font-family:var(--mono);font-size:12px;color:var(--dim);background:var(--panel2);border:1px solid var(--line);padding:4px 10px;border-radius:999px}
    .${P}-count b{color:var(--text)}
    .${P}-err{display:flex;align-items:center;gap:8px;background:color-mix(in srgb,var(--warn) 14%,var(--panel));border:1px solid var(--warn);color:var(--warn);padding:8px 12px;border-radius:var(--r);font-size:12.5px}
    .${P}-err .ic{font-size:14px}
    .${P}-list{display:flex;flex-direction:column;gap:12px}
    .${P}-card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 14px 12px;position:relative;overflow:hidden;transition:border-color .3s,box-shadow .3s,background .3s}
    .${P}-card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--line);transition:background .3s}
    .${P}-card.on::before{background:var(--accent)}
    .${P}-card.hit{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent),0 0 26px -6px var(--accent);background:color-mix(in srgb,var(--accent) 8%,var(--panel))}
    .${P}-card.off{opacity:.62}
    .${P}-card.off::before{background:var(--dim)}
    .${P}-top{display:flex;align-items:center;gap:10px;margin-bottom:12px}
    .${P}-sw{position:relative;display:inline-flex;align-items:center;cursor:pointer;flex:none}
    .${P}-sw input{position:absolute;opacity:0;width:0;height:0}
    .${P}-sw .tk{width:38px;height:21px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);position:relative;transition:background .2s,border-color .2s}
    .${P}-sw .tk::after{content:'';position:absolute;top:2px;left:2px;width:15px;height:15px;border-radius:50%;background:var(--dim);transition:transform .2s,background .2s}
    .${P}-sw input:checked + .tk{background:color-mix(in srgb,var(--accent) 30%,var(--panel2));border-color:var(--accent)}
    .${P}-sw input:checked + .tk::after{transform:translateX(17px);background:var(--accent)}
    .${P}-name{flex:1;min-width:80px;background:var(--panel2);border:1px solid var(--line);color:var(--text);border-radius:8px;padding:7px 10px;font-size:13.5px;font-weight:600}
    .${P}-name:focus{outline:none;border-color:var(--accent)}
    .${P}-x{flex:none;width:28px;height:28px;border-radius:8px;background:transparent;border:1px solid var(--line);color:var(--dim);cursor:pointer;font-size:14px;line-height:1;transition:.15s}
    .${P}-x:hover{color:var(--bad);border-color:var(--bad);background:color-mix(in srgb,var(--bad) 12%,transparent)}
    .${P}-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
    .${P}-blk{background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
    .${P}-lbl{font-size:10.5px;text-transform:uppercase;letter-spacing:.09em;color:var(--dim);margin-bottom:8px;display:flex;align-items:center;gap:6px}
    .${P}-lbl .tag{font-family:var(--mono);text-transform:none;letter-spacing:0;color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,transparent);padding:1px 6px;border-radius:5px;font-size:10px}
    .${P}-row{display:flex;align-items:center;gap:8px;margin-top:8px}
    .${P}-row:first-child{margin-top:0}
    .${P}-sel,.${P}-inp{background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:8px;padding:7px 9px;font-size:12.5px;font-family:inherit}
    .${P}-sel:focus,.${P}-inp:focus{outline:none;border-color:var(--accent)}
    .${P}-sel{cursor:pointer}
    .${P}-inp{width:100%}
    .${P}-inp.num{width:74px;text-align:right;font-family:var(--mono)}
    .${P}-inp.bad{border-color:var(--bad);box-shadow:0 0 0 1px var(--bad)}
    .${P}-srcrow{display:flex;gap:6px}
    .${P}-srcrow .${P}-sel{flex:1;min-width:0}
    .${P}-learn{flex:none;width:34px;height:34px;border-radius:8px;background:var(--panel);border:1px solid var(--line);color:var(--accent);cursor:pointer;font-size:15px;transition:.15s}
    .${P}-learn:hover{border-color:var(--accent)}
    .${P}-learn.on{background:color-mix(in srgb,var(--accent) 22%,var(--panel));border-color:var(--accent);animation:${P}-pulse 1s infinite}
    @keyframes ${P}-pulse{0%,100%{box-shadow:0 0 0 0 color-mix(in srgb,var(--accent) 55%,transparent)}50%{box-shadow:0 0 0 6px transparent}}
    .${P}-hint{font-size:11px;color:var(--dim);margin-top:7px;font-family:var(--mono)}
    .${P}-hint.on{color:var(--accent)}
    .${P}-slider{flex:1;accent-color:var(--accent);height:4px;cursor:pointer}
    .${P}-val{font-family:var(--mono);font-size:12px;color:var(--accent);min-width:38px;text-align:right}
    .${P}-act{display:flex;flex-direction:column;gap:8px}
    .${P}-act .${P}-sel{width:100%}
    .${P}-foot{display:flex;align-items:center;gap:10px;margin-top:12px;padding-top:12px;border-top:1px solid var(--line);flex-wrap:wrap}
    .${P}-chip{display:inline-flex;align-items:center;gap:7px;background:var(--panel2);border:1px solid var(--line);border-radius:999px;padding:5px 11px;font-size:12px}
    .${P}-chip .n{font-family:var(--mono);color:var(--accent);font-weight:700}
    .${P}-chip .t{color:var(--dim);font-family:var(--mono);font-size:11px}
    .${P}-btns{display:flex;gap:8px;margin-left:auto}
    .${P}-btns .btn{padding:6px 12px;font-size:12px}
    .${P}-empty{border:1.5px dashed var(--line);border-radius:var(--r);padding:34px 24px;text-align:center;background:color-mix(in srgb,var(--panel) 40%,transparent)}
    .${P}-empty .big{font-size:34px;margin-bottom:10px;opacity:.7}
    .${P}-empty h3{margin:0 0 6px;font-size:15px}
    .${P}-empty p{margin:0 auto 18px;max-width:440px;color:var(--dim);font-size:13px;line-height:1.5}
    .${P}-tpl{display:flex;flex-direction:column;gap:8px;align-items:center}
    .${P}-tpl .btn{max-width:340px;text-align:left}
    .${P}-tpl .btn small{display:block;color:var(--dim);font-size:11px;margin-top:2px;font-weight:400}
    @media (max-width:760px){
      .${P}-grid{grid-template-columns:1fr}
      .${P}-btns{margin-left:0;width:100%}
      .${P}-btns .btn{flex:1}
      .${P}-top{flex-wrap:wrap}
    }
  `);

  const SRC_RE = /^(midi\.(cc|note)\.\d+\.\d+|midi\.pitch\.\d+|audio\.(rms|level|bass|mid|high|beat|bpm)|clock\.(beat|bar)|lfo\.[1-4]|osc\.[\w\/.-]+|gpio\.\d+)$/;
  const COND = [
    { t: 'rise', l: 'sube de' },
    { t: 'fall', l: 'baja de' },
    { t: 'above', l: 'por encima de' },
    { t: 'below', l: 'por debajo de' },
    { t: 'every', l: 'cada N pulsos' }
  ];
  const ACT = [
    { t: 'scene', l: 'Lanzar escena' },
    { t: 'set', l: 'Ajustar parámetro' },
    { t: 'shader', l: 'Cambiar shader' },
    { t: 'layer', l: 'Mostrar / ocultar deck' },
    { t: 'object', l: 'Cambiar objeto' },
    { t: 'image', l: 'Cambiar imagen' },
    { t: 'text', l: 'Mostrar texto' }
  ];

  const clamp = App.clamp;
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : d; };
  const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const srcLabel = s => {
    if (!s) return '—';
    if (s.startsWith('midi.cc.')) return 'MIDI CC ' + s.split('.').slice(2).join('.');
    if (s.startsWith('midi.note.')) return 'MIDI Nota ' + s.split('.').slice(2).join('.');
    if (s.startsWith('midi.pitch.')) return 'MIDI Pitch ' + s.split('.').slice(2).join('');
    if (s.startsWith('audio.')) return 'Audio · ' + s.slice(6);
    if (s.startsWith('gpio.')) return 'GPIO ' + s.slice(5);
    if (s.startsWith('osc.')) return 'OSC ' + s.slice(4);
    return s;
  };

  let root = null;
  let cards = new Map();      // id -> refs
  let order = [];             // ids en orden de render
  let sig = '';               // firma estructural del servidor
  let dirty = false;          // hay edición local pendiente de guardar
  let shaders = [];           // [{id,title,author,cost,runnable}]
  let shadersLoaded = false;
  let learnId = null;         // id de la regla en modo aprender
  let prevCounts = {};        // id -> count anterior (para detectar hit)
  let seq = 0;

  const save = App.debounce(() => {
    if (!dirty) return;
    dirty = false;
    const rules = order.map(id => cards.get(id).rule);
    App.triggers(rules);
  }, 400);

  function nextId() {
    const used = new Set(order);
    let n = 1;
    while (used.has('r' + n)) n++;
    return 'r' + n;
  }

  function defaultRule() {
    const schema = App.state ? App.state.schema : {};
    const action = schema.hue ? { type: 'set', param: 'hue', value: 0.9 } : { type: 'text', value: 'KUBOSHOW' };
    return { id: nextId(), name: 'Nueva regla', enabled: true, source: 'audio.beat', cond: { type: 'rise', level: 0.5, n: 1 }, action, cooldown: 0, duration: 0 };
  }

  function normalize(r) {
    const schema = App.state ? App.state.schema : {};
    const c = r.cond || {};
    const a = r.action || {};
    const cond = { type: COND.some(x => x.t === c.type) ? c.type : 'rise' };
    if (cond.type !== 'every') cond.level = clamp(num(c.level, 0.5), 0, 1);
    else cond.n = Math.round(clamp(num(c.n, 1), 1, 64));
    const action = { type: ACT.some(x => x.t === a.type) ? a.type : 'set' };
    if (action.type === 'set') {
      const sp = schema[a.param];
      action.param = sp ? a.param : (schema.hue ? 'hue' : Object.keys(schema)[0] || 'hue');
      if (sp) {
        if (sp.type === 'number') action.value = clamp(num(a.value, sp.default), sp.min, sp.max);
        else if (sp.type === 'bool') action.value = !!a.value;
        else if (sp.type === 'enum') action.value = sp.options.includes(a.value) ? a.value : sp.options[0];
        else action.value = String(a.value == null ? '' : a.value).slice(0, sp.max_len || 64);
      } else action.value = a.value;
    } else if (action.type === 'shader') action.id = String(a.id || '');
    else if (action.type === 'layer') { action.layer = a.layer === 'deckB' ? 'deckB' : 'deckA'; action.show = !!a.show; }
    else if (action.type === 'object') action.name = String(a.name || '');
    else if (action.type === 'image' || action.type === 'scene') action.name = String(a.name || '');
    else if (action.type === 'text') action.value = String(a.value == null ? '' : a.value).slice(0, 64);
    return {
      id: String(r.id || nextId()).slice(0, 32),
      name: String(r.name == null ? '' : r.name).slice(0, 48),
      enabled: !!r.enabled,
      source: String(r.source || 'audio.beat'),
      cond, action,
      quantize: r.quantize === 'beat' ? 'beat' : 'off',
      cooldown: clamp(num(r.cooldown, 0), 0, 60),
      duration: clamp(num(r.duration, 0), 0, 60)
    };
  }

  function structSig(rules) {
    return JSON.stringify((rules || []).map(r => normalize(r)));
  }

  function sourceOptions() {
    const seen = [];
    const st = App.state;
    if (st && st.inputs) for (const k of Object.keys(st.inputs)) if (!seen.includes(k)) seen.push(k);
    return seen;
  }

  function condText(c) {
    const lab = (COND.find(x => x.t === c.type) || {}).l || c.type;
    if (c.type === 'every') return 'cada ' + Math.round(c.n || 1) + ' pulsos';
    return lab + ' ' + (Math.round((c.level == null ? 0.5 : c.level) * 100) / 100);
  }

  function actText(a) {
    const schema = App.state ? App.state.schema : {};
    switch (a.type) {
      case 'set': { const sp = schema[a.param]; return (sp ? sp.label : a.param) + ' → ' + a.value; }
      case 'shader': return 'shader → ' + (a.id || '—');
      case 'layer': return (a.show ? 'mostrar' : 'ocultar') + ' deck ' + (a.layer === 'deckB' ? 'B' : 'A');
      case 'object': return 'objeto → ' + (a.name || '—');
      case 'scene': return 'escena → ' + (a.name || '—');
      case 'image': return 'imagen → ' + (a.name || '—');
      case 'text': return 'texto → “' + (a.value || '') + '”';
      default: return a.type;
    }
  }

  function buildCard(rule) {
    const schema = App.state ? App.state.schema : {};
    const r = normalize(rule);

    const card = App.el('div', { class: P + '-card' });
    const top = App.el('div', { class: P + '-top' });
    const swWrap = App.el('label', { class: P + '-sw' });
    const sw = App.el('input', { type: 'checkbox' });
    swWrap.append(sw, App.el('span', { class: 'tk' }));
    const name = App.el('input', { class: P + '-name', type: 'text', maxlength: 48, value: r.name, placeholder: 'Nombre de la regla' });
    const x = App.el('button', { class: P + '-x', title: 'Quitar regla' }, '✕');
    top.append(swWrap, name, x);

    const grid = App.el('div', { class: P + '-grid' });

    // ---- bloque fuente / condición ----
    const srcBlk = App.el('div', { class: P + '-blk' });
    srcBlk.append(App.el('div', { class: P + '-lbl' }, 'Fuente', App.el('span', { class: 'tag' }, 'cuándo')));
    const srcRow = App.el('div', { class: P + '-srcrow' });
    const srcSel = App.el('select', { class: P + '-sel' });
    const learnBtn = App.el('button', { class: P + '-learn', title: 'Aprender fuente' }, '⚡');
    srcRow.append(srcSel, learnBtn);
    const srcOther = App.el('input', { class: P + '-inp', type: 'text', placeholder: 'midi.cc.1.7 · audio.beat · osc./x · gpio.0', spellcheck: false });
    const srcHint = App.el('div', { class: P + '-hint' }, 'fuente válida');
    srcBlk.append(srcRow, srcOther, srcHint);

    const condRow = App.el('div', { class: P + '-row' });
    const condSel = App.el('select', { class: P + '-sel' });
    COND.forEach(c => condSel.append(App.el('option', { value: c.t }, c.l)));
    const lvlWrap = App.el('div', { class: P + '-row', style: { flex: 1 } });
    const lvlSlider = App.el('input', { class: P + '-slider', type: 'range', min: 0, max: 1, step: 0.01 });
    const lvlVal = App.el('span', { class: P + '-val' }, '');
    lvlWrap.append(lvlSlider, lvlVal);
    const nWrap = App.el('div', { class: P + '-row', style: { flex: 1 } });
    const nInp = App.el('input', { class: P + '-inp num', type: 'number', min: 1, max: 64, step: 1 });
    nWrap.append(App.el('span', { class: 'dim' }, 'pulsos'), nInp);
    condRow.append(condSel);
    srcBlk.append(condRow, lvlWrap, nWrap);

    // ---- bloque acción ----
    const actBlk = App.el('div', { class: P + '-blk' });
    actBlk.append(App.el('div', { class: P + '-lbl' }, 'Acción', App.el('span', { class: 'tag' }, 'qué hace')));
    const actSel = App.el('select', { class: P + '-sel', 'aria-label': 'Tipo de acción' });
    ACT.forEach(a => actSel.append(App.el('option', { value: a.t }, a.l)));
    const actBody = App.el('div', { class: P + '-act' });
    actBlk.append(actSel, actBody);

    grid.append(srcBlk, actBlk);

    // ---- tiempos (cooldown / duración) ----
    const timesGrid = App.el('div', { class: P + '-grid', style: { marginTop: '10px' } });
    const cdBlk = App.el('div', { class: P + '-blk' });
    cdBlk.append(App.el('div', { class: P + '-lbl' }, 'Espera mínima'));
    const cdRow = App.el('div', { class: P + '-row' });
    const cdInp = App.el('input', { class: P + '-inp num', type: 'number', min: 0, max: 60, step: 0.1, value: r.cooldown });
    cdRow.append(cdInp, App.el('span', { class: 'dim' }, 's'));
    cdBlk.append(cdRow);

    const duBlk = App.el('div', { class: P + '-blk' });
    duBlk.append(App.el('div', { class: P + '-lbl' }, 'Revierte tras'));
    const duRow = App.el('div', { class: P + '-row' });
    const duInp = App.el('input', { class: P + '-inp num', type: 'number', min: 0, max: 60, step: 0.1, value: r.duration });
    duRow.append(duInp, App.el('span', { class: 'dim' }, 's'));
    duBlk.append(duRow, App.el('div', { class: P + '-hint' }, '0 = no revierte'));

    const quantize = App.el('select', { class: P + '-sel', 'aria-label': 'Cuantizar al pulso' },
      App.el('option', { value: 'off' }, 'Sin cuantizar'),
      App.el('option', { value: 'beat' }, 'Al siguiente pulso'));
    quantize.addEventListener('change', () => { r.quantize = quantize.value; markDirty(); });
    timesGrid.append(cdBlk, duBlk, App.el('div', { class: P + '-blk' },
      App.el('div', { class: P + '-lbl' }, 'Cuantización'), quantize));

    // ---- pie ----
    const foot = App.el('div', { class: P + '-foot' });
    const chip = App.el('span', { class: P + '-chip' },
      App.el('span', { class: 'n' }, '0'),
      App.el('span', { class: 't' }, '—'));
    const btns = App.el('div', { class: P + '-btns' });
    const testBtn = App.el('button', { class: 'btn sm' }, 'probar');
    const delBtn = App.el('button', { class: 'btn sm bad' }, 'quitar');
    btns.append(testBtn, delBtn);
    foot.append(chip, btns);

    card.append(top, grid, timesGrid, foot);

    const refs = {
      rule: r, card, sw, name, x, srcSel, srcOther, srcHint, learnBtn,
      condSel, lvlWrap, lvlSlider, lvlVal, nWrap, nInp,
      actSel, actBody, cdInp, duInp,
      chipN: chip.children[0], chipT: chip.children[1], testBtn
    };

    // ---- lógica de fuente ----
    function refreshSrcSel() {
      const cur = r.source;
      srcSel.textContent = '';
      const opts = sourceOptions();
      opts.forEach(s => srcSel.append(App.el('option', { value: s }, srcLabel(s))));
      srcSel.append(App.el('option', { value: '__other' }, 'otra…'));
      if (opts.includes(cur)) { srcSel.value = cur; }
      else { srcSel.value = '__other'; srcOther.value = cur; }
      applySrcMode();
    }
    function applySrcMode() {
      const other = srcSel.value === '__other';
      srcOther.style.display = other ? '' : 'none';
      if (other) { r.source = srcOther.value.trim(); validateSrc(); }
      else { r.source = srcSel.value; }
    }
    function validateSrc() {
      const ok = SRC_RE.test(r.source);
      srcOther.classList.toggle('bad', !ok);
      srcHint.textContent = ok ? 'fuente válida' : 'formato: midi.cc.1.7 · audio.beat · osc./x · gpio.0';
      srcHint.classList.toggle('on', ok);
    }
    function onSrcSel() { applySrcMode(); markDirty(); }
    function onSrcOther() { r.source = srcOther.value.trim(); validateSrc(); markDirty(); }

    // ---- condición ----
    function applyCond() {
      const every = r.cond.type === 'every';
      lvlWrap.style.display = every ? 'none' : '';
      nWrap.style.display = every ? '' : 'none';
      if (!every) { lvlSlider.value = r.cond.level; lvlVal.textContent = Math.round(r.cond.level * 100) / 100; }
      else nInp.value = r.cond.n;
    }
    function onCondSel() { r.cond.type = condSel.value; applyCond(); markDirty(); }
    function onLvl() { r.cond.level = clamp(num(lvlSlider.value, 0.5), 0, 1); lvlVal.textContent = Math.round(r.cond.level * 100) / 100; markDirty(); }
    function onN() { r.cond.n = Math.round(clamp(num(nInp.value, 1), 1, 64)); markDirty(); }

    // ---- tiempos ----
    function applyTimes() {
      cdInp.value = r.cooldown;
      duInp.value = r.duration;
      quantize.value = r.quantize;
    }
    function onCd() { r.cooldown = clamp(num(cdInp.value, 0), 0, 60); markDirty(); }
    function onDu() { r.duration = clamp(num(duInp.value, 0), 0, 60); markDirty(); }

    // ---- acción ----
    function buildActBody() {
      actBody.textContent = '';
      const a = r.action;
      if (a.type === 'set') {
        const pSel = App.el('select', { class: P + '-sel' });
        Object.keys(schema).forEach(k => pSel.append(App.el('option', { value: k }, (schema[k].label || k) + '  ·  ' + k)));
        const valRow = App.el('div', { class: P + '-row' });
        let valCtl;
        const sp = schema[a.param];
        if (sp && sp.type === 'number') {
          valCtl = App.el('input', { class: P + '-inp num', type: 'number', min: sp.min, max: sp.max, step: sp.step, value: a.value });
          valRow.append(valCtl);
        } else if (sp && sp.type === 'bool') {
          valCtl = App.el('select', { class: P + '-sel' });
          valCtl.append(App.el('option', { value: 'true' }, 'Sí'), App.el('option', { value: 'false' }, 'No'));
          valCtl.value = a.value ? 'true' : 'false';
          valRow.append(valCtl);
        } else if (sp && sp.type === 'enum') {
          valCtl = App.el('select', { class: P + '-sel' });
          sp.options.forEach(o => valCtl.append(App.el('option', { value: o }, o)));
          valCtl.value = a.value;
          valRow.append(valCtl);
        } else {
          valCtl = App.el('input', { class: P + '-inp', type: 'text', maxlength: (sp && sp.max_len) || 64, value: a.value });
          valRow.append(valCtl);
        }
        function onParam() {
          const np = pSel.value; const nsp = schema[np];
          if (nsp) {
            if (nsp.type === 'number') a.value = clamp(num(a.value, nsp.default), nsp.min, nsp.max);
            else if (nsp.type === 'bool') a.value = !!a.value;
            else if (nsp.type === 'enum') a.value = nsp.options.includes(a.value) ? a.value : nsp.options[0];
            else a.value = String(a.value == null ? '' : a.value).slice(0, nsp.max_len || 64);
          }
          a.param = np; buildActBody(); markDirty();
        }
        pSel.value = a.param;
        pSel.addEventListener('change', onParam);
        valCtl.addEventListener('input', () => {
          const nsp = schema[a.param];
          if (nsp && nsp.type === 'number') a.value = clamp(num(valCtl.value, nsp.default), nsp.min, nsp.max);
          else if (nsp && nsp.type === 'bool') a.value = valCtl.value === 'true';
          else if (nsp && nsp.type === 'enum') a.value = valCtl.value;
          else a.value = String(valCtl.value).slice(0, (nsp && nsp.max_len) || 64);
          markDirty();
        });
        actBody.append(pSel, valRow);
      } else if (a.type === 'shader') {
        const sSel = App.el('select', { class: P + '-sel' });
        const run = shaders.filter(s => s.runnable);
        if (!run.length) sSel.append(App.el('option', { value: '' }, '— cargando —'));
        run.forEach(s => sSel.append(App.el('option', { value: s.id }, s.title + '  ·  ' + s.id)));
        if (a.id && !run.some(s => s.id === a.id)) {
          sSel.append(App.el('option', { value: a.id }, a.id + ' (no disponible)'));
        }
        sSel.value = a.id;
        sSel.addEventListener('change', () => { a.id = sSel.value; markDirty(); });
        actBody.append(sSel);
      } else if (a.type === 'layer') {
        const lRow = App.el('div', { class: P + '-row' });
        const lSel = App.el('select', { class: P + '-sel' });
        lSel.append(App.el('option', { value: 'deckA' }, 'Deck A'), App.el('option', { value: 'deckB' }, 'Deck B'));
        const sSel = App.el('select', { class: P + '-sel' });
        sSel.append(App.el('option', { value: 'true' }, 'Mostrar'), App.el('option', { value: 'false' }, 'Ocultar'));
        lSel.value = a.layer; sSel.value = a.show ? 'true' : 'false';
        lSel.addEventListener('change', () => { a.layer = lSel.value; markDirty(); });
        sSel.addEventListener('change', () => { a.show = sSel.value === 'true'; markDirty(); });
        lRow.append(lSel, sSel);
        actBody.append(lRow);
      } else if (a.type === 'object') {
        const sp = schema.model;
        if (sp && sp.options) {
          const oSel = App.el('select', { class: P + '-sel' });
          sp.options.forEach(o => oSel.append(App.el('option', { value: o }, o)));
          oSel.value = a.name;
          oSel.addEventListener('change', () => { a.name = oSel.value; markDirty(); });
          actBody.append(oSel);
        } else {
          const t = App.el('input', { class: P + '-inp', type: 'text', value: a.name, placeholder: 'nombre del modelo' });
          t.addEventListener('input', () => { a.name = t.value; markDirty(); });
          actBody.append(t);
        }
      } else if (a.type === 'image') {
        const sp = schema.ch0;
        if (sp && sp.options) {
          const oSel = App.el('select', { class: P + '-sel' });
          sp.options.forEach(o => oSel.append(App.el('option', { value: o }, o)));
          oSel.value = a.name;
          oSel.addEventListener('change', () => { a.name = oSel.value; markDirty(); });
          actBody.append(oSel);
        } else {
          const t = App.el('input', { class: P + '-inp', type: 'text', value: a.name, placeholder: 'nombre de la imagen' });
          t.addEventListener('input', () => { a.name = t.value; markDirty(); });
          actBody.append(t);
        }
      } else if (a.type === 'scene') {
        const scene = App.el('select', { class: P + '-sel', 'aria-label': 'Escena a lanzar' });
        const names = App.state.show.scenes.map(s => s.name);
        if (!names.includes(a.name)) scene.append(App.el('option', { value: a.name }, a.name + ' (eliminada)'));
        names.forEach(name => scene.append(App.el('option', { value: name }, name)));
        scene.value = a.name;
        scene.addEventListener('change', () => { a.name = scene.value; markDirty(); });
        actBody.append(scene);
      } else if (a.type === 'text') {
        const t = App.el('input', { class: P + '-inp', type: 'text', maxlength: 64, value: a.value, placeholder: 'texto a mostrar' });
        t.addEventListener('input', () => { a.value = t.value.slice(0, 64); markDirty(); });
        actBody.append(t);
      }
    }
    function onActSel() {
      const t = actSel.value; const old = r.action;
      const na = { type: t };
      if (t === 'set') { na.param = old.param || (schema.hue ? 'hue' : Object.keys(schema)[0] || 'hue'); na.value = old.value; }
      else if (t === 'shader') na.id = old.id || (shaders.find(s => s.runnable) || {}).id || '';
      else if (t === 'layer') { na.layer = old.layer || 'deckA'; na.show = old.show !== undefined ? old.show : true; }
      else if (t === 'object') na.name = old.name || '';
      else if (t === 'image') na.name = old.name || '';
      else if (t === 'scene') {
        const scenes = App.state.show.scenes;
        if (!scenes.length) {
          actSel.value = old.type;
          App.toast('Guarda primero una escena', 'bad');
          return;
        }
        na.name = scenes[0].name;
      }
      else if (t === 'text') na.value = old.value || '';
      r.action = na; buildActBody(); markDirty();
    }

    // ---- eventos ----
    sw.addEventListener('change', () => { r.enabled = sw.checked; markDirty(); });
    name.addEventListener('input', () => { r.name = name.value.slice(0, 48); markDirty(); });
    x.addEventListener('click', () => removeRule(r.id));
    srcSel.addEventListener('change', onSrcSel);
    srcOther.addEventListener('input', onSrcOther);
    learnBtn.addEventListener('click', () => {
      if (learnId && learnId !== r.id) { const o = cards.get(learnId); if (o) o.learnBtn.classList.remove('on'); }
      if (learnId === r.id) { App.learn.cancel(); learnId = null; learnBtn.classList.remove('on'); srcHint.textContent = 'fuente válida'; return; }
      learnId = r.id; learnBtn.classList.add('on'); srcHint.textContent = 'esperando señal…'; srcHint.classList.add('on');
      App.learn.start(src => {
        if (learnId === r.id) {
          r.source = src; srcSel.value = '__other'; srcOther.value = src; applySrcMode(); validateSrc();
          learnId = null; learnBtn.classList.remove('on'); srcHint.textContent = 'fuente aprendida: ' + src; srcHint.classList.add('on');
          markDirty(); App.toast('Fuente aprendida: ' + src, 'ok');
        }
      });
    });
    condSel.addEventListener('change', onCondSel);
    lvlSlider.addEventListener('input', onLvl);
    nInp.addEventListener('input', onN);
    cdInp.addEventListener('input', onCd);
    duInp.addEventListener('input', onDu);
    actSel.addEventListener('change', onActSel);

    testBtn.addEventListener('click', () => {
      const s = r.source; if (!s) return;
      App.input(s, 0); setTimeout(() => App.input(s, 1), 120);
    });
    delBtn.addEventListener('click', () => removeRule(r.id));

    // ---- estado inicial ----
    sw.checked = r.enabled;
    condSel.value = r.cond.type;
    actSel.value = r.action.type;
    refreshSrcSel();
    applyCond();
    applyTimes();
    buildActBody();

    return refs;
  }

  function removeRule(id) {
    const c = cards.get(id); if (!c) return;
    if (!confirm('¿Quitar la regla “' + (c.rule.name || id) + '”?')) return;
    c.card.remove(); cards.delete(id); order = order.filter(x => x !== id);
    delete prevCounts[id];
    markDirty();
  }

  function markDirty() { dirty = true; save(); }

  function addRule(rule) {
    const r = normalize(rule);
    const refs = buildCard(r);
    cards.set(r.id, refs); order.push(r.id);
    root.querySelector('.' + P + '-list').append(refs.card);
    markDirty();
  }

  function updateCard(id, st) {
    const c = cards.get(id); if (!c) return;
    const r = c.rule;
    const ts = st.triggerState || [];
    const info = ts.find(x => x.id === id);
    const count = info ? (info.count || 0) : 0;
    const last = info ? info.last : null;

    c.card.classList.toggle('on', r.enabled);
    c.card.classList.toggle('off', !r.enabled);

    // chip contador + tiempo desde el último
    c.chipN.textContent = String(count);
    const ago = info ? info.ago : null;
    if (last == null || ago == null) c.chipT.textContent = '—';
    else c.chipT.textContent = ago < 1 ? 'ahora' : (ago < 60 ? Math.round(ago) + ' s' : App.fmtTime(ago));

    // hit: el contador subió entre renders
    const prev = prevCounts[id];
    if (prev !== undefined && count > prev) {
      c.card.classList.add('hit');
      clearTimeout(c._hitT); c._hitT = setTimeout(() => c.card.classList.remove('hit'), 420);
    }
    prevCounts[id] = count;

    // resumen de la regla (solo si no hay foco en un input de la tarjeta)
    const focused = c.card.contains(document.activeElement);
    if (!focused) {
      const summary = srcLabel(r.source) + '  ·  ' + condText(r.cond) + '  →  ' + actText(r.action);
      if (c._summary !== summary) { c._summary = summary; c.name.placeholder = summary; }
    }
  }

  function render(state) {
    if (!root || !state) return;
    const rules = state.show && state.show.triggers ? state.show.triggers : [];
    const newSig = structSig(rules);

    // cabecera: contador + error
    const ts = state.triggerState || [];
    const total = ts.reduce((a, x) => a + (x.count || 0), 0);
    root.querySelector('.' + P + '-count').innerHTML = '<b>' + rules.length + '</b> ' + (rules.length === 1 ? 'regla' : 'reglas') + ' · <b>' + total + '</b> ' + (total === 1 ? 'disparo' : 'disparos');
    const err = state.triggerError;
    const errEl = root.querySelector('.' + P + '-err');
    if (err) { if (!errEl) { const e = App.el('div', { class: P + '-err' }, App.el('span', { class: 'ic' }, '⚠'), err); root.querySelector('.' + P + '-head').append(e); } else errEl.lastChild.textContent = err; }
    else if (errEl) errEl.remove();

    // reconstruir solo si cambia la estructura y no hay edición pendiente
    if (newSig !== sig && !dirty) {
      sig = newSig;
      cards.forEach(c => c.card.remove()); cards.clear(); order = []; prevCounts = {};
      const list = root.querySelector('.' + P + '-list'); list.textContent = '';
      const empty = root.querySelector('.' + P + '-empty'); if (empty) empty.remove();
      rules.forEach(r => { const refs = buildCard(normalize(r)); cards.set(refs.rule.id, refs); order.push(refs.rule.id); list.append(refs.card); });
    }

    // vacía
    if (order.length === 0) {
      if (!root.querySelector('.' + P + '-empty')) {
        const empty = App.el('div', { class: P + '-empty' },
          App.el('div', { class: 'big' }, '⚡'),
          App.el('h3', {}, 'Sin disparadores'),
          App.el('p', {}, 'Crea una regla “si pasa X en una fuente, haz Y”. Empieza con una plantilla o pulsa “+ Nueva regla”.'),
          App.el('div', { class: P + '-tpl' },
            App.el('button', { class: 'btn sm', onclick: () => addRule(templateBeat()) }, 'Beat cambia de shader', App.el('small', {}, 'audio.beat cada 4 pulsos → shader')),
            App.el('button', { class: 'btn sm', onclick: () => addRule(templateNote()) }, 'Nota MIDI muestra texto', App.el('small', {}, 'midi.note.1.36 sube → “KUBOSHOW” 2 s')),
            App.el('button', { class: 'btn sm', onclick: () => addRule(templateBass()) }, 'Graves golpean el objeto', App.el('small', {}, 'audio.bass por encima de 0.8 → set pulse 1'))
          ));
        root.querySelector('.' + P + '-list').append(empty);
      }
    } else {
      const empty = root.querySelector('.' + P + '-empty'); if (empty) empty.remove();
    }

    // refrescar cada tarjeta visible
    order.forEach(id => updateCard(id, state));
  }

  function templateBeat() {
    const run = shaders.find(s => s.runnable);
    return { id: nextId(), name: 'Beat cambia de shader', enabled: true, source: 'audio.beat', cond: { type: 'every', n: 4 }, action: { type: 'shader', id: run ? run.id : '' }, cooldown: 0, duration: 0 };
  }
  function templateNote() {
    return { id: nextId(), name: 'Nota MIDI muestra texto', enabled: true, source: 'midi.note.1.36', cond: { type: 'rise', level: 0.5 }, action: { type: 'text', value: 'KUBOSHOW' }, cooldown: 0, duration: 2 };
  }
  function templateBass() {
    const schema = App.state ? App.state.schema : {};
    const param = schema.pulse ? 'pulse' : (schema.hue ? 'hue' : Object.keys(schema)[0] || 'hue');
    return { id: nextId(), name: 'Graves golpean el objeto', enabled: true, source: 'audio.bass', cond: { type: 'above', level: 0.8 }, action: { type: 'set', param, value: 1 }, cooldown: 0.3, duration: 0 };
  }

  function init(r) {
    root = r;
    const head = App.el('div', { class: P + '-head' },
      App.el('div', { class: P + '-title' }, App.el('span', { class: 'ic' }, '⚡'), 'Disparadores'),
      App.el('span', { class: P + '-count' }, '0 reglas · 0 disparos'),
      App.el('span', { class: 'sp' }),
      App.el('button', { class: 'btn pri sm', onclick: () => addRule(defaultRule()) }, '+ Nueva regla'));
    const list = App.el('div', { class: P + '-list' });
    r.append(App.el('div', { class: P + '-wrap' }, head, list));

    if (!shadersLoaded) {
      fetch('/api/shaders').then(x => x.json()).then(j => {
        shaders = (j && j.shaders) || [];
        shadersLoaded = true;
        // refrescar selects de shader ya montados
        cards.forEach(c => { if (c.rule.action.type === 'shader') { c.actSel.value = c.rule.action.type; buildActBodyFor(c); } });
      }).catch(() => { shadersLoaded = true; });
    }
  }

  function buildActBodyFor(c) {
    // reutiliza la lógica: reconstruye el cuerpo de acción de una tarjeta existente
    const schema = App.state ? App.state.schema : {};
    const a = c.rule.action;
    c.actBody.textContent = '';
    if (a.type === 'shader') {
      const sSel = App.el('select', { class: P + '-sel' });
      const run = shaders.filter(s => s.runnable);
      if (!run.length) sSel.append(App.el('option', { value: '' }, '— cargando —'));
      run.forEach(s => sSel.append(App.el('option', { value: s.id }, s.title + '  ·  ' + s.id)));
      if (a.id && !run.some(s => s.id === a.id)) {
        sSel.append(App.el('option', { value: a.id }, a.id + ' (no disponible)'));
      }
      sSel.value = a.id;
      sSel.addEventListener('change', () => { a.id = sSel.value; markDirty(); });
      c.actBody.append(sSel);
    }
  }

  App.panel({ id: 'triggers', title: 'Disparadores', icon: '⚡', order: 35, init, render });
})();
