/* panel_play.js — the Play page: everything needed to have something spectacular on the wall without building a show.
   Looks, effects held with a finger, sound reaction and the autopilot, all over POST /api/play (instant.py). They live
   on top of the show and never edit it. The rules and texts are in play_logic.js. */
(() => {
  'use strict';
  const E = App.el, L = PlayLogic;
  const MONITOR_KEY = 'desk.monitor.play', MOOD_KEY = 'desk.play.mood';
  const recall = key => { try { return localStorage.getItem(key); } catch (_) { return null; } };
  const store = (key, value) => { try { localStorage.setItem(key, value); } catch (_) {} };
  const COLORS = { white: '#e8eef5', red: '#ff5d6c', orange: '#ff9f43', yellow: '#ffd43b', green: '#4ade80',
    cyan: '#2ee6c5', blue: '#5b9dff', violet: '#b07bff', pink: '#ff4fa3' };

  App.addCSS(`
.p-play{max-width:1320px;margin-inline:auto;display:grid;gap:calc(14px*var(--sp));-webkit-touch-callout:none}
.p-play button{touch-action:manipulation;-webkit-tap-highlight-color:transparent;user-select:none;-webkit-user-select:none}
.pl-stage{position:relative;aspect-ratio:16/9;border-radius:var(--r);overflow:hidden;border:1px solid var(--line);
  background:radial-gradient(circle at 50% 120%,#1b2a3d,#05070a 70%)}
.pl-stage img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#000}
.pl-now{color:#f0f4f8;position:absolute;inset:auto 0 0 0;display:flex;align-items:flex-end;gap:calc(10px*var(--sp));padding:34px 14px 12px;
  background:linear-gradient(transparent,#000c)}
.pl-now>div{flex:1;min-width:0}
.pl-now b{display:block;font-size:calc(22px*var(--fs));line-height:1.15;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pl-now span{color:#cfd8e3;font-size:var(--t13)}
.pl-stage .pl-eye{position:absolute;top:8px;right:8px;background:#0009;border-color:#fff3;color:#f0f4f8;font-size:var(--t12)}
.pl-stage .pl-touch{position:absolute;top:8px;left:8px;min-height:max(44px,var(--touch));text-decoration:none;background:#000b;
  border-color:var(--accent);color:#f0f4f8;font-weight:700}
.pl-now .btn{background:#0009;border-color:#fff4;color:#f0f4f8}
.pl-go{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr);gap:calc(10px*var(--sp))}
.pl-go .btn{min-height:calc(60px*(.4 + .6*var(--sp)));font-size:var(--t15);font-weight:700;line-height:1.2}
.pl-auto{position:relative;overflow:hidden;flex-direction:column;gap:2px;align-items:flex-start;padding-inline:16px;text-align:left}
.pl-auto small{font-size:var(--t12);font-weight:500;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pl-auto i{position:absolute;left:0;bottom:0;height:4px;width:0;background:currentColor;transition:width .3s linear}
.pl-auto[aria-pressed=true]{background:var(--accent);border-color:var(--accent-d);color:var(--accent-ink)}
.pl-tabs{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}
.pl-tabs::-webkit-scrollbar{display:none}
.pl-tabs .btn{flex:none;border-radius:99px;padding-inline:16px;font-weight:600}
.pl-tabs .btn[aria-pressed=true]{background:var(--c);border-color:var(--c);color:#0b0f15}
.pl-tabs .live::before{content:'';width:8px;height:8px;border-radius:50%;background:currentColor;box-shadow:0 0 6px currentColor}
.pl-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:calc(10px*var(--sp))}
.pl-tile{position:relative;aspect-ratio:16/10;padding:0;border:2px solid var(--line);border-radius:var(--r);overflow:hidden;
  background:var(--panel2) center/cover;color:#fff;font:inherit;cursor:pointer;transition:transform .08s}
.pl-tile .pl-name{position:absolute;inset:auto 0 0 0;padding:18px 8px 6px;font-size:var(--t13);font-weight:600;line-height:1.15;text-align:left;
  background:linear-gradient(transparent,#000d);text-shadow:0 1px 3px #000}
.pl-tile:active{transform:scale(.96)}
.pl-tile[aria-pressed=true]{border-color:var(--c);box-shadow:0 0 0 2px var(--c),0 0 22px -4px var(--c)}
.pl-tile .pl-num{position:absolute;top:6px;left:6px;display:none;font:700 var(--t12) var(--mono);min-width:22px;padding:1px 6px;border-radius:var(--r-xs);background:#000b;color:#fff;font-style:normal}
@media(hover:none){.pl-tile .pl-num{display:block}}
.pl-tile .pl-miss{position:absolute;inset:0 0 auto 0;padding:4px 6px;background:var(--amber);color:var(--amber-ink);font-size:var(--t11);
  font-weight:700;line-height:1.15;text-align:left;text-shadow:none;overflow-wrap:anywhere;max-height:62%;overflow:hidden}
.pl-tile:has(.pl-miss) :is(.pl-num,kbd){top:auto;bottom:30px}
.pl-go.two{grid-template-columns:minmax(0,2fr) minmax(0,1fr)}
.pl-tile kbd{position:absolute;top:6px;left:6px;font:600 var(--t11) var(--mono);padding:1px 6px;border-radius:var(--r-xs);background:#000a;color:#dde}
.pl-head{display:flex;align-items:baseline;gap:calc(10px*var(--sp));margin:0 0 8px}
.pl-head h2{margin:0;color:var(--text);font-size:var(--t15);letter-spacing:0;text-transform:none}
.pl-head span{color:var(--dim);font-size:var(--t12)}
.pl-hits{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.pl-hits .btn{min-height:calc(58px*(.4 + .6*var(--sp)));font-weight:700;border:2px solid color-mix(in srgb,var(--c) 45%,var(--line));color:color-mix(in srgb,var(--c) var(--tint,100%),var(--text));touch-action:none;padding-inline:4px;overflow:hidden}
.pl-hits .btn.held{background:var(--c);border-color:var(--c);color:#0b0f15}
.pl-knobs{display:grid;gap:6px}
.pl-knob{display:grid;grid-template-columns:62px minmax(0,1fr);align-items:center;gap:calc(10px*var(--sp));min-height:var(--touch)}
.pl-knob input{height:var(--touch);margin:0}
.pl-knob .pl-hue{appearance:none;-webkit-appearance:none;height:16px;border-radius:var(--r-sm);
  background:linear-gradient(90deg,#f44,#fd3,#4e6,#3dd,#46f,#d4f,#f44)}
.pl-hue::-webkit-slider-thumb{-webkit-appearance:none;width:26px;height:26px;border-radius:50%;background:#fff;border:3px solid #0b0f15;box-shadow:0 0 0 1px #fff8}
.pl-hue::-moz-range-thumb{width:22px;height:22px;border-radius:50%;background:#fff;border:3px solid #0b0f15}
.pl-sound{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px 10px;align-items:center}
.pl-sound p{margin:0;color:var(--dim);font-size:var(--t13)}
.pl-sound .btn{min-height:calc(52px*(.4 + .6*var(--sp)));font-weight:700}
.pl-more{display:flex;flex-wrap:wrap;gap:calc(10px*var(--sp)) 16px;align-items:center}
.pl-more label{display:flex;align-items:center;gap:8px;color:var(--dim)}
.pl-more select{min-height:var(--touch)}
.pl-side{display:grid;gap:calc(14px*var(--sp));align-content:start}
.pl-main{display:grid;gap:calc(14px*var(--sp));align-content:start;min-width:0}
kbd.pl-key{font:600 var(--t10) var(--mono);opacity:.6;margin-left:4px}
@media(hover:none){.p-play kbd{display:none}}
@media(min-width:1000px){
  .p-play{grid-template-columns:minmax(0,1.5fr) minmax(330px,1fr);align-items:start}
}
@media(max-width:999px){
  .pl-side{display:contents}
  .pl-main{display:contents}
  .pl-stage{order:0}.pl-go{order:1}.pl-looks{order:2}.pl-fx{order:3}.pl-tune{order:4}.pl-options{order:5}
}
@media(max-height:500px) and (max-width:1000px){.pl-stage{aspect-ratio:auto;height:45dvh}}
@media(max-width:760px){
  .p-play{gap:calc(10px*var(--sp))}
  .pl-stage{aspect-ratio:auto;height:max(110px,20dvh)}
  .pl-stage.off{height:96px}
  .pl-now b{font-size:var(--t18)}
  .pl-go{gap:8px}
  .pl-go .btn{min-height:calc(54px*(.4 + .6*var(--sp)));font-size:var(--t14);padding-inline:8px}
  .pl-tiles{gap:6px}
  .pl-tile{aspect-ratio:1/1;border-radius:var(--r-sm)}
  .pl-tile .pl-name{font-size:var(--t11);padding:14px 5px 4px}
  .pl-hits{gap:6px}
  .pl-hits .btn{min-height:calc(50px*(.4 + .6*var(--sp)));font-size:var(--t12)}
  .pl-fx.card{padding:10px 12px}
  .pl-fx .pl-head span{display:none}
}
`);

  let catalogue = null, refs = null, mood = recall(MOOD_KEY) || 'party', shownTabs = '', shownTiles = '', version = 0, asked = false;
  let ownFirst = true;                    // a show with scenes opens on them
  const phone = matchMedia(LiveLogic.PHONE);
  const sceneSteps = state => mood === L.SCENES && state.show.cues.length > 0;
  App.on('opened', () => { ownFirst = true; });
  phone.addEventListener('change', () => render(App.state));
  const send = command => App.post('/api/play', command);
  const button = (cls, attrs, ...kids) => E('button', { type: 'button', class: 'btn ' + cls, ...attrs }, ...kids);
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };
  const attr = (node, name, value) => { if (node.getAttribute(name) !== value) node.setAttribute(name, value); };

  /* ---- effects: held, never stuck. The desk also lets go by itself after a while. ---- */
  const held = new Set();
  function hold(id, on) {
    if (on === held.has(id)) return;
    if (on) held.add(id); else held.delete(id);
    refs.hits.get(id)?.classList.toggle('held', on);
    send({ action: 'hit', id, on });
  }
  const letGo = () => [...held].forEach(id => hold(id, false));
  addEventListener('blur', letGo);
  document.addEventListener('visibilitychange', () => { if (document.hidden) letGo(); });

  function hitButton(hit, index) {
    const node = button('', {
      'data-hit': hit.id, style: { '--c': COLORS[hit.color] },
      onpointerdown: e => { if (e.button) return; try { node.setPointerCapture(e.pointerId); } catch (_) {} hold(hit.id, true); },
      onpointerup: () => hold(hit.id, false), onpointercancel: () => hold(hit.id, false), onlostpointercapture: () => hold(hit.id, false),
      oncontextmenu: e => e.preventDefault(),
      onkeydown: e => { if ((e.key === ' ' || e.key === 'Enter')) { e.preventDefault(); if (!e.repeat) hold(hit.id, true); } },
      onkeyup: e => { if (e.key === ' ' || e.key === 'Enter') hold(hit.id, false); },
    }, hit.label, E('kbd', { class: 'pl-key', 'aria-hidden': 'true' }, L.HIT_KEYS[index].toUpperCase()));
    node.style.setProperty('--c', COLORS[hit.color]);
    return node;
  }

  /* ---- looks ---- */
  function press(tile) {
    if (tile.scene) App.post('/api/scene', { action: 'launch', name: tile.scene });
    else send({ action: 'look', id: tile.look });
  }
  function drawTabs(state) {
    const tabs = L.moods(catalogue, state);
    if (!tabs.some(t => t.id === mood)) mood = tabs[0].id;
    const live = state.play.mood || (state.scene.current ? L.SCENES : ''), key = tabs.map(t => t.id).join() + '|' + mood + '|' + live;
    if (key === shownTabs) return;
    shownTabs = key;
    const at = refs.tabs.scrollLeft, focus = document.activeElement?.dataset?.mood;
    refs.tabs.replaceChildren(...tabs.map(t => {
      const node = button(t.id === live ? 'live' : '', { 'data-mood': t.id, title: t.id === live ? 'On the wall now' : null, 'aria-pressed': String(t.id === mood), onclick: () => choose(t.id) }, t.label);
      node.style.setProperty('--c', COLORS[t.color]);
      if (t.id === focus) setTimeout(() => node.focus({ preventScroll: true }));
      return node;
    }));
    refs.tabs.scrollLeft = at;
    refs.tiles.style.setProperty('--c', COLORS[tabs.find(t => t.id === mood).color]);
  }
  function choose(id) { mood = id; store(MOOD_KEY, id); render(App.state); }
  function drawTiles(state) {
    const tiles = L.tiles(catalogue, state, mood), key = tiles.map(t => [t.key, t.cue, t.missing].join()).join('\n');
    if (key !== shownTiles) {
      shownTiles = key;
      refs.tiles.replaceChildren(...tiles.map((tile, i) => E('button', { type: 'button', class: 'pl-tile',
        title: tile.name + (tile.missing ? ' — missing: ' + tile.missing.join(', ') : ''),
        style: { backgroundImage: `url("/assets/thumbs/${encodeURIComponent(tile.thumb)}.jpg")` }, onclick: () => press(tile) },
      tile.cue && E('i', { class: 'pl-num', 'aria-hidden': 'true' }, String(tile.cue)),
      i < 8 && E('kbd', { 'aria-hidden': 'true' }, String(i + 1)), E('span', { class: 'pl-name' }, tile.name),
      tile.missing && E('span', { class: 'pl-miss' }, '⚠ Missing ' + tile.missing.join(', ')))));
    }
    tiles.forEach((tile, i) => attr(refs.tiles.children[i], 'aria-pressed', String(tile.on)));
    tiles.forEach((tile, i) => App.prepare?.tile(refs.tiles.children[i], tile));      // a scene's own picture (prepare.js)
  }

  /* ---- the picture: on by default here, because the projector may be off or in another room ---- */
  function drawPicture(state) {
    const { enabled, version: latest, error } = state.preview;
    if (!asked && App.current === 'play' && !OperatorAccess.guest) {
      asked = true;
      if (!enabled && recall(MONITOR_KEY) !== '0') App.post('/api/preview', { enabled: true });
    }
    refs.stage.classList.toggle('off', !enabled);
    text(refs.eye, enabled ? 'Hide picture' : 'Show picture');
    if (!enabled || !latest || error) { refs.image.hidden = true; version = 0; return; }
    if (latest !== version && (!refs.image.src || refs.image.complete)) { version = latest; refs.image.src = '/preview.jpg?v=' + latest; }
  }

  function slider(label, attrs, read, write) {
    const input = E('input', { type: 'range', min: 0, max: 1, step: .01, 'aria-label': label, ...attrs });
    input.addEventListener('input', () => write(input.valueAsNumber));
    return { row: E('div', { class: 'pl-knob' }, E('span', {}, label), input), draw: state => {
      const value = read(state.values);
      if (document.activeElement !== input && Math.abs(input.valueAsNumber - value) > .004) input.valueAsNumber = value;
    }, input };
  }

  function build(root) {
    refs = {};
    refs.image = E('img', { alt: 'What the projector shows', hidden: true, onload: () => { refs.image.hidden = !version; } });
    refs.eye = button('sm pl-eye', { onclick: async () => {
      const enabled = !App.state.preview.enabled;
      if (await App.post('/api/preview', { enabled })) store(MONITOR_KEY, enabled ? '1' : '0');
    } });
    refs.title = E('b', {}); refs.note = E('span', {});
    refs.back = button('sm', { hidden: true, title: 'Leave the looks and return to the show that was on before', onclick: () => send({ action: 'back' }) }, 'Back to my show');
    const touch = E('a', { class: 'btn pl-touch', href: '/touch', title: 'Paint on the wall with your finger' }, 'Touch the wall');
    refs.stage = E('div', { class: 'pl-stage' }, refs.image, refs.eye, touch,
      E('div', { class: 'pl-now' }, E('div', { role: 'status' }, refs.title, refs.note), refs.back));

    refs.autoTitle = E('span', {}); refs.autoNote = E('small', {}); refs.progress = E('i', {});
    refs.auto = button('pri pl-auto', { 'aria-pressed': 'false', title: 'The desk changes the look by itself, even with this page closed (P)',
      onclick: () => send({ action: 'autopilot', on: !App.state.play.autopilot.on }) }, refs.autoTitle, refs.autoNote, refs.progress);
    // In "My scenes" the next one is the next scene; on a phone that is GO in the bar below, so no second button.
    refs.next = button('cue-step', { onclick: () => sceneSteps(App.state) ? App.cueStep('next') : send({ action: 'next' }) }, 'Next look');
    const go = refs.go = E('div', { class: 'pl-go' }, refs.auto,
      button('', { title: 'A look you did not expect (R)', onclick: () => send({ action: 'surprise' }) }, 'Surprise me'), refs.next);

    refs.tabs = E('div', { class: 'pl-tabs', role: 'group', 'aria-label': 'Moods' });
    refs.tiles = E('div', { class: 'pl-tiles' });
    refs.keep = button('sm', { hidden: true, title: 'Save this look, with your colour and speed, as a scene of your show', onclick: keep }, 'Keep as a scene');

    refs.hits = new Map(catalogue.hits.map((hit, i) => [hit.id, hitButton(hit, i)]));
    const fx = E('section', { class: 'card pl-fx' },
      E('div', { class: 'pl-head' }, E('h2', {}, 'Hold for effects'), E('span', {}, 'They stop when you let go')),
      E('div', { class: 'pl-hits' }, [...refs.hits.values()]));

    refs.sliders = [
      slider('Light', {}, v => v.level, v => App.set({ level: v })),
      slider('Colour', { class: 'pl-hue' }, v => v.hue, v => App.set({ hue: v })),
      slider('Speed', {}, v => L.speedToSlider(v.speed), v => App.set({ speed: L.sliderToSpeed(v) })),
    ];
    refs.music = button('', { 'aria-pressed': 'false', onclick: () => send({ action: 'music', on: !App.state.play.music }) });
    refs.sound = E('p', { role: 'status' });
    const tune = E('section', { class: 'card pl-tune' }, E('div', { class: 'pl-knobs' }, refs.sliders.map(s => s.row)),
      E('div', { class: 'pl-sound' }, refs.sound, null, refs.music,
        button('', { title: 'Tap in time with the music (T)', onclick: () => send({ action: 'tap' }) }, 'Tap the beat')));
    refs.sound.style.gridColumn = '1/-1';

    refs.every = E('select', { onchange: () => send({ action: 'autopilot', on: App.state.play.autopilot.on, seconds: Number(refs.every.value) }) },
      L.EVERY.map(([value, label]) => E('option', { value }, label)));
    refs.autoMood = E('select', { onchange: () => send({ action: 'autopilot', on: App.state.play.autopilot.on, mood: refs.autoMood.value }) },
      E('option', { value: 'all' }, 'All moods'), catalogue.moods.map(m => E('option', { value: m.id }, m.label)));
    refs.startup = E('select', { onchange: () => send({ action: 'startup', mode: refs.startup.value }) },
      E('option', { value: 'resume' }, 'carries on where it was'), E('option', { value: 'autopilot' }, 'starts the autopilot'));
    const options = E('section', { class: 'card pl-options pl-more' },
      E('label', {}, 'Autopilot changes every', refs.every), E('label', {}, 'with', refs.autoMood),
      E('label', {}, 'When switched on, the desk', refs.startup), refs.keep);

    root.replaceChildren(
      E('div', { class: 'pl-main' }, refs.stage, App.overlayButtons('pl-onscreen'), go, E('section', { class: 'pl-looks grid' }, refs.tabs, refs.tiles)),
      E('div', { class: 'pl-side' }, fx, tune, App.gamesCard?.(), App.creaturesCard?.(), options));
  }

  async function keep() {
    const look = catalogue.looks.find(l => l.id === App.state.play.look);
    if (!look) return;
    const name = await App.prompt('Scene name', { title: 'Keep this look', value: look.name, ok: 'Keep', maxLength: 64,
      validate: value => !value ? 'Give it a name.' : (App.state.show.scenes || []).some(s => s.name === value) ? 'You already have a scene with that name.' : '' });
    if (name && await App.post('/api/scene', { action: 'save', name, fade: 1 })) App.toast('“' + name + '” is now one of your scenes.');
  }

  function render(state) {
    if (!refs || !state || !state.play) return;
    if (ownFirst) {
      ownFirst = false;
      if ((state.show.scenes || []).length && !state.play.look) mood = L.SCENES;
    }
    drawPicture(state); drawTabs(state); drawTiles(state);
    const steps = sceneSteps(state);
    refs.next.hidden = steps && phone.matches;
    refs.go.classList.toggle('two', refs.next.hidden);
    text(refs.next, steps ? 'Next scene ›' : 'Next look');
    attr(refs.next, 'title', steps ? 'The next scene of the cue list (N, →)' : 'The next look of this mood (N)');
    const now = App.gameOnWall?.(state) || App.worldOnWall?.(state) || L.nowPlaying(catalogue, state), auto = L.autopilot(catalogue, state), { play } = state;
    text(refs.title, now.title); text(refs.note, now.note);
    refs.back.hidden = !play.canGoBack; refs.keep.hidden = !play.look;
    text(refs.autoTitle, auto.title); text(refs.autoNote, auto.note);
    attr(refs.auto, 'aria-pressed', String(play.autopilot.on)); refs.progress.style.width = auto.progress * 100 + '%';
    for (const [id, node] of refs.hits) node.classList.toggle('held', held.has(id) || play.hits.includes(id));
    refs.sliders.forEach(s => s.draw(state));
    text(refs.music, play.music ? 'Moves with music: on' : 'Moves with music: off');
    attr(refs.music, 'aria-pressed', String(play.music)); refs.music.classList.toggle('on', play.music);
    text(refs.sound, L.sound(play));
    for (const [node, value] of [[refs.every, String(L.every(play.autopilot.seconds))], [refs.autoMood, play.autopilot.mood], [refs.startup, play.startup]])
      if (document.activeElement !== node && node.value !== value) node.value = value;
  }

  const typing = e => e.ctrlKey || e.metaKey || e.altKey || App.current !== 'play' || !refs
    || e.target.closest('input:not([type=range]), textarea, select, [contenteditable="true"], dialog[open]');
  document.addEventListener('keydown', e => {
    if (e.repeat || typing(e) || document.querySelector('dialog[open]')) return;
    const key = L.key(e.key);
    if (!key) return;
    e.preventDefault();
    if (key.hit !== undefined) hold(catalogue.hits[key.hit].id, true);
    else if (key.tile !== undefined) refs.tiles.children[key.tile]?.click();
    else if (key.action === 'next') refs.next.click();
    else send(key);
  });
  document.addEventListener('keyup', e => {
    const key = refs && L.key(e.key);
    if (key && key.hit !== undefined) hold(catalogue.hits[key.hit].id, false);
  });

  App.panel({
    id: 'play', title: 'Play', order: 0,
    init(root) {
      root.textContent = 'Loading the looks…';
      const load = async () => {
        try {
          const reply = await fetch('/api/play');
          if (!reply.ok) throw new Error('HTTP ' + reply.status);
          catalogue = await reply.json();
          build(root); render(App.state);
        } catch (_) { setTimeout(load, 2000); }
      };
      load();
    },
    render,
  });
})();
