/* overlay_logic.js — pure rules of the text and logo over the picture (no DOM): what the buttons say, where a
   finger on the monitor is on the wall, and what the old title field has to warn about. Tested in
   ui/test/overlay_logic.test.js. */
(function (root) {
  'use strict';
  const MAX_TEXT = 200;
  const LETTERS_3D = 24;      // decks_text.MAX_CARACTERES: the 3D text draws no more
  const LOOKS = [['bold', 'Bold'], ['bar', 'Caption bar'], ['poster', 'Poster'], ['elegant', 'Elegant'], ['neon', 'Neon'], ['pixel', 'Pixel']];
  const COLOURS = [['White', '#ffffff'], ['Yellow', '#ffd43b'], ['Orange', '#ff9f43'], ['Red', '#ff4d5e'], ['Pink', '#ff6fc0'],
    ['Cyan', '#2ee6c5'], ['Green', '#4ade80'], ['Black', '#111111']];

  const slotOf = (state, slot) => state && state.show && state.show.overlay && state.show.overlay[slot] || null;
  const filled = (slot, value) => !!value && !!(slot === 'text' ? value.text.trim() : value.image);

  /* The one-tap button next to "Text" and "Logo": null while there is nothing to show. */
  function quick(state, slot) {
    const value = slotOf(state, slot);
    if (!filled(slot, value)) return null;
    const what = slot === 'text' ? 'text' : 'logo';
    return { shown: value.shown, label: (value.shown ? 'Hide ' : 'Show ') + what };
  }

  /* The part of the projector's screen the picture covers, as the desk calculates it: {l, r, t, b} margins. */
  function margins(state) {
    const out = state && state.show && state.show.outputs && state.show.outputs[0];
    const v = state && state.values || {};
    const crop = out && out.crop || { l: 0, r: 0, t: 0, b: 0 };
    const wide = 1 - crop.l - crop.r, high = 1 - crop.t - crop.b;
    const l = crop.l + wide * (v.left || 0), r = crop.r + wide * (v.right || 0);
    const t = crop.t + high * (v.top || 0), b = crop.b + high * (v.bottom || 0);
    const start = v.cropStart || 0, end = v.cropEnd === undefined ? 1 : v.cropEnd, across = 1 - l - r;
    return { l: l + across * start, r: r + across * (1 - end), t, b };
  }
  const region = state => state && state.show && state.show.outputs && state.show.outputs[0]
    && state.show.outputs[0].region || { x: 0, y: 0, w: 1, h: 1 };
  const clamp = v => Math.max(0, Math.min(1, v));
  const round = v => Math.round(v * 1000) / 1000;

  /* A point of the monitor picture (0..1 of its width and height) as a place on the canvas. */
  function placeAt(state, x, y) {
    const m = margins(state), g = region(state);
    const wide = 1 - m.l - m.r, high = 1 - m.t - m.b;
    return { x: round(clamp(g.x + clamp((x - m.l) / (wide || 1)) * g.w)), y: round(clamp(g.y + clamp((y - m.t) / (high || 1)) * g.h)) };
  }

  /* A box [centre x, centre y, width, height] of the canvas as percentages of the monitor picture. */
  function onMonitor(state, box) {
    const m = margins(state), g = region(state);
    const wide = 1 - m.l - m.r, high = 1 - m.t - m.b;
    const [cx, cy, w, h] = box;
    return { left: (m.l + (cx - w / 2 - g.x) / g.w * wide) * 100, top: (m.t + (cy - h / 2 - g.y) / g.h * high) * 100,
      width: w / g.w * wide * 100, height: h / g.h * high * 100 };
  }

  /* Where the box will be once its centre is dropped at `place`: the desk keeps it inside the picture. */
  function kept(box, place) {
    const fit = (wanted, size) => size >= 0.97 ? 0.5 : Math.max(size / 2 + 0.02, Math.min(1 - size / 2 - 0.02, wanted));
    return [fit(place.x, box[2]), fit(place.y, box[3]), box[2], box[3]];
  }

  const uses3d = state => {
    const v = state && state.values || {};
    if (state && state.render && state.render.modo === 'layers') return (state.activeLayers || []).some(l => l.enabled !== false && l.source === 'text');
    return v.deckA === 'text' || v.deckB === 'text';
  };

  /* The note under the old title field: it takes more letters than the wall shows. */
  function titleNote(state, typed) {
    const count = Array.from(typed || '').length, three = uses3d(state);
    const note = three
      ? count > LETTERS_3D ? 'The wall only shows the first ' + LETTERS_3D + ' letters in 3D.' : 'The 3D text shows up to ' + LETTERS_3D + ' letters.'
      : 'A small title in the corner; the 3D text shows up to ' + LETTERS_3D + ' letters of it.';
    return { count: count + '/' + LETTERS_3D, over: count > LETTERS_3D, note: note + ' For big or longer text use' };
  }

  /* The small title that is also on the wall, to offer to take it off: '' when it is not drawn. */
  function cornerTitle(state) {
    if (!state || uses3d(state) || (state.render && state.render.modo === 'layers')) return '';
    return String(state.values && state.values.text || '').trim();
  }

  const api = { MAX_TEXT, LETTERS_3D, LOOKS, COLOURS, slotOf, filled, quick, margins, placeAt, onMonitor, kept, uses3d, titleNote, cornerTitle };
  if (typeof module !== 'undefined') module.exports = api;
  else root.OverlayLogic = api;
})(typeof window !== 'undefined' ? window : globalThis);
