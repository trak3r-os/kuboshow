/* shader_rank.js — the default order of shaders in every chooser (Desk picker, Library, Create event), plus the
   knob names a shader declares. Pure functions; the choosers keep their own pinned items (current, recent,
   favourites) and filters on top of this order. Tested in ui/test/shader_rank.test.js. */
(function (root) {
  'use strict';

  const MADE_HERE = 'kuboshow';
  const COST_ORDER = { low: 0, medium: 1, high: 2 };
  const KNOBS = ['mando1', 'mando2', 'mando3', 'mando4'];

  /* {mando1: 'Rotation speed', ...} with only the knobs the shader names, first letter capitalised. */
  function knobNames(shader) {
    const out = {};
    const controls = (shader && shader.controls) || {};
    for (const key of KNOBS) {
      const text = typeof controls[key] === 'string' ? controls[key].trim() : '';
      if (text) out[key] = text.charAt(0).toUpperCase() + text.slice(1);
    }
    return out;
  }
  const knobCount = shader => Object.keys(knobNames(shader)).length;
  /* Short badge text for a card, '' when the shader does not name its knobs. */
  const knobBadge = shader => { const n = knobCount(shader); return n ? (n === 1 ? '1 knob' : n + ' knobs') : ''; };
  const madeHere = shader => !!shader && String(shader.author || '').toLowerCase() === MADE_HERE;

  /* Comparator: runnable first, made for this desk, more named knobs, has a thumbnail, lower cost, title, id. */
  function compare(a, b) {
    const by = (x, y) => (x === y ? 0 : x < y ? -1 : 1);
    return by(a.runnable === false ? 1 : 0, b.runnable === false ? 1 : 0)
      || by(madeHere(a) ? 0 : 1, madeHere(b) ? 0 : 1)
      || by(knobCount(b), knobCount(a))
      || by(a.thumbnail ? 0 : 1, b.thumbnail ? 0 : 1)
      || by(COST_ORDER[a.cost] ?? 3, COST_ORDER[b.cost] ?? 3)
      || String(a.title || a.id).localeCompare(String(b.title || b.id))
      || by(String(a.id), String(b.id));
  }
  const sort = shaders => (shaders || []).slice().sort(compare);

  const api = { compare, sort, knobNames, knobCount, knobBadge, madeHere, KNOBS };
  if (typeof module !== 'undefined') module.exports = api;
  else root.ShaderRank = api;
})(typeof window !== 'undefined' ? window : globalThis);
