/* core.js — bus de eventos, API y registro de paneles de Shaderdesk. Los paneles viven en ui/panel_*.js */
'use strict';
const App = (() => {
  const A = { state: null, panels: [], _h: {}, _pend: {}, _learn: null, _prevInputs: {} };
  A.on = (e, f) => ((A._h[e] ||= []).push(f), f);
  A.emit = (e, d) => (A._h[e] || []).forEach(f => { try { f(d); } catch (x) { console.error('PANEL handler ' + e + ': ' + x.stack); } });

  /* hyperscript: A.el('div',{class:'x',onclick:fn,style:{}} ,'texto', hijo...) */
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
  A.addCSS = css => document.head.append(A.el('style', {}, css));
  A.toast = (msg, kind = 'ok') => {
    const t = A.el('div', { class: 'toast ' + kind }, msg);
    document.getElementById('toasts').append(t); setTimeout(() => t.remove(), 3200);
  };
  A.clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  /* Text for a value next to its control: fractions (a 0..1 range) as 0..100, like their inputs. */
  A.fmtValue = (v, min, max, step) => min >= 0 && max <= 1 && max > min
    ? (v * 100).toFixed(step && step < 0.01 ? 1 : 0) : v.toFixed(step < 0.1 ? 2 : 1);
  A.fmtTime = s => { s = Math.max(0, s || 0); const m = Math.floor(s / 60); return String(m).padStart(2, '0') + ':' + (s % 60).toFixed(1).padStart(4, '0'); };
  A.debounce = (f, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms); }; };

  /* ---- API: toda llamada devuelve el estado nuevo y emite 'state' ---- */
  A.post = async (path, body) => {
    if (!OperatorAccess.guard()) return null;
    try {
      const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
      const j = await r.json();
      if (!r.ok) { A.toast(j.error || ('Error ' + r.status), 'bad'); return null; }
      if (j.schema) A._setState(j);
      return j;
    } catch (e) { A.toast('Sin conexión con desk.py', 'bad'); return null; }
  };
  A._setState = s => {
    // valores locales con "pin": mientras el usuario arrastra un control, el servidor no lo pisa
    A.state = s; A.schema = s.schema; A.outputSchema = s.outputSchema || {}; A.emit('state', s);
  };
  A.refresh = async () => {
    try { const r = await fetch('/api/state'); A._setState(await r.json()); document.getElementById('conn').classList.add('on'); }
    catch (e) { document.getElementById('conn').classList.remove('on'); }
  };
  A.set = (patch) => {                       // /api/update, con coalescing a ~30 ms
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
  A.show = () => JSON.parse(JSON.stringify(A.state.show));   // copia editable del documento
  A.bindingFor = param => (A.state.show.bindings || []).find(b => b.param === param) || null;

  /* spec de un parámetro: normal (schema) o de salida (outputSchema) */
  A.spec = param => {
    if (A.schema && A.schema[param]) return A.schema[param];
    if (A.outputSchema && A.outputSchema[param]) return A.outputSchema[param];
    return A.state?.musical?.bindingSchema?.[param] || null;
  };

  /* ---- aprender: el próximo source que cambie en state.inputs ---- */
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
  /* crea (o sustituye) el binding de un parámetro con el rango completo por defecto */
  A.bind = (source, param, low, high) => {
    const sp = A.spec(param), doc = A.show();
    if (!sp) { A.toast('Parámetro desconocido: ' + param, 'bad'); return null; }
    doc.bindings = (doc.bindings || []).filter(b => b.param !== param && !(b.source === source && b.param === param));
    if (low === undefined) { low = sp.type === 'number' ? sp.min : (sp.options ? sp.options[0] : false); }
    if (high === undefined) { high = sp.type === 'number' ? sp.max : (sp.options ? sp.options[sp.options.length - 1] : true); }
    doc.bindings.push({ source, param, low, high });
    return A.configure(doc);
  };
  A.unbind = param => { const d = A.show(); d.bindings = d.bindings.filter(b => b.param !== param); return A.configure(d); };

  /* ---- paneles ---- */
  A.panel = def => A.panels.push(def);
  /* Basic view: the rail shows only what it takes to build and run a show; "Ver todo" adds the advanced panels. */
  const BASIC = new Set(['guide', 'mesa', 'scenes', 'proj', 'timeline', 'inputs', 'lib', 'devices']);
  A.view = {
    all: (() => { try { return localStorage.getItem('desk.view') === 'all'; } catch (_) { return false; } })(),
    apply() {
      const extra = A.panels.filter(p => !BASIC.has(p.id));
      extra.forEach(p => { p.btn.hidden = !this.all && p.id !== A.current; });
      this.btn.textContent = this.all ? 'Ver lo básico' : 'Ver todo (+' + extra.length + ')';
      this.btn.setAttribute('aria-pressed', String(this.all));
      document.body.classList.toggle('basic-view', !this.all);
    },
    toggle() {
      this.all = !this.all;
      try { localStorage.setItem('desk.view', this.all ? 'all' : 'basic'); } catch (_) {}
      this.apply();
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
    const p = A.panels.find(x => x.id === id); if (p && A.state && p.render) safe(p, 'render');
  };
  const safe = (p, fn) => { try { p[fn](fn === 'render' ? A.state : p.root); } catch (x) { console.error('PANEL ' + p.id + ' ' + fn + ': ' + x.stack); } };

  A.boot = async () => {
    window.addEventListener('error', e => console.error('JS error: ' + e.message + ' @' + e.filename + ':' + e.lineno));
    window.addEventListener('unhandledrejection', e => console.error('Promise: ' + (e.reason && e.reason.stack || e.reason)));
    await OperatorAccess.init();
    await A.refresh();
    if (!A.state) { document.getElementById('main').textContent = 'desk.py no responde'; return; }
    const rail = document.getElementById('rail'), main = document.getElementById('main');
    A.panels.sort((a, b) => (a.order || 0) - (b.order || 0)).forEach(p => {
      p.sec = A.el('section', { class: 'panel', id: 'p-' + p.id }); p.root = A.el('div', { class: 'p-' + p.id }); p.sec.append(p.root); main.append(p.sec);
      const ns = 'http://www.w3.org/2000/svg';
      const icon = document.createElementNS(ns, 'svg');
      const use = document.createElementNS(ns, 'use');
      use.setAttribute('href', '/ui/icons.svg#' + p.id);
      icon.setAttribute('aria-hidden', 'true');
      icon.append(use);
      p.btn = A.el('button', { 'aria-label': p.title, onclick: () => A.select(p.id) },
        A.el('span', { class: 'ic' }, icon), p.title);
      rail.append(p.btn); safe(p, 'init');
    });
    A.view.btn = A.el('button', { class: 'rail-more', type: 'button', onclick: () => A.view.toggle() });
    rail.append(A.view.btn);
    A.on('state', s => {
      const c = document.getElementById('clock'); c.textContent = A.fmtTime(s.position) + ' / ' + A.fmtTime(s.show.duration);
      const cur = A.panels.find(p => p.id === A.current); if (cur && cur.render) safe(cur, 'render');
      const bo = document.getElementById('bo'); bo.classList.toggle('bad', !!s.values.blackout); bo.classList.toggle('on', !s.values.blackout);
      bo.textContent = s.values.blackout ? '■ APAGADO' : '● EN VIVO';
    });
    A.live.init();
    document.getElementById('bo').onclick = () => A.set({ blackout: !A.state.values.blackout });
    const hash = location.hash.slice(1);
    A.select(A.panels.some(p => p.id === hash) ? hash : A.panels[0].id);
    A._setState(A.state);
    setInterval(() => { if (!document.hidden) A.refresh(); }, 120);
  };
  return A;
})();
