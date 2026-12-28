/* ui/panel_camera.js - "Camera" panel: which camera is used, what it sees, how people are cut out of it, and putting
   it on the wall. POST /api/camera (camera.py); the rules and texts are in camera_logic.js. */
(() => {
  'use strict';
  const E = App.el, L = CameraLogic;
  const BEFORE = 'desk.camera.before', NAMES = 'desk.camera.names';

  App.addCSS(`
    .cam-wrap{display:flex;flex-direction:column;gap:14px;max-width:1180px}
    .cam-work{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:14px;align-items:start}
    .cam-view{position:sticky;top:0;z-index:4}
    .cam-col{display:flex;flex-direction:column;gap:14px;min-width:0}
    .cam-note{font-size:var(--t13);color:var(--dim);line-height:1.45;margin:8px 0 0}
    .cam-note.warn{color:var(--warn)}
    .cam-note:empty{display:none}
    .cam-devices{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,210px),1fr));gap:8px}
    .cam-dev{display:flex;flex-direction:column;gap:4px;align-items:stretch;justify-content:flex-start;text-align:left;padding:10px 12px;
      min-height:var(--touch);line-height:1.35}
    .cam-dev.on{color:var(--text)}
    .cam-dev-head{display:flex;align-items:center;gap:8px;min-width:0}
    .cam-dev-head b{flex:1;min-width:0;font-size:var(--t15);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .cam-dev small{font-size:var(--t12);color:var(--dim)}
    .cam-dev-state{margin-top:auto;display:flex;gap:7px;align-items:baseline;font-size:var(--t12);font-weight:600}
    .cam-dev-state.empty{display:none}
    .cam-dot{width:9px;height:9px;border-radius:50%;flex:none;align-self:center;background:var(--dim)}
    .cam-dot.ok{background:var(--ok);box-shadow:0 0 10px color-mix(in srgb,var(--ok) 60%,transparent)}
    .cam-dot.err{background:var(--bad)}
    .cam-dot.busy{background:transparent;border:2px solid var(--line);border-top-color:var(--accent);animation:cam-spin .8s linear infinite}
    .cam-dot.off{display:none}
    @keyframes cam-spin{to{transform:rotate(360deg)}}
    .cam-head{display:flex;align-items:center;gap:8px 14px;flex-wrap:wrap;margin-bottom:10px}
    .cam-head h2{margin:0;flex:1 1 auto}
    .cam-seg{display:flex;min-width:0}
    .cam-seg .btn{flex:1;min-width:0;border-radius:0;padding-inline:10px;white-space:nowrap}
    .cam-seg .btn+.btn{margin-left:-1px}
    .cam-seg .btn:first-child{border-radius:var(--r-sm) 0 0 var(--r-sm)}
    .cam-seg .btn:last-child{border-radius:0 var(--r-sm) var(--r-sm) 0}
    .cam-seg .btn.on{position:relative;z-index:1}
    .cam-stage{position:relative;width:100%;aspect-ratio:16/9;max-height:62vh;background:#000;border:1px solid var(--line);
      border-radius:var(--r-sm);overflow:hidden}
    .cam-stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
    .cam-stage.stale img{opacity:.3}
    .cam-stage.pick{cursor:crosshair;touch-action:manipulation}
    .cam-over{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;
      padding:16px;text-align:center;color:#f0f4f8;text-shadow:0 1px 4px #000;pointer-events:none}
    .cam-over:empty{display:none}
    .cam-over strong{font-size:calc(96px*var(--fs));line-height:1;font-variant-numeric:tabular-nums}
    .cam-over.count{background:#0007;font-size:var(--t18);font-weight:700}
    .cam-hint{position:absolute;left:50%;bottom:8px;transform:translateX(-50%);max-width:calc(100% - 16px);padding:4px 12px;
      border-radius:99px;background:#000b;color:#f0f4f8;font-size:var(--t12);text-align:center;pointer-events:none;width:max-content}
    .cam-mark{position:absolute;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:3px solid #fff;
      box-shadow:0 0 0 2px #000,inset 0 0 0 2px #000;pointer-events:none}
    .cam-under{display:flex;align-items:center;gap:12px;margin-top:8px}
    .cam-under p{flex:1;margin:0;font-size:var(--t13);color:var(--dim)}
    .cam-under .meter{width:110px;flex:none}
    .cam-choices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
    .cam-choices .btn{flex-direction:column;gap:2px;line-height:1.25;justify-content:flex-start;padding:10px 6px;text-align:center}
    .cam-choices .btn small{font-size:var(--t11);color:var(--dim)}
    .cam-sub{display:flex;flex-direction:column;gap:10px;margin-top:12px}
    .cam-sub .cam-note{margin:0}
    .cam-line{display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap}
    .cam-line>.grow{flex:1 1 200px}
    .cam-swatch{width:var(--touch);height:var(--touch);border-radius:var(--r-sm);border:2px solid var(--line);flex:none}
    .cam-switch{display:flex;gap:10px;align-items:center;min-height:var(--touch);cursor:pointer}
    .cam-switch input{width:20px;height:20px;accent-color:var(--accent)}
    .cam-switch.off{opacity:.5;cursor:default}
    .cam-label{font-size:var(--t12);color:var(--dim);min-width:64px}
    .cam-line>.cam-seg{flex:1 1 200px}
    .cam-ctls{margin-top:8px}
    .cam-ctl{display:grid;grid-template-columns:minmax(0,150px) minmax(0,1fr) 46px;gap:0 10px;align-items:center}
    .cam-ctl label{font-size:var(--t13);line-height:1.2}
    .cam-ctl input{height:var(--touch);margin:0}
    .cam-ctl output{font-family:var(--mono);font-size:var(--t12);color:var(--accent);text-align:right}
    .cam-h3{margin:14px 0 2px;font-size:var(--t13);font-weight:700}
    .cam-where{justify-content:space-between;flex-wrap:nowrap;margin-bottom:4px}
    .cam-where .cam-h3{margin:0}
    .cam-where .btn{flex:none}
    .cam-me{display:flex;gap:10px 16px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
    .cam-me .btn{flex:0 1 auto;font-size:var(--t15);font-weight:700;padding-inline:20px;min-height:calc(var(--touch) + 8px)}
    .cam-me p{flex:1 1 260px;margin:0;font-size:var(--t13);color:var(--dim)}
    .cam-looks{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
    .cam-look{display:flex;flex-direction:column;padding:0;overflow:hidden;min-height:var(--touch);background:var(--panel2);
      border:2px solid var(--line);border-radius:var(--r-sm);color:var(--text);font:inherit;cursor:pointer;touch-action:manipulation}
    .cam-look img,.cam-look .cam-blank{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;background:var(--field)}
    .cam-look .cam-blank{display:grid;place-items:center;color:var(--dim)}
    .cam-blank svg{width:28px;height:28px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
    .cam-look span{padding:6px 4px 7px;font-size:var(--t13);font-weight:600;line-height:1.2}
    .cam-look[aria-pressed="true"]{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent),0 0 16px -4px var(--accent)}
    .cam-look[aria-pressed="true"] span{background:var(--accent);color:var(--accent-ink)}
    .cam-place{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 22px}
    .cam-place .cam-ctl{grid-template-columns:auto minmax(0,1fr) 46px}
    @media (max-width:900px){
      .cam-work{display:flex;flex-direction:column;align-items:stretch}
      .cam-view{top:-12px}
      .cam-stage{max-height:30dvh}
      .cam-place{grid-template-columns:minmax(0,1fr)}
      .cam-place .cam-ctl{grid-template-columns:96px minmax(0,1fr) 46px}
    }
    @media (max-width:560px){
      .cam-view{padding:8px 10px}
      .cam-view h2{display:none}
      .cam-view .cam-head{margin-bottom:6px}
      .cam-view .cam-seg{flex:1}
      .cam-under{display:none}
      .cam-ctl{grid-template-columns:minmax(0,1fr) 46px}
      .cam-ctl input{grid-row:2;grid-column:1/-1}
      .cam-place .cam-ctl{grid-template-columns:76px minmax(0,1fr) 42px}
      .cam-place .cam-ctl input{grid-row:auto;grid-column:auto}
      .cam-looks{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
      .cam-look span{font-size:var(--t12);overflow-wrap:anywhere}
      .cam-me .btn{flex:1 1 100%}
      .cam-me p{flex-basis:100%}
    }
    @media (max-height:500px){.cam-view{position:static}.cam-stage{max-height:70dvh}}
  `);

  const load = (key, empty) => { try { return JSON.parse(localStorage.getItem(key)) || empty; } catch (_) { return empty; } };
  const keep = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch (_) {} };
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };
  const pressed = (node, on) => { node.classList.toggle('on', on); node.setAttribute('aria-pressed', String(on)); };

  let status = null, asked = 0, busy = false, sending = 0, answers = 0, r = null, view = 'picture', looping = false;
  let looks = null, looksAt = 0, looksWanted = true, shownUrl = '', shownCamera = null, waiting = null, learningWas = false;
  let seconds = 5, before = load(BEFORE, null);
  const names = load(NAMES, {});
  const refused = new Set();                  // cameras that did not let the desk hold their light

  /* ---- the desk ---- */
  async function send(body) {
    sending++;
    const answer = await App.post('/api/camera', body);
    sending--; answers++;
    if (answer && 'chosen' in answer) take(answer);
    return answer;
  }
  async function poll() {
    if (busy || performance.now() - asked < (status && status.learning ? 300 : 1000)) return;
    busy = true; asked = performance.now();
    const seen = answers;
    try {
      const reply = await fetch('/api/camera');
      if (reply.ok) {
        const next = await reply.json();
        if (seen === answers && !sending) take(next);          // an older answer than a command's is dropped
      }
    } catch (_) { /* the desk's own banner says it */ } finally { busy = false; }
  }
  function take(next) {
    status = next;
    let renamed = false;
    for (const card of L.cards(status)) if (['usb', 'hdmi'].includes(card.kind) && names[card.id] !== card.title) { names[card.id] = card.title; renamed = true; }
    if (renamed) keep(NAMES, names);
    if (learningWas && !status.learning && status.plate) App.toast('Background learnt. Step back in.', 'ok');
    learningWas = !!status.learning;
    draw();
    pictures();
  }

  /* ---- the live picture: one request at a time, about eight a second, none while nobody sees the page ---- */
  const usingId = () => (status && status.using && status.using.id) || null;
  const wanted = () => App.current === 'camera' && !document.hidden && !!usingId();

  async function pictures() {
    if (looping || !wanted()) return;
    looping = true;
    while (wanted()) {
      const started = performance.now(), kind = view, camera = usingId();
      let wait = 125;
      try {
        const reply = await fetch('/camera.jpg?view=' + kind, { cache: 'no-store', signal: AbortSignal.timeout ? AbortSignal.timeout(4000) : undefined });
        if (reply.status === 200) {
          const blob = await reply.blob();
          // Not until it is live: just after a change the desk may still hand out the camera before this one.
          if (kind === view && camera === usingId() && status.live) await paint(blob, kind);
        } else wait = status.error ? 1000 : 350;      // nothing yet; asking again is what makes the desk open it
      } catch (_) { wait = 1000; }
      await new Promise(done => setTimeout(done, Math.max(20, wait - (performance.now() - started))));
    }
    looping = false;
  }
  async function paint(blob, kind) {
    const url = URL.createObjectURL(blob);
    r.img.src = url;
    try { await r.img.decode(); } catch (_) {}
    if (shownUrl) URL.revokeObjectURL(shownUrl);
    shownUrl = url; r.img.hidden = false;
    if (r.img.naturalWidth) {
      const shape = r.img.naturalWidth + ' / ' + r.img.naturalHeight;
      if (r.stage.style.aspectRatio !== shape) r.stage.style.aspectRatio = shape;
    }
    if (waiting && kind === 'picture') { waiting(); waiting = null; }
    drawStage();
  }
  /* The desk picks colours from the last picture it drew: ask for that view and wait for a new one. */
  async function freshPicture() {
    if (view === 'picture' && !r.img.hidden) return;
    setView('picture');
    await new Promise(done => { waiting = done; setTimeout(done, 2000); });
  }

  /* ---- sliders: never moved under a finger ---- */
  const sliders = [];
  function slider(label, attrs, show, write) {
    const id = 'cam-s' + sliders.length;
    const input = E('input', { type: 'range', id, ...attrs }), out = E('output', { for: id });
    let touched = -1e9, down = false;
    input.addEventListener('pointerdown', () => { down = true; });
    for (const name of ['pointerup', 'pointercancel', 'change', 'blur']) input.addEventListener(name, () => { down = false; });
    input.addEventListener('input', () => { touched = performance.now(); out.textContent = show(input.valueAsNumber); write(input.valueAsNumber); });
    const one = {
      row: E('div', { class: 'cam-ctl' }, E('label', { for: id }, label), input, out), input,
      set(value) {
        const age = performance.now() - touched;
        if (down || age < 1500 || (document.activeElement === input && age < 4000)) return;
        if (!(Math.abs(input.valueAsNumber - value) < 0.004)) input.valueAsNumber = value;
        text(out, show(value));
      },
      release() { touched = -1e9; down = false; },
    };
    sliders.push(one);
    return one;
  }
  const releaseSliders = () => sliders.forEach(s => s.release());

  function segmented(label, options, choose) {
    const buttons = options.map(([value, title]) => E('button', { class: 'btn', type: 'button', 'aria-pressed': 'false', onclick: () => choose(value) }, title));
    return { root: E('div', { class: 'cam-seg', role: 'group', 'aria-label': label }, buttons),
      set: value => options.forEach(([v], i) => pressed(buttons[i], v === value)) };
  }

  const setting = L.sender(values => send({ action: 'set', values }), 110);
  const place = L.sender(patch => App.set(patch), 110);
  const percent = v => Math.round(v * 100) + '%';
  const signed = v => (Math.round(v * 100) > 0 ? '+' : '') + Math.round(v * 100);

  const VIEWS = {
    picture: 'What the camera sees.',
    cut: 'Only this part of the picture is kept.',
    motion: 'Lit where something moves.',
  };
  function setView(kind) {
    view = kind;
    r.views.set(kind);
    text(r.viewNote, VIEWS[kind]);
    drawStage();
  }

  /* ---- the wall ---- */
  const update = patch => Object.keys(patch).length ? App.post('/api/update', patch) : Promise.resolve(true);
  const forget = () => { before = null; keep(BEFORE, null); };

  async function toggleMe() {
    const values = App.state.values;
    if (L.meOver(values)) {
      if (await update(L.takeOffPatch(values, before))) forget();
    } else {
      const over = L.overPatch(values);
      if (over.blocked) return App.toast(over.blocked, 'bad');
      before = over.before; keep(BEFORE, before);
      if (!await update(over.patch)) forget();
    }
    drawWall();
  }
  async function useLook(look) {
    const values = App.state.values;
    if (L.meOver(values)) {                  // every camera look already has you in it
      if (!await update(L.takeOffPatch(values, before))) return;
      forget();
    }
    if (!await App.shader(look.id)) return;
    if (await update(L.lookPatch(App.state.values))) App.toast(look.title + ' is on the wall.', 'ok');
    drawWall();
  }

  async function loadLooks() {
    looksWanted = false; looksAt = performance.now();
    try {
      const reply = await fetch('/api/shaders');
      if (!reply.ok) throw new Error('HTTP ' + reply.status);
      looks = L.looks(await reply.json());
    } catch (_) { looksWanted = true; return; }
    const blank = () => E('i', { class: 'cam-blank' }, App.icon('camera'));
    r.looks.replaceChildren(...looks.map(look => {
      const picture = look.thumbnail ? E('img', { src: look.thumbnail, alt: '', loading: 'lazy', width: 320, height: 180 }) : blank();
      if (look.thumbnail) picture.addEventListener('error', () => picture.replaceWith(blank()));
      return E('button', { class: 'cam-look', type: 'button', 'data-shader': look.id, 'aria-pressed': 'false', onclick: () => useLook(look) },
        picture, E('span', {}, look.title));
    }));
    text(r.looksNote, looks.length ? '' : 'This desk has no camera looks yet.');
    drawWall();
  }
  App.on('shaders', () => { looksWanted = true; });

  /* ---- the page ---- */
  function init(root) {
    r = { cards: new Map() };
    r.devices = E('div', { class: 'cam-devices', role: 'group', 'aria-label': 'Which camera' });
    r.deviceNote = E('p', { class: 'cam-note', role: 'status' });
    const which = E('div', { class: 'card' }, E('h2', {}, 'Which camera'), r.devices, r.deviceNote);

    // ---- live picture ----
    r.views = segmented('What to look at', [['picture', 'Picture'], ['cut', 'Cut-out'], ['motion', 'Movement']], setView);
    r.img = E('img', { alt: 'Live picture of the camera', hidden: true, draggable: false });
    r.over = E('div', { class: 'cam-over', role: 'status' });
    r.hint = E('div', { class: 'cam-hint', hidden: true }, 'Tap the cloth to choose its colour');
    r.mark = E('div', { class: 'cam-mark', hidden: true });
    r.stage = E('div', { class: 'cam-stage', onclick: pick }, r.img, r.over, r.hint, r.mark);
    r.viewNote = E('p', {});
    r.moves = E('i');
    r.view = E('div', { class: 'card cam-view' }, E('div', { class: 'cam-head' }, E('h2', {}, 'Live picture'), r.views.root), r.stage,
      E('div', { class: 'cam-under' }, r.viewNote, E('span', { class: 'cam-label' }, 'Movement'),
        E('div', { class: 'meter', role: 'presentation' }, r.moves)));

    // ---- cut people out ----
    const choice = (value, title, sub) => {
      const node = E('button', { class: 'btn', type: 'button', 'aria-pressed': 'false', 'data-key': value,
        onclick: () => { if (value === 'color') setView('picture'); send({ action: 'set', values: { key: value } }); } },
      E('b', {}, title), E('small', {}, sub));
      return [value, node];
    };
    r.keys = new Map([choice('none', 'Nothing', 'Whole picture'), choice('color', 'Green cloth', 'Or any plain colour'),
      choice('background', 'Without a cloth', 'Learn the empty room')]);

    r.swatch = E('span', { class: 'cam-swatch', role: 'img', 'aria-label': 'Colour of the cloth' });
    r.green = E('button', { class: 'btn pri', type: 'button',
      onclick: async () => { await freshPicture(); releaseSliders(); if (await send({ action: 'green' })) App.toast('Cloth found.', 'ok'); } }, 'Find the cloth');
    r.colorBox = E('div', { class: 'cam-sub' },
      E('div', { class: 'cam-line' }, r.green, r.swatch, E('span', { class: 'cam-label' }, 'Colour of the cloth')),
      E('p', { class: 'cam-note' }, 'Press Find the cloth, or tap the cloth in the picture. This is what films call chroma key.'));

    r.seconds = segmented('Countdown', [[3, '3 s'], [5, '5 s'], [10, '10 s']], value => { seconds = value; r.seconds.set(value); });
    r.seconds.set(seconds);
    r.learn = E('button', { class: 'btn pri grow', type: 'button', onclick: () => send({ action: 'learn', seconds }) }, 'Everybody out, learn the background');
    r.forget = E('button', { class: 'btn', type: 'button', onclick: () => send({ action: 'forget' }) }, 'Forget it');
    r.plate = E('p', { class: 'cam-note', role: 'status' });
    r.light = E('input', { type: 'checkbox', onchange: holdLight });
    r.lightRow = E('label', { class: 'cam-switch' }, r.light, 'Hold the light');
    r.lightNote = E('p', { class: 'cam-note' });
    r.backBox = E('div', { class: 'cam-sub' },
      E('div', { class: 'cam-line' }, E('span', { class: 'cam-label' }, 'Countdown'), r.seconds.root),
      E('div', { class: 'cam-line' }, r.learn, r.forget), r.plate, E('div', {}, r.lightRow, r.lightNote));

    const keying = (name, label) => slider(label, { min: 0, max: 1, step: .01 }, percent, v => setting({ [name]: v }));
    r.keying = { tolerance: keying('tolerance', 'How much is cut'), softness: keying('softness', 'Soft edge'),
      spill: keying('spill', 'Remove the green glow'), clean: keying('clean', 'Clean the edge') };
    r.keyBox = E('div', { class: 'cam-ctls' }, Object.values(r.keying).map(s => s.row));
    const cut = E('div', { class: 'card' }, E('h2', {}, 'Cut people out'),
      E('div', { class: 'cam-choices', role: 'group', 'aria-label': 'How people are cut out' }, [...r.keys.values()]),
      r.colorBox, r.backBox, r.keyBox);

    // ---- picture ----
    r.mirror = E('input', { type: 'checkbox', onchange: () => send({ action: 'set', values: { mirror: r.mirror.checked } }) });
    r.turn = segmented('Turn the picture', [[0, '0°'], [90, '90°'], [180, '180°'], [270, '270°']], turn => send({ action: 'set', values: { turn } }));
    r.shape = segmented('Shape of the picture', [['auto', 'Automatic'], ['16:9', 'Wide'], ['4:3', 'Square-ish']], shape => send({ action: 'set', values: { shape } }));
    r.crop = [['Cut from the left', 0], ['Cut from the right', 2], ['Cut from the top', 1], ['Cut from the bottom', 3]].map(([label, at]) =>
      ({ at, s: slider(label, { min: 0, max: .45, step: .01 }, percent, () => {
        const crop = [0, 0, 0, 0];
        for (const c of r.crop) crop[c.at] = c.s.input.valueAsNumber;
        setting({ crop });
      }) }));
    const look = (name, label, min, max, show) => slider(label, { min, max, step: .01 }, show, v => setting({ [name]: v }));
    r.grade = { brightness: look('brightness', 'Brightness', -.5, .5, signed), contrast: look('contrast', 'Contrast', .3, 2.5, percent),
      saturation: look('saturation', 'Colour strength', 0, 2.5, percent) };
    const reset = async () => {
      if (!await App.confirm('Every setting of this camera goes back to how it came.', { title: 'Reset this camera?', ok: 'Reset' })) return;
      releaseSliders();
      send({ action: 'reset' });
    };
    const picture = E('div', { class: 'card' }, E('h2', {}, 'Picture'),
      E('label', { class: 'cam-switch' }, r.mirror, 'Mirror, like a looking glass'),
      E('div', { class: 'cam-line' }, E('span', { class: 'cam-label' }, 'Turn'), r.turn.root),
      E('div', { class: 'cam-line', style: { marginTop: '8px' } }, E('span', { class: 'cam-label' }, 'Shape'), r.shape.root),
      E('div', { class: 'cam-ctls' }, r.crop.map(c => c.s.row), Object.values(r.grade).map(s => s.row)),
      E('div', { class: 'cam-line', style: { marginTop: '10px' } }, E('button', { class: 'btn', type: 'button', onclick: reset }, 'Reset this camera')));

    r.work = E('div', { class: 'cam-work', hidden: true }, r.view, E('div', { class: 'cam-col' }, cut, picture));

    // ---- on the wall ----
    r.me = E('button', { class: 'btn pri', type: 'button', 'aria-pressed': 'false', onclick: toggleMe }, 'Put me over what is on the wall');
    r.meNote = E('p', { role: 'status' });
    r.dark = E('p', { class: 'cam-note warn', role: 'status' });
    r.looks = E('div', { class: 'cam-looks', role: 'group', 'aria-label': 'Camera looks' });
    r.looksNote = E('p', { class: 'cam-note' });
    r.size = slider('Size', { min: -1, max: 1, step: .01 }, v => percent(L.sliderToZoom(v)), v => place({ cam_zoom: L.sliderToZoom(v) }));
    r.across = slider('Left – right', { min: -1, max: 1, step: .01 }, signed, v => place({ cam_x: v }));
    r.up = slider('Down – up', { min: -1, max: 1, step: .01 }, signed, v => place({ cam_y: v }));
    const middle = () => { releaseSliders(); App.set({ cam_zoom: 1, cam_x: 0, cam_y: 0 }); };
    r.wall = E('div', { class: 'card', hidden: true }, E('h2', {}, 'On the wall'),
      E('div', { class: 'cam-me' }, r.me, r.meNote), r.dark,
      E('div', { class: 'cam-line cam-where' }, E('p', { class: 'cam-h3' }, 'Where you are on the wall'),
        E('button', { class: 'btn sm', type: 'button', onclick: middle }, 'Back to the middle')),
      E('div', { class: 'cam-place' }, r.size.row, r.across.row, r.up.row),
      E('p', { class: 'cam-h3' }, 'Camera looks'), E('p', { class: 'cam-note', style: { margin: '0 0 8px' } }, 'Tap one: it goes on the wall.'),
      r.looks, r.looksNote);

    root.append(E('div', { class: 'cam-wrap' }, which, r.work, r.wall));
    setView(view);
  }

  async function holdLight() {
    const camera = usingId(), held = r.light.checked;
    if (await send({ action: 'light', held })) return;
    if (held && App.conn.ok) refused.add(camera);          // the desk has said why in a notice
    r.light.checked = !held;
    draw();
  }

  const pickable = () => view === 'picture' && !!status && status.live && !status.learning && !r.img.hidden && status.settings.key === 'color';
  let markTimer = 0;
  function pick(event) {
    if (!pickable()) return;
    const box = r.img.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    const point = L.pickPoint(x, y, box.width, box.height, r.img.naturalWidth, r.img.naturalHeight);
    if (!point) return;
    r.mark.style.left = x + 'px'; r.mark.style.top = y + 'px'; r.mark.hidden = false;
    clearTimeout(markTimer); markTimer = setTimeout(() => { r.mark.hidden = true; }, 900);
    send({ action: 'pick', ...point });
  }

  /* ---- drawing: texts and states only, the controls are never rebuilt ---- */
  function deviceCard(id) {
    const c = {};
    c.title = E('b'); c.used = E('span', { class: 'chip acc' }, 'In use'); c.note = E('small');
    c.dot = E('i', { class: 'cam-dot' }); c.state = E('span');
    c.line = E('span', { class: 'cam-dev-state' }, c.dot, c.state);
    c.root = E('button', { class: 'btn cam-dev', type: 'button', 'data-camera': id, 'aria-pressed': 'false',
      onclick: () => { if (status && status.chosen !== id) send({ action: 'select', id }); } },
    E('span', { class: 'cam-dev-head' }, c.title, c.used), c.note, c.line);
    return c;
  }
  function drawDevices() {
    const list = L.cards(status, names);
    const same = list.length === r.devices.children.length && list.every((card, i) => r.devices.children[i].dataset.camera === card.id);
    if (!same) {
      for (const card of list) if (!r.cards.has(card.id)) r.cards.set(card.id, deviceCard(card.id));
      const focused = document.activeElement;
      r.devices.replaceChildren(...list.map(card => r.cards.get(card.id).root));
      if (r.devices.contains(focused)) focused.focus({ preventScroll: true });
    }
    for (const card of list) {
      const c = r.cards.get(card.id);
      text(c.title, card.title); text(c.note, card.note); text(c.state, card.state);
      c.used.hidden = !card.inUse;
      pressed(c.root, card.chosen);
      c.dot.className = 'cam-dot ' + (card.dot || 'off');
      c.line.classList.toggle('empty', !card.state);
    }
    text(r.deviceNote, !status ? 'Looking for cameras…' : status.using ? '' : L.noPicture(status));
  }

  function drawStage() {
    if (!r || !status) return;
    const camera = usingId();
    if (camera !== shownCamera) {            // no picture of the camera before this one
      shownCamera = camera; r.img.hidden = true; r.stage.style.aspectRatio = '';
    }
    const count = L.countdown(status.learning), why = L.noPicture(status) || (r.img.hidden ? 'Waiting for the picture…' : '');
    r.over.classList.toggle('count', !!count);
    if (count) {
      const key = count.big + '|' + count.text;
      if (r.over.dataset.key !== key) { r.over.dataset.key = key; r.over.replaceChildren(...[count.big && E('strong', {}, count.big), E('span', {}, count.text)].filter(Boolean)); }
    } else if (r.over.dataset.key !== why) { r.over.dataset.key = why; r.over.textContent = why; }
    r.stage.classList.toggle('stale', !status.live && !r.img.hidden);
    const can = pickable();
    r.stage.classList.toggle('pick', can);
    r.hint.hidden = !can;
    r.moves.style.width = Math.min(100, Math.round(status.movement * 100)) + '%';
  }

  function drawSettings() {
    const s = status.settings, kind = status.using.kind;
    for (const [key, node] of r.keys) pressed(node, key === s.key);
    r.colorBox.hidden = s.key !== 'color';
    r.backBox.hidden = s.key !== 'background';
    r.keyBox.hidden = s.key === 'none';
    r.keying.spill.row.hidden = s.key !== 'color';
    for (const [name, one] of Object.entries(r.keying)) one.set(s[name]);
    r.swatch.style.background = L.colorCss(s.color);
    r.learn.disabled = !!status.learning;
    r.forget.disabled = !status.plate && !status.learning;
    text(r.plate, status.learning ? 'Learning…' : status.plate ? 'The background is learnt. Learn it again if the camera or the lights move.'
      : 'Nothing learnt yet: until then the whole picture is shown.');
    r.plate.classList.toggle('warn', !status.learning && !status.plate);
    const real = kind === 'usb' || kind === 'hdmi', no = refused.has(status.using.id);
    r.light.disabled = !s.held && (!real || no);
    r.lightRow.classList.toggle('off', r.light.disabled);
    if (!r.light.matches(':active')) r.light.checked = s.held;
    text(r.lightNote, !real ? 'Only a real camera can hold its light.'
      : no ? 'This camera does not let the desk hold its light. Look for it in the menu of the camera.'
        : 'A camera that brightens and darkens by itself spoils the learnt background.');
    r.mirror.checked = s.mirror;
    r.turn.set(s.turn); r.shape.set(s.shape);
    for (const c of r.crop) c.s.set(s.crop[c.at]);
    for (const [name, one] of Object.entries(r.grade)) one.set(s[name]);
  }

  function drawWall() {
    if (!r || !App.state) return;
    const values = App.state.values, on = L.meOver(values);
    r.wall.hidden = !((status && status.using) || on);
    const blocked = on ? '' : L.overPatch(values).blocked || '';
    text(r.me, on ? 'Take me off' : 'Put me over what is on the wall');
    r.me.disabled = !!blocked;
    r.me.setAttribute('aria-pressed', String(on));
    r.me.classList.toggle('pri', !on); r.me.classList.toggle('on', on);
    const whole = status && status.settings.key === 'none';
    text(r.meNote, blocked || (on ? (whole ? 'The whole picture covers the wall: choose how to cut people out, above.' : 'You are on top of what is on the wall.')
      : (whole ? 'First choose how to cut people out, or the camera covers everything.' : 'You appear on top, and what is on the wall stays behind you.')));
    text(r.dark, values.blackout ? 'Blackout is on: the wall is black. Press the button at the top to go live.'
      : values.freeze ? 'Freeze is on: the wall holds one picture. Press Frozen at the top to let it move.' : '');
    const decks = L.shown(values), seen = (values.deckA === 'neon' && decks !== 'B') || (values.deckB === 'neon' && decks !== 'A');
    for (const node of r.looks.children) pressed(node, seen && node.dataset.shader === App.state.shader);
    r.size.set(L.zoomToSlider(values.cam_zoom)); r.across.set(values.cam_x); r.up.set(values.cam_y);
  }

  function draw() {
    if (!r) return;
    drawDevices();
    if (!status) return;
    r.work.hidden = !status.using;
    if (status.using) { drawSettings(); drawStage(); }
    drawWall();
  }

  App.panel({ id: 'camera', title: 'Camera', order: 36, init, render: () => {
    poll(); draw(); pictures();
    if (looksWanted && performance.now() - looksAt > 3000) loadLooks();
  } });
})();
