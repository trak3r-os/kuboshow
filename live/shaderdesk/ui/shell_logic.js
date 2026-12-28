/* shell_logic.js — pure logic of the application shell (rail grouping, project names, unsaved changes, palette
   search). No DOM here, so it can be tested with `node --test ui/test/shell_logic.test.js`. */
const ShellLogic = (() => {
  /* The rail follows the job to do. `advanced` groups only appear with "Show advanced panels". Panels that are
     not listed here (a new panel from another file) fall into the last group, so nothing is ever unreachable. */
  const RAIL_GROUPS = [
    { id: 'start', label: 'Start', panels: ['play', 'guide'] },
    { id: 'build', label: 'Build', panels: ['mesa', 'scenes', 'proj', 'timeline', 'lib'] },
    { id: 'connect', label: 'Connect', panels: ['launchpad', 'inputs', 'devices', 'camera', 'amiga'] },
    { id: 'live', label: 'Live', advanced: true, panels: ['workspace', 'clips', 'morph', 'macros', 'event'] },
    { id: 'advanced', label: 'Advanced', advanced: true, panels: ['layers', 'song', 'tempo', 'arrangement', 'triggers'] },
  ];
  const BASIC = ['play', 'guide', 'mesa', 'scenes', 'proj', 'timeline', 'inputs', 'lib', 'devices', 'launchpad', 'camera', 'amiga'];

  /* panels: [{id, order}] → [{id, label, advanced, ids:[...]}] (empty groups dropped), in rail order. */
  const railLayout = panels => {
    const known = new Set(RAIL_GROUPS.flatMap(g => g.panels));
    const byOrder = [...panels].sort((a, b) => (a.order || 0) - (b.order || 0));
    const present = new Set(panels.map(p => p.id));
    const groups = RAIL_GROUPS.map(g => ({
      id: g.id, label: g.label, advanced: !!g.advanced,
      ids: g.panels.filter(id => present.has(id)),
    }));
    const last = groups[groups.length - 1];
    for (const p of byOrder) if (!known.has(p.id)) last.ids.push(p.id);
    return groups.filter(g => g.ids.length);
  };

  /* Same two rules as the server (`_safe_name`) and the wizard: not empty, <= max chars, no / or \ or control. */
  const validName = (text, max = 96) => {
    if (typeof text !== 'string') return '';
    const trimmed = text.trim();
    if (!trimmed || trimmed.length > max || trimmed === '.' || trimmed === '..') return '';
    for (const char of trimmed) {
      const code = char.charCodeAt(0);
      if (code < 32 || code === 127 || char === '/' || char === '\\') return '';
    }
    return trimmed;
  };
  const nameProblem = (text, max = 96) => {
    if (validName(text, max)) return '';
    if (typeof text === 'string' && text.trim().length > max) return 'Use at most ' + max + ' characters.';
    return 'Give it a name without / or \\ characters.';
  };

  /* A fingerprint of the show document that ignores what is not saved with a project (blackout) and what only moving
     through the show changed: `moved` is state.moved, the values the document had before scenes were launched over
     it (null: it had none), and `overlay` is state.movedOverlay, [the text and logo it had before] or null. */
  const fingerprint = (show, moved, overlay) => {
    if (!show || typeof show !== 'object') return '';
    const copy = Object.assign({}, show);
    delete copy.blackout;
    if (overlay) { copy.overlay = overlay[0]; if (!overlay[0]) delete copy.overlay; }
    if (copy.base && typeof copy.base === 'object') {
      const base = Object.assign({}, copy.base, moved);
      delete base.blackout;
      copy.base = Object.fromEntries(Object.keys(base).sort().filter(key => base[key] !== null).map(key => [key, base[key]]));
    }
    return JSON.stringify(copy);
  };
  /* Short, storable digest of a fingerprint (djb2 + length). */
  const digest = text => {
    let h = 5381;
    for (let i = 0; i < text.length; i++) h = ((h << 5) + h + text.charCodeAt(i)) | 0;
    return (h >>> 0).toString(36) + '.' + text.length.toString(36);
  };

  /* status of the project for the header.
     name: show name; projects: saved names; baseline: fingerprint/digest at last save/load or null; current: now. */
  const saveStatus = ({ name, projects, baseline, current }) => {
    const saved = Array.isArray(projects) && projects.includes(name);
    const changed = baseline !== null && baseline !== undefined && baseline !== current;
    if (!name || name === 'Untitled') return changed ? 'unsaved' : 'new';
    if (!saved) return 'unsaved';
    return changed ? 'dirty' : 'saved';
  };
  const STATUS_TEXT = {
    new: 'New show', unsaved: 'Not saved yet', dirty: 'Unsaved changes', saved: 'All changes saved',
  };

  /* ---- palette search ---- */
  const fold = text => String(text || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const subsequence = (needle, hay) => {
    let i = 0;
    for (const ch of hay) if (ch === needle[i] && ++i === needle.length) return true;
    return false;
  };
  /* lower is better; -1 = no match. */
  const scoreToken = (token, title, extra) => {
    if (title.startsWith(token)) return 0;
    if (title.split(/[^a-z0-9]+/).some(w => w.startsWith(token))) return 1;
    if (title.includes(token)) return 2;
    if (extra.includes(token)) return 3;
    if (token.length >= 3 && subsequence(token, title)) return 4;
    return -1;
  };
  /* items: [{title, keywords?, ...}]. Returns the matching items, best first (stable for equal scores). */
  const search = (items, query, limit = 50) => {
    const tokens = fold(query).split(/\s+/).filter(Boolean);
    if (!tokens.length) return items.slice(0, limit);
    const scored = [];
    items.forEach((item, index) => {
      const title = fold(item.title), extra = fold([item.group, item.keywords].filter(Boolean).join(' '));
      let total = 0;
      for (const token of tokens) {
        const s = scoreToken(token, title, extra);
        if (s < 0) { total = -1; break; }
        total += s;
      }
      if (total >= 0) scored.push([total, index, item]);
    });
    scored.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    return scored.slice(0, limit).map(entry => entry[2]);
  };

  return { RAIL_GROUPS, BASIC, railLayout, validName, nameProblem, fingerprint, digest, saveStatus, STATUS_TEXT, search };
})();
if (typeof module !== 'undefined') module.exports = ShellLogic;
