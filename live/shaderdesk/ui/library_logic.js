'use strict';
/* Pure helpers for the Library panel (shader filtering, favourites, show contents). Tested in ui/test/library_logic.test.js. */
const LibraryLogic = (() => {
  const isCommercial = (note) => {
    const n = String(note || '').toLowerCase();
    if (!n || n.includes('nc') || n.includes('non-commercial') || n.includes('no comercial')) return false;
    return n.includes('mit') || n.includes('cc0') || n.includes('public domain');
  };

  /* A repository shader with no frame rate measured on the Pi. "Measured only" hides these, never your imports. */
  const isUnmeasured = s => s.measured === false && !s.user;

  /* Filter by text (title or author), cost, licence, favourites, "names its knobs", measured and imported;
     favourites come first, order is otherwise kept. */
  const filterShaders = (shaders, { q = '', cost = '', license = '', favOnly = false, favs = new Set(), knobsOnly = false,
    measuredOnly = false, userOnly = false } = {}) => {
    const needle = q.trim().toLowerCase();
    const hits = shaders.filter(s => {
      if (measuredOnly && isUnmeasured(s)) return false;
      if (userOnly && !s.user) return false;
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

  /* The chips that say a shader has no measurement: [{text, title}], empty for a measured one. */
  const measureChips = s => {
    if (!s || s.measured !== false) return [];
    const chips = [{ text: 'Not measured on the Pi', title: s.note || 'No frame rate has been measured for it on the Raspberry Pi. Try it before the show.' }];
    if (Number.isFinite(s.gpu_ms)) {
      const ms = s.gpu_ms.toLocaleString('en', { maximumFractionDigits: 1 });
      chips.push({ text: `Pi GPU test: ${ms} ms at 640x360`, title: s.note || 'Time of one frame in a GPU test on the Pi' });
    }
    return chips;
  };

  /* Import: the same size limit as shader_import.MAX_SOURCE_BYTES. */
  const MAX_SHADER_BYTES = 128 * 1024;
  const SHADER_FILES = '.glsl,.frag,.fs,.txt';
  const titleFromFile = name => String(name || '').replace(/\.[^.]*$/, '').replace(/[_-]+/g, ' ').trim().slice(0, 80);
  /* What stops an import before it is sent, '' when nothing does. */
  const importProblem = (code, title) => {
    if (!String(code || '').trim()) return 'Paste the code or choose a file.';
    if (new TextEncoder().encode(code).length > MAX_SHADER_BYTES) return 'The shader is larger than 128 KB.';
    if (!String(title || '').trim()) return 'Give the shader a title.';
    return '';
  };

  /* Comparable signature of the parts of a show that a project stores (ignores live position, blackout...). */
  const signature = (show) => show ? JSON.stringify(show) : '';

  return { isCommercial, isUnmeasured, filterShaders, countByCost, hasContent, replacesText, nextChunk, signature,
    measureChips, MAX_SHADER_BYTES, SHADER_FILES, titleFromFile, importProblem };
})();
if (typeof module !== 'undefined') module.exports = LibraryLogic;
