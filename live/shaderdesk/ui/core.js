/* core.js — Shaderdesk event bus, API and panel registry. The panels live in ui/panel_*.js */
'use strict';
const App = (() => {
  const A = { state: null, panels: [], _h: {}, _pend: {}, _learn: null, _prevInputs: {} };
  A.on = (e, f) => ((A._h[e] ||= []).push(f), f);
  A.emit = (e, d) => (A._h[e] || []).forEach(f => { try { f(d); } catch (x) { console.error('PANEL handler ' + e + ': ' + x.stack); } });

  /* hyperscript: A.el('div',{class:'x',onclick:fn,style:{}} ,'text', child...) */
  A.el = (tag, attrs, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') n.className = v;
      else if (k === 'style' && typeof v === 'object') Object.assign(n.style, v);
      else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v);
      else if (k in n && k !== 'list') { try { n[k] = v; } catch (_) { n.setAttribute(k, v); } }
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids.flat(9)) if (c != null && c !== false) n.append(c.nodeType ? c : document.createTextNode(String(c)));
    if (tag === 'input') A.percent(n);
    return n;
  };

  /* Fractions on screen as 0..100: a number or range input whose whole range lies in 0..1 shows percent, while
     its value and valueAsNumber keep reading and writing 0..1, so panel code and the API stay unchanged. */
  const nativeValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  const nativeNumber = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'valueAsNumber');
  const tidy = v => Math.round(v * 1e6) / 1e6;
  A.percent = input => {
    if (!['number', 'range'].includes(input.type) || input.dataset.percent) return input;
    const min = parseFloat(input.getAttribute('min')), max = parseFloat(input.getAttribute('max'));
    if (!(min >= 0 && max <= 1 && max > min)) return input;
    const current = nativeValue.get.call(input), step = input.getAttribute('step');
    input.dataset.percent = '1';
    input.min = tidy(min * 100);
    input.max = tidy(max * 100);
    input.step = step && step !== 'any' ? tidy(parseFloat(step) * 100) : 'any';
    Object.defineProperty(input, 'value', {
      configurable: true,
      get() { const raw = nativeValue.get.call(this); return raw === '' ? '' : String(tidy(parseFloat(raw) / 100)); },
      set(v) { const n = parseFloat(v); nativeValue.set.call(this, Number.isFinite(n) ? String(tidy(n * 100)) : ''); },
    });
    Object.defineProperty(input, 'valueAsNumber', {
      configurable: true,
      get() { return nativeNumber.get.call(this) / 100; },
      set(v) { nativeNumber.set.call(this, v * 100); },
    });
    input.value = current;
    return input;
  };

  /* The mouse wheel over a number field or slider moves it one step (Shift: a tenth of a step). */
  const wheelChange = new WeakMap();
  document.addEventListener('wheel', e => {
    const input = e.target;
    if (!(input instanceof HTMLInputElement) || !['number', 'range'].includes(input.type) || input.disabled || input.readOnly) return;
    e.preventDefault();
    if (document.activeElement !== input) input.focus({ preventScroll: true });  // panels leave focused fields alone
    const min = parseFloat(input.min), max = parseFloat(input.max), step = parseFloat(input.step);
    const unit = (Number.isFinite(step) && step > 0 ? step : (Number.isFinite(min) && Number.isFinite(max) && max - min <= 10 ? (max - min) / 100 : 1)) * (e.shiftKey ? 0.1 : 1);
    const now = parseFloat(nativeValue.get.call(input));
    let next = (Number.isFinite(now) ? now : (Number.isFinite(min) ? min : 0)) + (e.deltaY < 0 || e.deltaX < 0 ? unit : -unit);
    if (Number.isFinite(min)) next = Math.max(min, next);
    if (Number.isFinite(max)) next = Math.min(max, next);
    nativeValue.set.call(input, String(tidy(next)));
    input.dispatchEvent(new Event('input', { bubbles: true }));
    clearTimeout(wheelChange.get(input));
    wheelChange.set(input, setTimeout(() => input.dispatchEvent(new Event('change', { bubbles: true })), 250));
  }, { passive: false });
  /* A symbol of ui/icons.svg, hidden from screen readers: the control around it carries the name. */
  A.icon = id => {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg'), use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '/ui/icons.svg#' + id);
    svg.setAttribute('aria-hidden', 'true');
    svg.append(use);
    return svg;
  };
  A.addCSS = css => document.head.append(A.el('style', {}, css));
  /* A colour token of the current style for a canvas: App.ink('accent') or App.ink('accent', .28). Kept until the style
     changes ('appearance'), because reading computed styles on every frame is slow. */
  const inks = new Map();
  A.ink = (name, alpha = 1) => {
    let hex = inks.get(name);
    if (!hex) inks.set(name, hex = getComputedStyle(document.documentElement).getPropertyValue('--' + name).trim());
    return alpha < 1 ? hex + Math.round(alpha * 255).toString(16).padStart(2, '0') : hex;
  };
  A.on('appearance', () => inks.clear());
  /* Toasts: success ones fade after 3.5 s, errors stay 9 s (role=alert), every toast can be dismissed with a click
     or its ✕, an identical message that is still on screen only counts up (x2) instead of stacking. In Perform mode
     success ones are gone in 1.8 s and base.css lets taps through them.
     opts.action = {label, run} adds a button (the notice waits while it has the focus). Returns {dismiss}. */
  const toastLive = new Map();
  const dropToast = key => {
    const t = toastLive.get(key); if (!t) return;
    clearTimeout(t.timer); toastLive.delete(key); t.node.remove();
  };
  A.toast = (msg, kind = 'ok', opts = {}) => {
    const box = document.getElementById('toasts'); if (!box) return;
    const text = String(msg), key = kind + '|' + text;
    const ms = opts.ms || (kind === 'bad' ? 9000 : A.live && A.live.active ? 1800 : 3500);
    if (opts.action) dropToast(key);                            // the button must act on the latest change
    let t = toastLive.get(key);
    if (t) {
      clearTimeout(t.timer); t.n++; t.count.textContent = '\u00d7' + t.n; t.count.hidden = false;
    } else {
      const count = A.el('span', { class: 'toast-n', hidden: true });
      const node = A.el('div', { class: 'toast ' + kind, role: kind === 'bad' ? 'alert' : 'status', onclick: () => dropToast(key) },
        A.el('span', { class: 'toast-msg' }, text), count,
        opts.action && A.el('button', { class: 'btn sm toast-act', type: 'button',
          onclick: () => { dropToast(key); opts.action.run(); } }, opts.action.label),
        A.el('button', { class: 'toast-x', type: 'button', 'aria-label': 'Dismiss notification', onclick: () => dropToast(key) }, '\u2715'));
      t = { node, count, n: 1, timer: 0 };
      if (opts.action) {
        const entry = t;
        node.classList.add('has-action');
        node.addEventListener('focusin', () => clearTimeout(entry.timer));
        node.addEventListener('focusout', () => { entry.timer = setTimeout(() => dropToast(key), ms); });
      }
      toastLive.set(key, t); box.append(node);
      const most = window.matchMedia('(max-width:760px)').matches ? 2 : 4;     // fewer on a phone: they sit over the page
      while (toastLive.size > most) dropToast(toastLive.keys().next().value);
    }
    t.timer = setTimeout(() => dropToast(key), ms);
    const shown = t;
    return { dismiss: () => { if (toastLive.get(key) === shown) dropToast(key); } };
  };

  /* Dialogs: native <dialog class="dlg"> (styles in base.css). App.confirm and App.prompt replace the browser's
     confirm()/prompt(): they resolve instead of blocking, look like the desk, and work with touch and keyboard. */
  let dialogCount = 0;
  const openDialog = build => new Promise(resolve => {
    const dlg = A.el('dialog', { class: 'dlg' }), id = 'dlg-' + (++dialogCount);
    let result = null;
    const done = v => { result = v; if (dlg.open) dlg.close(); };
    const focus = build(dlg, done, id);
    dlg.addEventListener('close', () => { dlg.remove(); resolve(result); });
    document.body.append(dlg);
    dlg.showModal();
    if (focus) focus.focus();
  });
  /* App.confirm(message, {ok:'Delete', cancel:'Cancel', title:'Delete scene?', danger:true}) -> Promise<boolean> */
  A.confirm = (message, o = {}) => openDialog((dlg, done, id) => {
    const okBtn = A.el('button', { class: 'btn ' + (o.danger ? 'bad' : 'pri'), type: 'button', onclick: () => done(true) }, o.ok || 'OK');
    const noBtn = A.el('button', { class: 'btn', type: 'button', onclick: () => done(false) }, o.cancel || 'Cancel');
    dlg.setAttribute('aria-labelledby', id + '-t'); dlg.setAttribute('aria-describedby', id + '-m');
    dlg.append(A.el('h2', { id: id + '-t' }, o.title || (o.danger ? 'Are you sure?' : 'Please confirm')),
      A.el('p', { id: id + '-m', class: 'dlg-text' }, message),
      A.el('div', { class: 'dlg-actions' }, noBtn, okBtn));
    return o.danger ? noBtn : okBtn;       // a destructive question never has "yes" under the Enter key
  }).then(v => v === true);
  /* App.prompt(label, {value, placeholder, title, ok, maxLength, validate}) -> Promise<string|null>
     validate(text) may return an error message (the dialog stays open and shows it); anything else accepts. */
  A.prompt = (label, o = {}) => openDialog((dlg, done, id) => {
    const input = A.el('input', { type: 'text', id: id + '-i', value: o.value || '', placeholder: o.placeholder || '',
      maxLength: o.maxLength || 200, autocomplete: 'off', spellcheck: false, 'aria-describedby': id + '-e' });
    const err = A.el('p', { id: id + '-e', class: 'dlg-error', role: 'alert' });
    const form = A.el('form', { class: 'dlg-prompt', novalidate: true, onsubmit: e => {
      e.preventDefault();
      const text = input.value.trim();
      const problem = o.validate ? o.validate(text) : '';
      if (problem !== undefined && problem !== null && problem !== true && problem !== '') {
        err.textContent = typeof problem === 'string' ? problem : 'That value is not valid.';
        input.setAttribute('aria-invalid', 'true'); input.focus(); return;
      }
      done(text);
    } },
      A.el('label', { for: id + '-i' }, label), input, err,
      A.el('div', { class: 'dlg-actions' },
        A.el('button', { class: 'btn', type: 'button', onclick: () => done(null) }, 'Cancel'),
        A.el('button', { class: 'btn pri', type: 'submit' }, o.ok || 'OK')));
    input.addEventListener('input', () => { err.textContent = ''; input.removeAttribute('aria-invalid'); });
    dlg.setAttribute('aria-labelledby', id + '-t');
    dlg.append(A.el('h2', { id: id + '-t' }, o.title || label), form);
    setTimeout(() => input.select(), 0);
    return input;
  });
  A.clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  /* Text for a value next to its control: fractions (a 0..1 range) as 0..100, like their inputs. */
  A.fmtValue = (v, min, max, step) => min >= 0 && max <= 1 && max > min
    ? (v * 100).toFixed(step && step < 0.01 ? 1 : 0) : v.toFixed(step < 0.1 ? 2 : 1);
  A.fmtTime = s => { s = Math.max(0, s || 0); const m = Math.floor(s / 60); return String(m).padStart(2, '0') + ':' + (s % 60).toFixed(1).padStart(4, '0'); };
  A.debounce = (f, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms); }; };

  /* ---- API: every call returns the new state and emits 'state' ---- */
  /* Connection health: the red dot shows at the first failed poll; the "lost connection" banner (shell.js) needs two
     in a row so one slow request does not flash it. 'connection' is emitted with true/false when that changes. */
  A.conn = { ok: true, fails: 0 };
  const setConn = ok => {
    const dot = document.getElementById('conn');
    if (dot) { dot.classList.toggle('on', ok); dot.title = ok ? 'Connected to the desk' : 'No connection to the desk'; }
    if (ok) {
      A.conn.fails = 0;
      if (!A.conn.ok) { A.conn.ok = true; A.emit('connection', true); }
    } else if (++A.conn.fails >= 2 && A.conn.ok) { A.conn.ok = false; A.emit('connection', false); }
  };
  let changes = 0;                            // answers to a change applied so far
  A.post = async (path, body) => {
    if (!OperatorAccess.guard()) return null;
    let r;
    try { r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }); }
    catch (e) { setConn(false); A.toast('No connection to the desk. The change was not applied.', 'bad'); return null; }
    let j = null;
    try { j = await r.json(); } catch (e) { /* a reply that is not JSON is handled below */ }
    if (!r.ok) { A.toast((j && j.error) || ('Error ' + r.status), 'bad'); return null; }
    if (!j) { A.toast('The desk sent a reply that could not be read.', 'bad'); return null; }
    if (j.schema) { changes++; A._setState(j); }
    return j;
  };
  A._setState = s => {
    // local values with "pin": while the user drags a control, the server does not overwrite it
    A.state = s; A.schema = s.schema; A.outputSchema = s.outputSchema || {}; A.emit('state', s);
  };
  A.refresh = async () => {
    const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 8000), asked = changes;
    try {
      const r = await fetch('/api/state', { signal: abort.signal });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const state = await r.json();
      // Asked before a change that has already been answered: it may be older, and would undo it on screen.
      if (asked === changes) A._setState(state);
      setConn(true); return true;
    } catch (e) { setConn(false); return false; }
    finally { clearTimeout(timer); }
  };
  A.set = (patch) => {                       // /api/update, with coalescing to ~30 ms
    if (!OperatorAccess.guard()) return;
    Object.assign(A._pend, patch); clearTimeout(A._pt);
    A._pt = setTimeout(() => { const p = A._pend; A._pend = {}; A.post('/api/update', p); }, 30);
    if (A.state) Object.assign(A.state.values, patch);
  };
  A.transport = (action, extra) => A.post('/api/transport', Object.assign({ action }, extra));
  A.configure = doc => A.post('/api/configure', doc);
  A.output = cmd => A.post('/api/output', cmd);
  A.shader = id => A.post('/api/shader', { id });
  A.project = (action, name) => A.post('/api/project', { action, name });
  A.demo = name => A.post('/api/demo', { name });
  A.triggers = rules => A.post('/api/triggers', { rules });
  A.launchpad = config => A.post('/api/launchpad', { config });
  A.input = (source, value) => A.post('/api/input', { source, value });
  A.show = () => JSON.parse(JSON.stringify(A.state.show));   // editable copy of the document
  A.bindingFor = param => (A.state.show.bindings || []).find(b => b.param === param) || null;

  /* spec of a parameter: normal (schema) or output (outputSchema) */
  A.spec = param => {
    if (A.schema && A.schema[param]) return A.schema[param];
    if (A.outputSchema && A.outputSchema[param]) return A.outputSchema[param];
    return A.state?.musical?.bindingSchema?.[param] || null;
  };

  /* ---- learn: the next source that changes in state.inputs ---- */
  A.learn = {
    start(cb) { A._learn = cb; A._prevInputs = Object.assign({}, A.state ? A.state.inputs : {}); A.emit('learn', true); },
    cancel() { A._learn = null; A.emit('learn', false); },
    get active() { return !!A._learn; }
  };
  A.on('state', s => {
    if (!A._learn) return;
    for (const [k, v] of Object.entries(s.inputs || {})) {
      if (k.startsWith('clock.') || k.startsWith('lfo.')) continue;
      const p = A._prevInputs[k];
      if (p === undefined || Math.abs(p - v) > 0.04) { const cb = A._learn; A._learn = null; A.emit('learn', false); cb(k); return; }
    }
  });
  /* creates (or replaces) the binding of a parameter with the full default range */
  A.bind = (source, param, low, high) => {
    const sp = A.spec(param), doc = A.show();
    if (!sp) { A.toast('Unknown parameter: ' + param, 'bad'); return null; }
    doc.bindings = (doc.bindings || []).filter(b => b.param !== param && !(b.source === source && b.param === param));
    if (low === undefined) { low = sp.type === 'number' ? sp.min : (sp.options ? sp.options[0] : false); }
    if (high === undefined) { high = sp.type === 'number' ? sp.max : (sp.options ? sp.options[sp.options.length - 1] : true); }
    doc.bindings.push({ source, param, low, high });
    return A.configure(doc);
  };
  A.unbind = param => { const d = A.show(); d.bindings = d.bindings.filter(b => b.param !== param); return A.configure(d); };

  /* ---- panels ---- */
  A.panel = def => A.panels.push(def);
  /* Basic view: the rail shows only what it takes to build and run a show; "Show advanced" adds the advanced panels
     (and the controls marked .advanced inside the basic ones). The rail is grouped by the job to do, from ShellLogic. */
  const BASIC = new Set(ShellLogic.BASIC);
  A.view = {
    all: (() => { try { return localStorage.getItem('desk.view') === 'all'; } catch (_) { return false; } })(),
    apply() {
      const extra = A.panels.filter(p => !BASIC.has(p.id));
      extra.forEach(p => { p.btn.hidden = !this.all && p.id !== A.current; });
      (A.railGroups || []).forEach(g => { g.el.hidden = g.btns.every(b => b.hidden); });
      const label = this.all ? '\u2212 Hide advanced' : '+ Advanced (' + extra.length + ')';
      if (this.btn.textContent !== label) this.btn.textContent = label;
      this.btn.title = this.all ? 'Back to the basic view' : 'Advanced view: adds ' + extra.length + ' panels ('
        + extra.map(p => p.title).join(', ') + ') and the extra controls inside the basic panels';
      this.btn.setAttribute('aria-expanded', String(this.all));
      document.body.classList.toggle('basic-view', !this.all);
    },
    toggle() {
      this.all = !this.all;
      try { localStorage.setItem('desk.view', this.all ? 'all' : 'basic'); } catch (_) {}
      this.apply();
      A.emit('view', this.all);
    },
  };       // {id,title,icon,order,init(root),render(state)}
  A.select = id => {
    if (!A.live.allowed(id)) return;
    A.panels.forEach(p => {
      const selected = p.id === id;
      p.sec.classList.toggle('on', selected);
      p.btn.classList.toggle('on', selected);
      if (selected) p.btn.setAttribute('aria-current', 'page');
      else p.btn.removeAttribute('aria-current');
    });
    A.current = id; try { history.replaceState(null, '', '#' + id); } catch (_) {}
    if (A.view.btn) A.view.apply();
    const p = A.panels.find(x => x.id === id);
    if (p) {
      document.title = p.title + ' \u00b7 Shaderdesk';
      if (!p.btn.hidden) p.btn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    }
    if (p && A.state && p.render) safe(p, 'render');
    A.emit('select', id);
  };
  const safe = (p, fn) => { try { p[fn](fn === 'render' ? A.state : p.root); } catch (x) { console.error('PANEL ' + p.id + ' ' + fn + ': ' + x.stack); } };

  /* The poll: every 120 ms, never overlapping (a slow desk must not pile up requests); once per second while the
     connection is down. */
  const poll = async () => {
    const t0 = performance.now();
    if (!document.hidden) await A.refresh();
    setTimeout(poll, A.conn.ok ? Math.max(0, 120 - (performance.now() - t0)) : 1000);
  };

  A.boot = async () => {
    window.addEventListener('error', e => console.error('JS error: ' + e.message + ' @' + e.filename + ':' + e.lineno));
    window.addEventListener('unhandledrejection', e => console.error('Promise: ' + (e.reason && e.reason.stack || e.reason)));
    await OperatorAccess.init();
    const main = document.getElementById('main');
    if (!await A.refresh()) {            // the desk is starting or the Wi-Fi is down: keep trying, the banner explains it
      main.textContent = 'Waiting for the desk\u2026';
      A.conn.fails = Math.max(A.conn.fails, 2); setConn(false);
      while (!await A.refresh()) await new Promise(r => setTimeout(r, 1500));
      main.textContent = '';
    }
    const rail = document.getElementById('rail');
    const layout = ShellLogic.railLayout(A.panels);
    const position = new Map(layout.flatMap(g => g.ids).map((id, i) => [id, i]));
    A.panels.sort((a, b) => position.get(a.id) - position.get(b.id));    // Alt+1..9 follow the rail
    const byId = new Map(A.panels.map(p => [p.id, p]));
    A.railGroups = layout.map(g => {
      const items = A.el('div', { class: 'rail-items' });
      const label = A.el('span', { class: 'rail-label', id: 'rail-g-' + g.id }, g.label);
      const el = A.el('div', { class: 'rail-group', role: 'group', 'aria-labelledby': 'rail-g-' + g.id, 'data-group': g.id }, label, items);
      rail.append(el);
      return { id: g.id, el, items, btns: [], ids: g.ids };
    });
    for (const g of A.railGroups) for (const id of g.ids) {
      const p = byId.get(id);
      p.sec = A.el('section', { class: 'panel', id: 'p-' + p.id }); p.root = A.el('div', { class: 'p-' + p.id }); p.sec.append(p.root); main.append(p.sec);
      p.btn = A.el('button', { 'aria-label': p.title, onclick: () => A.select(p.id) },
        A.el('span', { class: 'ic' }, A.icon(p.id)), p.title);
      g.items.append(p.btn); g.btns.push(p.btn); p.group = g.id; safe(p, 'init');
    }
    A.view.btn = A.el('button', { class: 'rail-more', type: 'button', 'aria-expanded': 'false', onclick: () => A.view.toggle() });
    rail.append(A.view.btn);
    // header texts: write to the DOM only when they change (this runs on every poll)
    const clock = document.getElementById('clock'), bo = document.getElementById('bo');
    const boMain = A.el('span', { class: 'bo-main' }), boSub = A.el('span', { class: 'bo-sub' });
    bo.replaceChildren(boMain, boSub); bo.setAttribute('aria-label', 'Blackout');
    const frz = document.getElementById('frz'), frzText = A.el('span', {});
    frz.replaceChildren(A.icon('freeze'), frzText);        // narrow top bars show only the snowflake (base.css)
    let clockText = '', boState = null, frzState = null;
    A.on('state', s => {
      const text = A.fmtTime(s.position) + ' / ' + A.fmtTime(s.show.duration);
      if (text !== clockText) { clockText = text; clock.textContent = text; }
      const cur = A.panels.find(p => p.id === A.current); if (cur && cur.render) safe(cur, 'render');
      const out = !!s.values.blackout;
      if (out !== boState) {
        boState = out;
        bo.classList.toggle('bad', out); bo.classList.toggle('on', !out);
        bo.setAttribute('aria-pressed', String(out));
        bo.title = out ? 'Blackout is on: the projection is black. Click to go live again (B)' : 'Master blackout: click to turn the projection black without stopping anything (B)';
        boMain.textContent = out ? '\u25a0 BLACKOUT' : '\u25cf LIVE';
        boSub.replaceChildren(A.el('span', { class: 'bo-verb' }, 'Press to '), out ? 'go live' : 'black out');
      }
      const frozen = !!s.values.freeze;
      if (frozen !== frzState) {
        frzState = frozen;
        frz.setAttribute('aria-pressed', String(frozen));
        frzText.textContent = frozen ? 'Frozen' : 'Freeze';
        frz.title = frozen ? 'The projectors are holding one picture while you edit. Click to show the live output again'
          : 'Freeze output: hold the current picture on the projectors while you keep editing';
      }
    });
    A.live.init();
    bo.onclick = () => A.set({ blackout: !A.state.values.blackout });
    frz.onclick = () => A.set({ freeze: !A.state.values.freeze });
    const hash = location.hash.slice(1);
    A.select(A.panels.some(p => p.id === hash) ? hash : A.panels[0].id);
    A._setState(A.state);
    A.emit('ready', true);
    poll();
  };
  return A;
})();
