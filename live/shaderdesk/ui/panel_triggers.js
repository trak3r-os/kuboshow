/* ui/panel_triggers.js - "Triggers" panel: rules written as a sentence, "When [source] [happens] -> [do this]". */
(() => {
  'use strict';

  const P = 'trg'; // unique panel class prefix
  const L = InputsLogic;

  App.addCSS(`
    .${P}-wrap{display:flex;flex-direction:column;gap:14px;padding:2px;max-width:1000px}
    .${P}-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    .${P}-title{font-size:var(--t15);font-weight:700;letter-spacing:.02em;display:flex;align-items:center;gap:8px}
    .${P}-title .ic{color:var(--accent);font-size:var(--t18)}
    .${P}-count{font-family:var(--mono);font-size:var(--t12);color:var(--dim);background:var(--panel2);border:1px solid var(--line);padding:4px 10px;border-radius:999px}
    .${P}-count b{color:var(--text)}
    .${P}-intro{font-size:calc(13.5px*var(--fs));color:var(--dim);line-height:1.5;margin:0}
    .${P}-intro b{color:var(--text);font-weight:600}
    .${P}-err{display:flex;align-items:center;gap:8px;background:color-mix(in srgb,var(--warn) 14%,var(--panel));border:1px solid var(--warn);color:var(--warn);padding:8px 12px;border-radius:var(--r);font-size:calc(12.5px*var(--fs))}
    .${P}-list{display:flex;flex-direction:column;gap:12px}
    .${P}-card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px;position:relative;overflow:hidden;transition:border-color .3s,box-shadow .3s,background .3s}
    .${P}-card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--line);transition:background .3s}
    .${P}-card.on::before{background:var(--accent)}
    .${P}-card.hit{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent),0 0 26px -6px var(--accent);background:color-mix(in srgb,var(--accent) 8%,var(--panel))}
    .${P}-card.off{opacity:.62}
    .${P}-card.off::before{background:var(--dim)}
    .${P}-top{display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap}
    .${P}-sw{position:relative;display:inline-flex;align-items:center;cursor:pointer;flex:none;width:46px;height:44px}
    .${P}-sw input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer;z-index:2}
    .${P}-sw .tk{width:44px;height:24px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);position:relative;transition:background .2s,border-color .2s}
    .${P}-sw .tk::after{content:'';position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:50%;background:var(--dim);transition:transform .2s,background .2s}
    .${P}-sw input:checked + .tk{background:color-mix(in srgb,var(--accent) 30%,var(--panel2));border-color:var(--accent)}
    .${P}-sw input:checked + .tk::after{transform:translateX(20px);background:var(--accent)}
    .${P}-sw input:focus-visible + .tk{outline:2px solid var(--accent);outline-offset:2px}
    .${P}-name{flex:1;min-width:120px;min-height:var(--touch);background:var(--panel2);border:1px solid var(--line);color:var(--text);border-radius:var(--r-sm);padding:7px 10px;font-size:calc(13.5px*var(--fs));font-weight:600}
    .${P}-name:focus{outline:none;border-color:var(--accent)}
    .${P}-sentence{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;padding:12px;background:var(--panel2);border:1px solid var(--line);border-radius:var(--r-sm)}
    .${P}-word{font-weight:700;color:var(--accent);font-size:var(--t14)}
    .${P}-grp{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
    .${P}-sel,.${P}-inp{background:var(--panel);border:1px solid var(--line);color:var(--text);border-radius:var(--r-sm);padding:7px 9px;font-size:var(--t13);font-family:inherit;min-height:var(--touch);max-width:100%}
    .${P}-sel:focus,.${P}-inp:focus{outline:none;border-color:var(--accent)}
    .${P}-sel{cursor:pointer}
    .${P}-inp{width:100%}
    .${P}-inp.num{width:80px;text-align:right;font-family:var(--mono)}
    .${P}-inp.bad{border-color:var(--bad);box-shadow:0 0 0 1px var(--bad)}
    .${P}-lvl{display:flex;align-items:center;gap:8px;min-width:150px}
    .${P}-slider{flex:1;min-width:90px;accent-color:var(--accent);height:var(--touch);cursor:pointer}
    .${P}-val{font-family:var(--mono);font-size:var(--t13);color:var(--accent);min-width:42px;text-align:right}
    .${P}-learn{flex:none;width:var(--touch);height:var(--touch);border-radius:var(--r-sm);background:var(--panel);border:1px solid var(--line);color:var(--accent);cursor:pointer;font-size:var(--t16);transition:.15s}
    .${P}-learn:hover{border-color:var(--accent)}
    .${P}-learn.on{background:color-mix(in srgb,var(--accent) 22%,var(--panel));border-color:var(--accent);animation:${P}-pulse 1s infinite}
    @keyframes ${P}-pulse{0%,100%{box-shadow:0 0 0 0 color-mix(in srgb,var(--accent) 55%,transparent)}50%{box-shadow:0 0 0 6px transparent}}
    .${P}-hint{font-size:var(--t12);color:var(--dim)}
    .${P}-hint.on{color:var(--accent)}
    .${P}-hint.bad{color:var(--bad)}
    .${P}-act{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
    .${P}-summary{margin:10px 2px 0;font-size:var(--t13);color:var(--dim);line-height:1.45}
    .${P}-summary b{color:var(--text);font-weight:600}
    .${P}-more>summary{cursor:pointer;list-style:none;font-size:calc(12.5px*var(--fs));color:var(--dim);min-height:var(--touch-m);display:flex;align-items:center;gap:6px}
    .${P}-more>summary::-webkit-details-marker{display:none}
    .${P}-more>summary::before{content:'\\25B8';font-size:var(--t10);transition:transform .15s}
    .${P}-more[open]>summary::before{transform:rotate(90deg)}
    .${P}-opts{display:flex;flex-wrap:wrap;gap:12px 20px;padding:6px 0 4px}
    .${P}-opt{display:flex;flex-direction:column;gap:4px;font-size:var(--t12);color:var(--dim)}
    .${P}-opt .row{gap:6px}
    .${P}-foot{display:flex;align-items:center;gap:10px;margin-top:8px;padding-top:10px;border-top:1px solid var(--line);flex-wrap:wrap}
    .${P}-chip{display:inline-flex;align-items:center;gap:7px;background:var(--panel2);border:1px solid var(--line);border-radius:999px;padding:5px 11px;font-size:var(--t12)}
    .${P}-chip .n{font-family:var(--mono);color:var(--accent);font-weight:700}
    .${P}-chip .t{color:var(--dim);font-family:var(--mono);font-size:var(--t11)}
    .${P}-btns{display:flex;gap:8px;margin-left:auto}
    .${P}-empty{border:1.5px dashed var(--line);border-radius:var(--r);padding:26px 22px;text-align:center;background:color-mix(in srgb,var(--panel) 40%,transparent)}
    .${P}-empty h3{margin:0 0 6px;font-size:var(--t15)}
    .${P}-empty p{margin:0 auto 16px;max-width:480px;color:var(--dim);font-size:var(--t13);line-height:1.5}
    .${P}-tpl{display:flex;flex-direction:column;gap:8px;align-items:center}
    .${P}-tpl .btn{display:flex;flex-direction:column;align-items:flex-start;width:100%;max-width:460px;text-align:left;height:auto;padding:10px 14px}
    .${P}-tpl .btn b{display:block;font-weight:600}
    .${P}-tpl .btn small{display:block;color:var(--dim);font-size:calc(11.5px*var(--fs));margin-top:2px;font-weight:400}
    @media (max-width:760px){
      .${P}-sentence{flex-direction:column;align-items:stretch}
      .${P}-grp,.${P}-act{flex-wrap:nowrap}
      .${P}-grp .${P}-sel,.${P}-act .${P}-sel{flex:1;min-width:0}
      .${P}-btns{margin-left:0;width:100%}
      .${P}-btns .btn{flex:1}
      .${P}-word{margin-bottom:-4px}
    }
  `);

  const ACT = [
    { t: 'scene', l: 'launch a scene' },
    { t: 'blackout', l: 'switch blackout on or off' },
    { t: 'set', l: 'set a control to a value' },
    { t: 'shader', l: 'change the shader' },
    { t: 'layer', l: 'show or hide a deck' },
    { t: 'object', l: 'change the 3D object' },
    { t: 'image', l: 'change the image' },
    { t: 'text', l: 'show a text' },
    { t: 'amiga', l: 'play an effect on the Amiga' }
  ];
  const actKey = a => (a.type === 'set' && a.param === 'blackout' ? 'blackout' : a.type);
  const REAL_TYPES = ['set', 'shader', 'layer', 'object', 'image', 'text', 'scene', 'amiga'];
  /* Sources always offered, even when nothing is sending yet. */
  const COMMON_SOURCES = ['audio.beat', 'audio.bass', 'audio.mid', 'audio.high', 'clock.beat', 'clock.bar', 'lfo.1', 'midi.note.1.36'];

  const clamp = App.clamp;
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : d; };
  const confirmAsk = (msg, opts) => (App.confirm ? App.confirm(msg, opts) : Promise.resolve(confirm(msg)));
  const wait = ms => new Promise(r => setTimeout(r, ms));

  let root = null;
  let cards = new Map();      // id -> refs
  let order = [];             // ids in render order
  let sig = '';               // server structural signature
  let dirty = false;          // there is pending local editing to save
  let shaders = [];           // [{id,title,author,cost,runnable}]
  let shadersLoaded = false;
  let learnId = null;         // id of the rule in learn mode
  let learnTimer = null;
  let prevCounts = {};        // id -> previous count (to detect hit)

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
    return { id: nextId(), name: '', enabled: true, source: 'audio.beat', cond: { type: 'rise', level: 0.5, n: 1 }, action, cooldown: 0, duration: 0 };
  }

  function normalize(r) {
    const schema = App.state ? App.state.schema : {};
    const c = r.cond || {};
    const a = r.action || {};
    const cond = { type: L.COND.some(x => x.t === c.type) ? c.type : 'rise' };
    if (cond.type !== 'every') cond.level = clamp(num(c.level, 0.5), 0, 1);
    else cond.n = Math.round(clamp(num(c.n, 1), 1, 64));
    const action = { type: REAL_TYPES.includes(a.type) ? a.type : 'set' };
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
    else if (action.type === 'amiga') action.effect = String(a.effect || '');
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

  const liveSources = () => Object.keys((App.state && App.state.inputs) || {});

  /* Plain-language description of an action. */
  function actPhrase(a) {
    const schema = App.state ? App.state.schema : {};
    switch (a.type) {
      case 'set': {
        const sp = schema[a.param];
        if (a.param === 'blackout') return 'turn blackout ' + (a.value ? 'on' : 'off');
        let v = a.value;
        if (sp && sp.type === 'number') v = sp.min >= 0 && sp.max <= 1 ? Math.round(a.value * 100) + '%' : String(Math.round(a.value * 100) / 100);
        else if (sp && sp.type === 'bool') v = a.value ? 'on' : 'off';
        return 'set ' + (sp ? sp.label : a.param) + ' to ' + v;
      }
      case 'shader': { const s = shaders.find(x => x.id === a.id); return 'change the shader to ' + (s ? s.title : (a.id || '—')); }
      case 'layer': return (a.show ? 'show' : 'hide') + ' deck ' + (a.layer === 'deckB' ? 'B' : 'A');
      case 'object': return 'show the object ' + (a.name || '—');
      case 'scene': return 'launch the scene “' + (a.name || '—') + '”';
      case 'image': return 'show the image ' + (a.name || '—');
      case 'text': return 'show the text “' + (a.value || '') + '”';
      case 'amiga': return 'play ' + (a.effect || '—') + ' on the Amiga';
      default: return a.type;
    }
  }
  const ruleSentence = r => 'When ' + L.describe(r.source).label + ' ' + L.condPhrase(r.cond) + ', ' + actPhrase(r.action) +
    (r.duration > 0 ? ' for ' + r.duration + ' s' : '') + (r.quantize === 'beat' ? ' on the next beat' : '') + '.';

  function sourceGroups(current) {
    const live = liveSources();
    const groups = [];
    if (live.length) groups.push(['Sending now', live.slice().sort(new Intl.Collator('en', { numeric: true }).compare)]);
    const common = COMMON_SOURCES.filter(s => !live.includes(s));
    groups.push([live.length ? 'Also available' : 'Common sources', common]);
    if (current && !live.includes(current) && !common.includes(current) && L.isSource(current)) groups.push(['This rule', [current]]);
    return groups;
  }
  const hasOption = (groups, s) => groups.some(([, list]) => list.includes(s));

  function buildCard(rule) {
    const schema = App.state ? App.state.schema : {};
    const r = normalize(rule);

    const card = App.el('div', { class: P + '-card' });
    const top = App.el('div', { class: P + '-top' });
    const swWrap = App.el('label', { class: P + '-sw' });
    const sw = App.el('input', { type: 'checkbox', 'aria-label': 'Rule enabled' });
    swWrap.append(sw, App.el('span', { class: 'tk' }));
    const name = App.el('input', { class: P + '-name', type: 'text', maxlength: 48, value: r.name, placeholder: 'Rule name (optional)', 'aria-label': 'Rule name' });
    const testBtn = App.el('button', { class: 'btn sm', type: 'button', title: 'Sends a made-up signal on the source to check that the rule fires' }, 'Test');
    const delBtn = App.el('button', { class: 'btn sm bad', type: 'button', 'aria-label': 'Remove rule' }, 'Remove');
    top.append(swWrap, name, testBtn, delBtn);

    // ---- "When [source] [condition]" ----
    const srcSel = App.el('select', { class: P + '-sel', 'aria-label': 'Source' });
    const learnBtn = App.el('button', { class: P + '-learn', type: 'button', title: 'Learn: press, then move a knob or make a sound', 'aria-label': 'Learn source' }, '⚡');
    const srcOther = App.el('input', { class: P + '-inp', type: 'text', placeholder: 'midi.cc.1.7 · audio.b3 · osc.fader1', spellcheck: false, 'aria-label': 'Source id', style: { width: '210px' } });
    const srcHint = App.el('div', { class: P + '-hint' });
    const condSel = App.el('select', { class: P + '-sel', 'aria-label': 'Condition' });
    L.COND.forEach(c => condSel.append(App.el('option', { value: c.t }, c.label)));
    const lvlSlider = App.el('input', { class: P + '-slider', type: 'range', min: 0, max: 1, step: 0.01, 'aria-label': 'Level' });
    const lvlVal = App.el('span', { class: P + '-val' }, '');
    const lvlWrap = App.el('div', { class: P + '-lvl' }, lvlSlider, lvlVal);
    const nInp = App.el('input', { class: P + '-inp num', type: 'number', min: 1, max: 64, step: 1, 'aria-label': 'Number of pulses' });
    const nWrap = App.el('div', { class: P + '-grp' }, nInp, App.el('span', { class: 'dim' }, 'times'));

    // ---- "do [action]" ----
    const actSel = App.el('select', { class: P + '-sel', 'aria-label': 'Action type' });
    ACT.forEach(a => actSel.append(App.el('option', { value: a.t }, a.l)));
    const actBody = App.el('div', { class: P + '-act' });

    const sentence = App.el('div', { class: P + '-sentence' },
      App.el('span', { class: P + '-word' }, 'When'),
      App.el('div', { class: P + '-grp' }, srcSel, learnBtn),
      srcOther,
      condSel, lvlWrap, nWrap,
      App.el('span', { class: P + '-word' }, '→'),
      actSel, actBody);
    const summary = App.el('div', { class: P + '-summary', role: 'status' });

    // ---- more options ----
    const cdInp = App.el('input', { class: P + '-inp num', type: 'number', min: 0, max: 60, step: 0.1, value: r.cooldown, 'aria-label': 'Minimum wait in seconds' });
    const duInp = App.el('input', { class: P + '-inp num', type: 'number', min: 0, max: 60, step: 0.1, value: r.duration, 'aria-label': 'Revert after seconds' });
    const quantize = App.el('select', { class: P + '-sel', 'aria-label': 'Quantize to pulse' },
      App.el('option', { value: 'off' }, 'Right away'),
      App.el('option', { value: 'beat' }, 'On the next beat'));
    const more = App.el('details', { class: P + '-more' },
      App.el('summary', {}, 'More options'),
      App.el('div', { class: P + '-opts' },
        App.el('label', { class: P + '-opt' }, 'Ignore repeats for', App.el('span', { class: 'row' }, cdInp, 'seconds')),
        App.el('label', { class: P + '-opt' }, 'Undo after (0 = keep)', App.el('span', { class: 'row' }, duInp, 'seconds')),
        App.el('label', { class: P + '-opt' }, 'Fire', quantize)));

    // ---- footer ----
    const chip = App.el('span', { class: P + '-chip' }, App.el('span', { class: 'n' }, '0'), App.el('span', { class: 't' }, '—'));
    const foot = App.el('div', { class: P + '-foot' }, App.el('span', { class: 'dim', style: { fontSize: 'var(--t12)' } }, 'Fired'), chip);

    card.append(top, sentence, summary, more, foot);

    const refs = {
      rule: r, card, sw, name, srcSel, srcOther, srcHint, learnBtn,
      condSel, lvlWrap, lvlSlider, lvlVal, nWrap, nInp,
      actSel, actBody, cdInp, duInp, summary,
      chipN: chip.children[0], chipT: chip.children[1], testBtn
    };

    // ---- source logic ----
    function refreshSrcSel() {
      const cur = r.source;
      const groups = sourceGroups(cur);
      srcSel.textContent = '';
      for (const [label, list] of groups) {
        if (!list.length) continue;
        const og = App.el('optgroup', { label });
        list.forEach(s => og.append(App.el('option', { value: s }, L.describe(s).label)));
        srcSel.append(og);
      }
      srcSel.append(App.el('option', { value: '__other' }, 'Other (type an id)…'));
      if (hasOption(groups, cur)) srcSel.value = cur;
      else { srcSel.value = '__other'; srcOther.value = cur; }
      applySrcMode();
    }
    function applySrcMode() {
      const other = srcSel.value === '__other';
      srcOther.style.display = other ? '' : 'none';
      if (other) { r.source = srcOther.value.trim(); validateSrc(); }
      else { r.source = srcSel.value; srcHint.textContent = ''; srcHint.className = P + '-hint'; }
      refreshSummary();
    }
    function validateSrc() {
      const ok = L.isSource(r.source);
      srcOther.classList.toggle('bad', !ok);
      srcHint.textContent = ok ? '' : 'Not a valid source. Examples: midi.cc.1.7, audio.beat, osc.fader1';
      srcHint.className = P + '-hint' + (ok ? '' : ' bad');
    }
    function onSrcSel() { applySrcMode(); markDirty(); }
    function onSrcOther() { r.source = srcOther.value.trim(); validateSrc(); refreshSummary(); markDirty(); }

    // ---- condition ----
    function applyCond() {
      const every = r.cond.type === 'every';
      lvlWrap.style.display = every ? 'none' : '';
      nWrap.style.display = every ? '' : 'none';
      if (!every) { lvlSlider.value = r.cond.level; lvlVal.textContent = Math.round(r.cond.level * 100) + '%'; }
      else nInp.value = r.cond.n;
    }
    function onCondSel() {
      r.cond.type = condSel.value;
      if (r.cond.type === 'every') { delete r.cond.level; r.cond.n = r.cond.n || 4; } else { delete r.cond.n; if (r.cond.level == null) r.cond.level = 0.5; }
      applyCond(); refreshSummary(); markDirty();
    }
    function onLvl() { r.cond.level = clamp(num(lvlSlider.value, 0.5), 0, 1); lvlVal.textContent = Math.round(r.cond.level * 100) + '%'; refreshSummary(); markDirty(); }
    function onN() { r.cond.n = Math.round(clamp(num(nInp.value, 1), 1, 64)); refreshSummary(); markDirty(); }

    // ---- times ----
    function applyTimes() { cdInp.value = r.cooldown; duInp.value = r.duration; quantize.value = r.quantize; }
    function onCd() { r.cooldown = clamp(num(cdInp.value, 0), 0, 60); markDirty(); }
    function onDu() { r.duration = clamp(num(duInp.value, 0), 0, 60); refreshSummary(); markDirty(); }
    quantize.addEventListener('change', () => { r.quantize = quantize.value; refreshSummary(); markDirty(); });

    function refreshSummary() {
      const text = ruleSentence(r);
      refs.summaryText = text;
      summary.textContent = text;
      name.title = text;
    }

    // ---- action ----
    const selectOf = (opts, value, label) => {
      const s = App.el('select', { class: P + '-sel', 'aria-label': label });
      opts.forEach(([v, t]) => s.append(App.el('option', { value: v }, t)));
      s.value = value;
      return s;
    };
    function buildActBody() {
      actBody.textContent = '';
      const a = r.action;
      if (actKey(a) === 'blackout') {
        const s = selectOf([['true', 'Turn on'], ['false', 'Turn off']], a.value ? 'true' : 'false', 'Blackout state');
        s.addEventListener('change', () => { a.value = s.value === 'true'; refreshSummary(); markDirty(); });
        actBody.append(s);
      } else if (a.type === 'set') {
        const pSel = App.el('select', { class: P + '-sel', 'aria-label': 'Control to set' });
        const groups = new Map();
        Object.keys(schema).forEach(k => { if (k === 'blackout') return; const g = schema[k].group || 'Other'; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(k); });
        for (const [g, keys] of groups) {
          const og = App.el('optgroup', { label: g });
          keys.forEach(k => og.append(App.el('option', { value: k }, schema[k].label || k)));
          pSel.append(og);
        }
        const valRow = App.el('div', { class: P + '-grp' });
        let valCtl;
        const sp = schema[a.param];
        if (sp && sp.type === 'number') {
          valCtl = App.el('input', { class: P + '-inp num', type: 'number', min: sp.min, max: sp.max, step: sp.step, value: a.value, 'aria-label': 'Value' });
          valRow.append(valCtl, App.el('span', { class: 'dim' }, sp.min >= 0 && sp.max <= 1 ? '%' : ''));
        } else if (sp && sp.type === 'bool') {
          valCtl = selectOf([['true', 'On'], ['false', 'Off']], a.value ? 'true' : 'false', 'Value');
          valRow.append(valCtl);
        } else if (sp && sp.type === 'enum') {
          valCtl = selectOf(sp.options.map(o => [o, o]), a.value, 'Value');
          valRow.append(valCtl);
        } else {
          valCtl = App.el('input', { class: P + '-inp', type: 'text', maxlength: (sp && sp.max_len) || 64, value: a.value, 'aria-label': 'Value' });
          valRow.append(valCtl);
        }
        const onParam = () => {
          const np = pSel.value; const nsp = schema[np];
          if (nsp) {
            if (nsp.type === 'number') a.value = clamp(num(a.value, nsp.default), nsp.min, nsp.max);
            else if (nsp.type === 'bool') a.value = !!a.value;
            else if (nsp.type === 'enum') a.value = nsp.options.includes(a.value) ? a.value : nsp.options[0];
            else a.value = String(a.value == null ? '' : a.value).slice(0, nsp.max_len || 64);
          }
          a.param = np; buildActBody(); refreshSummary(); markDirty();
        };
        pSel.value = a.param;
        pSel.addEventListener('change', onParam);
        valCtl.addEventListener('input', () => {
          const nsp = schema[a.param];
          if (nsp && nsp.type === 'number') a.value = clamp(num(valCtl.value, nsp.default), nsp.min, nsp.max);
          else if (nsp && nsp.type === 'bool') a.value = valCtl.value === 'true';
          else if (nsp && nsp.type === 'enum') a.value = valCtl.value;
          else a.value = String(valCtl.value).slice(0, (nsp && nsp.max_len) || 64);
          refreshSummary(); markDirty();
        });
        actBody.append(pSel, App.el('span', { class: 'dim' }, 'to'), valRow);
      } else if (a.type === 'shader') {
        const sSel = App.el('select', { class: P + '-sel', 'aria-label': 'Shader' });
        const run = shaders.filter(s => s.runnable);
        if (!run.length) sSel.append(App.el('option', { value: '' }, '— loading —'));
        run.forEach(s => sSel.append(App.el('option', { value: s.id }, s.title)));
        if (a.id && !run.some(s => s.id === a.id)) sSel.append(App.el('option', { value: a.id }, a.id + ' (not available)'));
        sSel.value = a.id;
        sSel.addEventListener('change', () => { a.id = sSel.value; refreshSummary(); markDirty(); });
        actBody.append(sSel);
      } else if (a.type === 'layer') {
        const lSel = selectOf([['deckA', 'Deck A'], ['deckB', 'Deck B']], a.layer, 'Deck');
        const sSel = selectOf([['true', 'Show'], ['false', 'Hide']], a.show ? 'true' : 'false', 'Show or hide');
        lSel.addEventListener('change', () => { a.layer = lSel.value; refreshSummary(); markDirty(); });
        sSel.addEventListener('change', () => { a.show = sSel.value === 'true'; refreshSummary(); markDirty(); });
        actBody.append(sSel, lSel);
      } else if (a.type === 'object' || a.type === 'image') {
        const sp = a.type === 'object' ? schema.model : schema.ch0;
        if (sp && sp.options) {
          const oSel = selectOf(sp.options.map(o => [o, o]), a.name, a.type === 'object' ? 'Object' : 'Image');
          oSel.addEventListener('change', () => { a.name = oSel.value; refreshSummary(); markDirty(); });
          actBody.append(oSel);
        } else {
          const t = App.el('input', { class: P + '-inp', type: 'text', value: a.name, placeholder: a.type + ' name', 'aria-label': 'Name' });
          t.addEventListener('input', () => { a.name = t.value; refreshSummary(); markDirty(); });
          actBody.append(t);
        }
      } else if (a.type === 'scene') {
        const scene = App.el('select', { class: P + '-sel', 'aria-label': 'Scene to launch' });
        const names = App.state.show.scenes.map(s => s.name);
        if (!names.includes(a.name)) scene.append(App.el('option', { value: a.name }, (a.name || 'choose a scene') + (a.name ? ' (deleted)' : '')));
        names.forEach(n => scene.append(App.el('option', { value: n }, n)));
        scene.value = a.name;
        scene.addEventListener('change', () => { a.name = scene.value; refreshSummary(); markDirty(); });
        actBody.append(scene);
      } else if (a.type === 'amiga') {
        const names = App.amigaEffects().slice();
        if (a.effect && !names.includes(a.effect)) names.unshift(a.effect);
        const s = selectOf(names.map(n => [n, n]), a.effect, 'Amiga effect');
        s.addEventListener('change', () => { a.effect = s.value; refreshSummary(); markDirty(); });
        actBody.append(s);
      } else if (a.type === 'text') {
        const t = App.el('input', { class: P + '-inp', type: 'text', maxlength: 64, value: a.value, placeholder: 'text to show', 'aria-label': 'Text to show', style: { width: '220px' } });
        t.addEventListener('input', () => { a.value = t.value.slice(0, 64); refreshSummary(); markDirty(); });
        actBody.append(t);
      }
    }
    async function onActSel() {
      const t = actSel.value; const old = r.action;
      if (t === 'amiga') {
        const names = await App.loadAmigaEffects();
        if (actSel.value !== t) return;                  // changed again while the list was coming
        if (!names.length) {
          actSel.value = actKey(old);
          App.toast('Connect the Amiga first (Amiga panel), then pick its effect here', 'bad');
          return;
        }
      }
      const na = { type: t === 'blackout' ? 'set' : t };
      if (t === 'blackout') { na.param = 'blackout'; na.value = true; }
      else if (t === 'set') { na.param = old.param && old.param !== 'blackout' ? old.param : (schema.hue ? 'hue' : Object.keys(schema)[0] || 'hue'); na.value = old.param === 'blackout' ? undefined : old.value; }
      else if (t === 'shader') na.id = old.id || (shaders.find(s => s.runnable) || {}).id || '';
      else if (t === 'layer') { na.layer = old.layer || 'deckA'; na.show = old.show !== undefined ? old.show : true; }
      else if (t === 'object') na.name = old.name || (schema.model && schema.model.options ? schema.model.options[0] : '');
      else if (t === 'image') na.name = old.name || (schema.ch0 && schema.ch0.options ? schema.ch0.options[0] : '');
      else if (t === 'scene') {
        const scenes = App.state.show.scenes;
        if (!scenes.length) {
          actSel.value = actKey(old);
          App.toast('Save a scene first (Scenes panel), then pick it here', 'bad');
          return;
        }
        na.name = scenes[0].name;
      } else if (t === 'text') na.value = old.value || '';
      else if (t === 'amiga') na.effect = App.amigaEffects()[0];
      if (t === 'set') {
        const sp = schema[na.param];
        if (sp && sp.type === 'number') na.value = clamp(num(na.value, sp.default), sp.min, sp.max);
        else if (sp && sp.type === 'bool') na.value = !!na.value;
        else if (sp && sp.type === 'enum') na.value = sp.options.includes(na.value) ? na.value : sp.options[0];
        else na.value = String(na.value == null ? '' : na.value);
      }
      r.action = na; buildActBody(); refreshSummary(); markDirty();
    }

    // ---- events ----
    sw.addEventListener('change', () => { r.enabled = sw.checked; markDirty(); });
    name.addEventListener('input', () => { r.name = name.value.slice(0, 48); markDirty(); });
    delBtn.addEventListener('click', () => removeRule(r.id));
    srcSel.addEventListener('change', onSrcSel);
    srcOther.addEventListener('input', onSrcOther);
    const endLearn = () => { clearTimeout(learnTimer); learnId = null; learnBtn.classList.remove('on'); };
    learnBtn.addEventListener('click', () => {
      if (learnId && learnId !== r.id) { const o = cards.get(learnId); if (o) { o.learnBtn.classList.remove('on'); o.srcHint.textContent = ''; } }
      if (learnId === r.id) { App.learn.cancel(); endLearn(); srcHint.textContent = ''; return; }
      learnId = r.id; learnBtn.classList.add('on');
      srcHint.textContent = 'Waiting for a control to move… move a knob or make a sound (20 s).'; srcHint.className = P + '-hint on';
      clearTimeout(learnTimer);
      learnTimer = setTimeout(() => { if (learnId === r.id) { App.learn.cancel(); endLearn(); srcHint.textContent = 'Nothing moved: Learn stopped.'; srcHint.className = P + '-hint'; } }, 20000);
      App.learn.start(src => {
        if (learnId !== r.id) return;
        endLearn();
        r.source = src;
        refreshSrcSel();
        srcHint.textContent = 'Learned: ' + L.describe(src).label; srcHint.className = P + '-hint on';
        markDirty(); App.toast('Learned source: ' + L.describe(src).label, 'ok');
      });
    });
    condSel.addEventListener('change', onCondSel);
    lvlSlider.addEventListener('input', onLvl);
    nInp.addEventListener('input', onN);
    cdInp.addEventListener('input', onCd);
    duInp.addEventListener('input', onDu);
    actSel.addEventListener('change', onActSel);

    testBtn.addEventListener('click', async () => {
      const s = r.source;
      if (!L.isSource(s)) { App.toast('Choose a valid source first', 'bad'); return; }
      if (dirty) { App.toast('Saving the rule first, press Test again in a moment', 'warn'); return; }
      if (!r.enabled) { App.toast('The rule is switched off: switch it on to test it', 'warn'); return; }
      testBtn.disabled = true;
      try { for (const v of L.testSequence(r)) { await App.input(s, v); await wait(110); } }
      finally { testBtn.disabled = false; }
    });

    // ---- initial state ----
    sw.checked = r.enabled;
    condSel.value = r.cond.type;
    actSel.value = actKey(r.action);
    refreshSrcSel();
    applyCond();
    applyTimes();
    buildActBody();
    refreshSummary();

    return refs;
  }

  async function removeRule(id) {
    const c = cards.get(id); if (!c) return;
    const label = c.rule.name || ruleSentence(c.rule);
    if (!(await confirmAsk('Remove this rule? ' + label, { title: 'Remove rule?', ok: 'Remove', danger: true }))) return;
    if (!cards.has(id)) return;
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
    refs.card.scrollIntoView({ block: 'nearest' });
  }

  function updateCard(id, st) {
    const c = cards.get(id); if (!c) return;
    const r = c.rule;
    const ts = st.triggerState || [];
    const info = ts.find(x => x.id === id);
    const count = info ? (info.count || 0) : 0;

    c.card.classList.toggle('on', r.enabled);
    c.card.classList.toggle('off', !r.enabled);

    c.chipN.textContent = String(count);
    const ago = info ? info.ago : null;
    const last = info ? info.last : null;
    if (last == null) c.chipT.textContent = 'not yet';
    else if (ago == null) c.chipT.textContent = '';
    else c.chipT.textContent = ago < 1 ? 'just now' : (ago < 60 ? Math.round(ago) + ' s ago' : App.fmtTime(ago) + ' ago');

    const prev = prevCounts[id];
    if (prev !== undefined && count > prev) {
      c.card.classList.add('hit');
      clearTimeout(c._hitT); c._hitT = setTimeout(() => c.card.classList.remove('hit'), 420);
    }
    prevCounts[id] = count;
  }

  function templates() {
    const schema = App.state ? App.state.schema : {};
    const run = shaders.find(s => s.runnable);
    const param = schema.pulse ? 'pulse' : (schema.hue ? 'hue' : Object.keys(schema)[0] || 'hue');
    return [
      { title: 'Every 4 beats, change the shader', sub: 'Beat of the sound, every 4th time → next look',
        rule: () => ({ id: nextId(), name: 'Every 4 beats, change the shader', enabled: true, source: 'audio.beat', cond: { type: 'every', n: 4 }, action: { type: 'shader', id: run ? run.id : '' }, cooldown: 0, duration: 0 }) },
      { title: 'A loud bass kicks the 3D object', sub: 'Bass above 80% → Pulse to maximum',
        rule: () => ({ id: nextId(), name: 'Bass kicks the object', enabled: true, source: 'audio.bass', cond: { type: 'above', level: 0.8 }, action: { type: 'set', param, value: 1 }, cooldown: 0.3, duration: 0 }) },
      { title: 'A MIDI pad flashes a text', sub: 'MIDI note 36 (first pad) goes up → show “KUBOSHOW” for 2 s',
        rule: () => ({ id: nextId(), name: 'Pad shows text', enabled: true, source: 'midi.note.1.36', cond: { type: 'rise', level: 0.5 }, action: { type: 'text', value: 'KUBOSHOW' }, cooldown: 0, duration: 2 }) },
    ];
  }

  function render(state) {
    if (!root || !state) return;
    const rules = state.show && state.show.triggers ? state.show.triggers : [];
    const newSig = structSig(rules);

    const ts = state.triggerState || [];
    const total = ts.reduce((a, x) => a + (x.count || 0), 0);
    root.querySelector('.' + P + '-count').innerHTML = '<b>' + rules.length + '</b> ' + (rules.length === 1 ? 'rule' : 'rules') + ' · <b>' + total + '</b> ' + (total === 1 ? 'firing' : 'firings');
    const err = state.triggerError;
    const errEl = root.querySelector('.' + P + '-err');
    if (err) { if (!errEl) { const e = App.el('div', { class: P + '-err', role: 'alert' }, App.el('span', {}, '⚠'), err); root.querySelector('.' + P + '-head').append(e); } else errEl.lastChild.textContent = err; }
    else if (errEl) errEl.remove();

    // rebuild only if the structure changes and there are no pending edits
    if (newSig !== sig && !dirty) {
      sig = newSig;
      cards.forEach(c => c.card.remove()); cards.clear(); order = []; prevCounts = {};
      const list = root.querySelector('.' + P + '-list'); list.textContent = '';
      const empty = root.querySelector('.' + P + '-empty'); if (empty) empty.remove();
      rules.forEach(r => { const refs = buildCard(normalize(r)); cards.set(refs.rule.id, refs); order.push(refs.rule.id); list.append(refs.card); });
    }

    if (order.length === 0) {
      if (!root.querySelector('.' + P + '-empty')) {
        const empty = App.el('div', { class: P + '-empty' },
          App.el('h3', {}, 'No rules yet'),
          App.el('p', {}, 'A rule watches one source and does something when it happens. Add an example in one tap and change it to taste, or press “+ New rule”.'),
          App.el('div', { class: P + '-tpl' }, ...templates().map(t =>
            App.el('button', { class: 'btn', type: 'button', onclick: () => addRule(t.rule()) }, App.el('b', {}, t.title), App.el('small', {}, t.sub)))));
        root.querySelector('.' + P + '-list').append(empty);
      }
    } else {
      const empty = root.querySelector('.' + P + '-empty'); if (empty) empty.remove();
    }

    order.forEach(id => updateCard(id, state));
  }

  function init(r) {
    root = r;
    const head = App.el('div', { class: P + '-head' },
      App.el('div', { class: P + '-title' }, 'Triggers'),
      App.el('span', { class: P + '-count' }, '0 rules · 0 firings'),
      App.el('span', { class: 'sp' }),
      App.el('button', { class: 'btn pri sm', type: 'button', onclick: () => addRule(defaultRule()) }, '+ New rule'));
    const list = App.el('div', { class: P + '-list' });
    r.append(App.el('div', { class: P + '-wrap' },
      App.el('p', { class: P + '-intro' }, App.el('b', {}, 'When something happens, do something. '),
        'Pick a source (a knob, the bass, the beat), say when it counts, and choose what the desk does. Use Test to check a rule without any equipment.'),
      head, list));

    const loadShaders = () => fetch('/api/shaders').then(x => x.json()).then(j => {
      shaders = (j && j.shaders) || [];
      shadersLoaded = true;
      sig = '';   // rebuild the cards once, so shader names show up in the sentences and the shader pickers
    }).catch(() => { shadersLoaded = true; });
    App.on('shaders', loadShaders);
    if (!shadersLoaded) loadShaders();
  }

  App.panel({ id: 'triggers', title: 'Triggers', icon: '⚡', order: 35, init, render });
})();
