/* ============================================================
   panel_devices.js - "Devices" panel: turn the outside world on (sound, MIDI, OSC, gamepad...) and see at a
   glance whether each one is actually sending data. Vanilla JS, no dependencies.
   ============================================================ */

/* ---------- CSS (prefix dv-) ---------- */
App.addCSS(`
.dv-wrap{display:flex;flex-direction:column;gap:14px;max-width:1000px}
.dv-sec{display:flex;align-items:center;gap:8px;font-size:var(--t12);font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);margin-top:2px}
.dv-sec::before{content:'';width:8px;height:8px;border-radius:2px;background:var(--accent);box-shadow:0 0 10px var(--accent)}
.dv-intro{font-size:calc(13.5px*var(--fs));color:var(--dim);line-height:1.5;margin:0}
.dv-intro b{color:var(--text);font-weight:600}

/* --- hub status card --- */
.dv-status{display:flex;flex-wrap:wrap;align-items:center;gap:14px;padding:14px 16px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel2)}
.dv-dot{width:13px;height:13px;border-radius:50%;flex:none;background:var(--dim);box-shadow:0 0 0 4px color-mix(in srgb,var(--dim) 15%,transparent);transition:background .2s,box-shadow .2s}
.dv-dot.ok{background:var(--ok);box-shadow:0 0 0 4px color-mix(in srgb,var(--ok) 18%,transparent),0 0 16px color-mix(in srgb,var(--ok) 55%,transparent);animation:dv-pulse 1.9s ease-in-out infinite}
.dv-dot.err{background:var(--bad);box-shadow:0 0 0 4px color-mix(in srgb,var(--bad) 18%,transparent),0 0 16px color-mix(in srgb,var(--bad) 50%,transparent)}
.dv-dot.busy{background:transparent;box-shadow:none;border:2px solid var(--line);border-top-color:var(--accent);animation:dv-spin .8s linear infinite}
@keyframes dv-spin{to{transform:rotate(360deg)}}
@keyframes dv-pulse{0%,100%{box-shadow:0 0 0 4px color-mix(in srgb,var(--ok) 18%,transparent),0 0 14px color-mix(in srgb,var(--ok) 50%,transparent)}50%{box-shadow:0 0 0 7px color-mix(in srgb,var(--ok) 5%,transparent),0 0 26px color-mix(in srgb,var(--ok) 80%,transparent)}}
.dv-status-main{flex:1;min-width:200px}
.dv-status-title{font-size:var(--t15);font-weight:700;color:var(--text)}
.dv-status-sub{font-size:calc(12.5px*var(--fs));color:var(--dim);margin-top:2px}
.dv-status-actions{display:flex;gap:8px;flex:none}
.dv-log{flex:1 0 100%;margin-top:0;border-top:1px solid var(--line);padding-top:6px}
.dv-log summary{cursor:pointer;font-size:var(--t12);font-weight:600;color:var(--dim);user-select:none;list-style:none;display:flex;align-items:center;gap:6px;min-height:32px}
.dv-log summary::-webkit-details-marker{display:none}
.dv-log summary::before{content:'\\25B8';transition:transform .15s;font-size:var(--t10)}
.dv-log[open] summary::before{transform:rotate(90deg)}
.dv-logerr{font-size:var(--t12);color:var(--bad);margin-top:8px;word-break:break-word}
.dv-loglist{margin-top:8px;max-height:170px;overflow:auto;display:flex;flex-direction:column;gap:3px;font-family:var(--mono);font-size:calc(11.5px*var(--fs));line-height:1.5}
.dv-logline{color:var(--dim);white-space:pre-wrap;word-break:break-word;padding-left:2px}
.dv-logline:last-child{color:var(--text)}
.dv-logempty{color:var(--dim);font-style:italic;font-size:var(--t12);margin-top:8px}

/* --- cards --- */
.dv-devs{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:12px;align-items:start}
.dv-dev{border:1px solid var(--line);border-radius:var(--r);background:var(--panel2);padding:13px 14px;display:flex;flex-direction:column;gap:10px;transition:border-color .2s,box-shadow .2s}
.dv-dev.on{border-color:color-mix(in srgb,var(--accent) 45%,var(--line))}
.dv-dev.live{box-shadow:0 0 0 1px color-mix(in srgb,var(--accent) 30%,transparent)}
.dv-dev-head{display:flex;align-items:center;gap:12px}
.dv-dev-ico{width:38px;height:38px;border-radius:var(--r-sm);display:flex;align-items:center;justify-content:center;font-size:var(--t19);background:var(--panel);border:1px solid var(--line);flex:none}
.dv-dev-txt{flex:1;min-width:0}
.dv-dev-name{font-size:calc(14.5px*var(--fs));font-weight:700;color:var(--text)}
.dv-dev-desc{font-size:var(--t12);color:var(--dim);margin-top:2px;line-height:1.4}
.dv-dev-body{display:flex;flex-direction:column;gap:8px}
.dv-dev-body.disabled .dv-field,.dv-dev-body.disabled .dv-more{opacity:.5;pointer-events:none}
.dv-note{font-size:var(--t12);color:var(--dim);line-height:1.45}
.dv-note b{color:var(--text);font-weight:600}
.dv-note:empty{display:none}
.dv-missing{display:flex;align-items:center;gap:8px;font-size:var(--t12);color:var(--warn);background:color-mix(in srgb,var(--warn) 10%,transparent);border:1px solid color-mix(in srgb,var(--warn) 30%,transparent);border-radius:var(--r-sm);padding:8px 10px}
.dv-missing b{font-weight:700}
.dv-pads{display:flex;align-items:center;gap:10px;font-size:var(--t13);color:var(--text)}
.dv-badge{display:inline-flex;align-items:center;gap:6px;margin-top:5px;font-size:calc(11.5px*var(--fs));font-weight:600;padding:2px 9px;border-radius:99px;border:1px solid var(--line);color:var(--dim)}
.dv-badge i{width:8px;height:8px;border-radius:50%;background:var(--dim)}
.dv-badge.receiving{color:var(--ok);border-color:var(--ok-line)}.dv-badge.receiving i{background:var(--ok);box-shadow:0 0 8px var(--ok)}
.dv-badge.waiting,.dv-badge.quiet,.dv-badge.stopped{color:var(--warn);border-color:var(--warn-line)}.dv-badge.waiting i,.dv-badge.quiet i,.dv-badge.stopped i{background:var(--warn)}
.dv-hint{font-size:calc(12.5px*var(--fs));color:var(--warn);line-height:1.45}
.dv-hint:empty{display:none}
.dv-meter{display:flex;align-items:center;gap:10px;font-size:var(--t12);color:var(--dim)}
.dv-meter .meter{flex:1;height:8px}
.dv-more>summary{cursor:pointer;list-style:none;font-size:calc(12.5px*var(--fs));color:var(--dim);min-height:var(--touch-s);display:flex;align-items:center;gap:6px;user-select:none}
.dv-more>summary::-webkit-details-marker{display:none}
.dv-more>summary::before{content:'\\25B8';font-size:var(--t10);transition:transform .15s}
.dv-more[open]>summary::before{transform:rotate(90deg)}
.dv-more-body{display:flex;flex-direction:column;gap:10px;padding:4px 0 2px}

/* --- controls --- */
.dv-field{display:flex;flex-direction:column;gap:5px}
.dv-label{font-size:var(--t11);font-weight:600;color:var(--dim);text-transform:uppercase;letter-spacing:.04em}
.dv-input,.dv-select{width:100%;min-height:var(--touch);background:var(--panel);border:1px solid var(--line);border-radius:var(--r-sm);color:var(--text);padding:9px 11px;font-size:var(--t13);font-family:inherit;transition:border-color .15s,box-shadow .15s}
.dv-input:focus,.dv-select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent)}
.dv-input.err,.dv-select.err{border-color:var(--bad);box-shadow:0 0 0 3px color-mix(in srgb,var(--bad) 22%,transparent)}
.dv-err{font-size:calc(11.5px*var(--fs));color:var(--bad)}
.dv-err:empty{display:none}

/* --- switch --- */
.dv-switch{position:relative;display:inline-block;width:52px;height:30px;flex:none}
.dv-switch input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer;z-index:2}
.dv-track{position:absolute;inset:0;background:var(--panel);border:1px solid var(--line);border-radius:999px;transition:background .2s,border-color .2s}
.dv-knob{position:absolute;top:4px;left:4px;width:22px;height:22px;border-radius:50%;background:var(--dim);transition:transform .2s,background .2s;box-shadow:0 1px 3px rgba(0,0,0,.4)}
.dv-switch input:checked ~ .dv-track{background:color-mix(in srgb,var(--accent) 32%,var(--panel));border-color:var(--accent)}
.dv-switch input:checked ~ .dv-knob{transform:translateX(22px);background:var(--accent)}
.dv-switch input:focus-visible ~ .dv-track{box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 30%,transparent)}

/* --- connection --- */
.dv-urls{display:flex;flex-direction:column;gap:6px}
.dv-url{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.dv-url span{font-size:var(--t11);font-weight:600;color:var(--dim);text-transform:uppercase;letter-spacing:.04em;min-width:50px}
.dv-url a{color:var(--text);font-family:var(--mono);font-size:var(--t13);word-break:break-all}
.dv-url .btn{margin-left:auto}
.dv-ban{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.dv-ban .dv-note{flex:1;min-width:160px}

/* --- action bar --- */
.dv-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:sticky;top:0;z-index:3;background:var(--bg);padding:10px 0;border-bottom:1px solid var(--line)}
.dv-dirty{display:none;align-items:center;gap:7px;font-size:var(--t12);font-weight:600;color:var(--warn)}
.dv-dirty .dv-dot{width:9px;height:9px;background:var(--warn);box-shadow:0 0 10px color-mix(in srgb,var(--warn) 60%,transparent);animation:dv-pulse2 1.4s ease-in-out infinite}
@keyframes dv-pulse2{0%,100%{opacity:1}50%{opacity:.35}}
.dv-actions .dv-spacer{flex:1}

@media (max-width:520px){
  .dv-devs{grid-template-columns:1fr}
  .dv-status-actions{width:100%}
  .dv-status-actions .btn{flex:1}
  .dv-dev-head{gap:10px}
  .dv-dev-ico{width:34px;height:34px;font-size:var(--t17)}
  .dv-actions{gap:8px}
  .dv-actions .btn{flex:1;min-width:0}
  .dv-actions .dv-spacer{display:none}
  .dv-url .btn{margin-left:0}
}
`);

