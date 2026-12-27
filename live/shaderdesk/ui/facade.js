// The phone page at /facade: draws the current step and talks to the desk. The decisions are in ui/facade_logic.js,
// the marks and the straightening in ui/facade_detect.js.
(() => {
  'use strict';
  const L = FacadeLogic;
  const $ = id => document.getElementById(id);
  const el = (tag, attrs, ...kids) => {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attrs || {})) {
      if (value == null || value === false) continue;
      if (name === 'class') node.className = value;
      else if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
      else node.setAttribute(name, value === true ? '' : value);
    }
    node.append(...kids.flat(9).filter(kid => kid != null && kid !== false));
    return node;
  };
  const button = (text, onclick, cls = '', attrs = {}) =>
    el('button', {type: 'button', class: 'btn ' + cls, onclick, ...attrs}, text);

  const STORE = 'facade.state', STORE_PHOTO = 'facade.photo';
  let state = L.restore(read(STORE));
  let photo = null;            // the last photo, at most 1280 px, for tapping its corners
  let straight = null;         // that photo seen as the projector sees it: the shapes are drawn on it
  let corners = L.defaultCorners();
  let desk = null;             // the last /api/state
  let kits = null;
  let busy = '';               // what is being worked out; nothing else can be pressed meanwhile
  let chartOn = false;         // what the desk was last told about the marks
  let chartQueue = Promise.resolve();
  let shownStep = null;
  let missed = null;           // a tap where nothing could be traced
  let corner = null;           // corner mode of the last step: 0..3, or null to move everything
  let stepSize = 'fine';
  let facadeName = 'My facade';

  function read(key) { try { return sessionStorage.getItem(key); } catch (_) { return null; } }
  function write(key, value) { try { sessionStorage.setItem(key, value); } catch (_) { /* private mode or full */ } }

  // ---- the desk ----
  function say(text = '', ok = false) {
    const note = $('note');
    note.textContent = text;
    note.hidden = !text;
    note.classList.toggle('ok', ok);
  }
  async function request(path, options, quiet) {
    const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 15000);
    try {
      const response = await fetch(path, {...options, signal: abort.signal});
      const data = await response.json().catch(() => null);
      if (response.ok && data) return data;
      if (!quiet) say((data && data.error) || 'The desk refused that (error ' + response.status + ').');
    } catch (_) {
      if (!quiet) say('No connection to the desk. Check the Wi-Fi and try again.');
    } finally { clearTimeout(timer); }
    return null;
  }
  async function post(path, body) {
    if (!OperatorAccess.guard()) { say('Type the operator token, then press again.'); return null; }
    const data = await request(path, {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)});
    if (data && data.schema) desk = data;
    return data;
  }
  async function refresh() {
    const data = await request('/api/state', {}, true);
    if (data) desk = data;
    return !!data;
  }
  const aspect = () => L.projectorAspect(desk && desk.performance);
  // The marks follow the step, one request at a time.
  function syncChart() {
    chartQueue = chartQueue.then(async () => {
      const want = L.wantsChart(state);
      if (want === chartOn) return;
      if (await post('/api/output', L.chartBody(want))) { chartOn = want; drawWall(); }
    });
  }
  function chartOffNow() {      // the page is closing: the request has to outlive it
    if (!chartOn) return;
    chartOn = false;
    fetch('/api/output', {method: 'POST', keepalive: true, headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(L.chartBody(false))}).catch(() => {});
  }

  function dispatch(event) {
    const before = state;
    state = L.reduce(state, event);
    write(STORE, JSON.stringify(state));
    if (state.step !== before.step) { say(); missed = null; }
    // A nudge changes nothing on screen but Undo; redrawing the pad would end the press that is being held.
    if (event.type === 'nudged' && !before.saved) drawBar();
    else render();
    syncChart();
  }
  // Wait until the screen shows what was just drawn: the analysis blocks the page for a moment.
  const painted = () => new Promise(resolve => requestAnimationFrame(() => setTimeout(resolve, 30)));
  async function working(text, job) {
    if (busy) return;
    busy = text;
    say();
    render();
    await painted();
    try { await job(); } finally { busy = ''; render(); }
  }

  // ---- the photo ----
  async function decode(file) {
    try { return await createImageBitmap(file, {imageOrientation: 'from-image'}); } catch (_) {
      const url = URL.createObjectURL(file), image = new Image();
      try { image.src = url; await image.decode(); return image; } finally { URL.revokeObjectURL(url); }
    }
  }
  const newCanvas = (width, height) => el('canvas', {width, height});
  const pixels = canvas => canvas.getContext('2d', {willReadFrequently: true}).getImageData(0, 0, canvas.width, canvas.height);

  function usePhoto(file) {
    working('Looking for the four marks\u2026', async () => {
      let picture;
      try { picture = await decode(file); } catch (_) { return dispatch({type: 'badPhoto'}); }
      const [width, height] = L.fitSize(picture.width, picture.height);
      photo = newCanvas(width, height);
      photo.getContext('2d', {willReadFrequently: true}).drawImage(picture, 0, 0, width, height);
      if (picture.close) picture.close();
      dispatch({type: 'looking'});
      const found = FacadeDetect.findMarkers(pixels(photo));
      if (!found) { corners = L.defaultCorners(); return dispatch({type: 'noMarks'}); }
      corners = found.corners;
      await scan();
    });
  }
  // Straightens the photo from the four mark centres and looks for the shapes on it.
  async function scan() {
    busy = 'Finding windows and doors\u2026';
    render();
    await painted();
    await refresh();
    const shape = aspect(), [width, height] = L.frameSize(shape);
    const image = FacadeDetect.straighten(pixels(photo), corners, width, height);
    straight = newCanvas(width, height);
    const context = straight.getContext('2d', {willReadFrequently: true});
    context.putImageData(image instanceof ImageData ? image : new ImageData(image.data, image.width, image.height), 0, 0);
    const surfaces = L.toSurfaces(FacadeDetect.findSurfaces(image), points => FacadeDetect.roleOf(points, shape));
    write(STORE_PHOTO, straight.toDataURL('image/jpeg', .8));
    dispatch({type: 'scanned', surfaces});
  }

  // ---- pictures on screen ----
  function screenPicture(source, cls, label) {
    const width = $('view').clientWidth - 28;
    const [w, h] = L.boxSize([source.width, source.height], width, Math.max(220, window.innerHeight * .5));
    const ratio = window.devicePixelRatio || 1;
    const canvas = el('canvas', {class: 'picture ' + cls, width: Math.round(w * ratio), height: Math.round(h * ratio),
      'aria-label': label, role: 'img'});
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    const context = canvas.getContext('2d');
    context.scale(ratio, ratio);
    return {canvas, context, size: [w, h]};
  }
  function outline(context, points, [w, h]) {
    context.beginPath();
    for (const [x, y] of points) context.lineTo(x * w, y * h);
    context.closePath();
  }
  const spot = (event, canvas) => {
    const box = canvas.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  };

  function cornerPicture() {
    const {canvas, context, size} = screenPicture(photo, 'dots', 'Your photo with four dots to place on the marks');
    const [w, h] = size;
    const loupe = $('loupe'), zoom = loupe.getContext('2d');
    let held = -1, from = null, start = null;
    function draw() {
      context.drawImage(photo, 0, 0, w, h);
      context.strokeStyle = '#2ee6c5';
      context.lineWidth = 2;
      outline(context, corners, size);
      context.stroke();
      corners.forEach(([x, y], i) => {
        context.beginPath();
        context.arc(x * w, y * h, 13, 0, Math.PI * 2);
        context.fillStyle = '#07090dcc';
        context.fill();
        context.stroke();
        context.fillStyle = '#fff';
        context.font = 'bold 14px system-ui, sans-serif';
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        context.fillText(String(i + 1), x * w, y * h);
      });
    }
    function magnify(event) {
      const [left, top] = L.loupeSpot([event.clientX, event.clientY], 120, window.innerWidth);
      loupe.style.left = left + 'px';
      loupe.style.top = top + 'px';
      const [x, y] = corners[held], side = 40 * photo.width / w;        // three times what is on screen
      zoom.fillStyle = '#000';
      zoom.fillRect(0, 0, 240, 240);
      zoom.drawImage(photo, x * photo.width - side / 2, y * photo.height - side / 2, side, side, 0, 0, 240, 240);
      zoom.strokeStyle = '#2ee6c5';
      zoom.lineWidth = 3;
      zoom.beginPath();
      zoom.moveTo(120, 80); zoom.lineTo(120, 160);
      zoom.moveTo(80, 120); zoom.lineTo(160, 120);
      zoom.stroke();
      loupe.hidden = false;
    }
    canvas.addEventListener('pointerdown', event => {
      held = L.nearestDot(corners.map(([x, y]) => [x * w, y * h]), spot(event, canvas));
      if (held < 0) return;
      event.preventDefault();
      canvas.setPointerCapture(event.pointerId);
      from = spot(event, canvas);
      start = corners[held];
      magnify(event);
    });
    canvas.addEventListener('pointermove', event => {
      if (held < 0) return;
      corners = corners.map((c, i) => (i === held ? L.dragDot(start, from, spot(event, canvas), size) : c));
      draw();
      magnify(event);
    });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      canvas.addEventListener(type, () => { held = -1; loupe.hidden = true; });
    }
    draw();
    return canvas;
  }

  function shapePicture() {
    const {canvas, context, size} = screenPicture(straight || newCanvas(...L.frameSize(aspect())), 'shapes',
      'The straightened photo with the shapes found. ' + L.summary(state.surfaces));
    const [w, h] = size;
    if (straight) context.drawImage(straight, 0, 0, w, h);
    for (const surface of state.surfaces) {
      const {color, label} = L.role(surface.role), on = surface.id === state.selected;
      outline(context, surface.points, size);
      context.fillStyle = color + (on ? '66' : '2b');
      context.fill();
      context.lineWidth = on ? 6 : 4;
      context.strokeStyle = on ? '#fff' : '#000c';
      context.stroke();
      context.lineWidth = on ? 3 : 2;
      context.strokeStyle = color;
      context.stroke();
      const xs = surface.points.map(p => p[0] * w), ys = surface.points.map(p => p[1] * h);
      context.font = 'bold 11px system-ui, sans-serif';
      if (Math.max(...xs) - Math.min(...xs) > context.measureText(label).width + 8 && Math.max(...ys) - Math.min(...ys) > 16) {
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        const x = (Math.min(...xs) + Math.max(...xs)) / 2, y = (Math.min(...ys) + Math.max(...ys)) / 2;
        context.lineWidth = 3;
        context.strokeStyle = '#000';
        context.strokeText(label, x, y);
        context.fillStyle = '#fff';
        context.fillText(label, x, y);
      }
    }
    canvas.addEventListener('click', event => {
      const [x, y] = spot(event, canvas);
      tapShapes([x / w, y / h], size);
    });
    return canvas;
  }
  function tapShapes(point, size) {
    say();
    missed = null;
    const hit = L.hitSurface(state.surfaces, point, size);
    if (hit || state.selected) return dispatch({type: 'select', id: hit === state.selected ? null : hit});
    if (state.surfaces.length >= L.MAX_SURFACES) {
      return say('That is the most shapes that fit (' + L.MAX_SURFACES + '). Delete one first.');
    }
    if (!straight) return;
    const image = pixels(straight);
    const points = L.traceShape(tolerance =>
      PhotoMap.traceRegion(image, point[0] * image.width, point[1] * image.height, tolerance));
    if (points) return addShape(points);
    missed = point;
    render();
  }
  const addShape = points => {
    missed = null;
    dispatch({type: 'add', surface: {id: L.nextId(state.surfaces), role: FacadeDetect.roleOf(points, aspect()), points}});
  };

  // ---- the looks ----
  let askingKits = false;
  async function loadKits() {
    if (askingKits) return;
    askingKits = true;
    const reply = await post('/api/facade', {action: 'kits'});
    askingKits = false;
    if (reply) { kits = reply.kits; render(); }
  }
  const kitName = id => (kits && kits.find(k => k.id === id) || {name: 'The look'}).name;
  function applyKit(id) {
    if (id === state.applied && !state.stale) return say(kitName(id) + ' is already on the wall.', true);
    working('Fitting the look to your wall\u2026', async () => {
      await sender.idle();
      await refresh();
      const replaced = state.applied ? 0 : zonesOnDesk();
      if (!await post('/api/facade', L.applyBody(id, state.surfaces))) return;
      // Repeat the line-up made so far, so another look lands in the same place.
      let repeated = 0;
      const gesture = newGesture();
      if (state.surfaces.length) {
        for (const nudge of state.tuned) {
          if (!await post('/api/facade', L.adjustBody(nudge, gesture))) break;
          repeated++;
        }
      }
      await refresh();
      dispatch({type: 'applied', kit: id, steps: repeated ? 2 : 1});
      if (replaced) say('It replaced ' + counted(replaced) + '. Undo brings them back.', true);
    });
  }
  // What the first look would take the place of: zones drawn on the desk or left by another day.
  const zonesOnDesk = () => ((desk && desk.show.outputs[0] && desk.show.outputs[0].zones) || []).length;
  const counted = n => (n === 1 ? 'the 1 zone' : 'the ' + n + ' zones');

  // ---- line it up ----
  let gestures = 0, hold = null;
  const newGesture = () => 'facade-' + Date.now().toString(36) + '-' + (++gestures);
  const sender = L.createSender({
    now: () => performance.now(),
    wait: ms => new Promise(resolve => setTimeout(resolve, ms)),
    async send(nudge, gesture) {
      if (!await post('/api/facade', L.adjustBody(nudge, gesture))) { stopHold(); return false; }
      say();
      dispatch({type: 'nudged', nudge, gesture});
      return true;
    },
  });
  function stopHold() {
    if (!hold) return;
    clearTimeout(hold.timer);
    hold = null;
  }
  function press(name) {
    stopHold();
    const nudge = L.nudge(name, stepSize, corner);
    if (!nudge) return;
    const gesture = newGesture();
    sender.push(nudge, gesture);
    const again = () => { sender.push(nudge, gesture); hold.timer = setTimeout(again, 110); };
    hold = {timer: setTimeout(again, 400)};
  }
  function padButton(name, symbol, label, attrs = {}) {
    return el('button', {type: 'button', class: 'btn', 'aria-label': label, ...attrs,
      onpointerdown: event => {
        if (event.button) return;
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        press(name);
      },
      onpointerup: stopHold, onpointercancel: stopHold, onlostpointercapture: stopHold,
      oncontextmenu: event => event.preventDefault(),
      onclick: event => { if (!event.detail) { press(name); stopHold(); } },      // keyboard and screen readers
    }, symbol, el('small', {'aria-hidden': 'true'}, label));
  }
  function pad() {
    const whole = corner === null;
    const blank = () => el('span');
    const size = button(stepSize === 'fine' ? 'Small steps' : 'Big steps', () => {
      stepSize = stepSize === 'fine' ? 'big' : 'fine';
      render();
    }, 'size' + (stepSize === 'big' ? ' on' : ''), {'aria-pressed': String(stepSize === 'big')});
    return el('div', {class: 'pad'},
      whole ? padButton('left-turn', '\u21ba', 'Turn left') : blank(), padButton('up', '\u25b2', 'Up'),
      whole ? padButton('right-turn', '\u21bb', 'Turn right') : blank(),
      padButton('left', '\u25c0', 'Left'), size, padButton('right', '\u25b6', 'Right'),
      whole ? padButton('smaller', '\u2212', 'Smaller') : blank(), padButton('down', '\u25bc', 'Down'),
      whole ? padButton('bigger', '+', 'Bigger') : blank());
  }

  async function undo() {
    working('Taking it back\u2026', async () => {
      stopHold();
      await sender.idle();
      await refresh();
      const entry = state.undo[state.undo.length - 1];
      if (!entry) return;
      if (desk && !desk.history.undo) { dispatch({type: 'historyEmpty'}); return say('There is nothing left to undo.'); }
      for (let i = 0; i < entry.steps; i++) if (!await post('/api/history', {action: 'undo'})) return;
      dispatch({type: 'undone'});
      say('Undone. Check the wall.', true);
    });
  }
  async function save() {
    const name = facadeName.trim();
    if (!name) return say('Give this facade a name first.');
    working('Saving\u2026', async () => {
      await sender.idle();
      const reply = await post('/api/facade', L.saveBody(name));
      if (reply) dispatch({type: 'saved', name: reply.saved || name});
    });
  }

  // ---- what each step shows ----
  const chartSketch = () => {
    const holder = el('div');
    const mark = (x, y) => `<rect x="${x - 13}" y="${y - 13}" width="26" height="26" fill="#000"/>` +
      `<rect x="${x - 9}" y="${y - 9}" width="18" height="18" fill="#fff"/><rect x="${x - 5}" y="${y - 5}" width="10" height="10" fill="#000"/>`;
    holder.innerHTML = '<svg class="sketch" viewBox="0 0 300 170" role="img" aria-label="A white picture with a square mark near each corner">' +
      '<rect width="300" height="170" fill="#fff"/>' + mark(30, 22) + mark(270, 22) + mark(270, 148) + mark(30, 148) + '</svg>';
    return holder.firstChild;
  };
  const warning = (title, ...body) => el('div', {class: 'warn'}, el('h2', {}, title), ...body);
  function deskWarnings() {
    const list = [];
    if (desk && desk.values && desk.values.blackout) {
      list.push(warning('The projection is blacked out', el('p', {}, 'Nothing shows on the wall until it is turned on.'),
        button('Turn it on', async () => { if (await post('/api/update', {blackout: false})) { await refresh(); render(); } }, 'wide')));
    }
    if (desk && desk.display === 'none') {
      list.push(warning('No projector', el('p', {}, desk.displayReason || 'The desk is running without a projector screen.')));
    }
    return list;
  }
  const main = (text, onclick, attrs = {}) => button(text, onclick, 'pri', attrs);
  const pick = id => () => $(id).click();

  const screens = {
    light: () => ({
      title: 'Light the wall',
      wall: 'The wall has not changed yet. The next button lights it white with four square marks.',
      content: [
        state.trouble === 'failed' && warning('Something went wrong', el('p', {}, 'The marks are off. Light the wall and try again.')),
        deskWarnings(),
        el('p', {}, 'Point the projector at the front of the building, so its picture covers everything you want to light.'),
        chartSketch(),
        el('p', {class: 'hint'}, 'Then stand where you can see the whole picture: you will take one photo of it.'),
        state.scanned && button('Skip: keep the shapes I have', () => dispatch({type: 'keep'}), 'wide'),
      ],
      main: main('Light the wall', () => working('Lighting the wall\u2026', async () => {
        if (!await post('/api/output', L.chartBody(true))) return;
        chartOn = true;
        dispatch({type: 'lit'});
      })),
    }),
    photo: () => {
      const failed = state.trouble === 'nomarks';
      return {
        title: 'Take a photo',
        wall: () => (chartOn ? 'The wall now shows four square marks.'
          : 'The marks are not on the wall yet. If they do not appear, go back and light it again.'),
        content: [
          deskWarnings(),
          failed && warning('The four marks were not found', el('ul', {},
            el('li', {}, 'Step back until all four marks fit in the photo.'),
            el('li', {}, 'Keep street lamps and headlights out of the picture.'),
            el('li', {}, 'Hold the phone level and still.'),
            el('li', {}, 'Or tap the four marks yourself, on the photo you took.'))),
          state.trouble === 'badphoto' && warning('That picture could not be opened', el('p', {}, 'Take a new one with the camera.')),
          failed && photo && button('Tap the corners by hand', () => dispatch({type: 'byHand'}), 'wide'),
          !failed && [chartSketch(), el('ul', {},
            el('li', {}, 'All four marks must be in the photo.'),
            el('li', {}, 'Hold the phone level. Standing a little to one side is fine.'),
            el('li', {}, 'Avoid street lamps and headlights.'))],
          button('Use a photo from the gallery', pick('gallery'), 'wide'),
          state.scanned && button('Keep the shapes I have', () => dispatch({type: 'keep'}), 'wide'),
        ],
        main: main(failed ? 'Take another photo' : 'Take the photo', pick('camera')),
      };
    },
    corners: () => ({
      title: 'Tap the four marks',
      wall: 'The wall still shows the marks. Now look at your photo.',
      content: [
        el('p', {}, 'Drag each dot onto the middle of its mark: 1 top left, 2 top right, 3 bottom right, 4 bottom left.'),
        photo ? cornerPicture() : el('p', {class: 'hint'}, 'Take a photo first.'),
        button('Take another photo', pick('camera'), 'wide'),
      ],
      main: main('Use these corners', () => {
        const problem = L.cornersProblem(corners);
        if (problem) return say(problem);
        working('Straightening the photo\u2026', scan);
      }, {disabled: !photo}),
    }),
    surfaces: () => {
      const chosen = state.surfaces.find(s => s.id === state.selected);
      return {
        title: 'Check the shapes',
        wall: !state.applied ? 'The marks are off. The wall will not change until you choose a look.'
          : 'The marks are off. The wall shows ' + kitName(state.applied) + (state.stale ? ', fitted to the old shapes.' : '.'),
        content: [
          el('p', {}, el('b', {}, state.surfaces.length ? 'Found: ' + L.summary(state.surfaces) + '.' : 'No shapes yet.')),
          shapePicture(),
          chosen ? el('div', {class: 'sheet'},
            el('h2', {}, 'Selected: ' + L.role(chosen.role).label.toLowerCase() + '. It is a\u2026'),
            el('div', {class: 'roles'}, L.ROLES.map(role => {
              const chip = button([el('span', {class: 'swatch'}), role.short || role.label],
                () => dispatch({type: 'role', id: chosen.id, role: role.id}),
                chosen.role === role.id ? 'on' : '', {'aria-pressed': String(chosen.role === role.id)});
              chip.firstChild.style.background = role.color;
              return chip;
            }), button('Delete', () => dispatch({type: 'remove', id: chosen.id}), 'danger')))
            : el('p', {class: 'hint'}, state.surfaces.length
              ? 'Tap a shape to change or delete it. Tap a window or door that is missing to add it.'
              : 'Tap a window or a door to add it, or go on: the whole wall is still lit.'),
          missed && el('div', {class: 'warn'}, el('p', {}, 'No clear edge where you tapped.'),
            button('Put a box there', () => addShape(L.boxAt(missed, aspect())), 'wide')),
          state.past.length > 0 && button('\u21b6 Undo the last shape change', () => dispatch({type: 'undoShape'}), 'wide'),
          button('Take a new photo', () => dispatch({type: 'goto', step: 'photo'}), 'wide'),
        ],
        main: chosen ? main('Done', () => dispatch({type: 'select', id: null}))
          : main('Choose a look', () => dispatch({type: 'chooseLook'})),
      };
    },
    looks: () => {
      const on = state.applied && kitName(state.applied);
      return {
        title: 'Choose a look',
        wall: !on ? 'The wall has not changed yet. Tap a look to put it on.'
          : state.stale ? on + ' is on the wall, fitted to the shapes you had before.'
            : on + ' is on the wall. It changes by itself every 20 seconds.',
        content: [
          !state.applied && zonesOnDesk() > 0 && warning('A look replaces ' + counted(zonesOnDesk()) + ' on the wall',
            el('p', {}, 'They are on the desk now, drawn there or set up before. Undo brings them back.')),
          el('div', {class: 'kits'}, (kits || []).map(kit => {
            const paint = el('span', {class: 'paint'});
            paint.style.background = L.cardPaint(kit.colors);
            return el('button', {type: 'button', class: 'kit' + (kit.id === state.applied && !state.stale ? ' on' : ''),
              'aria-pressed': String(kit.id === state.applied), onclick: () => applyKit(kit.id)},
            paint, el('span', {class: 'words'}, el('b', {}, kit.name), el('small', {}, kit.description)));
          })),
          !kits && button('Load the looks again', loadKits, 'wide'),
          !state.applied && desk && desk.show.scenes && desk.show.scenes.length > 0 && el('p', {class: 'hint'},
            'A look replaces the scenes of the show that is open on the desk. Undo brings them back.'),
        ],
        undo: true,
        main: state.applied && state.stale ? main('Fit it to the new shapes', () => applyKit(state.applied))
          : main(state.applied ? 'Line it up' : 'Tap a look above', () => dispatch({type: 'adjust'}), {disabled: !state.applied}),
      };
    },
    adjust: () => {
      const on = kitName(state.applied);
      if (state.saved) {
        return {
          title: 'Saved',
          wall: on + ' stays on the wall, also if you close this page.',
          content: [
            el('p', {}, el('b', {}, 'This facade is saved as \u201c' + state.saved + '\u201d.')),
            el('p', {class: 'hint'}, 'Another day: open the desk, Create event, step \u201cChoose where to project\u201d, and press Apply next to its name.'),
            button('Try another look', () => dispatch({type: 'back'}), 'wide'),
            button('Move it again', () => dispatch({type: 'keepAdjusting'}), 'wide'),
          ],
          undo: true,
          main: el('a', {class: 'btn pri', href: '/'}, 'Open the desk'),
        };
      }
      const name = el('input', {type: 'text', id: 'name', maxlength: '64', value: facadeName, autocomplete: 'off',
        enterkeyhint: 'done', oninput: event => { facadeName = event.target.value; },
        onkeydown: event => { if (event.key === 'Enter') save(); }});
      return {
        title: 'Line it up',
        wall: on + ' is on the wall. Look at the building and press until it fits.',
        content: [
          !state.surfaces.length ? el('p', {}, 'There are no shapes to move: the whole wall is lit.') : [
            el('div', {class: 'seg', role: 'group', 'aria-label': 'What to move'},
              button('Everything', () => { corner = null; render(); }, corner === null ? 'on' : '', {'aria-pressed': String(corner === null)}),
              button('One corner', () => { corner = 0; render(); }, corner !== null ? 'on' : '', {'aria-pressed': String(corner !== null)})),
            corner !== null && el('div', {class: 'corners', role: 'group', 'aria-label': 'Which corner'},
              [[0, '\u2196 Top left'], [1, 'Top right \u2197'], [3, '\u2199 Bottom left'], [2, 'Bottom right \u2198']].map(([i, text]) =>
                button(text, () => { corner = i; render(); }, corner === i ? 'on' : '', {'aria-pressed': String(corner === i)}))),
            pad(),
            el('p', {class: 'hint'}, 'Keep a button pressed to move further.'),
          ],
          el('label', {class: 'field', for: 'name'}, 'Name of this facade'), name,
        ],
        undo: true,
        main: main('Save this facade', save),
      };
    },
  };

  const STEP_NAMES = ['Light the wall', 'Take a photo', 'Check the shapes', 'Choose a look', 'Line it up'];
  let screen = null;
  function drawWall() {
    if (!screen) return;
    const text = typeof screen.wall === 'function' ? screen.wall() : screen.wall;
    if ($('wall').textContent !== text) $('wall').textContent = text;
  }
  function drawBar() {
    if (!screen) return;
    if (busy) { $('bar').replaceChildren(main('Please wait\u2026', null, {disabled: true})); return; }
    const canUndo = screen.undo && state.undo.length > 0;
    const current = $('bar').querySelector('.undo');
    if (screen.drawn && !!current === canUndo) return;
    screen.drawn = true;
    $('bar').replaceChildren(...[canUndo && button('\u21b6 Undo', undo, 'undo'), screen.main].filter(Boolean));
  }
  function render() {
    stopHold();
    $('loupe').hidden = true;
    const step = state.step, number = L.stepNumber(step);
    screen = screens[step]();
    $('back').hidden = step === 'light';
    $('desk').hidden = step !== 'light';
    $('back').disabled = !!busy;
    $('count').textContent = 'Step ' + number + ' of ' + L.STEPS.length;
    $('dots').replaceChildren(...L.STEPS.map((id, i) => el('button', {type: 'button',
      class: i + 1 === number ? 'here' : i + 1 < number ? 'done' : null, onclick: () => dispatch({type: 'goto', step: id}),
      'aria-label': 'Step ' + (i + 1) + ': ' + STEP_NAMES[i], 'aria-current': i + 1 === number ? 'step' : null,
      disabled: !!busy || !L.canGo(state, id)})));
    $('title').textContent = screen.title;
    drawWall();
    $('content').replaceChildren(...(busy
      ? [el('div', {class: 'busy', role: 'status'}, el('div', {class: 'spinner'}), el('p', {}, busy))]
      : [screen.content].flat(9).filter(Boolean)));
    drawBar();
    if (step === 'looks' && !kits && !busy) loadKits();
    if (shownStep !== step) {
      if (shownStep) { window.scrollTo(0, 0); $('title').focus({preventScroll: true}); }
      shownStep = step;
    }
  }

  // ---- start ----
  async function start() {
    await OperatorAccess.init();
    while (!await refresh()) {
      say('No connection to the desk. Trying again\u2026');
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
    say();
    const saved = read(STORE_PHOTO);
    if (saved && state.scanned) {
      try {
        const image = new Image();
        image.src = saved;
        await image.decode();
        straight = newCanvas(image.width, image.height);
        straight.getContext('2d', {willReadFrequently: true}).drawImage(image, 0, 0);
      } catch (_) { /* the shapes are still there, only their photo is gone */ }
    }
    chartOn = !!(desk.zoneCalibration && desk.zoneCalibration.zone === 'markers');   // left behind by a lost page
    render();
    syncChart();
    if (!kits && state.applied) loadKits();
  }

  $('back').onclick = () => dispatch({type: 'back'});
  for (const id of ['camera', 'gallery']) {
    $(id).onchange = event => {
      const file = event.target.files[0];
      event.target.value = '';
      if (!file) return;
      if (!L.wantsChart(state)) dispatch({type: 'goto', step: 'photo'});
      usePhoto(file);
    };
  }
  // The phone's own back button goes back one step, and leaves the page only from the first one.
  let guarded = false;
  addEventListener('click', () => { if (!guarded) { guarded = true; history.pushState({facade: true}, ''); } }, true);
  addEventListener('popstate', () => {
    if (!guarded) return;
    if (state.step === 'light') { guarded = false; history.back(); return; }
    history.pushState({facade: true}, '');
    if (!busy) dispatch({type: 'back'});
  });
  addEventListener('pagehide', () => { stopHold(); chartOffNow(); });
  addEventListener('pageshow', event => { if (event.persisted) syncChart(); });
  addEventListener('blur', stopHold);
  document.addEventListener('visibilitychange', async () => {
    stopHold();
    if (!document.hidden && screen && await refresh() && !busy && (state.step === 'light' || state.step === 'photo')) render();
  });
  let width = innerWidth;
  addEventListener('resize', () => { if (innerWidth !== width) { width = innerWidth; if (screen) render(); } });
  // Anything unexpected while the marks are up: take them down and start the step again.
  const broke = event => {
    console.error(event.error || event.reason || event.message);
    busy = '';
    if (L.wantsChart(state)) dispatch({type: 'failed'});
    else say('Something went wrong. Try that again.');
  };
  addEventListener('error', broke);
  addEventListener('unhandledrejection', broke);
  start();
})();
