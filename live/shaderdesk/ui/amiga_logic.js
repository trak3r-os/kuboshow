'use strict';
/* ui/amiga_logic.js - pure rules of the Amiga panel: what to say about the connection, and how the scenes and links of
   the show change. No DOM here: `node --test ui/test/amiga_logic.test.js`. */
const AmigaLogic = (() => {
  const plural = (n, one, many) => n + ' ' + (n === 1 ? one : many);

  /* The status card: { dot: 'ok'|'busy'|'err'|'', title, sub }. */
  function headline(s) {
    if (!s) return { dot: 'busy', title: 'Looking…', sub: '' };
    if (!s.enabled) return { dot: '', title: 'Not connected', sub: 'Start DemoConfig on the Amiga, type its address and switch it on.' };
    if (!s.online) {
      if (!s.error) return { dot: 'busy', title: 'Connecting to ' + s.host + '…', sub: '' };
      return { dot: 'err', title: 'The Amiga does not answer', sub: s.error + (s.waiting ? '. The last effect you asked for will play when it is back.' : '. The show goes on without it.') };
    }
    const n = s.now || {};
    if (n.stopped) return { dot: 'err', title: (n.effect || 'The effect') + ' stopped', sub: (n.line ? 'Line ' + n.line + ': ' : '') + (n.error || '') };
    return { dot: 'ok', title: 'Playing ' + (n.effect || '…'), sub: n.paused ? 'Paused' : plural(n.fps || 0, 'frame', 'frames') + ' per second' };
  }

  /* Letters the Amiga cannot draw (its fonts are Latin-1); they would show as "?". */
  const missingLetters = text => [...new Set([...String(text || '')].filter(c => c.codePointAt(0) > 255))];

  const config = show => {
    const a = (show && show.amiga) || {};
    return { scenes: Object.assign({}, a.scenes), links: (a.links || []).map(l => Object.assign({}, l)) };
  };
  const linkFor = (show, param) => config(show).links.find(l => l.param === param) || null;

  /* Each returns the whole new {scenes, links} to send. */
  function withLink(show, param, source, low = 0, high = 1) {
    const c = config(show);
    const i = c.links.findIndex(l => l.param === param);
    if (!source) { if (i >= 0) c.links.splice(i, 1); return c; }
    const link = { source, param, low, high };
    if (i >= 0) c.links[i] = link; else c.links.push(link);
    return c;
  }
  function withScene(show, name, change) {
    const c = config(show), cue = Object.assign({}, c.scenes[name]);
    for (const [k, v] of Object.entries(change || {})) if (v === '' || v == null) delete cue[k]; else cue[k] = v;
    if (change && 'effect' in change && change.effect !== (c.scenes[name] || {}).effect && !('params' in change)) delete cue.params;
    if (!change || !Object.keys(cue).length) delete c.scenes[name]; else c.scenes[name] = cue;
    return c;
  }

  /* What is on the Amiga now, as the cue of a scene. */
  function snapshot(s) {
    if (!s || !s.now || !s.now.effect) return null;
    const cue = { effect: s.now.effect, speed: s.now.speed, params: Object.fromEntries((s.params || []).slice(0, 16).map(p => [p.name, p.value])) };
    if (s.now.text) cue.text = s.now.text;
    return cue;
  }
  function describe(cue) {
    if (!cue) return 'Leaves the Amiga as it is';
    const parts = [];
    if (cue.effect) parts.push('plays ' + cue.effect);
    if (cue.params && Object.keys(cue.params).length) parts.push(plural(Object.keys(cue.params).length, 'control', 'controls') + ' set');
    if (cue.speed != null) parts.push('speed ' + cue.speed + '%');
    if (cue.text) parts.push('text “' + (cue.text.length > 30 ? cue.text.slice(0, 29) + '…' : cue.text) + '”');
    const text = parts.join(', ');
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  const COMMON = ['audio.beat', 'audio.bass', 'audio.mid', 'audio.high', 'audio.level', 'clock.beat', 'clock.phase.4', 'lfo.1', 'lfo.2'];
  /* Sources to offer for a link: what is sending now, the usual ones, and the one in use even if it is silent. */
  function sources(live, current) {
    const now = [...(live || [])].sort(new Intl.Collator('en', { numeric: true }).compare);
    const rest = COMMON.filter(s => !now.includes(s));
    if (current && !now.includes(current) && !rest.includes(current)) rest.unshift(current);
    return { now, rest };
  }

  return { headline, missingLetters, config, linkFor, withLink, withScene, snapshot, describe, sources };
})();
if (typeof module !== 'undefined') module.exports = AmigaLogic;
