/* ============================================================
   panel_devices.js — "Devices" panel for web VJ desk
   Vanilla JS · ES2020 · no dependencies · dark style
   ============================================================ */

/* ---------- CSS (prefijo dv-) ---------- */
App.addCSS(`
.dv-wrap{display:flex;flex-direction:column;gap:14px}
.dv-sec{display:flex;align-items:center;gap:8px;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);margin-top:2px}
.dv-sec::before{content:'';width:8px;height:8px;border-radius:2px;background:var(--accent);box-shadow:0 0 10px var(--accent)}
.dv-sec .dv-secn{margin-left:auto;font-weight:600;letter-spacing:.02em;text-transform:none;color:var(--dim);font-size:11px}

/* --- tarjeta de estado --- */
.dv-status{display:flex;flex-wrap:wrap;align-items:center;gap:14px;padding:14px 16px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel2)}
.dv-dot{width:13px;height:13px;border-radius:50%;flex:none;background:#8a93a6;box-shadow:0 0 0 4px rgba(138,147,166,.15);transition:background .2s,box-shadow .2s}
.dv-dot.ok{background:var(--ok);box-shadow:0 0 0 4px rgba(74,222,128,.18),0 0 16px rgba(74,222,128,.55);animation:dv-pulse 1.9s ease-in-out infinite}
.dv-dot.err{background:var(--bad);box-shadow:0 0 0 4px rgba(248,113,113,.18),0 0 16px rgba(248,113,113,.5)}
@keyframes dv-pulse{0%,100%{box-shadow:0 0 0 4px rgba(74,222,128,.18),0 0 14px rgba(74,222,128,.5)}50%{box-shadow:0 0 0 7px rgba(74,222,128,.05),0 0 26px rgba(74,222,128,.8)}}
.dv-status-main{flex:1;min-width:0}
.dv-status-title{font-size:15px;font-weight:700;color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dv-status-sub{font-size:12px;color:var(--dim);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dv-status-actions{display:flex;gap:8px;flex:none}
.dv-log{flex:1 0 100%;margin-top:0;border-top:1px solid var(--line);padding-top:10px}
.dv-log summary{cursor:pointer;font-size:12px;font-weight:600;color:var(--dim);user-select:none;list-style:none;display:flex;align-items:center;gap:6px}
.dv-log summary::-webkit-details-marker{display:none}
.dv-log summary::before{content:'▸';transition:transform .15s;font-size:10px}
.dv-log[open] summary::before{transform:rotate(90deg)}
.dv-logerr{font-size:12px;color:var(--bad);margin-top:8px;word-break:break-word}
.dv-loglist{margin-top:8px;max-height:170px;overflow:auto;display:flex;flex-direction:column;gap:3px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11.5px;line-height:1.5}
.dv-logline{color:var(--dim);white-space:pre-wrap;word-break:break-word;padding-left:2px}
.dv-logline:last-child{color:var(--text)}
.dv-logempty{color:var(--dim);font-style:italic;font-size:12px;margin-top:8px}

/* --- tarjetas de dispositivo --- */
.dv-devs{display:flex;flex-direction:column;gap:10px}
.dv-dev{border:1px solid var(--line);border-radius:var(--r);background:var(--panel2);padding:13px 14px;display:flex;flex-direction:column;gap:12px;transition:border-color .2s,box-shadow .2s}
.dv-dev.on{border-color:color-mix(in srgb,var(--accent) 45%,var(--line));box-shadow:0 0 0 1px color-mix(in srgb,var(--accent) 22%,transparent)}
.dv-dev-head{display:flex;align-items:center;gap:12px}
.dv-dev-ico{width:38px;height:38px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:19px;background:var(--panel);border:1px solid var(--line);flex:none}
.dv-dev-txt{flex:1;min-width:0}
.dv-dev-name{font-size:14px;font-weight:700;color:var(--text)}
.dv-dev-desc{font-size:12px;color:var(--dim);margin-top:2px;line-height:1.4}
.dv-dev-body{display:flex;flex-direction:column;gap:8px}
.dv-dev-body.disabled{opacity:.45;pointer-events:none}
.dv-dev-body.disabled .dv-note{opacity:.7}
.dv-note{font-size:12px;color:var(--dim);line-height:1.45}
.dv-note b{color:var(--text);font-weight:600}
.dv-missing{display:flex;align-items:center;gap:8px;font-size:12px;color:#fbbf24;background:rgba(251,191,36,.1);border:1px solid rgba(251,191,36,.3);border-radius:8px;padding:8px 10px}
.dv-missing b{font-weight:700}

/* --- controles --- */
.dv-field{display:flex;flex-direction:column;gap:5px}
.dv-label{font-size:11px;font-weight:600;color:var(--dim);text-transform:uppercase;letter-spacing:.04em}
.dv-input,.dv-select{width:100%;background:var(--panel);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:9px 11px;font-size:13px;font-family:inherit;transition:border-color .15s,box-shadow .15s}
.dv-input:focus,.dv-select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent)}
.dv-input.err,.dv-select.err{border-color:var(--bad);box-shadow:0 0 0 3px color-mix(in srgb,var(--bad) 22%,transparent)}
.dv-err{font-size:11.5px;color:var(--bad);min-height:0}
.dv-err:empty{display:none}

/* --- switch --- */
.dv-switch{position:relative;display:inline-block;width:46px;height:26px;flex:none}
.dv-switch input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer;z-index:2}
.dv-track{position:absolute;inset:0;background:var(--panel);border:1px solid var(--line);border-radius:999px;transition:background .2s,border-color .2s}
.dv-knob{position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:#8a93a6;transition:transform .2s,background .2s;box-shadow:0 1px 3px rgba(0,0,0,.4)}
.dv-switch input:checked ~ .dv-track{background:color-mix(in srgb,var(--accent) 32%,var(--panel));border-color:var(--accent)}
.dv-switch input:checked ~ .dv-knob{transform:translateX(20px);background:var(--accent)}
.dv-switch input:focus-visible ~ .dv-track{box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 30%,transparent)}

/* --- barra de acciones --- */
.dv-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:sticky;bottom:-40px;z-index:3;background:var(--bg);padding:10px 0 14px;margin-bottom:-40px;border-top:1px solid var(--line)}
.dv-dirty{display:inline-flex;align-items:center;gap:7px;font-size:12px;font-weight:600;color:#fbbf24}
.dv-dirty .dv-dot{width:9px;height:9px;background:#fbbf24;box-shadow:0 0 10px rgba(251,191,36,.6);animation:dv-pulse2 1.4s ease-in-out infinite}
@keyframes dv-pulse2{0%,100%{opacity:1}50%{opacity:.35}}
.dv-actions .dv-spacer{flex:1}

/* --- responsive 390px --- */
@media (max-width:520px){
  .dv-status{flex-wrap:wrap}
  .dv-status-actions{width:100%;justify-content:flex-end}
  .dv-dev-head{gap:10px}
  .dv-dev-ico{width:34px;height:34px;font-size:17px}
  .dv-actions{gap:8px}
  .dv-actions .btn{flex:1;min-width:0}
  .dv-actions .dv-spacer{display:none}
}
`);

