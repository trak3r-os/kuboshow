/* overlay_desk.js — text and logo over the picture: the buttons of Desk and Play, the card with the live picture
   where they are written and placed, and the letter count under the old title field. Rules in overlay_logic.js. */
(() => {
  'use strict';
  const E = App.el, L = OverlayLogic;

  App.addCSS(`
.ov-quick{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.ov-quick .btn{min-height:var(--touch,44px)}
.ov-quick .ov-on{border-color:var(--accent);color:var(--accent);background:var(--on-bg)}
@media(max-width:999px){.p-play .pl-onscreen{order:1}}
.ov-card{position:fixed;z-index:55;right:0;bottom:0;width:min(460px,100%);display:flex;flex-direction:column;background:var(--bg);
  border-left:1px solid var(--line);box-shadow:-12px 0 34px var(--shade)}
.ov-card[hidden]{display:none}
.ov-head{display:flex;gap:6px;align-items:center;padding:8px 10px}
.ov-head .btn{min-height:44px}
.ov-head .ov-tab{flex:1}
.ov-head .ov-tab[aria-selected=true]{background:var(--accent);border-color:var(--accent-d);color:var(--accent-ink);font-weight:700}
.ov-head .ov-close{min-width:44px}
.ov-top{flex:none;padding:0 10px 8px;border-bottom:1px solid var(--line)}
.ov-stage{position:relative;margin-inline:auto;width:100%;max-width:calc(36dvh * var(--ov-ratio,1.7778));aspect-ratio:var(--ov-ratio,1.7778);
  background:#000;border:1px solid var(--line);border-radius:var(--r-sm);overflow:hidden;touch-action:none;cursor:move;user-select:none;-webkit-user-select:none}
.ov-stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;pointer-events:none}
.ov-wait{position:absolute;inset:45% 0 auto;text-align:center;color:#9aa;font-size:var(--t12)}
.ov-box{position:absolute;box-sizing:border-box;border:2px solid var(--accent);border-radius:4px;pointer-events:none;overflow:hidden;
  display:flex;align-items:center;justify-content:center;text-align:center;white-space:pre-line;color:#fff;font-weight:700;line-height:1.2;
  font-size:var(--t12);text-shadow:0 0 3px #000,0 1px 2px #000}
.ov-box[hidden]{display:none}
.ov-box.off{border-style:dashed;background:#0007}
.ov-box img{position:static;width:100%;height:100%;object-fit:contain;opacity:.75}
.ov-place{margin:6px 0 0;color:var(--dim);font-size:var(--t12);text-align:center}
.ov-body{flex:1;overflow:auto;padding:10px;display:grid;gap:12px;align-content:start;overscroll-behavior:contain}
.ov-body>[hidden],.ov-body .ov-row[hidden],.ov-body .ov-notice[hidden]{display:none}
.ov-pane{display:grid;gap:12px}
.ov-pane[hidden]{display:none}
.ov-card textarea{width:100%;box-sizing:border-box;min-height:78px;resize:vertical;font:inherit;font-size:16px;padding:8px 10px;
  background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:var(--r-sm)}
.ov-count{justify-self:end;margin:-10px 0 0;color:var(--dim);font-size:var(--t11)}
.ov-show{min-height:56px;font-size:var(--t16);font-weight:700}
.ov-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.ov-grid .btn{min-height:44px;padding-inline:4px}
.ov-grid .btn[aria-pressed=true],.ov-pictures .btn[aria-pressed=true]{border-color:var(--accent);background:var(--on-bg);box-shadow:0 0 0 1px var(--accent)}
.ov-colours{display:flex;flex-wrap:wrap;gap:8px}
.ov-colour{width:44px;height:44px;border-radius:50%;border:2px solid var(--line);cursor:pointer;padding:0;background:var(--c)}
.ov-colour[aria-pressed=true]{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent)}
.ov-colours input{width:44px;height:44px;padding:2px;border:2px dashed var(--line);border-radius:var(--r-sm);background:none;cursor:pointer}
.ov-row{display:grid;grid-template-columns:56px minmax(0,1fr);gap:10px;align-items:center;color:var(--dim)}
.ov-row input[type=range]{width:100%;height:44px;margin:0}
.ov-pictures{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.ov-pictures .btn{aspect-ratio:1;padding:3px;background:#0b0f15}
.ov-pictures img{width:100%;height:100%;object-fit:contain}
.ov-hint{margin:0;color:var(--dim);font-size:var(--t12)}
.ov-notice{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;margin:0;color:var(--dim);font-size:var(--t13)}
.ov-title-note{grid-column:1/-1;margin:0;padding-bottom:6px;color:var(--dim);font-size:var(--t12);line-height:1.6}
.ov-title-note b{font-family:var(--mono);font-weight:500;margin-right:8px}
.ov-title-note .btn{margin-left:8px;min-height:44px;min-width:56px}
.ov-title-note.over{color:var(--warn)}
@media(max-width:760px){.ov-card{width:100%;border-left:0}}
`);

  /* ---- sending: one request at a time, and what was typed or dragged meanwhile goes in the next one ---- */
  let pending = null, sending = null;
  function send(slot, patch) {
    if (!OperatorAccess.guard()) return Promise.resolve();
    pending = pending || {};
    pending[slot] = patch === null ? null : Object.assign({}, pending[slot], patch);
    if (!sending) sending = (async () => {
      while (pending) { const command = pending; pending = null; await App.post('/api/overlay', command); }
      sending = null;
    })();
    return sending;
  }
  const value = slot => L.slotOf(App.state, slot);

  /* Replace or remove, with the way back in the notice. */
  function replace(slot, patch, message) {
    if (!OperatorAccess.guard()) return;
    const before = value(slot);
    send(slot, patch).then(() => App.toast(message, 'ok', { ms: 8000,
      action: { label: 'Undo', run: () => send(slot, before ? { ...before } : null) } }));
  }

  /* ---- the buttons of Desk and Play ---- */
  const rows = [];
  App.overlayButtons = (cls = '') => {
    const open = (slot, label, title) => E('button', { type: 'button', class: 'btn', title, onclick: () => card.open(slot) }, label);
    const quick = slot => E('button', { type: 'button', class: 'btn', hidden: true, onclick: () => {
      const now = L.quick(App.state, slot);
      if (now) send(slot, { shown: !now.shown });
    } });
    const row = { text: quick('text'), logo: quick('logo') };
    rows.push(row);
    return E('div', { class: 'ov-quick ' + cls, role: 'group', 'aria-label': 'Text and logo on the wall' },
      open('text', 'Text', 'Write a text on the wall, over whatever is playing'), row.text,
      open('logo', 'Logo', 'Add a picture or logo over the video'), row.logo);
  };
  function drawRows(state) {
    for (const row of rows) for (const slot of ['text', 'logo']) {
      const now = L.quick(state, slot), button = row[slot];
      button.hidden = !now;
      if (!now) continue;
      if (button.textContent !== now.label) button.textContent = now.label;
      button.classList.toggle('ov-on', now.shown);
    }
  }

  /* ---- the card ---- */
  const card = (() => {
    let ref = null, tab = 'text', turnedMonitorOn = false, version = 0, drag = null, dropped = null, picturesKey = '';
    let typing = null;

    const button = (cls, attrs, ...kids) => E('button', { type: 'button', class: 'btn ' + cls, ...attrs }, ...kids);
    const set = (node, name, v) => { if (node.getAttribute(name) !== v) node.setAttribute(name, v); };
    const say = (node, v) => { if (node.textContent !== v) node.textContent = v; };

    function range(label, slot, key, min, max, step) {
      const input = E('input', { type: 'range', min, max, step, 'aria-label': label });
      input.addEventListener('input', () => send(slot, { [key]: input.valueAsNumber }));
      return { input, row: E('label', { class: 'ov-row' }, E('span', {}, label), input) };
    }

    function flushTyping() {
      if (!typing) return;
      clearTimeout(typing); typing = null;
      send('text', { text: ref.words.value });
    }

    function showHide(slot) {
      const now = value(slot);
      if (slot === 'text') {
        clearTimeout(typing); typing = null;
        if (!ref.words.value.trim()) { ref.words.focus(); App.toast('Write something first', 'warn'); return; }
        send('text', { text: ref.words.value, shown: !(now && now.shown) });
      } else if (!now || !now.image) App.toast('Choose a picture first', 'warn');
      else send('logo', { shown: !now.shown });
    }

    function textPane() {
      ref.words = E('textarea', { maxLength: L.MAX_TEXT, rows: 3, placeholder: 'What should the wall say?', 'aria-label': 'Text on the wall' });
      ref.words.addEventListener('input', () => {
        say(ref.count, Array.from(ref.words.value).length + '/' + L.MAX_TEXT);
        clearTimeout(typing);
        typing = setTimeout(flushTyping, 250);
      });
      ref.words.addEventListener('blur', flushTyping);
      ref.count = E('p', { class: 'ov-count', 'aria-hidden': 'true' });
      ref.showText = button('pri ov-show', { onclick: () => showHide('text') });
      ref.looks = L.LOOKS.map(([id, label]) => button('', { 'data-look': id, onclick: () => send('text', { look: id }) }, label));
      ref.colours = L.COLOURS.map(([name, colour]) => {
        const node = E('button', { type: 'button', class: 'ov-colour', 'data-colour': colour, 'aria-label': name, title: name,
          onclick: () => send('text', { color: colour }) });
        node.style.setProperty('--c', colour);
        return node;
      });
      ref.custom = E('input', { type: 'color', 'aria-label': 'Another colour', title: 'Another colour', oninput: () => send('text', { color: ref.custom.value }) });
      ref.size = range('Size', 'text', 'size', 0.03, 0.25, 0.005);
      ref.scroll = button('', { onclick: () => send('text', { scroll: !(value('text') || {}).scroll }) });
      ref.speed = range('Speed', 'text', 'speed', 0.03, 0.6, 0.01);
      ref.removeText = button('sm bad', { onclick: () => {
        clearTimeout(typing); typing = null;
        ref.words.value = '';
        replace('text', null, 'Text removed');
      } }, 'Remove text');
      ref.corner = E('span', {});
      ref.cornerRow = E('p', { class: 'ov-notice', hidden: true }, ref.corner, button('sm', { onclick: () => {
        const before = App.state.values.text;
        App.set({ text: '' });
        App.toast('Corner title removed', 'ok', { ms: 8000, action: { label: 'Undo', run: () => App.set({ text: before }) } });
      } }, 'Hide it'));
      return E('div', { class: 'ov-pane', role: 'tabpanel', 'aria-label': 'Text' }, ref.words, ref.count, ref.showText,
        E('div', { class: 'ov-grid', role: 'group', 'aria-label': 'Look' }, ref.looks),
        E('div', { class: 'ov-colours', role: 'group', 'aria-label': 'Colour' }, ref.colours, ref.custom),
        ref.size.row, ref.scroll, ref.speed.row, ref.cornerRow,
        E('p', { class: 'ov-hint' }, 'A scene saved now keeps the text and logo, shown or hidden. Scenes saved before there was one leave it as it is.'),
        ref.removeText);
    }

    function choose(image) {
      const now = value('logo');
      if (now && now.image && now.image !== image) replace('logo', { image, shown: true }, 'Logo changed');
      else send('logo', { image, shown: true });
    }

    /* A vector logo is drawn here, by the browser, and sent as a PNG: the colours stay as they are. */
    async function asPng(file) {
      const xml = new DOMParser().parseFromString(await file.text(), 'image/svg+xml');
      const svg = xml.documentElement;
      if (svg.nodeName !== 'svg' || xml.querySelector('parsererror')) throw new Error('That SVG file could not be read.');
      const box = (svg.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
      const number = name => /^\s*[\d.]+(px)?\s*$/.test(svg.getAttribute(name) || '') ? parseFloat(svg.getAttribute(name)) : 0;
      const width = box[2] || number('width') || 512, height = box[3] || number('height') || 512;
      const scale = 1024 / Math.max(width, height);
      if (box.length !== 4) svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
      svg.setAttribute('width', Math.max(1, Math.round(width * scale)));
      svg.setAttribute('height', Math.max(1, Math.round(height * scale)));
      const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], { type: 'image/svg+xml' }));
      try {
        const image = new Image();
        image.src = url;
        await image.decode().catch(() => { throw new Error('That SVG file could not be drawn.'); });
        const canvas = E('canvas', { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) });
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise(done => canvas.toBlob(done, 'image/png'));
        if (!blob) throw new Error('That SVG file could not be drawn.');
        return new File([blob], file.name.replace(/\.svg$/i, '') + '.png', { type: 'image/png' });
      } finally {
        URL.revokeObjectURL(url);
      }
    }

    async function upload() {
      let file = ref.file.files[0];
      if (!file || !OperatorAccess.guard()) return;
      ref.add.disabled = true;
      try {
        if (/\.svg$/i.test(file.name) || file.type === 'image/svg+xml') file = await asPng(file);
        if (!/\.(png|jpe?g|webp)$/i.test(file.name)) throw new Error('Choose a PNG, SVG, JPEG or WebP picture.');
        say(ref.add, 'Uploading…');
        const made = await App.sendFile('image', '/api/images/' + encodeURIComponent(file.name), file);
        await App.refresh();                    // the list of pictures is part of the state
        App.emit('media');
        choose(made.id);
      } catch (error) {
        App.toast(error.message, 'bad');
      } finally {
        ref.add.disabled = false;
        say(ref.add, 'Upload PNG or SVG');
        ref.file.value = '';
      }
    }

    function logoPane() {
      ref.file = E('input', { type: 'file', accept: 'image/png,image/svg+xml,image/jpeg,image/webp,.svg', hidden: true,
        'aria-label': 'Picture or logo to upload', onchange: upload });
      ref.add = button('ov-show', { onclick: () => { if (OperatorAccess.guard()) ref.file.click(); } }, 'Upload PNG or SVG');
      ref.showLogo = button('pri ov-show', { onclick: () => showHide('logo') });
      ref.pictures = E('div', { class: 'ov-pictures', role: 'group', 'aria-label': 'Your pictures' });
      ref.logoSize = range('Size', 'logo', 'size', 0.05, 0.8, 0.01);
      ref.removeLogo = button('sm bad', { onclick: () => replace('logo', null, 'Logo removed') }, 'Remove logo');
      return E('div', { class: 'ov-pane', role: 'tabpanel', 'aria-label': 'Picture or logo', hidden: true }, ref.showLogo, ref.add, ref.file,
        ref.pictures, ref.logoSize.row,
        E('p', { class: 'ov-hint' }, 'A PNG or SVG with a transparent background looks best.'), ref.removeLogo);
    }

    /* ---- placing it with a finger on the picture ---- */
    function place(event) {
      const bounds = ref.stage.getBoundingClientRect();
      const at = L.placeAt(App.state, (event.clientX - bounds.left) / bounds.width, (event.clientY - bounds.top) / bounds.height);
      const scrolls = tab === 'text' && (value('text') || {}).scroll;
      send(tab, scrolls ? { y: at.y } : at);
      drag.at = at;
      drawBox(App.state);
    }

    function drawBox(state) {
      const now = L.slotOf(state, tab), box = state.overlayBoxes && state.overlayBoxes[tab];
      ref.box.hidden = !(L.filled(tab, now) && box);
      say(ref.placeHint, ref.box.hidden
        ? (tab === 'text' ? 'Write something, then touch the picture to place it.' : 'Choose a picture, then touch the screen to place it.')
        : 'Touch or drag on the picture to place it.');
      if (ref.box.hidden) return;
      const held = drag && drag.at || dropped && Date.now() < dropped.until && dropped.at;
      const where = L.onMonitor(state, held ? L.kept(box, { x: now.scroll ? 0.5 : held.x, y: held.y }) : box);
      for (const key of ['left', 'top', 'width', 'height']) ref.box.style[key] = where[key] + '%';
      ref.box.classList.toggle('off', !now.shown);
      // While it is hidden the wall cannot show where it is, so the box does.
      const inside = now.shown ? '' : tab === 'text' ? 'text:' + now.text : 'logo:' + now.image;
      if (ref.box.dataset.inside !== inside) {
        ref.box.dataset.inside = inside;
        ref.box.replaceChildren(...(!inside ? [] : tab === 'text' ? [now.text] : [E('img', { alt: '', src: thumb(now.image) })]));
      }
    }

    const thumb = id => '/media/thumbs/' + encodeURIComponent(id) + '.jpg';

    function build() {
      ref = {};
      ref.tabs = [['text', 'Text'], ['logo', 'Picture or logo']].map(([id, label]) =>
        button('ov-tab', { role: 'tab', 'data-tab': id, onclick: () => choosePane(id) }, label));
      ref.image = E('img', { alt: 'What the wall shows', hidden: true });
      ref.image.addEventListener('load', () => {
        ref.image.hidden = false;
        ref.wait.hidden = true;
        ref.node.style.setProperty('--ov-ratio', String(ref.image.naturalWidth / ref.image.naturalHeight));
      });
      ref.wait = E('div', { class: 'ov-wait' }, 'Waiting for the picture…');
      ref.box = E('div', { class: 'ov-box', hidden: true });
      ref.stage = E('div', { class: 'ov-stage' }, ref.wait, ref.image, ref.box);
      ref.stage.addEventListener('pointerdown', event => {
        if (event.button || !L.filled(tab, value(tab))) return;
        event.preventDefault();
        ref.words.blur();
        try { ref.stage.setPointerCapture(event.pointerId); } catch (_) {}
        drag = {};
        place(event);
      });
      ref.stage.addEventListener('pointermove', event => { if (drag) place(event); });
      const drop = () => { if (drag) { dropped = { at: drag.at, until: Date.now() + 900 }; drag = null; } };
      ref.stage.addEventListener('pointerup', drop);
      ref.stage.addEventListener('pointercancel', drop);
      ref.placeHint = E('p', { class: 'ov-place', role: 'status' });
      const panes = [textPane(), logoPane()];
      ref.panes = { text: panes[0], logo: panes[1] };
      ref.node = E('div', { class: 'ov-card', role: 'dialog', 'aria-label': 'Text and logo on the wall', hidden: true },
        E('div', { class: 'ov-head', role: 'tablist' }, ref.tabs,
          button('ov-close', { 'aria-label': 'Close', title: 'Close (what is on the wall stays)', onclick: () => close() }, '✕')),
        E('div', { class: 'ov-top' }, ref.stage, ref.placeHint),
        E('div', { class: 'ov-body' }, panes));
      document.body.append(ref.node);
      document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && !ref.node.hidden && !document.querySelector('dialog[open]')) close();
      });
      addEventListener('resize', fit);
    }

    /* Below the top bar, so that Blackout stays at hand. */
    function fit() {
      const top = document.getElementById('top');
      if (ref && top) ref.node.style.top = Math.max(0, top.getBoundingClientRect().bottom) + 'px';
    }

    function choosePane(id) {
      flushTyping();
      tab = id;
      for (const node of ref.tabs) set(node, 'aria-selected', String(node.dataset.tab === id));
      for (const [name, pane] of Object.entries(ref.panes)) pane.hidden = name !== id;
      ref.box.dataset.inside = '';
      ref.box.replaceChildren();
      render(App.state);
    }

    function drawPictures(state) {
      const spec = state.schema && state.schema.image;
      const ids = spec ? spec.options.filter(id => id.startsWith('upload_')) : [];
      const current = (L.slotOf(state, 'logo') || {}).image || '';
      const key = ids.join() + '|' + current;
      if (key === picturesKey) return;
      picturesKey = key;
      ref.pictures.replaceChildren(...ids.map(id => {
        const name = spec.option_labels && spec.option_labels[id] || id;
        return button('', { 'aria-pressed': String(id === current), 'aria-label': name, title: name, 'data-picture': id, onclick: () => choose(id) },
          E('img', { alt: '', loading: 'lazy', src: thumb(id) }));
      }));
    }

    function render(state) {
      if (!ref || ref.node.hidden || !state) return;
      const { version: latest, enabled } = state.preview;
      if (enabled && latest && latest !== version && (!ref.image.getAttribute('src') || ref.image.complete)) {
        version = latest;
        ref.image.src = '/preview.jpg?v=' + latest;
      }
      const text = L.slotOf(state, 'text') || { text: '', look: 'bold', color: '#ffffff', size: 0.08, shown: false, scroll: false, speed: 0.15 };
      const logo = L.slotOf(state, 'logo') || { image: '', size: 0.18, shown: false };
      if (document.activeElement !== ref.words && !typing && !sending && ref.words.value !== text.text) ref.words.value = text.text;
      say(ref.count, Array.from(ref.words.value).length + '/' + L.MAX_TEXT);
      say(ref.showText, text.shown ? 'Hide from the wall' : 'Show on the wall');
      say(ref.showLogo, logo.shown ? 'Hide from the wall' : 'Show on the wall');
      ref.showLogo.hidden = !logo.image;
      for (const node of ref.looks) set(node, 'aria-pressed', String(node.dataset.look === text.look));
      for (const node of ref.colours) set(node, 'aria-pressed', String(node.dataset.colour === text.color));
      if (document.activeElement !== ref.custom) ref.custom.value = text.color;
      for (const [control, v] of [[ref.size, text.size], [ref.speed, text.speed], [ref.logoSize, logo.size]])
        if (document.activeElement !== control.input && Math.abs(control.input.valueAsNumber - v) > 0.004) control.input.valueAsNumber = v;
      say(ref.scroll, text.scroll ? 'Runs across like a ticker: on' : 'Run across like a ticker: off');
      set(ref.scroll, 'aria-pressed', String(text.scroll));
      ref.scroll.classList.toggle('on', text.scroll);
      ref.speed.row.hidden = !text.scroll;
      ref.removeText.hidden = !text.text;
      ref.removeLogo.hidden = !logo.image;
      const corner = L.cornerTitle(state);
      ref.cornerRow.hidden = !corner;
      say(ref.corner, corner ? `The small title “${corner.slice(0, 30)}” is also in the corner.` : '');
      drawPictures(state);
      drawBox(state);
    }

    function open(slot) {
      if (!ref) build();
      const closed = ref.node.hidden;
      ref.node.hidden = false;
      fit();
      choosePane(slot);
      if (closed) {
        // The picture is where things are placed, so it is on while the card is open.
        if (!App.state.preview.enabled && !OperatorAccess.guest) {
          turnedMonitorOn = true;
          App.post('/api/preview', { enabled: true });
        }
        if (slot === 'text' && !ref.words.value) ref.words.focus();
      }
    }

    function close() {
      flushTyping();
      ref.node.hidden = true;
      drag = null;
      version = 0;
      ref.image.removeAttribute('src');
      ref.image.hidden = true;
      ref.wait.hidden = false;
      if (turnedMonitorOn) App.post('/api/preview', { enabled: false });
      turnedMonitorOn = false;
    }

    return { open, render };
  })();

  /* "Send lower third" of the Event panel: a bar at the bottom of the picture. */
  App.overlayLowerThird = text => replace('text',
    { text: text.slice(0, L.MAX_TEXT), look: 'bar', color: '#ffffff', size: 0.06, x: 0.5, y: 1, scroll: false, shown: true },
    'Shown at the bottom of the picture');

  /* ---- the old title field of the Desk takes 64 letters and the wall draws 24: say so where they are typed ---- */
  let noted = null;
  function drawTitleNote(state) {
    const control = document.querySelector('.p-mesa .control[data-key="text"]');
    if (!control) return;
    if (!noted || noted.control !== control) {
      const count = E('b', {}), note = E('span', {});
      const node = E('p', { class: 'ov-title-note' }, count, note,
        E('button', { type: 'button', class: 'btn sm', onclick: () => card.open('text') }, 'Text'));
      noted = { control, node, count, note, input: control.querySelector('input') };
      noted.input.addEventListener('input', () => drawTitleNote(App.state));
      control.append(node);
    }
    const now = L.titleNote(state, document.activeElement === noted.input ? noted.input.value : state.values.text);
    if (noted.count.textContent !== now.count) noted.count.textContent = now.count;
    if (noted.note.textContent !== now.note) noted.note.textContent = now.note;
    noted.node.classList.toggle('over', now.over && L.uses3d(state));
  }

  App.on('state', state => { drawRows(state); drawTitleNote(state); card.render(state); });
})();
