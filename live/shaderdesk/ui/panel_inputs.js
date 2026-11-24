/* ui/panel_inputs.js — panel "Entradas" de Shaderdesk: monitor de fuentes, aprender, tabla de enlaces y simulador. */
(() => {
  'use strict';

  const P = 'pin'; // prefijo único del panel
  const SRC_RE = /^(midi\.(cc|note)\.\d+\.\d+|midi\.pitch\.\d+|audio\.(rms|level|bass|mid|high|beat|bpm|[bo][1-8])|clock\.(beat|bar|running|bpm|phase\.(1|2|4|8|16))|lfo\.[1-4]|osc\.[\w\/.-]+|gpio\.\d+|pad\.(a\.(1[0-5]|\d)|b\.(3[01]|[12]?\d))|dmx\.([1-9]\d{0,1}|[1-4]\d\d|50\d|51[0-2])|adc\.[0-7])$/;
  const GROUPS = [
    { id: 'clock', label: 'Tempo and phrase phase' },
    { id: 'lfo', label: 'LFO' },
    { id: 'midi', label: 'MIDI' },
    { id: 'audio', label: 'Audio' },
    { id: 'osc', label: 'OSC' },
    { id: 'gpio', label: 'GPIO' },
    { id: 'pad', label: 'Gamepad' },
    { id: 'dmx', label: 'Art-Net / sACN' },
    { id: 'adc', label: 'ADC' }
  ];

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : d; };
  const pct = v => (clamp(v || 0, 0, 1) * 100).toFixed(1) + '%';
  const fmtVal = v => (v == null ? '—' : (Math.round((v || 0) * 100) / 100).toString());
  const prefixOf = s => String(s || '').split('.')[0];
  const groupOf = s => { const p = prefixOf(s); return GROUPS.some(g => g.id === p) ? p : 'other'; };

  function bindableParams() {
    const sc = App.state && App.state.schema;
    const os = App.state && App.state.outputSchema;
    if (!sc) return [];
    const out = [];
    for (const k of Object.keys(sc)) { if (k === 'blackout') continue; const t = sc[k].type; if (t === 'number' || t === 'enum' || t === 'bool') out.push(k); }
    if (os) for (const k of Object.keys(os)) { const t = os[k].type; if (t === 'number' || t === 'enum' || t === 'bool') out.push(k); }
    return out.concat(Object.keys(App.state?.musical?.bindingSchema || {}));
  }

  function fillSelect(sel, params, current) {
    const prev = sel.value;
    if (!params.length) {
      if (sel.options.length !== 1 || sel.options[0].value !== '') { sel.textContent = ''; sel.append(App.el('option', { value: '' }, '—')); }
      return;
    }
    // Evita relleno en cada poll: si valores Y etiquetas ya coinciden, no tocar el select.
    if (sel.options.length === params.length) {
      let same = true;
      for (let i = 0; i < params.length; i++) {
        const o = sel.options[i];
        const sp = App.spec(params[i]);
        if (o.value !== params[i] || o.textContent !== (sp ? sp.label : params[i])) { same = false; break; }
      }
      if (same) {
        if (params.includes(current)) sel.value = current;
        else if (params.includes(prev)) sel.value = prev;
        return;
      }
    }
    sel.textContent = '';
    params.forEach(p => { const sp = App.spec(p); if (!sp) return; sel.append(App.el('option', { value: p }, sp.label)); });
    if (params.includes(current)) sel.value = current;
    else if (params.includes(prev)) sel.value = prev;
  }

  function makeRangeEditor(b, param, onCommit) {
    const sp = App.spec(param);
    const wrap = App.el('div', { class: P + '-range' });
    let lowEl, highEl;

    if (!sp) {
      // Estado obsoleto: el parámetro ya no tiene spec. Mostrar un marcador en vez de romper.
      wrap.append(App.el('span', { class: P + '-dim mono' }, '—'));
      return wrap;
    }

    if (sp.type === 'number') {
      const mk = (val) => App.el('input', {
        type: 'number', class: P + '-num', min: sp.min, max: sp.max, step: sp.step, value: val
      });
      lowEl = mk(b.low); highEl = mk(b.high);
      const commit = () => {
        const lo = clamp(num(lowEl.value, sp.min), sp.min, sp.max);
        const hi = clamp(num(highEl.value, sp.max), sp.min, sp.max);
        lowEl.value = lo; highEl.value = hi;
        onCommit({ low: lo, high: hi });
      };
      [lowEl, highEl].forEach(el => { el.addEventListener('change', commit); el.addEventListener('blur', commit); });
      wrap.append(lowEl, App.el('span', { class: P + '-dash' }, '–'), highEl);
    } else if (sp.type === 'enum') {
      const mk = (val) => {
        const s = App.el('select', { class: P + '-sel' });
        sp.options.forEach(o => s.append(App.el('option', { value: o }, o)));
        s.value = sp.options.includes(val) ? val : sp.options[0];
        return s;
      };
      lowEl = mk(b.low); highEl = mk(b.high);
      const commit = () => onCommit({ low: lowEl.value, high: highEl.value });
      lowEl.addEventListener('change', commit); highEl.addEventListener('change', commit);
      wrap.append(lowEl, App.el('span', { class: P + '-dash' }, '→'), highEl);
    } else { // bool
      const mk = (val) => {
        const s = App.el('select', { class: P + '-sel' });
        s.append(App.el('option', { value: 'true' }, 'Sí'));
        s.append(App.el('option', { value: 'false' }, 'No'));
        s.value = val === false ? 'false' : 'true';
        return s;
      };
      lowEl = mk(b.low); highEl = mk(b.high);
      const commit = () => onCommit({ low: lowEl.value === 'true', high: highEl.value === 'true' });
      lowEl.addEventListener('change', commit); highEl.addEventListener('change', commit);
      wrap.append(lowEl, App.el('span', { class: P + '-dash' }, '→'), highEl);
    }
    return wrap;
  }

  function makeSourceCard(src, val) {
    const card = App.el('div', { class: P + '-card' });
    const head = App.el('div', { class: P + '-cardhead' });
    head.append(App.el('span', { class: P + '-src mono' }, src));
    const valEl = App.el('span', { class: P + '-val mono' }, fmtVal(val));
    head.append(valEl);
    const meter = App.el('div', { class: 'meter ' + P + '-meter' });
    const bar = App.el('i');
    bar.style.width = pct(val);
    meter.append(bar);

    const sel = App.el('select', { class: P + '-sel ' + P + '-bindsel' });
    const okBtn = App.el('button', { class: 'btn sm ' + P + '-ok', disabled: true, title: 'Enlaza esta fuente al parámetro elegido' }, 'Aplicar');
    const linkBtn = App.el('button', { class: 'btn sm ' + P + '-link' }, 'Enlazar');

    const toggle = () => {
      const open = sel.classList.toggle('on');
      okBtn.disabled = !open || !sel.value;
      linkBtn.textContent = open ? 'Cancelar' : 'Enlazar';
    };
    linkBtn.addEventListener('click', toggle);
    sel.addEventListener('change', () => { okBtn.disabled = !sel.value; });
    okBtn.addEventListener('click', async () => {
      const p = sel.value; if (!p) return;
      const res = await App.bind(src, p);
      if (!res) return;
      const sp = App.spec(p);
      App.toast('Enlazado: ' + src + ' → ' + (sp ? sp.label : p), 'ok');
      sel.classList.remove('on'); okBtn.disabled = true; linkBtn.textContent = 'Enlazar';
    });

    card.append(head, meter, App.el('div', { class: P + '-cardfoot' }, linkBtn, sel, okBtn));
    return { card, bar, valEl };
  }

  function makeBindingRow(b) {
    const sp = App.spec(b.param);
    const label = sp ? sp.label : b.param;
    const row = App.el('div', { class: P + '-brow' });

    const srcCell = App.el('div', { class: P + '-cell ' + P + '-srcwrap' });
    srcCell.append(App.el('span', { class: P + '-src mono' }, b.source));
    const mini = App.el('div', { class: 'meter ' + P + '-mini' });
    const miniBar = App.el('i'); miniBar.style.width = '0%';
    mini.append(miniBar);
    srcCell.append(mini);

    const valEl = App.el('span', { class: P + '-val mono dim' }, '—');
    srcCell.append(valEl);

    row.append(srcCell, App.el('span', { class: P + '-arrow' }, '→'));

    const paramCell = App.el('div', { class: P + '-cell ' + P + '-param' });
    paramCell.append(App.el('span', {}, label));
    paramCell.append(App.el('span', { class: P + '-ptype dim mono' }, sp ? sp.type : ''));
    row.append(paramCell);

    const rangeCell = App.el('div', { class: P + '-cell ' + P + '-rangecell' });
    const commit = App.debounce((patch) => {
      const d = App.show();
      const t = (d.bindings || []).find(x => x.source === b.source && x.param === b.param);
      if (t) { t.low = patch.low; t.high = patch.high; }
      App.configure(d);
    }, 250);
    rangeCell.append(makeRangeEditor(b, b.param, commit));
    row.append(rangeCell);

    const invBtn = App.el('button', { class: 'btn sm ' + P + '-inv', title: 'Invertir rango' }, '⇄');
    invBtn.addEventListener('click', () => {
      const d = App.show();
      const t = (d.bindings || []).find(x => x.source === b.source && x.param === b.param);
      if (t) { const tmp = t.low; t.low = t.high; t.high = tmp; App.configure(d); }
    });

    const delBtn = App.el('button', { class: 'btn sm bad ' + P + '-del', title: 'Quitar enlace' }, '✕');
    delBtn.addEventListener('click', () => {
      const d = App.show();
      d.bindings = (d.bindings || []).filter(x => !(x.source === b.source && x.param === b.param));
      App.configure(d);
      App.toast('Enlace eliminado', 'ok');
    });

    const respCell = App.el('div', { class: P + '-cell ' + P + '-respcell' });
    const resp = b.response || {};

    const thInput = App.el('input', { type: 'number', min: '0', max: '1', step: '0.01', value: resp.threshold != null ? resp.threshold : 0.5, class: P + '-resp-in' });
    const atkInput = App.el('input', { type: 'number', min: '0', max: '5000', step: '1', value: resp.attack != null ? resp.attack : 0, class: P + '-resp-in' });
    const relInput = App.el('input', { type: 'number', min: '0', max: '5000', step: '1', value: resp.release != null ? resp.release : 0, class: P + '-resp-in' });
    const curveSel = App.el('select', { class: P + '-resp-sel' },
      App.el('option', { value: 'linear' }, 'Linear'),
      App.el('option', { value: 'smoothstep' }, 'Smooth'),
      App.el('option', { value: 'square' }, 'Square')
    );
    curveSel.value = resp.curve || 'linear';

    const commitResp = App.debounce(() => {
      const d = App.show();
      const t = (d.bindings || []).find(x => x.source === b.source && x.param === b.param);
      if (t) {
        const th = parseFloat(thInput.value);
        const atk = parseInt(atkInput.value, 10);
        const rel = parseInt(relInput.value, 10);
        const cur = curveSel.value;

        t.response = {
          threshold: isFinite(th) ? Math.max(0, Math.min(1, th)) : 0.5,
          attack: isFinite(atk) ? Math.max(0, Math.min(5000, atk)) : 0,
          release: isFinite(rel) ? Math.max(0, Math.min(5000, rel)) : 0,
          curve: ['linear', 'smoothstep', 'square'].includes(cur) ? cur : 'linear'
        };
        App.configure(d);
      }
    }, 250);

    [thInput, atkInput, relInput].forEach(el => el.addEventListener('change', commitResp));
    curveSel.addEventListener('change', commitResp);

    respCell.append(
      App.el('label', { class: P + '-resplbl' }, 'Th ', thInput),
      App.el('label', { class: P + '-resplbl' }, 'Atk ', atkInput),
      App.el('label', { class: P + '-resplbl' }, 'Rel ', relInput),
      curveSel
    );

    const saveBtn = App.el('button', { class: 'btn sm ' + P + '-save', title: 'Guardar copia en escena activa' }, '⤓');
    saveBtn.addEventListener('click', async () => {
      const doc = App.show();
      const sceneName = App.state.scene && App.state.scene.current;
      if (!sceneName) { App.toast('Elige una escena para guardar el mapeo', 'warn'); return; }
      const scene = (doc.scenes || []).find(s => s.name === sceneName);
      if (!scene) { App.toast('Escena no encontrada: ' + sceneName, 'warn'); return; }
      scene.bindings = scene.bindings || [];
      const copy = { source: b.source, param: b.param, low: b.low, high: b.high };
      if (b.response) copy.response = { threshold: b.response.threshold, attack: b.response.attack, release: b.response.release, curve: b.response.curve };
      const idx = scene.bindings.findIndex(x => x.param === b.param);
      if (idx >= 0) scene.bindings[idx] = copy; else scene.bindings.push(copy);
      if (await App.configure(doc)) App.toast('Cue mapping saved → ' + sceneName, 'ok');
    });

    row.append(respCell, invBtn, delBtn);
    if (!b.param.startsWith('outputs.')) row.append(saveBtn);
    return { row, miniBar, valEl };
  }

  function emptyState(icon, title, sub) {
    return App.el('div', { class: P + '-empty' },
      App.el('div', { class: P + '-emptyic' }, icon),
      App.el('div', { class: P + '-emptyt' }, title),
      sub ? App.el('div', { class: P + '-emptysub dim' }, sub) : null);
  }

  function buildMonitor() {
    const inputs = App.state.inputs || {};
    const keys = Object.keys(inputs).sort();
    const grid = App.el('div', { class: P + '-grid' });
    const cards = {};
    if (!keys.length) {
      grid.append(emptyState('🎚', 'Sin fuentes activas', 'Arranca hub.py (MIDI / audio / OSC) o mueve un mando.'));
    } else {
      const byGroup = {};
      keys.forEach(k => { (byGroup[groupOf(k)] = byGroup[groupOf(k)] || []).push(k); });
      const order = GROUPS.map(g => g.id).concat(['other']);
      order.forEach(gid => {
        const list = byGroup[gid]; if (!list) return;
        const gl = GROUPS.find(g => g.id === gid);
        grid.append(App.el('div', { class: P + '-grouplabel' }, gl ? gl.label : 'Otras'));
        list.forEach(k => { const c = makeSourceCard(k, inputs[k]); cards[k] = c; grid.append(c.card); });
      });
    }
    return { grid, cards, sig: JSON.stringify(keys) };
  }

  function buildBindings(sig) {
    const list = (App.state.show && App.state.show.bindings) || [];
    const wrap = App.el('div', { class: P + '-bwrap' });
    const rows = {};
    if (!list.length) {
      wrap.append(emptyState('🔗', 'Sin enlaces todavía', 'Usa “Enlazar” en una fuente o el modo Aprender para conectar una entrada a un parámetro.'));
    } else {
      list.forEach(b => { const r = makeBindingRow(b); rows[b.source + '\u0001' + b.param] = r; wrap.append(r.row); });
    }
    return { wrap, rows, sig };
  }

  App.addCSS(`
  .${P}-panel{display:flex;flex-direction:column;gap:14px}
  .${P}-legend{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
  .${P}-legend .chip{font-size:12px}
  .${P}-count{margin-left:auto;font-size:12px;color:var(--dim);display:flex;align-items:center;gap:7px}
  .${P}-dot{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 10px var(--accent);animation:${P}-pulse 1.6s ease-in-out infinite}
  @keyframes ${P}-pulse{0%,100%{opacity:.35;transform:scale(.8)}50%{opacity:1;transform:scale(1.2)}}
  .${P}-card{background:var(--panel2);border:1px solid var(--line);border-radius:var(--r);padding:11px 12px;display:flex;flex-direction:column;gap:9px;position:relative;overflow:hidden}
  .${P}-card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;background:linear-gradient(var(--accent),var(--magenta));opacity:.55}
  .${P}-cardhead{display:flex;justify-content:space-between;align-items:center;gap:8px}
  .${P}-src{font-size:12px;color:var(--text);word-break:break-all}
  .${P}-val{font-size:12px;color:var(--accent)}
  .${P}-meter{height:8px}
  .${P}-cardfoot{display:flex;align-items:center;gap:6px}
  .${P}-link{white-space:nowrap}
  .${P}-bindsel{flex:1;min-width:0;font-size:12px;padding:5px 6px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px)}
  .${P}-bindsel:not(.on){display:none}
  .${P}-bindsel.on{display:block}
  .${P}-bindsel:not(.on) + .${P}-ok{display:none}
  .${P}-grouplabel{grid-column:1/-1;font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin:6px 0 2px;display:flex;align-items:center;gap:8px}
  .${P}-grouplabel::after{content:'';flex:1;height:1px;background:var(--line)}
  .${P}-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
  .${P}-empty{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:8px;padding:34px 20px;border:1px dashed var(--line);border-radius:var(--r);background:var(--panel2)}
  .${P}-emptyic{font-size:34px;opacity:.85}
  .${P}-emptyt{font-size:15px;font-weight:600}
  .${P}-emptysub{font-size:12.5px;max-width:420px;line-height:1.5}
  .${P}-learn{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:14px 16px;border-radius:var(--r);background:linear-gradient(135deg,rgba(46,230,197,.08),rgba(255,0,200,.06));border:1px solid var(--line)}
  .${P}-learn.on{border-color:var(--accent);box-shadow:inset 0 0 34px rgba(46,230,197,.12)}
  .${P}-learnsel{min-width:180px;font-size:13px;padding:9px 10px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px)}
  .${P}-learnbtn{font-size:15px;padding:10px 20px}
  .${P}-learnmsg{flex:1;min-width:180px;font-size:13px;color:var(--dim);display:flex;align-items:center;gap:9px}
  .${P}-learn.on .${P}-learnmsg{color:var(--accent)}
  .${P}-spin{width:15px;height:15px;border-radius:50%;border:2px solid var(--line);border-top-color:var(--accent);display:inline-block;animation:${P}-spin .8s linear infinite}
  @keyframes ${P}-spin{to{transform:rotate(360deg)}}
  .${P}-bwrap{display:flex;flex-direction:column;gap:8px}
  .${P}-brow{display:grid;grid-template-columns:minmax(150px,1.3fr) 22px minmax(120px,1fr) minmax(150px,1.4fr) auto auto;gap:10px;align-items:center;padding:9px 12px;background:var(--panel2);border:1px solid var(--line);border-radius:var(--r)}
  .${P}-cell{min-width:0}
  .${P}-srcwrap{display:flex;flex-direction:column;gap:5px}
  .${P}-mini{height:5px}
  .${P}-arrow{color:var(--accent);font-size:16px;text-align:center}
  .${P}-param{display:flex;flex-direction:column;gap:2px}
  .${P}-ptype{font-size:10.5px;letter-spacing:.05em;text-transform:uppercase}
  .${P}-rangecell{display:flex;align-items:center;gap:6px}
  .${P}-num{width:74px;font-size:12px;padding:5px 6px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px)}
  .${P}-sel{font-size:12px;padding:5px 6px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px)}
  .${P}-dash{color:var(--dim)}
  .${P}-inv,.${P}-del{padding:6px 9px}
  .${P}-sim{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:14px 16px}
  .${P}-sim input[type=text]{flex:1;min-width:220px;font-family:var(--mono);font-size:13px;padding:9px 10px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:calc(var(--r) - 3px)}
  .${P}-sim input[type=text].bad{border-color:var(--bad);box-shadow:0 0 0 1px var(--bad)}
  .${P}-sim input[type=range]{flex:1;min-width:160px;accent-color:var(--accent)}
  .${P}-simval{font-family:var(--mono);font-size:13px;color:var(--accent);min-width:44px;text-align:right}
  .${P}-hint{font-size:11.5px;color:var(--dim);width:100%}
  @media (max-width:760px){
    .${P}-grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}
    .${P}-brow{grid-template-columns:1fr 22px;grid-auto-rows:auto}
    .${P}-arrow{grid-row:1;grid-column:2}
    .${P}-srcwrap{grid-column:1}
    .${P}-param{grid-column:1;grid-row:2}
    .${P}-rangecell{grid-column:1;grid-row:3}
    .${P}-inv,.${P}-del{grid-column:2;justify-self:end}
    .${P}-count{margin-left:0;width:100%}
  }
  `);

  App.panel({
    id: 'inputs',
    title: 'Entradas',
    icon: '🎚',
    order: 30,

    init(root) {
      const rootEl = App.el('div', { class: P + '-panel' });

      // Cabecera: leyenda + contador
      const legend = App.el('div', { class: P + '-legend' });
      GROUPS.forEach(g => legend.append(App.el('span', { class: 'chip acc' }, g.label)));
      const countEl = App.el('span', { class: P + '-count' }, App.el('span', { class: P + '-dot' }), '0 fuentes activas');
      legend.append(countEl);

      // Monitor
      const monCard = App.el('div', { class: 'card' });
      monCard.append(App.el('div', { class: 'row' }, App.el('span', { class: 'dim' }, 'Fuentes en vivo'), App.el('span', { class: 'sp' })));
      const monBody = App.el('div');
      monCard.append(monBody);

      // Aprender
      const learnCard = App.el('div', { class: 'card' });
      const learnWrap = App.el('div', { class: P + '-learn' });
      const learnSel = App.el('select', { class: P + '-learnsel' });
      const learnBtn = App.el('button', { class: 'btn pri ' + P + '-learnbtn' }, '⚡ Aprender');
      const cancelBtn = App.el('button', { class: 'btn sm ' + P + '-cancel', style: { display: 'none' } }, 'Cancelar');
      const learnMsg = App.el('div', { class: P + '-learnmsg' }, 'Elige un parámetro y pulsa Aprender para capturar la próxima fuente que se mueva.');
      learnWrap.append(learnSel, learnBtn, cancelBtn, learnMsg);
      learnCard.append(App.el('div', { class: 'row' }, App.el('span', {}, 'Aprender'), App.el('span', { class: 'sp' }), App.el('span', { class: 'dim' }, 'auto-enlaza la fuente')), learnWrap);

      // Enlaces
      const bindCard = App.el('div', { class: 'card' });
      bindCard.append(App.el('div', { class: 'row' }, App.el('span', {}, 'Enlaces'), App.el('span', { class: 'sp' })));
      const bindBody = App.el('div');
      bindCard.append(bindBody);

      // Probar fuente
      const simCard = App.el('div', { class: 'card' });
      const simSrc = App.el('input', { type: 'text', placeholder: 'midi.cc.0.7  ·  audio.bass  ·  osc.beat  ·  gpio.3' });
      const simRange = App.el('input', { type: 'range', min: '0', max: '1', step: '0.01', value: '0' });
      const simVal = App.el('span', { class: P + '-simval' }, '0.00');
      const simBtn = App.el('button', { class: 'btn pri sm' }, 'Enviar');
      const simHint = App.el('div', { class: P + '-hint' }, 'Simula una entrada sin hardware. Formato: midi.cc.CANAL.NOTA, midi.pitch.CANAL, audio.<rms|level|bass|mid|high|beat|bpm|b1..b8|o1..o8>, osc.<ruta>, gpio.N, pad.a.N, pad.b.N, dmx.N, adc.N');
      simCard.append(App.el('div', { class: 'row' }, App.el('span', {}, 'Probar fuente'), App.el('span', { class: 'sp' }), App.el('span', { class: 'dim' }, 'simulador')),
        App.el('div', { class: P + '-sim' }, simSrc, simRange, simVal, simBtn, simHint));

      // Easiest flow first: learn a control, then see what is linked, then the raw sources.
      simCard.classList.add('advanced');
      rootEl.append(legend, learnCard, bindCard, monCard, simCard);
      root.append(rootEl);

      // ---- estado interno ----
      const S = { mon: null, bind: null, learn: false };

      // ---- aprender ----
      const setLearnUI = on => {
        S.learn = on;
        learnWrap.classList.toggle('on', on);
        learnSel.disabled = on;
        learnBtn.style.display = on ? 'none' : '';
        cancelBtn.style.display = on ? '' : 'none';
        if (on) {
          learnMsg.textContent = '';
          learnMsg.append(App.el('span', { class: P + '-spin' }), 'Mueve un mando, toca una nota o haz ruido…');
        } else {
          learnMsg.textContent = 'Elige un parámetro y pulsa Aprender para capturar la próxima fuente que se mueva.';
        }
      };
      learnBtn.addEventListener('click', () => {
        const p = learnSel.value; if (!p) { App.toast('Elige un parámetro primero', 'bad'); return; }
        App.learn.start(async src => {
          const res = await App.bind(src, p);
          if (!res) return;
          const sp = App.spec(p);
          App.toast('Aprendido: ' + src + ' → ' + (sp ? sp.label : p), 'ok');
        });
      });
      cancelBtn.addEventListener('click', () => App.learn.cancel());
      App.on('learn', setLearnUI);

      // ---- simulador ----
      const simSend = () => {
        const src = simSrc.value.trim();
        if (!SRC_RE.test(src)) { simSrc.classList.add('bad'); App.toast('Formato de fuente no válido', 'bad'); return; }
        simSrc.classList.remove('bad');
        App.input(src, clamp(num(simRange.value, 0), 0, 1));
      };
      simRange.addEventListener('input', () => { simVal.textContent = App.fmtValue(num(simRange.value, 0), 0, 1, .01); });
      simBtn.addEventListener('click', simSend);
      simSrc.addEventListener('keydown', e => { if (e.key === 'Enter') simSend(); });

      // ---- render ----
      function render(state) {
        if (!state) return;
        const inputs = state.inputs || {};
        const keys = Object.keys(inputs);

        // contador
        countEl.textContent = keys.length + (keys.length === 1 ? ' fuente activa' : ' fuentes activas');

        // monitor: reconstruir solo si cambia el conjunto de fuentes
        const sig = JSON.stringify(keys.slice().sort());
        if (!S.mon || S.mon.sig !== sig) {
          monBody.textContent = '';
          S.mon = buildMonitor();
          monBody.append(S.mon.grid);
        } else {
          for (const k of keys) { const c = S.mon.cards[k]; if (c) { c.bar.style.width = pct(inputs[k]); c.valEl.textContent = fmtVal(inputs[k]); } }
        }

        // enlaces: firma compartida con label + low/high para reconstruir solo en cambios reales
        const blist = (state.show && state.show.bindings) || [];
        const bsig = JSON.stringify(blist.map(b => {
          const sp = App.spec(b.param);
          return b.source + '\u0001' + b.param + '\u0001' + (sp ? sp.label : b.param) + '\u0001' + b.low + '\u0001' + b.high;
        }));
        if (!S.bind || S.bind.sig !== bsig) {
          bindBody.textContent = '';
          S.bind = buildBindings(bsig);
          bindBody.append(S.bind.wrap);
        } else {
          for (const b of blist) {
            const r = S.bind.rows[b.source + '\u0001' + b.param];
            if (r) {
              r.miniBar.style.width = pct(inputs[b.source]);
              if (r.valEl) {
                const srcVal = inputs[b.source];
                const outVal = b.param.startsWith('outputs.') ? (state.outputValues || {})[b.param] : (state.values || {})[b.param];
                r.valEl.textContent = outVal != null ? fmtVal(outVal) : '—';
              }
            }
          }
        }

        // selects de parámetro (estructura estable, solo refrescar opciones)
        const params = bindableParams();
        fillSelect(learnSel, params, learnSel.value);
        for (const k of keys) { const c = S.mon && S.mon.cards[k]; if (c && c.card) { const sel = c.card.querySelector('.' + P + '-bindsel'); if (sel) fillSelect(sel, params, sel.value); } }
      }

      this.render = render;
      return { render };
    }
  });
})();
