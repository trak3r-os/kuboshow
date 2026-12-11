'use strict';
/* Pure helpers for the Library panel (shader filtering, favourites, show contents). Tested in ui/test/library_logic.test.js. */
const LibraryLogic = (() => {
  const isCommercial = (note) => {
    const n = String(note || '').toLowerCase();
    if (!n || n.includes('nc') || n.includes('non-commercial') || n.includes('no comercial')) return false;
    return n.includes('mit') || n.includes('cc0') || n.includes('public domain');
  };

  /* Filter by text (title or author), cost, licence, favourites and "names its knobs"; favourites come first, order is otherwise kept. */
  const filterShaders = (shaders, { q = '', cost = '', license = '', favOnly = false, favs = new Set(), knobsOnly = false } = {}) => {
    const needle = q.trim().toLowerCase();
    const hits = shaders.filter(s => {
      if (cost && s.cost !== cost) return false;
      if (license === 'commercial' && !isCommercial(s.license_note)) return false;
      if (favOnly && !favs.has(s.id)) return false;
      if (knobsOnly && !Object.values(s.controls || {}).some(v => v && String(v).trim())) return false;
      if (!needle) return true;
      return String(s.title || '').toLowerCase().includes(needle) || String(s.author || '').toLowerCase().includes(needle)
        || String(s.id || '').toLowerCase().includes(needle);
    });
    return [...hits.filter(s => favs.has(s.id)), ...hits.filter(s => !favs.has(s.id))];
  };

  const countByCost = (shaders) => {
    const out = { low: 0, medium: 0, high: 0 };
    for (const s of shaders) if (s.cost in out) out[s.cost]++;
    return out;
  };

  /* True when the show holds something a Load would throw away. */
  const hasContent = (show) => !!show && ((show.scenes || []).length > 0 || (show.tracks || []).length > 0
    || (show.bindings || []).length > 0 || (show.triggers || []).length > 0
    || (show.outputs || []).some(o => (o.zones || []).length > 0));

  /* One-line description of what a Load would replace, e.g. 'the open show "Gala" (3 scenes)'. */
  const replacesText = (show) => {
    if (!hasContent(show)) return 'the empty show';
    const n = (show.scenes || []).length;
    const name = show.name && show.name !== 'Untitled' ? ` "${show.name}"` : '';
    return `the open show${name}` + (n ? ` (${n} scene${n === 1 ? '' : 's'})` : '');
  };

  /* Chunked rendering: how many cards to show after `shown` + one step, never above `total`. */
  const nextChunk = (shown, total, step = 36) => Math.min(total, shown + step);

  /* Comparable signature of the parts of a show that a project stores (ignores live position, blackout...). */
  const signature = (show) => show ? JSON.stringify(show) : '';

  return { isCommercial, filterShaders, countByCost, hasContent, replacesText, nextChunk, signature };
})();
if (typeof module !== 'undefined') module.exports = LibraryLogic;
