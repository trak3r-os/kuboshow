'use strict';
/* Pure helpers for the Scenes panel (names, fades, cue order). Tested in ui/test/scenes_logic.test.js. */
const SceneLogic = (() => {
  /* "Scene 3": the first number above the count that no scene already uses. */
  const suggestName = (scenes) => {
    const used = new Set(scenes.map(s => s.name));
    let n = scenes.length + 1;
    while (used.has('Scene ' + n)) n++;
    return 'Scene ' + n;
  };

  /* "Scene 3 copy", "Scene 3 copy 2"... */
  const copyName = (scenes, name) => {
    const used = new Set(scenes.map(s => s.name));
    const stem = name.replace(/ copy( \d+)?$/, '');
    const make = suffix => stem.slice(0, 64 - suffix.length) + suffix;
    let candidate = make(' copy'), n = 2;
    while (used.has(candidate)) candidate = make(' copy ' + n++);
    return candidate;
  };

  const fadeLabel = (fade) => !fade ? 'Cut' : (Math.round(fade * 10) / 10) + ' s fade';

  /* Move one item; returns a new array (the original is untouched). */
  const move = (list, from, to) => {
    const out = list.slice();
    if (from < 0 || from >= out.length) return out;
    const [item] = out.splice(from, 1);
    out.splice(Math.max(0, Math.min(out.length, to)), 0, item);
    return out;
  };

  /* Index of the cue that Go / Next launches: the first one when nothing has run yet, none after the last. */
  const nextCue = (cue, size) => {
    const index = cue == null ? 0 : cue + 1;
    return index < size ? index : null;
  };

  /* Where a dragged row lands: the number of other rows whose vertical centre is above the pointer. */
  const dropIndex = (centers, from, pointerY) => {
    let index = 0;
    centers.forEach((center, i) => { if (i !== from && center < pointerY) index++; });
    return index;
  };

  /* Cue positions (1-based) of each scene, e.g. {A: [1, 3]}. */
  const cuePositions = (cues) => {
    const out = {};
    cues.forEach((name, i) => { (out[name] = out[name] || []).push(i + 1); });
    return out;
  };

  /* Does the scene show a shader (so a shader thumbnail is meaningful)? Otherwise describe the decks. */
  const lookSummary = (scene, labels = {}) => {
    const base = scene.base || {};
    const decks = [base.deckA, base.deckB].filter(Boolean);
    const shaderDeck = decks.includes('neon');
    return { shaderDeck, decks: decks.map(d => labels[d] || d) };
  };

  return { suggestName, copyName, fadeLabel, move, nextCue, dropIndex, cuePositions, lookSummary };
})();
if (typeof module !== 'undefined') module.exports = SceneLogic;
