'use strict';
/* ui/camera_logic.js - pure rules of the Camera panel: what each camera card says, where a tap falls on the picture,
   and what changes on the wall. No DOM here: `node --test ui/test/camera_logic.test.js`. */
const CameraLogic = (() => {
  const HDMI_NOTE = 'The same stick where the Amiga goes: whatever is plugged into it is the picture.';

  /* What is happening to the camera in use: { dot: 'ok'|'busy'|'err', text }. */
  function liveness(s) {
    if (!s || !s.using) return { dot: '', text: '' };
    if (s.live) {
      if (s.using.kind === 'practice') return { dot: 'ok', text: 'On' };
      const parts = ['Live'];
      if (s.size) parts.push(s.size[0] + '×' + s.size[1]);
      if (s.fps) parts.push(Math.round(s.fps) + ' per second');
      return { dot: 'ok', text: parts.join(' · ') };
    }
    return s.error ? { dot: 'err', text: s.error } : { dot: 'busy', text: 'Looking…' };
  }

  const deviceTitle = d => d.kind === 'hdmi' ? 'HDMI input' : d.kind === 'file' ? 'Video file' : d.name || 'USB camera';
  const deviceNote = d => d.kind === 'hdmi' ? HDMI_NOTE : d.kind === 'file' ? d.name + ', played as a camera to rehearse' : 'USB camera';

  /* The choices of "Which camera", in order. `names` remembers what each id was called, for one that was unplugged.
     Each: { id, kind, title, note, dot, state, chosen, inUse }. */
  function cards(s, names = {}) {
    if (!s) return [];
    const using = s.using && s.using.id;
    const card = (id, kind, title, note, state = { dot: '', text: '' }) =>
      ({ id, kind, title, note, dot: state.dot, state: state.text, chosen: s.chosen === id, inUse: using === id });
    const list = s.devices.map(d => card(d.id, d.kind, deviceTitle(d), deviceNote(d),
      using === d.id ? liveness(s) : { dot: '', text: 'Plugged in' }));
    if (!['auto', 'practice', 'none'].includes(s.chosen) && !s.devices.some(d => d.id === s.chosen))
      list.push(card(s.chosen, 'missing', names[s.chosen] || 'Your camera', 'The one you chose.',
        { dot: 'err', text: 'Not plugged in. Plug it in and it comes back by itself.' }));
    const used = list.find(c => c.inUse);
    const auto = card('auto', 'auto', 'Automatic', 'Takes whatever camera is plugged in.',
      s.chosen !== 'auto' ? { dot: '', text: '' } : used ? { dot: liveness(s).dot, text: 'Using: ' + used.title }
        : { dot: 'err', text: 'Nothing is plugged in.' });
    auto.inUse = false;                 // the device it picked carries the mark
    return [auto, ...list,
      card('practice', 'practice', 'Practice figure', 'A drawn dancer. No camera needed.', using === 'practice' ? liveness(s) : undefined),
      card('none', 'none', 'No camera', 'Lets go of the camera.', s.chosen === 'none' ? { dot: '', text: 'The camera is free' } : undefined)];
  }

  /* Why there is no picture to show, or '' when there is one. */
  function noPicture(s) {
    if (!s) return 'Looking for cameras…';
    if (!s.using) {
      if (s.chosen === 'none') return 'No camera. Choose one above.';
      if (s.chosen === 'auto') return 'No camera is plugged in. Plug one in, or try the practice figure.';
      return 'That camera is not plugged in.';
    }
    if (s.live) return '';
    return s.error || 'Looking at the camera…';
  }

  /* Where a point of the box falls on a picture shown with object-fit: contain: {x, y} in 0..1, y downwards, as the
     action `pick` reads them; null on the black bars. */
  function pickPoint(px, py, boxW, boxH, imgW, imgH) {
    if (!(boxW > 0 && boxH > 0 && imgW > 0 && imgH > 0)) return null;
    const scale = Math.min(boxW / imgW, boxH / imgH), w = imgW * scale, h = imgH * scale;
    const x = (px - (boxW - w) / 2) / w, y = (py - (boxH - h) / 2) / h;
    if (x < 0 || x > 1 || y < 0 || y > 1) return null;
    const round = v => Math.round(v * 10000) / 10000;
    return { x: round(x), y: round(y) };
  }

  /* The countdown over the picture while the background is learnt: {big, text} or null. */
  function countdown(learning) {
    if (!learning) return null;
    if (learning.phase === 'wait') return { big: String(Math.max(1, Math.ceil(learning.remaining))), text: 'Get out of the picture' };
    return { big: '', text: 'Learning the background. Stay out…' };
  }

  const colorCss = c => 'rgb(' + (c || [0, 0, 0]).map(v => Math.round(Math.min(1, Math.max(0, v)) * 255)).join(', ') + ')';

  /* Size slider: -1..1, with "as it is" (1) in the middle, 0.2 at one end and 4 at the other. */
  const sliderToZoom = p => Math.round(Math.pow(p < 0 ? 5 : 4, p) * 100) / 100;
  const zoomToSlider = z => Math.max(-1, Math.min(1, Math.log(z || 1) / Math.log((z || 1) < 1 ? 5 : 4)));

  /* ---- the wall ---- */
  const EPS = 0.001, ALPHA = ['over', 'mask', 'maskluma'];
  /* Which decks are seen: 'A', 'B' or 'AB' (as decks.py decides it). */
  const shown = v => v.mix <= EPS ? 'A' : v.mix >= 1 - EPS && !ALPHA.includes(v.blend) ? 'B' : 'AB';

  const meOver = v => !!v && v.deckB === 'live' && v.video === 'camera' && !v.clip && v.blend === 'over' && v.mix > EPS;

  const changes = (values, want) => Object.fromEntries(Object.entries(want).filter(([k, v]) => k in values && values[k] !== v));

  /* Put the live cut-out on top of what is seen: { patch, before } or { blocked: why }. `before` undoes it. */
  function overPatch(values) {
    const want = { deckB: 'live', video: 'camera', clip: '', key: 'off', vhold: false, blend: 'over', mix: 1 };
    const only = shown(values);
    const under = only === 'B' ? values.deckB : values.deckA;
    // The decks share one video: a video underneath would turn into the camera too.
    if (under === 'live' && (values.clip || values.video !== 'camera'))
      return { blocked: 'A video is on the wall, and it cannot play together with the camera. Put a look on first.' };
    if (only === 'B') want.deckA = values.deckB;
    const patch = changes(values, want);
    return { patch, before: Object.fromEntries(Object.keys(patch).map(k => [k, values[k]])) };
  }

  /* Take the live cut-out off again. Without `before` (put on from elsewhere) only deck B goes. */
  const takeOffPatch = (values, before) => changes(values, before && Object.keys(before).length ? before : { mix: 0, blend: 'normal' });

  /* After choosing a shader: what else has to change for it to be seen. */
  function lookPatch(values) {
    const only = shown(values);
    if ((values.deckA === 'neon' && only !== 'B') || (values.deckB === 'neon' && only !== 'A')) return {};
    return changes(values, values.deckA === 'neon' ? { mix: 0 } : { deckA: 'neon', mix: 0 });
  }

  /* The camera looks of the answer of /api/shaders. */
  function looks(catalogue) {
    const all = [...((catalogue && catalogue.shaders) || []), ...((catalogue && catalogue.unmeasured) || [])];
    const found = new Map(all.filter(s => String(s.id).startsWith('cam_') && s.runnable !== false).map(s => [s.id, s]));
    return [...found.values()].map(s => ({ id: s.id, thumbnail: s.thumbnail || null,
      title: String(s.title || s.id).replace(/^camera\s+(?=\S)/i, '') }))
      .sort((a, b) => (b.id === 'cam_plain') - (a.id === 'cam_plain') || a.title.localeCompare(b.title, 'en'));
  }

  /* Sliders: at most one message every `ms`, merged, and the last value always goes. */
  function sender(send, ms = 100, clock = () => Date.now(), later = (f, wait) => setTimeout(f, wait)) {
    let waiting = null, timer = false, last = -Infinity;
    const flush = () => { const patch = waiting; timer = false; waiting = null; if (!patch) return; last = clock(); send(patch); };
    return patch => {
      waiting = Object.assign(waiting || {}, patch);
      if (timer) return;
      const wait = last + ms - clock();
      if (wait <= 0) flush();
      else { timer = true; later(flush, wait); }
    };
  }

  return { HDMI_NOTE, liveness, cards, noPicture, pickPoint, countdown, colorCss, sliderToZoom, zoomToSlider, shown, meOver,
    overPatch, takeOffPatch, lookPatch, looks, sender };
})();
if (typeof module !== 'undefined') module.exports = CameraLogic;
