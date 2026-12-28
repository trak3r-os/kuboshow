/* ui/panel_amiga.js - "Amiga" panel: an Amiga running DemoConfig, played from the desk. Its effects, its controls (linked
   to the sound or a knob), the text of its scrollers, and what each scene of the show asks of it. */
(() => {
  'use strict';
  const E = App.el, L = AmigaLogic;

  App.addCSS(`
    .am-wrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;max-width:1180px;align-items:start}
    .am-wide{grid-column:1/-1}
    .am-col{display:flex;flex-direction:column;gap:14px;min-width:0}
    .am-col[hidden]{display:none}
    .am-head{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
    .am-dot{width:13px;height:13px;border-radius:50%;flex:none;background:var(--dim)}
    .am-dot.ok{background:var(--ok);box-shadow:0 0 12px color-mix(in srgb,var(--ok) 60%,transparent)}
    .am-dot.err{background:var(--bad)}
    .am-dot.busy{background:transparent;border:2px solid var(--line);border-top-color:var(--accent);animation:am-spin .8s linear infinite}
    @keyframes am-spin{to{transform:rotate(360deg)}}
    .am-title{flex:1;min-width:200px}
    .am-title b{display:block;font-size:var(--t15)}
    .am-title span,.am-note{font-size:var(--t13);color:var(--dim);line-height:1.45}
    .am-note{margin:8px 0 0}
    .am-note.warn{color:var(--warn)}
    .am-link{display:inline-block;color:var(--accent);padding-block:calc((var(--touch) - 1.45em) / 2);margin-block:calc((1.45em - var(--touch)) / 2)}
    .am-note:empty{display:none}
    .am-conn{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin-top:12px}
    .am-field{display:flex;flex-direction:column;gap:4px;font-size:var(--t12);color:var(--dim)}
    .am-in{min-height:var(--touch);background:var(--field);border:1px solid var(--line);color:var(--text);border-radius:var(--r-sm);padding:7px 10px;font:inherit;font-size:var(--t13);min-width:0;max-width:100%}
    .am-in:focus{outline:none;border-color:var(--accent)}
    .am-fx{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:8px}
    .am-fx .btn{min-height:var(--touch);overflow:hidden;text-overflow:ellipsis}
    .am-keys{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;align-items:center}
    .am-pic:not([hidden]){display:block}
    .am-pic{width:100%;max-width:400px;margin:0 auto;aspect-ratio:5/4;object-fit:contain;background:#000;border:1px solid var(--line);border-radius:var(--r-sm);image-rendering:pixelated}
    .am-ctl{display:grid;grid-template-columns:minmax(80px,120px) minmax(90px,1fr) 52px minmax(110px,170px);gap:6px 10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line-soft)}
    .am-ctl:last-child{border-bottom:0}
    .am-ctl label{overflow:hidden;text-overflow:ellipsis;font-size:var(--t13)}
    .am-ctl output{font-family:var(--mono);font-size:var(--t13);color:var(--accent);text-align:right}
    .am-range{grid-column:2/-1;display:flex;gap:8px;align-items:center;font-size:var(--t12);color:var(--dim)}
    .am-range .am-in{width:76px}
    .am-text{display:flex;gap:8px;margin-top:4px}
    .am-text .am-in{flex:1}
    .am-scene{display:grid;grid-template-columns:minmax(90px,1fr) minmax(110px,170px) minmax(120px,1.4fr) auto;gap:8px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line-soft)}
    .am-scene:last-child{border-bottom:0}
    .am-scene b{overflow:hidden;text-overflow:ellipsis}
    .am-scene small{grid-column:1/-1;color:var(--dim);font-size:var(--t12)}
    @media (max-width:900px){.am-wrap{grid-template-columns:minmax(0,1fr)}}
    @media (max-width:560px){.am-ctl{grid-template-columns:minmax(0,1fr) 52px}.am-ctl input[type=range],.am-ctl .am-in,.am-range{grid-column:1/-1}.am-range .am-in{grid-column:auto}.am-scene{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.am-scene .am-in{min-width:0}}
  `);

  let status = null, asked = 0, busy = false, r = {}, pictureAt = 0;
  const keys = {};                      // what each block was last drawn from, so a poll never rebuilds it for nothing
  const held = {};                      // param -> time of the last touch: the Amiga does not move it back meanwhile
  const changed = (block, value) => { const k = JSON.stringify(value); if (keys[block] === k) return false; keys[block] = k; return true; };
  const focused = node => node.contains(document.activeElement) && document.activeElement.matches('input:not([type=range]),select');

  const send = async body => {
    const s = await App.post('/api/amiga', body);
    if (s && 'online' in s) { status = s; draw(); }
    return s;
  };
  const cue = change => send(Object.assign({ action: 'cue' }, change));
  const saveShow = config => App.post('/api/amiga', { action: 'show', config }).then(draw);

  async function poll() {
    if (busy || performance.now() - asked < 1000) return;
    busy = true; asked = performance.now();
    try {
      const answer = await fetch('/api/amiga');
      if (answer.ok) { status = await answer.json(); draw(); }
    } catch (_) { /* the desk's own banner says it */ } finally { busy = false; }
  }

  function picture() {
    pictureAt = performance.now();
    const next = new Image();
    next.onload = () => { r.pic.src = next.src; r.pic.hidden = false; r.picNote.textContent = ''; };
    next.onerror = () => { r.picNote.textContent = 'No picture came back.'; };
    next.src = '/api/amiga/screen.bmp?' + Date.now();
  }

  /* Knob moves: the newest position wins, about eight times per second. */
  const waiting = {}; let timer = 0;
  function move(name, value) {
    held[name] = performance.now(); waiting[name] = value;
    if (!timer) timer = setTimeout(() => { timer = 0; const params = Object.assign({}, waiting); for (const k in waiting) delete waiting[k]; cue({ params }); }, 120);
  }

  function init(root) {
    const connect = () => send({ action: 'connect', enabled: r.on.checked, host: r.host.value, port: Number(r.port.value) || 0,
      ...(r.token.value ? { token: r.token.value } : {}) }).then(s => { if (s) { r.token.value = ''; keys.conn = ''; } else r.on.checked = !!(status && status.enabled); draw(); });
    r.dot = E('i', { class: 'am-dot busy' }); r.title = E('b'); r.sub = E('span');
    r.on = E('input', { type: 'checkbox', onchange: connect });
    r.host = E('input', { class: 'am-in', type: 'text', placeholder: '192.168.1.50', spellcheck: false, autocomplete: 'off', onchange: () => { if (r.on.checked) connect(); } });
    r.port = E('input', { class: 'am-in', type: 'number', min: 1, max: 65535, value: 6800, style: { width: '96px' }, onchange: () => { if (r.on.checked) connect(); } });
    r.token = E('input', { class: 'am-in', type: 'password', maxLength: 31, autocomplete: 'off', placeholder: 'none', onchange: () => { if (r.on.checked) connect(); } });
    r.refused = E('p', { class: 'am-note warn', role: 'status' });
    const head = E('div', { class: 'card am-wide' },
      E('div', { class: 'am-head', role: 'status' }, r.dot, E('div', { class: 'am-title' }, r.title, r.sub)),
      E('div', { class: 'am-conn' },
        E('label', { class: 'am-field' }, 'Address of the Amiga', r.host), E('label', { class: 'am-field' }, 'Port', r.port),
        E('label', { class: 'am-field' }, 'Password (if DemoConfig has one)', r.token),
        E('label', { class: 'row', style: { minHeight: 'var(--touch)' } }, r.on, 'Connected')), r.refused);

    r.fx = E('div', { class: 'am-fx' });
    r.pause = E('button', { class: 'btn', type: 'button', onclick: () => send({ action: status.now.paused ? 'resume' : 'pause' }) });
    r.cycle = E('select', { class: 'am-in', 'aria-label': 'Change effect by itself', onchange: () => send({ action: 'cycle', seconds: Number(r.cycle.value) }) },
      [[0, 'Stay on this effect'], [10, 'Next every 10 s'], [20, 'Next every 20 s'], [60, 'Next every minute']].map(([v, t]) => E('option', { value: v }, t)));
    r.info = E('input', { type: 'checkbox', onchange: () => send({ action: 'info', on: r.info.checked }) });
    r.effects = E('div', { class: 'card' }, E('h2', {}, 'Effects'), r.fx,
      E('div', { class: 'am-keys' },
        E('button', { class: 'btn', type: 'button', onclick: () => send({ action: 'previous' }) }, 'Previous'), r.pause,
        E('button', { class: 'btn', type: 'button', onclick: () => send({ action: 'next' }) }, 'Next'), r.cycle),
      E('div', { class: 'am-keys' }, E('label', { class: 'row' }, r.info, 'Name and speed on its screen'),
        E('button', { class: 'btn sm', type: 'button', title: 'Reads the list of effects again', onclick: () => send({ action: 'refresh' }) }, 'Reload the list')));

    r.pic = E('img', { class: 'am-pic', alt: 'Screen of the Amiga', hidden: true }); r.picNote = E('p', { class: 'am-note' });
    r.live = E('input', { type: 'checkbox' });
    r.screen = E('div', { class: 'card' }, E('h2', {}, 'Its screen'), r.pic, r.picNote,
      E('div', { class: 'am-keys' }, E('button', { class: 'btn', type: 'button', onclick: picture }, 'Take a picture'),
        E('label', { class: 'row' }, r.live, 'Every 3 seconds')),
      E('p', { class: 'am-note' }, 'A still over the network, to check what is on. To mix the Amiga into the show, plug its HDMI into a USB capture device: it appears as the video “captura0”.'),
      E('p', { class: 'am-note' }, 'The same HDMI input can take a camera: see the ',
        E('a', { class: 'am-link', href: '#camera', onclick: e => { e.preventDefault(); App.select('camera'); } }, 'Camera page'), '.'));

    r.ctl = E('div');
    r.speed = E('input', { type: 'range', min: 0, max: 400, step: 5, 'aria-label': 'Speed of everything',
      oninput: () => { held['%'] = performance.now(); r.speedOut.textContent = r.speed.value + '%'; }, onchange: () => cue({ speed: Number(r.speed.value) }) });
    r.speedOut = E('output');
    r.controls = E('div', { class: 'card' }, E('h2', {}, 'Controls'),
      E('div', { class: 'am-ctl' }, E('label', {}, 'Speed'), r.speed, r.speedOut, E('span', { class: 'am-note' }, 'whole effect')), r.ctl,
      E('p', { class: 'am-note' }, 'A linked control follows its source in any effect that has a control with that name. Links are saved with the show.'));

    const sendText = () => cue({ text: r.text.value });
    r.text = E('input', { class: 'am-in', type: 'text', maxLength: 127, 'aria-label': 'Text of the Amiga', oninput: letters, onkeydown: e => { if (e.key === 'Enter') sendText(); } });
    r.letters = E('p', { class: 'am-note' });
    r.words = E('div', { class: 'card' }, E('h2', {}, 'Text'),
      E('div', { class: 'am-text' }, r.text, E('button', { class: 'btn pri', type: 'button', onclick: sendText }, 'Send')), r.letters,
      E('p', { class: 'am-note' }, 'The effects that write something, such as the scroller, use this text.'));

    r.scenes = E('div');
    r.byScene = E('div', { class: 'card am-wide' }, E('h2', {}, 'With each scene'),
      E('p', { class: 'am-note', style: { margin: '0 0 8px' } }, 'Launching a scene of the show can change the Amiga at the same time.'), r.scenes);

    r.body = [E('div', { class: 'am-col' }, r.effects, r.controls), E('div', { class: 'am-col' }, r.words, r.screen)];
    root.append(E('div', { class: 'am-wrap' }, head, ...r.body, r.byScene));
  }

  function letters() {
    const bad = L.missingLetters(r.text.value);
    r.letters.classList.toggle('warn', bad.length > 0);
    r.letters.textContent = bad.length ? 'The Amiga has no ' + bad.join(' ') + ': it will show “?”.' : r.text.value.length + ' of 127 letters';
  }

  const option = (value, text, selected) => E('option', { value, selected: value === selected }, text);
  function sourceSelect(param, link) {
    const { now, rest } = L.sources(Object.keys(App.state.inputs || {}), link && link.source);
    const group = (label, list) => list.length ? E('optgroup', { label }, list.map(s => option(s, InputsLogic.describe(s).label, link && link.source))) : null;
    const select = E('select', { class: 'am-in', 'aria-label': 'Source that moves ' + param,
      onchange: () => saveShow(L.withLink(App.state.show, param, select.value, link ? link.low : 0, link ? link.high : 1)) },
      option('', 'By hand', link ? null : ''), group('Sending now', now), group('Also available', rest));
    select.value = link ? link.source : '';
    return select;
  }

  function drawControls() {
    const names = status.params.map(p => [p.name, p.min, p.max]);
    const links = L.config(App.state.show).links;
    if (!focused(r.ctl) && changed('ctl', [names, links, Object.keys(App.state.inputs || {}).sort()])) {
      r.rows = {};
      r.ctl.replaceChildren(...status.params.map(p => {
        const link = L.linkFor(App.state.show, p.name), out = E('output', {}, p.value);
        const slider = E('input', { type: 'range', min: p.min, max: p.max, step: 1, disabled: !!link, 'aria-label': p.name,
          oninput: () => { const v = Math.round(Number(slider.value)); out.textContent = v; move(p.name, v); } });
        slider.value = p.value;
        r.rows[p.name] = { slider, out };
        const end = (key, label) => {
          const field = E('input', { class: 'am-in', type: 'number', min: 0, max: 1, step: .05, 'aria-label': label + ' of ' + p.name,
            onchange: () => { const v = App.clamp(Number(field.value) || 0, 0, 1);
              saveShow(L.withLink(App.state.show, p.name, link.source, key === 'low' ? v : link.low, key === 'high' ? v : link.high)); } });
          field.value = link[key];
          return field;
        };
        return E('div', { class: 'am-ctl' }, E('label', { title: p.name }, p.name), slider, out, sourceSelect(p.name, link),
          link && E('div', { class: 'am-range' }, 'from', end('low', 'Start'), '% to', end('high', 'End'), '%'));
      }));
      if (!status.params.length) r.ctl.append(E('p', { class: 'am-note' }, 'This effect has no controls of its own.'));
    }
    for (const p of status.params) {
      const row = r.rows && r.rows[p.name];
      if (row && !(performance.now() - (held[p.name] || -1e9) < 3000)) { row.slider.value = p.value; row.out.textContent = p.value; }
    }
    if (!(performance.now() - (held['%'] || -1e9) < 3000)) { r.speed.value = status.now.speed; r.speedOut.textContent = status.now.speed + '%'; }
  }

  function drawScenes() {
    const show = App.state.show, cues = L.config(show).scenes, effects = status ? status.effects : [];
    const ready = !!(status && status.online);
    if (focused(r.scenes) || !changed('scenes', [show.scenes.map(s => s.name), cues, effects, ready])) return;
    r.scenes.replaceChildren(...show.scenes.map(({ name }) => {
      const c = cues[name], known = [...effects];
      if (c && c.effect && !known.includes(c.effect)) known.unshift(c.effect);
      const pick = E('select', { class: 'am-in', 'aria-label': 'Amiga effect for ' + name,
        onchange: () => saveShow(L.withScene(App.state.show, name, { effect: pick.value })) },
        option('', 'No change', ''), known.map(n => option(n, n)));
      pick.value = (c && c.effect) || '';
      const words = E('input', { class: 'am-in', type: 'text', maxLength: 127, placeholder: 'text: no change', value: (c && c.text) || '', 'aria-label': 'Amiga text for ' + name,
        onchange: () => saveShow(L.withScene(App.state.show, name, { text: words.value.trim() })) });
      return E('div', { class: 'am-scene' }, E('b', { title: name }, name), pick, words,
        E('span', { class: 'row' },
          E('button', { class: 'btn sm', type: 'button', disabled: !ready, title: 'Effect, controls, speed and text as they are on the Amiga now',
            onclick: () => { const now = L.snapshot(status); if (now) saveShow(L.withScene(App.state.show, name, now)); } }, 'Use what is on'),
          c && E('button', { class: 'btn sm', type: 'button', 'aria-label': 'Clear the Amiga cue of ' + name, onclick: () => saveShow(L.withScene(App.state.show, name, null)) }, 'Clear')),
        E('small', {}, L.describe(c)));
    }));
    if (!show.scenes.length) r.scenes.append(E('p', { class: 'am-note' }, 'Save a scene in Scenes first; it will be listed here.'));
  }

  function draw() {
    if (!r.dot || !App.state) return;
    const h = L.headline(status), online = !!(status && status.online && status.now);
    if (changed('head', h)) { r.dot.className = 'am-dot ' + h.dot; r.title.textContent = h.title; r.sub.textContent = h.sub; }
    r.body.forEach(column => { column.hidden = !online; });
    drawScenes();
    if (!status) return;
    if (changed('conn', [status.enabled, status.host, status.port, status.hasToken])) {
      r.on.checked = status.enabled; r.host.value = status.host; r.port.value = status.port; r.token.placeholder = status.hasToken ? 'saved' : 'none';
    }
    r.refused.textContent = status.refused ? 'The Amiga answered: ' + status.refused : '';
    if (!online) return;
    if (changed('fx', [status.effects, status.now.effect])) r.fx.replaceChildren(...status.effects.map(name => E('button', {
      class: 'btn' + (name === status.now.effect ? ' on' : ''), type: 'button', 'aria-pressed': String(name === status.now.effect), onclick: () => cue({ effect: name }) }, name)));
    if (changed('pause', status.now.paused)) r.pause.textContent = status.now.paused ? 'Resume' : 'Pause';
    if (document.activeElement !== r.cycle && changed('cycle', status.now.show)) {
      if (![...r.cycle.options].some(o => Number(o.value) === status.now.show)) r.cycle.append(option(status.now.show, 'Next every ' + status.now.show + ' s'));
      r.cycle.value = status.now.show;
    }
    r.info.checked = !!status.now.info;
    if (document.activeElement !== r.text && changed('text', status.now.text)) { r.text.value = status.now.text || ''; letters(); }
    drawControls();
    if (r.live.checked && performance.now() - pictureAt > 3000) picture();
  }

  App.panel({ id: 'amiga', title: 'Amiga', order: 37, init, render: () => { poll(); draw(); } });
  App.amigaEffects = () => (status ? status.effects : []);      // for the Triggers panel
  App.loadAmigaEffects = async () => { if (!status) await poll(); return App.amigaEffects(); };
})();