/* ============================================================ */

App.panel({
  id: 'devices',
  title: 'Devices',
  icon: '🎛',
  order: 35,

  init(root) {
    const L = InputsLogic;
    const S = {
      loaded: false, loading: false, applying: false, dirty: false, busy: '', statusFailed: false,
      status: null, detect: null,
      cfg: { simulate: false, midi: { enabled: false, port: '', out: '' }, audio: { enabled: false, device: 'default' }, osc: { enabled: false, port: 9000 }, gpio: { enabled: false, pins: [] }, joystick: { enabled: false, path: '' }, artnet: { enabled: false, universe: 0 }, sacn: { enabled: false, universe: 1 }, adc: { enabled: false, bus: 1, addr: 72 } },
      refs: {}, famEls: {},
      pads: null,     // POST /api/pads: the Launchpad the hub found
    };
    S.banner = { until: 0, timer: null };

    /* ---------- helpers ---------- */
    const norm = (s) => String(s || '').trim().toLowerCase();
    const normPort = (s) => String(s || '').trim();
    const normPins = (arr) => (Array.isArray(arr) ? arr : []).map((x) => parseInt(x, 10)).filter((n) => Number.isFinite(n));
    const FAMKEYS = ['midi', 'audio', 'osc', 'gpio', 'joystick', 'artnet', 'sacn', 'adc'];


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

    const updateDirty = () => {
      const d = S.refs.dirty;
      if (!d) return;
      d.style.display = S.dirty ? 'inline-flex' : 'none';
      const apply = S.refs.apply;
      if (apply) apply.disabled = !S.dirty || S.applying || S.loading;
      S.refs.actions.style.display = S.needsApply ? '' : 'none';
    };
    const setDirty = (v) => { S.dirty = v; if (v && S.applying) S.editedWhileApplying = true; if (!v) S.needsApply = false; updateDirty(); };
    // An edit inside a card waits for the "Apply and restart" button; a switch applies by itself and never raises the bar.
    const markEdit = () => { S.needsApply = true; setDirty(true); };

    const setErr = (key, msg) => {
      const input = S.refs[key + 'Input'];
      const err = S.refs[key + 'Err'];
      if (input) input.classList.toggle('err', !!msg);
      if (err) err.textContent = msg || '';
      if (msg && S.refs[key + 'More']) S.refs[key + 'More'].open = true;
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

      // Selects keep what the user picked even when the device is unplugged.
      const fillSelect = (sel, value, first, found, labelOf, valueOf, missingLabel) => {
        sel.innerHTML = '';
        first.forEach(([v, t]) => sel.appendChild(App.el('option', { value: v }, t)));
        found.forEach((p) => sel.appendChild(App.el('option', { value: valueOf(p) }, labelOf(p))));
        const known = first.some(([v]) => v === value) || found.some((p) => norm(valueOf(p)) === norm(value));
        if (value && !known) sel.appendChild(App.el('option', { value }, missingLabel + value));
        sel.value = value;
      };
      const dev = (p, key) => (p.name ? `${p.name} · ${p[key]}` : p[key]);
      fillSelect(r.midiPort, normPort(c.midi.port), [['', 'Any MIDI device']], S.detect?.midi || [], (p) => dev(p, 'port'), (p) => p.port, '(not detected) ');
      fillSelect(r.midiOut, String(c.midi.out || ''), [['', 'Automatic (finds a Launchpad)'], ['off', 'Off']], S.detect?.midiOut || [], (p) => dev(p, 'port'), (p) => p.port, '(not detected) ');
      fillSelect(r.audioDevice, norm(c.audio.device), [['auto', 'Automatic (USB interface)'], ['default', 'System default']], S.detect?.audio || [], (p) => dev(p, 'device'), (p) => p.device, '(not detected) ');
      fillSelect(r.joystickPath, String((c.joystick || {}).path || ''), [['', 'Automatic (first one found)']], S.detect?.joystick || [], (p) => dev(p, 'path'), (p) => p.path, '(not detected) ');

      r.oscPort.value = String(c.osc.port);
      r.artnetUniverse.value = String((c.artnet || {}).universe ?? 0);
      r.sacnUniverse.value = String((c.sacn || {}).universe ?? 1);
      r.adcBus.value = String((c.adc || {}).bus ?? 1);
      r.adcAddr.value = String((c.adc || {}).addr ?? 72);
      r.gpioPins.value = normPins(c.gpio.pins).join(', ');

      for (const k of FAMKEYS.concat('simulate')) setBodyDisabled(k, !r[k].checked);
      for (const k of ['osc', 'gpio', 'artnet', 'sacn']) setErr(k, '');
    };

    const validateGpio = () => {
      if (!S.refs.gpio.checked) { setErr('gpio', ''); return true; }
      const parts = S.refs.gpioPins.value.split(',').map((s) => s.trim()).filter(Boolean);
      if (!parts.length) { setErr('gpio', 'Type at least one pin number, for example 17, 27'); return false; }
      const nums = [];
      for (const p of parts) {
        if (!/^\d+$/.test(p)) { setErr('gpio', 'Only numbers separated by commas'); return false; }
        const n = parseInt(p, 10);
        if (n < 2 || n > 27) { setErr('gpio', `Pin ${n} is out of range (2–27)`); return false; }
        nums.push(n);
      }
      if (new Set(nums).size !== nums.length) { setErr('gpio', 'A pin is listed twice'); return false; }
      setErr('gpio', '');
      return true;
    };
    const validateOsc = () => {
      if (!S.refs.osc.checked) { setErr('osc', ''); return true; }
      const p = parseInt(S.refs.oscPort.value, 10);
      if (!Number.isFinite(p) || p < 1024 || p > 65535) { setErr('osc', 'Use a port between 1024 and 65535'); return false; }
      setErr('osc', '');
      return true;
    };
    const validateUniverse = (key, lo, hi) => {
      if (!S.refs[key].checked) { setErr(key, ''); return true; }
      const n = parseInt(S.refs[key + 'Universe'].value, 10);
      if (!Number.isFinite(n) || n < lo || n > hi) { setErr(key, `Universe between ${lo} and ${hi}`); return false; }
      setErr(key, '');
      return true;
    };

    /* ---------- data loading ---------- */
    const loadStatus = async () => {
      try {
        const res = await fetch('/api/hub', { headers: { Accept: 'application/json' } });
        if (!res.ok) { S.statusFailed = true; return; }
        const data = await res.json();
        S.statusFailed = false;
        S.status = data;
        if (!S.dirty && !S.applying) S.cfg = data.config || S.cfg; // polling never overwrites unsaved changes
      } catch (e) { S.statusFailed = true; }
    };
    const loadDetect = async () => {
      try {
        const res = await fetch('/api/hub/detect', { headers: { Accept: 'application/json' } });
        if (!res.ok) return;
        S.detect = await res.json();
      } catch (e) { /* offline: keep the last list */ }
    };
    const loadAll = async () => {
      S.loading = true; updateDirty();
      await Promise.all([loadStatus(), loadDetect(), loadPads()]);
      S.loaded = true;
      S.loading = false;
      // A switch flipped while this first load was still running is the user's choice: keep it.
      if (!S.dirty) { S.cfg = S.status?.config || S.cfg; syncForm(); }
      S.wrap.dataset.loaded = '1';
      updateDirty();
    };

    // Not App.post: a page that only looks must not be asked for the operator token.
    const loadPads = async () => {
      try {
        const res = await fetch('/api/pads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
        S.pads = res.ok ? await res.json() : null;
      } catch (e) { S.pads = null; }
    };

    /* One click: the knobs of a known controller go to colour, speed, level, the shader's knobs and mix. */
    const applyKnobs = async (profile) => {
      if (!App.state) return;
      const doc = App.show();
      doc.bindings = LaunchpadLogic.applyProfile(doc.bindings, profile, App.schema || {});
      if (await App.configure(doc)) App.toast(profile.name + ': ' + profile.hint + ' now work the picture', 'ok');
    };

    /* ---------- actions (with visible feedback) ---------- */
    const setBusy = (text) => { S.busy = text; renderStatus(); };
    const doAction = async (action) => {
      const words = { restart: ['Restarting the input hub…', 'Input hub restarted'], stop: ['Stopping the input hub…', 'Input hub stopped'], start: ['Starting the input hub…', 'Input hub started'] }[action];
      setBusy(words[0]);
      try {
        const st = await App.post('/api/hub', { action });
        if (st) { S.status = st; App.toast(words[1], 'ok'); }
      } finally { setBusy(''); }
    };

    const doApply = async () => {
      const ok = [validateOsc(), validateGpio(), validateUniverse('artnet', 0, 32767), validateUniverse('sacn', 1, 63999)].every(Boolean);
      if (!ok) { S.needsApply = true; updateDirty(); App.toast('Some settings need fixing before they can be applied', 'bad'); return; }
      const cfg = readForm();
      S.applying = true; S.editedWhileApplying = false; updateDirty();
      setBusy('Saving and restarting the input hub…');
      try {
        const st = await App.post('/api/hub', { config: cfg });
        if (st && S.editedWhileApplying) {
          S.status = st;            // flipped again during the restart: keep the form, apply once more
          autoApply();
        } else if (st) {
          S.status = st;
          S.cfg = st.config || cfg;
          syncForm();
          setDirty(false);
          App.toast(st.running ? 'Saved. The input hub restarted with the new devices.' : 'Saved. No device is switched on, so the input hub is stopped.', 'ok');
        } else {
          S.needsApply = true; setDirty(true); // App.post has already shown the error toast
        }
      } finally {
        S.applying = false; S.busy = ''; updateDirty(); renderStatus();
      }
    };
    // A switch applies by itself shortly after it is flipped; edits inside "More options" wait for the button.
    const autoApply = App.debounce(() => { if (S.dirty && !S.applying) doApply(); }, 700);

    const doDetect = async () => {
      const btn = S.refs.detectBtn;
      btn.disabled = true; btn.textContent = 'Looking…';
      await loadDetect();
      if (!S.dirty) syncForm(); else { const keep = S.cfg; S.cfg = readForm(); syncForm(); S.cfg = keep; }
      btn.disabled = false; btn.textContent = 'Look for devices again';
      const d = S.detect || {};
      const n = (d.midi || []).length + (d.audio || []).filter((x) => x.device !== 'default').length + (d.joystick || []).length;
      App.toast(n ? `Found ${n} device${n === 1 ? '' : 's'}` : 'No devices found: plug them in and try again', n ? 'ok' : 'warn');
    };

    /* ---------- status card ---------- */
    const seenInputs = () => Object.keys((App.state && App.state.inputs) || {});

    const renderStatus = () => {
      const st = S.status;
      const dot = S.refs.dot, title = S.refs.title, sub = S.refs.sub;
      const running = !!(st && st.running);
      S.refs.restartBtn.disabled = !running || !!S.busy;
      S.refs.stopBtn.disabled = !running || !!S.busy;
      S.refs.startBtn.disabled = running || !!S.busy || !(st && st.enabled);
      S.refs.startBtn.style.display = running ? 'none' : '';
      S.refs.restartBtn.style.display = running ? '' : 'none';
      S.refs.stopBtn.style.display = running ? '' : 'none';
      if (S.busy) { dot.className = 'dv-dot busy'; title.textContent = S.busy; sub.textContent = 'This takes a second.'; return; }
      if (!st) {
        dot.className = 'dv-dot';
        title.textContent = S.statusFailed ? 'Device management is not available' : 'Loading…';
        sub.textContent = S.statusFailed ? 'This desk was started without the input hub.' : '';
        return;
      }
      let cls, txt, subtxt;
      if (st.running) {
        const on = FAMKEYS.filter((k) => st.config[k] && st.config[k].enabled);
        const talking = on.filter((k) => L.deviceStatus(k, true, true, seenInputs(), null).state === 'receiving').length;
        cls = 'ok'; txt = 'Inputs are on';
        subtxt = !on.length && st.config.simulate ? 'Rehearsal mode: made-up signals are being sent.'
          : talking === on.length && on.length ? 'All ' + on.length + ' switched-on inputs are sending data.'
            : talking + ' of ' + on.length + ' switched-on inputs are sending data right now.';
      } else if (st.last_error) { cls = 'err'; txt = 'The input hub stopped with an error'; subtxt = st.last_error; }
      else if (!st.enabled) { cls = ''; txt = 'Nothing is switched on'; subtxt = 'Switch on Sound or MIDI below and the desk starts listening.'; }
      else { cls = ''; txt = 'The input hub is stopped'; subtxt = 'Press Start to listen to your devices again.'; }
      dot.className = 'dv-dot' + (cls ? ' ' + cls : '');
      if (title.textContent !== txt) title.textContent = txt;
      if (sub.textContent !== subtxt) sub.textContent = subtxt;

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
    };

    /* ---------- per-family live status ---------- */
    const firstIp = () => {
      const urls = (App.state && App.state.network && App.state.network.urls) || [];
      const u = urls.find((x) => x.ip);
      return u ? u.ip : '';
    };
    const nameList = (arr, key) => arr.map((p) => p.name || p[key]).join(', ');
    const renderFamilies = () => {
      const st = S.status;
      if (!st || !S.loaded) return;
      const seen = seenInputs();
      const inputs = (App.state && App.state.inputs) || {};
      const running = !!st.running;
      const det = S.detect || {};
      for (const key of FAMKEYS.concat('simulate')) {
        const el = S.famEls[key];
        const enabled = key === 'simulate' ? !!(st.config && st.config.simulate) : !!(st.config && st.config[key] && st.config[key].enabled);
        let stat;
        if (key === 'simulate') stat = enabled ? (running ? { state: 'receiving', text: 'Sending made-up signals' } : { state: 'stopped', text: 'On, but the hub is not running' }) : { state: 'off', text: 'Off' };
        else stat = L.deviceStatus(key, enabled, running, seen, key === 'audio' ? inputs['audio.rms'] : null);
        let hint = '', extra = '';
        if (key === 'audio') {
          const lvl = inputs['audio.rms'];
          S.refs.audioBar.style.width = lvl == null ? '0%' : (Math.max(0, Math.min(1, lvl)) * 100).toFixed(1) + '%';
          if (stat.state === 'waiting') hint = 'Nothing is coming in. Check the cable and the volume, and that the right device is chosen below.';
          else if (stat.state === 'quiet') hint = 'Sound is arriving but it is very quiet. Turn the source up.';
          else if (!enabled) hint = '';
          S.refs.audioMeter.style.display = enabled && running ? '' : 'none';
        } else if (key === 'midi') {
          const found = det.midi || [];
          extra = found.length ? 'Detected: ' + nameList(found, 'port') : 'No MIDI device detected. Plug it in and press “Look for devices again”.';
          const pad = enabled && running && S.pads && S.pads.device ? S.pads.name : '';
          const lp = pad ? pad + ' connected: its pads light up on their own.'
            : 'Launchpad not connected. Plug a Launchpad Mini in: there is nothing to set up.';
          if (pad && !found.length) extra = '';       // just plugged in: the list below is older than the hub's news
          if (S.refs.lpText.textContent !== lp) S.refs.lpText.textContent = lp;
          S.refs.lpDot.className = 'dv-dot' + (pad ? ' ok' : '');
          for (const [profile, btn] of S.refs.knobs) btn.classList.toggle('pri', found.some((p) => profile.match.test(p.name || '')));
          if (stat.state === 'waiting') hint = found.length ? 'Move a knob or press a pad on the controller to see it appear.' : '';
        } else if (key === 'osc') {
          const ip = firstIp(), p = parseInt(S.refs.oscPort.value, 10) || (st.config.osc || {}).port;
          extra = ip ? 'Send OSC messages to ' + ip + ':' + p + ' from your phone or tablet.' : 'Listening on UDP port ' + p + '.';
          if (stat.state === 'waiting') hint = 'Nothing received yet. In the app, set the target to the address above.';
        } else if (key === 'joystick') {
          const found = det.joystick || [];
          extra = found.length ? 'Detected: ' + nameList(found, 'path') : 'No gamepad detected. Plug it in and press “Look for devices again”.';
          if (stat.state === 'waiting') hint = found.length ? 'Move a stick or press a button.' : '';
        } else if (key === 'artnet' || key === 'sacn') {
          if (stat.state === 'waiting') hint = 'Nothing received yet. Point the lighting desk at this machine, universe ' + (S.refs[key + 'Universe'].value || '') + '.';
        } else if (key === 'gpio' || key === 'adc') {
          if (stat.state === 'waiting') hint = 'Nothing received yet. Press a button or move a knob wired to the Pi.';
        } else if (key === 'simulate') {
          extra = 'Useful to test links and rules without any hardware.';
        }
        const sig = stat.state + '|' + stat.text + '|' + hint + '|' + extra;
        if (el.sig === sig) continue;
        el.sig = sig;
        el.badge.className = 'dv-badge ' + stat.state;
        el.badgeText.textContent = stat.text;
        el.hint.textContent = hint;
        if (el.extra) el.extra.textContent = extra;
        el.card.classList.toggle('on', enabled);
        el.card.classList.toggle('live', stat.state === 'receiving');
      }
      if (S.famEls.audio) {   // the meter moves faster than the signature changes
        const lvl = inputs['audio.rms'];
        S.famEls.audio.levelText.textContent = lvl == null ? 'no signal' : Math.round(lvl * 100) + '%';
      }
    };

    /* ---------- DOM construction ---------- */
    const FAMS = [
      { key: 'audio', icon: '🎧', name: 'Sound', desc: 'Listens to a microphone or line input and turns the music into bass, mids, treble and beat.' },
      { key: 'midi', icon: '🎹', name: 'MIDI controller', desc: 'Knobs, faders and pads of a USB MIDI device or Launchpad.' },
      { key: 'osc', icon: '📡', name: 'Phone or tablet (OSC)', desc: 'Faders and buttons from apps such as TouchOSC, sent over Wi-Fi.' },
      { key: 'joystick', icon: '🎮', name: 'Gamepad', desc: 'Sticks and buttons of a USB or Bluetooth gamepad.' },
      { key: 'gpio', icon: '🔌', name: 'Buttons on the Pi (GPIO)', desc: 'Physical buttons wired to the Raspberry Pi pins.', adv: true },
      { key: 'artnet', icon: '💡', name: 'Lighting desk (Art-Net)', desc: 'Channels from a lighting desk over the network.', adv: true },
      { key: 'sacn', icon: '🎛', name: 'Lighting desk (sACN / E1.31)', desc: 'Channels from a lighting desk over the network (multicast).', adv: true },
      { key: 'adc', icon: '🎚', name: 'Analog knobs (ADS1115)', desc: 'Potentiometers and faders on an I²C board wired to the Pi.', adv: true },
      { key: 'simulate', icon: '🧪', name: 'Rehearsal', desc: 'Makes up sound and knob movement so you can try the desk with no hardware.' },
    ];

    const labelled = (label, ctl, extra) => {
      const id = 'dv-f-' + Math.random().toString(36).slice(2, 8);
      ctl.id = id;
      return App.el('div', { class: 'dv-field' }, App.el('label', { class: 'dv-label', for: id }, label), ctl, extra || null);
    };
    const mkSelect = (label) => App.el('select', { class: 'dv-select', 'aria-label': label, onchange: markEdit });
    const mkNumber = (label, attrs) => App.el('input', Object.assign({ class: 'dv-input', type: 'number', 'aria-label': label, oninput: markEdit }, attrs));
    const more = (key, ...kids) => {
      const d = App.el('details', { class: 'dv-more advanced' }, App.el('summary', {}, 'More options'), App.el('div', { class: 'dv-more-body' }, ...kids));
      S.refs[key + 'More'] = d;
      return d;
    };
    const missingNote = (label) => App.el('div', { class: 'dv-missing', style: { display: 'none' } }, '⚠️ ', App.el('b', {}, label), ' (sudo apt install alsa-utils)');

    const bodies = {};
    // audio
    S.refs.audioDevice = mkSelect('Sound device');
    S.refs.audioBar = App.el('i');
    S.refs.audioMeter = App.el('div', { class: 'dv-meter' }, 'Level', App.el('div', { class: 'meter' }, S.refs.audioBar), App.el('span', { class: 'mono' }, ''));
    S.refs.audioMissing = missingNote('arecord is missing');
    bodies.audio = [S.refs.audioMeter, labelled('Sound device', S.refs.audioDevice), S.refs.audioMissing];
    // midi
    S.refs.midiPort = mkSelect('MIDI input device');
    S.refs.midiOut = mkSelect('MIDI output for pad lights');
    S.refs.midiMissing = missingNote('aseqdump is missing');
    S.refs.lpDot = App.el('span', { class: 'dv-dot' });
    S.refs.lpText = App.el('span', {});
    S.refs.knobs = LaunchpadLogic.KNOB_PROFILES.map((profile) => [profile,
      App.el('button', { class: 'btn sm', type: 'button', onclick: () => applyKnobs(profile) }, profile.name)]);
    bodies.midi = [S.refs.midiMissing,
      App.el('div', { class: 'dv-pads', role: 'status' }, S.refs.lpDot, S.refs.lpText),
      App.el('button', { class: 'btn sm', type: 'button', onclick: () => App.select('launchpad') }, 'See the pads'),
      App.el('div', { class: 'dv-field' },
        App.el('span', { class: 'dv-label' }, 'Knob controller? One click maps it'),
        App.el('div', { class: 'dv-ban' }, ...S.refs.knobs.map(([, btn]) => btn)),
        App.el('div', { class: 'dv-note' }, 'Factory settings of the controller. For any other one use MIDI learn on each control.')),
      more('midi',
      labelled('Input device', S.refs.midiPort),
      labelled('Pad lights (output)', S.refs.midiOut, App.el('div', { class: 'dv-note' }, 'Automatic lights a Launchpad. Choose a port only to send the values of linked parameters back to another controller.')))];
    // osc
    S.refs.oscPort = mkNumber('OSC UDP port', { min: 1024, max: 65535, oninput: markEdit });
    S.refs.oscInput = S.refs.oscPort; S.refs.oscErr = App.el('div', { class: 'dv-err' });
    bodies.osc = [more('osc', labelled('UDP port', S.refs.oscPort, S.refs.oscErr))];
    // joystick
    S.refs.joystickPath = mkSelect('Gamepad device');
    bodies.joystick = [more('joystick', labelled('Device', S.refs.joystickPath, App.el('div', { class: 'dv-note' }, 'It is picked up again only after you unplug and plug it. Pair a Bluetooth gamepad with bluetoothctl first.')))];
    // gpio
    S.refs.gpioPins = App.el('input', { class: 'dv-input', type: 'text', placeholder: '17, 27', 'aria-label': 'GPIO pins', oninput: markEdit });
    S.refs.gpioInput = S.refs.gpioPins; S.refs.gpioErr = App.el('div', { class: 'dv-err' });
    bodies.gpio = [labelled('Pins (BCM numbers 2–27, separated by commas)', S.refs.gpioPins, S.refs.gpioErr)];
    // universes
    for (const [key, def, name] of [['artnet', 0, 'Art-Net'], ['sacn', 1, 'sACN']]) {
      S.refs[key + 'Universe'] = mkNumber(name + ' universe', { min: 0, max: 63999, value: def });
      S.refs[key + 'Input'] = S.refs[key + 'Universe']; S.refs[key + 'Err'] = App.el('div', { class: 'dv-err' });
      bodies[key] = [App.el('div', { class: 'dv-note' }, 'Channels arrive as ', App.el('b', {}, 'DMX channel 1 … 512'), '.'),
        more(key, labelled('Universe', S.refs[key + 'Universe'], S.refs[key + 'Err']))];
    }
    // adc
    S.refs.adcBus = mkNumber('I2C bus', { min: 0, max: 9, value: 1 });
    S.refs.adcAddr = mkNumber('I2C address', { min: 72, max: 75, value: 72 });
    bodies.adc = [App.el('div', { class: 'dv-note' }, 'Turn on I²C with raspi-config first. Knobs arrive as Analog knob 1 … 4.'),
      more('adc', labelled('I²C bus', S.refs.adcBus), labelled('Address (72–75 = 0x48–0x4B)', S.refs.adcAddr))];
    bodies.simulate = [];

    const devCard = (f) => {
      const input = App.el('input', { type: 'checkbox', 'aria-label': 'Switch ' + f.name + ' on or off', onchange: () => { setBodyDisabled(f.key, !input.checked); setDirty(true); autoApply(); } });
      const sw = App.el('label', { class: 'dv-switch' }, input, App.el('span', { class: 'dv-track' }), App.el('span', { class: 'dv-knob' }));
      const badgeText = App.el('span', {}, 'Off');
      const badge = App.el('span', { class: 'dv-badge off' }, App.el('i'), badgeText);
      const extra = App.el('div', { class: 'dv-note' });
      const hint = App.el('div', { class: 'dv-hint', role: 'status' });
      const levelText = S.refs.audioMeter.lastChild;
      const body = App.el('div', { class: 'dv-dev-body' }, extra, hint, ...bodies[f.key]);
      const card = App.el('div', { class: 'dv-dev' + (f.adv ? ' advanced' : ''), 'data-dev': f.key },
        App.el('div', { class: 'dv-dev-head' },
          App.el('div', { class: 'dv-dev-ico', 'aria-hidden': 'true' }, f.icon),
          App.el('div', { class: 'dv-dev-txt' }, App.el('div', { class: 'dv-dev-name' }, f.name), App.el('div', { class: 'dv-dev-desc' }, f.desc), badge),
          sw),
        body);
      S.refs[f.key] = input;
      S.refs[f.key + 'Body'] = body;
      S.famEls[f.key] = { card, badge, badgeText, extra: f.key === 'audio' ? null : extra, hint, levelText, sig: '' };
      return card;
    };
    const cards = FAMS.map(devCard);

    // --- hub status card ---
    const mkBtn = (cls, text, fn) => App.el('button', { class: 'btn sm ' + cls, type: 'button', onclick: fn }, text);
    S.refs.startBtn = mkBtn('', 'Start', () => doAction('start'));
    S.refs.restartBtn = mkBtn('', 'Restart', () => doAction('restart'));
    S.refs.stopBtn = mkBtn('bad', 'Stop', () => doAction('stop'));
    S.refs.dot = App.el('span', { class: 'dv-dot' });
    S.refs.title = App.el('div', { class: 'dv-status-title', role: 'status' }, 'Loading…');
    S.refs.sub = App.el('div', { class: 'dv-status-sub' });
    S.refs.logErr = App.el('div', { class: 'dv-logerr' });
    S.refs.logEmpty = App.el('div', { class: 'dv-logempty' }, 'No log entries');
    S.refs.logList = App.el('div', { class: 'dv-loglist' });
    const statusCard = App.el('div', { class: 'card dv-status' },
      S.refs.dot,
      App.el('div', { class: 'dv-status-main' }, S.refs.title, S.refs.sub),
      App.el('div', { class: 'dv-status-actions' }, S.refs.startBtn, S.refs.restartBtn, S.refs.stopBtn),
      App.el('details', { class: 'dv-log' }, App.el('summary', {}, 'Log of the input hub'), S.refs.logErr, S.refs.logEmpty, S.refs.logList));

    // --- action bar (only visible with unapplied changes) ---
    S.refs.dirty = App.el('span', { class: 'dv-dirty' }, App.el('span', { class: 'dv-dot' }), 'Unapplied changes');
    S.refs.detectBtn = mkBtn('', 'Look for devices again', doDetect);
    S.refs.apply = mkBtn('pri', 'Apply and restart', doApply);
    S.refs.actions = App.el('div', { class: 'dv-actions' }, S.refs.dirty, App.el('span', { class: 'dv-spacer' }), S.refs.apply);

    // --- connection card ---
    const netUrls = App.el('div', { class: 'dv-urls' });
    const banNote = App.el('div', { class: 'dv-note', role: 'status' });
    const showBtn = App.el('button', { class: 'btn pri', type: 'button' }, 'Show the address on the projector for 30 s');
    const hideBtn = App.el('button', { class: 'btn', type: 'button', style: { display: 'none' } }, 'Hide now');
    S.refs.netUrls = netUrls; S.refs.banNote = banNote; S.refs.showBtn = showBtn; S.refs.hideBtn = hideBtn;
    S.netSig = '';

    const setBanner = async (visible) => App.post('/api/banner', { visible });
    const stopBannerTimer = () => { clearInterval(S.banner.timer); S.banner.timer = null; S.banner.until = 0; };
    const tickBanner = async () => {
      const left = Math.ceil((S.banner.until - Date.now()) / 1000);
      if (left <= 0) { stopBannerTimer(); await setBanner(false); App.toast('Address hidden from the projector', 'ok'); return; }
      banNote.textContent = 'Showing on the projector, hides in ' + left + ' s.';
    };
    showBtn.addEventListener('click', async () => {
      if (!(await setBanner(true))) return;
      stopBannerTimer();
      S.banner.until = Date.now() + 30000;
      S.banner.timer = setInterval(tickBanner, 1000);
      tickBanner();
      renderBanner();
    });
    hideBtn.addEventListener('click', async () => { stopBannerTimer(); await setBanner(false); renderBanner(); });
    const renderBanner = () => {
      const net = App.state && App.state.network;
      const visible = !!(net && net.banner && net.banner.visible);
      const timed = !!S.banner.timer;
      showBtn.style.display = visible ? 'none' : '';
      hideBtn.style.display = visible ? '' : 'none';
      if (!visible) { banNote.textContent = 'Your audience or crew can open the desk from the QR code and addresses that appear in a corner of the output.'; }
      else if (!timed) banNote.textContent = 'The address is showing on the projector.';
    };
    S.renderBanner = renderBanner;

    const netCard = App.el('div', { class: 'card dv-dev on' },
      App.el('div', { class: 'dv-dev-head' },
        App.el('div', { class: 'dv-dev-ico', 'aria-hidden': 'true' }, '🌐'),
        App.el('div', { class: 'dv-dev-txt' },
          App.el('div', { class: 'dv-dev-name' }, 'Open this desk from a phone or laptop'),
          App.el('div', { class: 'dv-dev-desc' }, 'Type one of these addresses in the browser of any device on the same Wi-Fi or cable.'))),
      netUrls,
      App.el('div', { class: 'dv-ban' }, showBtn, hideBtn, banNote));

    // --- mount ---
    S.wrap = App.el('div', { class: 'dv-wrap' },
      App.el('p', { class: 'dv-intro' }, App.el('b', {}, 'Switch on what you plug in. '),
        'Each card shows whether that input is really sending data, so you know it works before the show.'),
      S.refs.actions,
      statusCard,
      App.el('div', { class: 'dv-sec' }, 'Inputs'),
      App.el('div', { class: 'dv-devs' }, ...cards),
      App.el('div', { class: 'dv-ban' }, S.refs.detectBtn),
      App.el('div', { class: 'dv-sec' }, 'Connection'),
      netCard);
    root.appendChild(S.wrap);

    updateDirty();

    /* ---------- polling (render() is called every ~120 ms) ---------- */
    let lastSig = '', lastPoll = 0, lastDetect = 0, started = false;
    const poll = async () => {
      lastPoll = Date.now();
      await Promise.all([loadStatus(), loadPads()]);
      if (Date.now() - lastDetect > 10000 && !S.dirty) {
        lastDetect = Date.now();
        const before = JSON.stringify(S.detect);
        await loadDetect();
        if (JSON.stringify(S.detect) !== before && !S.dirty && !root.contains(document.activeElement)) syncForm();
      }
      const sig = JSON.stringify(S.status);
      if (sig !== lastSig) { lastSig = sig; renderStatus(); }
    };
    S.renderStatus = renderStatus; S.renderFamilies = renderFamilies;
    S.start = () => {
      if (started) return; started = true;
      loadAll().then(() => { lastSig = JSON.stringify(S.status); lastDetect = Date.now(); renderStatus(); });
    };
    S.tick = () => {
      if (!started || S.loading || S.applying || S.busy) return;
      if (Date.now() - lastPoll > 2000) poll();
    };
    this._S = S;
  },

  render() {
    const S = this._S;
    if (!S) return;
    S.start();
    S.tick();
    S.renderBanner();
    const net = App.state && App.state.network;
    if (net) {
      const sig = JSON.stringify(net.urls);
      if (sig !== S.netSig) {
        S.netSig = sig;
        S.refs.netUrls.textContent = '';
        const urls = net.urls || [];
        if (!urls.length) S.refs.netUrls.textContent = 'No network address found. Connect the machine to a network.';
        const kinds = { cable: 'Cable', wifi: 'Wi-Fi', name: 'Name', other: 'Other' };
        urls.forEach((u) => {
          const copy = App.el('button', { class: 'btn sm', type: 'button', 'aria-label': 'Copy ' + u.url }, 'Copy');
          copy.addEventListener('click', async () => {
            try { await navigator.clipboard.writeText(u.url); }
            catch (_) {
              const t = App.el('textarea', { value: u.url, style: { position: 'fixed', opacity: '0' } });
              document.body.append(t); t.select();
              try { document.execCommand('copy'); } catch (__) { /* nothing else to try */ }
              t.remove();
            }
            App.toast('Address copied', 'ok');
          });
          S.refs.netUrls.appendChild(App.el('div', { class: 'dv-url' }, App.el('span', {}, kinds[u.kind] || u.kind), App.el('a', { href: u.url, target: '_blank', rel: 'noopener' }, u.url), copy));
        });
      }
    }
    S.renderStatus();
    S.renderFamilies();
  },
});