/* ============================================================ */

App.panel({
  id: 'devices',
  title: 'Devices',
  icon: '🎛',
  order: 35,

  init(root) {
    const S = {
      loaded: false, loading: false, applying: false, dirty: false,
      status: null, detect: null,
      cfg: { simulate:false, midi:{enabled:false,port:'',out:''}, audio:{enabled:false,device:'default'}, osc:{enabled:false,port:9000}, gpio:{enabled:false,pins:[]}, joystick:{enabled:false,path:''}, artnet:{enabled:false,universe:0}, sacn:{enabled:false,universe:1}, adc:{enabled:false,bus:1,addr:72} },
      refs: {},
    };

    /* ---------- helpers ---------- */
    const norm = (s) => String(s || '').trim().toLowerCase();
    const normPort = (s) => String(s || '').trim();
    const normPins = (arr) => (Array.isArray(arr) ? arr : []).map((x) => parseInt(x, 10)).filter((n) => Number.isFinite(n));

    const cfgEqual = (a, b) => {
      if (!a || !b) return false;
      if (!!a.simulate !== !!b.simulate) return false;
      for (const k of ['midi', 'audio', 'osc', 'gpio', 'joystick', 'artnet', 'sacn', 'adc']) {
        const x = a[k] || {}, y = b[k] || {};
        if (!!x.enabled !== !!y.enabled) return false;
        if (k === 'midi' && (normPort(x.port) !== normPort(y.port) || String(x.out || '') !== String(y.out || ''))) return false;
        if (k === 'audio' && norm(x.device) !== norm(y.device)) return false;
        if (k === 'osc' && parseInt(x.port, 10) !== parseInt(y.port, 10)) return false;
        if (k === 'joystick' && String(x.path || '') !== String(y.path || '')) return false;
        if ((k === 'artnet' || k === 'sacn') && parseInt(x.universe, 10) !== parseInt(y.universe, 10)) return false;
        if (k === 'adc' && (parseInt(x.bus, 10) !== parseInt(y.bus, 10) || parseInt(x.addr, 10) !== parseInt(y.addr, 10))) return false;
        if (k === 'gpio' && JSON.stringify(normPins(x.pins)) !== JSON.stringify(normPins(y.pins))) return false;
      }
      return true;
    };

    const readForm = () => {
      const r = S.refs;
      return {
        simulate: !!r.simulate.checked,
        midi: { enabled: !!r.midi.checked, port: normPort(r.midiPort.value), out: r.midiOut.value || '' },
        audio: { enabled: !!r.audio.checked, device: norm(r.audioDevice.value) || 'default' },
        osc: { enabled: !!r.osc.checked, port: parseInt(r.oscPort.value, 10) },
        gpio: { enabled: !!r.gpio.checked, pins: normPins(r.gpioPins.value.split(',')) },
        joystick: { enabled: !!r.joystick.checked, path: r.joystickPath.value },
        artnet: { enabled: !!r.artnet.checked, universe: parseInt(r.artnetUniverse.value, 10) },
        sacn: { enabled: !!r.sacn.checked, universe: parseInt(r.sacnUniverse.value, 10) },
        adc: { enabled: !!r.adc.checked, bus: parseInt(r.adcBus.value, 10), addr: parseInt(r.adcAddr.value, 10) },
      };
    };

    const setDirty = (v) => { S.dirty = v; updateDirty(); };

    const updateDirty = () => {
      const d = S.refs.dirty;
      if (!d) return;
      d.style.display = S.dirty ? 'inline-flex' : 'none';
      const apply = S.refs.apply;
      if (apply) apply.disabled = !S.dirty || S.applying || S.loading;
    };

    const setErr = (key, msg) => {
      const r = S.refs;
      const input = r[key + 'Input'];
      const err = r[key + 'Err'];
      if (input) input.classList.toggle('err', !!msg);
      if (err) err.textContent = msg || '';
    };

    const setBodyDisabled = (key, disabled) => {
      const b = S.refs[key + 'Body'];
      if (b) b.classList.toggle('disabled', disabled);
    };

    const syncForm = () => {
      const c = S.cfg, r = S.refs;
      const miss = S.detect?.missing || [];
      r.midiMissing.style.display = miss.includes('aseqdump') ? 'flex' : 'none';
      r.audioMissing.style.display = miss.includes('arecord') ? 'flex' : 'none';
      r.simulate.checked = !!c.simulate;
      r.midi.checked = !!c.midi.enabled;
      r.audio.checked = !!c.audio.enabled;
      r.osc.checked = !!c.osc.enabled;
      r.gpio.checked = !!c.gpio.enabled;
      for (const k of ['joystick', 'artnet', 'sacn', 'adc']) r[k].checked = !!(c[k] && c[k].enabled);

      // MIDI select
      const mp = normPort(c.midi.port);
      const msel = r.midiPort;
      msel.innerHTML = '';
      msel.appendChild(App.el('option', { value: '' }, 'Any port'));
      (S.detect?.midi || []).forEach((p) => msel.appendChild(App.el('option', { value: p.port }, p.name ? `${p.name} · ${p.port}` : p.port)));
      if (mp && !(S.detect?.midi || []).some((p) => normPort(p.port) === mp)) {
        msel.appendChild(App.el('option', { value: mp }, `(no detectado) ${mp}`));
      }
      msel.value = mp;

      // MIDI out (LED feedback, e.g. Launchpad): independent of the input switch
      const mo = String(c.midi.out || '');
      const osel = r.midiOut;
      osel.innerHTML = '';
      osel.appendChild(App.el('option', { value: '' }, 'No output'));
      (S.detect?.midiOut || []).forEach((p) => osel.appendChild(App.el('option', { value: p.port }, p.name ? `${p.name} · ${p.port}` : p.port)));
      if (mo && !(S.detect?.midiOut || []).some((p) => p.port === mo)) {
        osel.appendChild(App.el('option', { value: mo }, `(no detectado) ${mo}`));
      }
      osel.value = mo;

      // Audio select
      const ad = norm(c.audio.device);
      const asel = r.audioDevice;
      asel.innerHTML = '';
      asel.appendChild(App.el('option', { value: 'auto' }, 'Automatic (USB interface)'));
      asel.appendChild(App.el('option', { value: 'default' }, 'Default'));
      (S.detect?.audio || []).forEach((d) => asel.appendChild(App.el('option', { value: d.device }, d.name ? `${d.name} · ${d.device}` : d.device)));
      if (ad && ad !== 'default' && ad !== 'auto' && !(S.detect?.audio || []).some((d) => norm(d.device) === ad)) {
        asel.appendChild(App.el('option', { value: ad }, `(no detectado) ${ad}`));
      }
      asel.value = ad;

      // OSC
      r.oscPort.value = String(c.osc.port);

      // Joystick
      const jp = String((c.joystick || {}).path || '');
      const jsel = r.joystickPath;
      jsel.innerHTML = '';
      jsel.appendChild(App.el('option', { value: '' }, 'Automatic (first knob)'));
      (S.detect?.joystick || []).forEach((d) => jsel.appendChild(App.el('option', { value: d.path }, d.name ? `${d.name} · ${d.path}` : d.path)));
      if (jp && !(S.detect?.joystick || []).some((d) => d.path === jp)) jsel.appendChild(App.el('option', { value: jp }, `(no detectado) ${jp}`));
      jsel.value = jp;

      // Art-Net / sACN / ADC
      r.artnetUniverse.value = String((c.artnet || {}).universe ?? 0);
      r.sacnUniverse.value = String((c.sacn || {}).universe ?? 1);
      r.adcBus.value = String((c.adc || {}).bus ?? 1);
      r.adcAddr.value = String((c.adc || {}).addr ?? 72);

      // GPIO
      r.gpioPins.value = normPins(c.gpio.pins).join(', ');

      setBodyDisabled('midi', !r.midi.checked);
      setBodyDisabled('audio', !r.audio.checked);
      setBodyDisabled('osc', !r.osc.checked);
      setBodyDisabled('gpio', !r.gpio.checked);
      for (const k of ['joystick', 'artnet', 'sacn', 'adc']) setBodyDisabled(k, !r[k].checked);

      setErr('osc', '');
      setErr('gpio', '');
      setErr('artnet', '');
      setErr('sacn', '');
      updateOscNote();
    };

    const updateOscNote = () => {
      const p = parseInt(S.refs.oscPort.value, 10);
      S.refs.oscNote.textContent = Number.isFinite(p) ? `Listen UDP on ${p} · data like /path value` : 'Listens to UDP on — · data as /path value';
    };

    const validateGpio = () => {
      const raw = S.refs.gpioPins.value;
      if (!raw.trim()) { setErr('gpio', 'Introduce at least one pin'); return false; }
      const parts = raw.split(',').map((s) => s.trim()).filter(Boolean);
      if (!parts.length) { setErr('gpio', 'Introduce at least one pin'); return false; }
      const nums = [];
      for (const p of parts) {
        if (!/^\d+$/.test(p)) { setErr('gpio', 'Only integers separated by commas'); return false; }
        const n = parseInt(p, 10);
        if (n < 2 || n > 27) { setErr('gpio', `Pin out of range (BCM 2–27): ${n}`); return false; }
        nums.push(n);
      }
      if (new Set(nums).size !== nums.length) { setErr('gpio', 'There are duplicate pins'); return false; }
      setErr('gpio', '');
      return true;
    };

    const validateOsc = () => {
      const p = parseInt(S.refs.oscPort.value, 10);
      if (!Number.isFinite(p) || p < 1024 || p > 65535) { setErr('osc', 'Port between 1024 and 65535'); return false; }
      setErr('osc', '');
      return true;
    };

    const validateUniverse = (key, lo, hi) => {
      const n = parseInt(S.refs[key + 'Universe'].value, 10);
      if (!Number.isFinite(n) || n < lo || n > hi) { setErr(key, `Universe between ${lo} and ${hi}`); return false; }
      setErr(key, '');
      return true;
    };

    /* ---------- data loading ---------- */
    const loadStatus = async () => {
      try {
        const res = await fetch('/api/hub', { headers: { Accept: 'application/json' } });
        if (!res.ok) return;
        const data = await res.json();
        S.status = data;
        if (!S.dirty) S.cfg = data.config || S.cfg; // the polling does not overwrite the form with unsaved changes
      } catch (e) { /* red: without throwing */ }
    };

    const loadDetect = async () => {
      try {
        const res = await fetch('/api/hub/detect', { headers: { Accept: 'application/json' } });
        if (!res.ok) return;
        S.detect = await res.json();
      } catch (e) { /* red: without throwing */ }
    };

    const loadAll = async () => {
      S.loading = true; updateDirty();
      await Promise.all([loadStatus(), loadDetect()]);
      S.cfg = S.status?.config || S.cfg;
      S.loaded = true;
      S.loading = false;
      syncForm();
      setDirty(false);
    };

    /* ---------- acciones ---------- */
    const doAction = async (action) => {
      const btn = S.refs[action + 'Btn'];
      if (btn) btn.disabled = true;
      try {
        const st = await App.post('/api/hub', { action });
        if (st) { S.status = st; }
      } finally {
        if (btn) btn.disabled = false;
      }
    };

    const doApply = async () => {
      if (!validateOsc() || !validateGpio() || !validateUniverse('artnet', 0, 32767) || !validateUniverse('sacn', 1, 63999)) return;
      const cfg = readForm();
      S.applying = true; updateDirty();
      try {
        const st = await App.post('/api/hub', { config: cfg });
        if (st) {
          S.status = st;
          S.cfg = st.config || cfg;
          syncForm();
          setDirty(false);
          App.toast('Hub restarted', 'ok');
        } else {
          setDirty(true); // App.post has already shown the error toast
        }
      } finally {
        S.applying = false; updateDirty();
      }
    };

    const doDetect = async () => {
      const btn = S.refs.detectBtn;
      if (btn) { btn.disabled = true; btn.textContent = 'Detecting…'; }
      await loadDetect();
      syncForm(); // refresh selects preserving the chosen value
      if (btn) { btn.disabled = false; btn.textContent = 'Detect again'; }
    };

    /* ---------- state render ---------- */
    const renderStatus = () => {
      const st = S.status;
      const dot = S.refs.dot, title = S.refs.title, sub = S.refs.sub;
      if (!st) {
        dot.className = 'dv-dot'; title.textContent = 'Loading…'; sub.textContent = '';
        return;
      }
      let cls, txt, subtxt;
      if (st.running) { cls = 'ok'; txt = `Hub active · pid ${st.pid ?? '—'}`; subtxt = 'Hub running'; }
      else if (st.last_error) { cls = 'err'; txt = 'Hub with error'; subtxt = st.last_error; }
      else if (!st.enabled) { cls = ''; txt = 'No active devices'; subtxt = 'Activate at least one device and apply changes'; }
      else { cls = ''; txt = 'Hub stopped'; subtxt = 'Configured but not running'; }
      dot.className = 'dv-dot' + (cls ? ' ' + cls : '');
      title.textContent = txt;
      sub.textContent = subtxt;

      const errEl = S.refs.logErr;
      errEl.textContent = st.last_error || '';
      errEl.style.display = st.last_error ? 'block' : 'none';

      const list = S.refs.logList;
      const lines = Array.isArray(st.log) ? st.log.slice(-40) : [];
      if (lines.length !== list.childElementCount) {
        list.innerHTML = '';
        lines.forEach((l) => list.appendChild(App.el('div', { class: 'dv-logline' }, String(l))));
      } else {
        for (let i = 0; i < lines.length; i++) { const c = list.children[i]; if (c && c.textContent !== String(lines[i])) c.textContent = String(lines[i]); }
      }
      S.refs.logEmpty.style.display = lines.length ? 'none' : 'block';

      // botones
      S.refs.restartBtn.disabled = !st.running || S.applying;
      S.refs.stopBtn.disabled = !st.running || S.applying;
    };

    /* ---------- DOM construction ---------- */
    const devCard = (key, icon, name, desc, body, ...extra) => {
      const sw = App.el('label', { class: 'dv-switch' },
        App.el('input', { type: 'checkbox', onchange: () => { setBodyDisabled(key, !S.refs[key].checked); setDirty(true); } }),
        App.el('span', { class: 'dv-track' }),
        App.el('span', { class: 'dv-knob' }));
      const card = App.el('div', { class: 'dv-dev' },
        App.el('div', { class: 'dv-dev-head' },
          App.el('div', { class: 'dv-dev-ico' }, icon),
          App.el('div', { class: 'dv-dev-txt' },
            App.el('div', { class: 'dv-dev-name' }, name),
            App.el('div', { class: 'dv-dev-desc' }, desc)),
          sw),
        App.el('div', { class: 'dv-dev-body' }, body),
        ...extra);
      S.refs[key] = sw.querySelector('input');
      S.refs[key + 'Card'] = card;
      S.refs[key + 'Body'] = card.querySelector('.dv-dev-body');
      return card;
    };

    const missingNote = (key, label) => App.el('div', { class: 'dv-missing', style: { display: 'none' } }, '⚠️ ', App.el('b', {}, label), ' (sudo apt install alsa-utils)');

    // --- status card ---
    const statusCard = App.el('div', { class: 'card dv-status' },
      App.el('span', { class: 'dv-dot' }),
      App.el('div', { class: 'dv-status-main' },
        App.el('div', { class: 'dv-status-title' }, 'Loading…'),
        App.el('div', { class: 'dv-status-sub' })),
      App.el('div', { class: 'dv-status-actions' },
        App.el('button', { class: 'btn sm', onclick: () => doAction('restart') }, 'Restart'),
        App.el('button', { class: 'btn sm bad', onclick: () => doAction('stop') }, 'Stop')),
      App.el('details', { class: 'dv-log' },
        App.el('summary', {}, 'Log'),
        App.el('div', { class: 'dv-logerr' }),
        App.el('div', { class: 'dv-logempty' }, 'No log entries'),
        App.el('div', { class: 'dv-loglist' })));

    S.refs.dot = statusCard.querySelector('.dv-dot');
    S.refs.title = statusCard.querySelector('.dv-status-title');
    S.refs.sub = statusCard.querySelector('.dv-status-sub');
    S.refs.restartBtn = statusCard.querySelectorAll('.dv-status-actions .btn')[0];
    S.refs.stopBtn = statusCard.querySelectorAll('.dv-status-actions .btn')[1];
    S.refs.logErr = statusCard.querySelector('.dv-logerr');
    S.refs.logEmpty = statusCard.querySelector('.dv-logempty');
    S.refs.logList = statusCard.querySelector('.dv-loglist');

    // --- MIDI ---
    const midiCard = devCard('midi', '🎹', 'MIDI', 'MIDI control input (aseqdump)',
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'Port'),
        App.el('select', { class: 'dv-select', onchange: () => setDirty(true) })),
      missingNote('midi', 'Missing aseqdump'),
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'Output (LEDs)'),
        App.el('select', { class: 'dv-select dv-select-out', onchange: () => setDirty(true) }),
        App.el('div', { class: 'dv-dev-desc' }, 'amidi port that receives the colors of the pads. The Launchpad Mini MK3 shows two ports: test the second one if the LEDs do not respond.')));
    S.refs.midiPort = midiCard.querySelector('.dv-dev-body .dv-select');
    S.refs.midiOut = midiCard.querySelector('.dv-select-out');
    S.refs.midiMissing = midiCard.querySelector('.dv-missing');

    // --- Audio ---
    const audioCard = devCard('audio', '🎧', 'Audio', 'Audio capture (arecord)',
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'Device'),
        App.el('select', { class: 'dv-select', onchange: () => setDirty(true) })),
      missingNote('audio', 'Missing arecord'));
    S.refs.audioDevice = audioCard.querySelector('.dv-select');
    S.refs.audioMissing = audioCard.querySelector('.dv-missing');

    // --- OSC ---
    const oscCard = devCard('osc', '📡', 'OSC', 'Reception of OSC messages by UDP',
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'UDP port'),
        App.el('input', { class: 'dv-input', type: 'number', min: 1024, max: 65535, oninput: () => { updateOscNote(); setDirty(true); } }),
        App.el('div', { class: 'dv-err' })),
      App.el('div', { class: 'dv-note' }));
    S.refs.oscPort = oscCard.querySelector('.dv-input');
    S.refs.oscInput = S.refs.oscPort;
    S.refs.oscErr = oscCard.querySelector('.dv-err');
    S.refs.oscNote = oscCard.querySelector('.dv-note');

    // --- GPIO ---
    const gpioCard = devCard('gpio', '🔌', 'GPIO', 'Input pins (BCM 2–27)',
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'Pines BCM'),
        App.el('input', { class: 'dv-input', type: 'text', placeholder: '17, 27', oninput: () => setDirty(true) }),
        App.el('div', { class: 'dv-err' })),
      App.el('div', { class: 'dv-note' }, 'BCM pins 2–27, separated by commas. Ex.: ', App.el('b', {}, '17, 27')));
    S.refs.gpioPins = gpioCard.querySelector('.dv-input');
    S.refs.gpioInput = S.refs.gpioPins;
    S.refs.gpioErr = gpioCard.querySelector('.dv-err');

    // --- Gamepad / Art-Net / sACN / ADC ---
    const joyCard = devCard('joystick', '🎮', 'Knob / gamepad', 'USB or Bluetooth axes and buttons (pad.a / pad.b)',
      App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, 'Device'),
        App.el('select', { class: 'dv-select', onchange: () => setDirty(true) })),
      App.el('div', { class: 'dv-note' }, 'Reconnects only if you unplug it. Pair the Bluetooth knob with bluetoothctl first.'));
    S.refs.joystickPath = joyCard.querySelector('.dv-select');

    const uniCard = (key, icon, name, desc, def) => {
      const c = devCard(key, icon, name, desc,
        App.el('div', { class: 'dv-field' },
          App.el('label', { class: 'dv-label' }, 'Universe'),
          App.el('input', { class: 'dv-input', type: 'number', min: 0, max: 63999, value: def, oninput: () => setDirty(true) }),
          App.el('div', { class: 'dv-err' })),
        App.el('div', { class: 'dv-note' }, 'Channels arrive as ', App.el('b', {}, 'dmx.1 … dmx.512'), '.'));
      S.refs[key + 'Universe'] = c.querySelector('.dv-input');
      S.refs[key + 'Input'] = S.refs[key + 'Universe'];
      S.refs[key + 'Err'] = c.querySelector('.dv-err');
      return c;
    };
    const artnetCard = uniCard('artnet', '💡', 'Art-Net', 'Light desk over network (UDP 6454)', 0);
    const sacnCard = uniCard('sacn', '🎛', 'sACN / E1.31', 'Light desk over network (UDP 5568, multicast)', 1);

    const numField = (label, min, max, ref, def) => {
      const f = App.el('div', { class: 'dv-field' },
        App.el('label', { class: 'dv-label' }, label),
        App.el('input', { class: 'dv-input', type: 'number', min, max, value: def, oninput: () => setDirty(true) }));
      S.refs[ref] = f.querySelector('.dv-input');
      return f;
    };
    const adcCard = devCard('adc', '🎚', 'ADS1115 (I²C)', 'Analog potentiometers and faders (adc.0 … adc.3)',
      App.el('div', { class: 'dv-field' }, numField('Bus I²C', 0, 9, 'adcBus', 1), numField('Address (48–75 decimal = 0x30–0x4B)', 72, 75, 'adcAddr', 72)),
      App.el('div', { class: 'dv-note' }, 'Enable I²C with raspi-config. Default address 72 (0x48).'));

    // --- Rehearsal (simulate) ---
    const simCard = devCard('simulate', '🧪', 'Rehearsal', 'Generates fake MIDI/audio sources, without hardware',
      App.el('div', { class: 'dv-note' }, 'Useful for testing the desk without connecting real hardware.'));

    // --- action bar ---
    const dirtyEl = App.el('span', { class: 'dv-dirty' }, App.el('span', { class: 'dv-dot' }), 'Unapplied changes');
    const actions = App.el('div', { class: 'dv-actions' },
      App.el('button', { class: 'btn sm', onclick: doDetect }, 'Detect again'),
      dirtyEl,
      App.el('span', { class: 'dv-spacer' }),
      App.el('button', { class: 'btn pri sm', onclick: doApply }, 'Apply and restart'));
    S.refs.detectBtn = actions.querySelector('.btn.sm');
    S.refs.dirty = dirtyEl;
    S.refs.apply = actions.querySelector('.btn.pri');

    // --- connection info (addresses that open this desk, and the on-screen banner) ---
    const netInput = App.el('input', { type: 'checkbox', onchange: () => {
      App.post('/api/banner', { visible: netInput.checked });
    } });
    const netUrls = App.el('div', { class: 'dv-note' });
    const netCard = App.el('div', { class: 'dv-dev on' },
      App.el('div', { class: 'dv-dev-head' },
        App.el('div', { class: 'dv-dev-ico' }, '🌐'),
        App.el('div', { class: 'dv-dev-txt' },
          App.el('div', { class: 'dv-dev-name' }, 'Connection'),
          App.el('div', { class: 'dv-dev-desc' }, 'Addresses that open this desk. The switch shows them over the output.')),
        App.el('label', { class: 'dv-switch' }, netInput,
          App.el('span', { class: 'dv-track' }), App.el('span', { class: 'dv-knob' }))),
      netUrls);
    S.refs.netInput = netInput;
    S.refs.netUrls = netUrls;
    S.netSig = '';

    // --- montar ---
    root.appendChild(App.el('div', { class: 'dv-wrap' },
      statusCard,
      netCard,
      App.el('div', { class: 'dv-sec' }, 'Input devices'),
      App.el('div', { class: 'dv-devs' }, midiCard, audioCard, oscCard, joyCard, artnetCard, sacnCard, adcCard, gpioCard, simCard),
      actions));

    updateOscNote();
    updateDirty();

    /* ---------- render (every ~120 ms) ---------- */
    let lastSig = '', lastPoll = 0, started = false;
    const poll = async () => {
      lastPoll = Date.now();
      await loadStatus();
      const sig = JSON.stringify(S.status);
      if (sig !== lastSig) { lastSig = sig; renderStatus(); }
    };
    S.start = () => {
      if (started) return; started = true;
      loadAll().then(() => { lastSig = JSON.stringify(S.status); renderStatus(); });
    };
    S.tick = () => {
      if (!started || S.loading || S.applying) return;
      if (Date.now() - lastPoll > 2000) poll();
    };
    this._S = S;
  },

  // render() is invoked every ~120 ms: here we only poll the hub's state every 2 s
  // and we rebuild the DOM only when it changes (see poll()).
  render() {
    const S = this._S;
    if (!S) return;
    S.start();
    S.tick();
    const net = App.state && App.state.network;
    if (net) {
      const sig = JSON.stringify(net);
      if (sig !== S.netSig) {
        S.netSig = sig;
        S.refs.netInput.checked = !!(net.banner && net.banner.visible);
        S.refs.netUrls.textContent = '';
        const urls = net.urls || [];
        if (!urls.length) S.refs.netUrls.textContent = 'No network address found.';
        urls.forEach(u => S.refs.netUrls.appendChild(
          App.el('div', {}, App.el('b', {}, u.kind + ' '), u.url)));
      }
    }
  }
});
