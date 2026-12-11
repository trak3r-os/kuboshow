'use strict';
const WizardLogic = (() => {
  const blankShow = (name, show, keep) => {
    const result = { name, duration: 60 };
    if (keep) {
      if (show.quality) result.quality = { ...show.quality };
      if (show.outputs) result.outputs = show.outputs.map(({ zones, ...rest }) => ({ ...rest }));
    }
    return result;
  };

  const progress = (state, ack) => {
    const { show = {}, projects = [] } = state;
    const { name, scenes = [], cues = [], tracks = [], outputs = [] } = show;
    const hasZones = outputs.some(output => output.zones && output.zones.length > 0);
    const hasActs = outputs.some(output => output.zones && output.zones.some(zone => zone.acts && zone.acts.length > 0));
    const hasTracks = tracks.length > 0;
    const hasName = name && name !== 'Untitled';
    const hasFit = ack && ack.fit;
    const hasNoZones = ack && ack.noZones;
    const hasSkipAnimate = ack && ack.skipAnimate;
    const hasSave = projects.includes(name) && name;

    return [
      { id: 'event', done: Boolean(hasName), optional: false },
      { id: 'projector', done: Boolean(hasFit), optional: false },
      { id: 'zones', done: Boolean(hasZones || hasNoZones), optional: false },
      { id: 'looks', done: Boolean(scenes.length > 0), optional: false },
      { id: 'animate', done: Boolean(hasTracks || hasActs || hasSkipAnimate), optional: true },
      { id: 'save', done: Boolean(hasSave), optional: false },
    ];
  };

  const firstOpen = progress => {
    for (const step of progress) {
      if (!step.done) return step.id;
    }
    return null;
  };

  /* Id of the step after `id`, or null at the end. */
  const nextStep = (progress, id) => {
    const index = progress.findIndex(step => step.id === id);
    return index >= 0 && index + 1 < progress.length ? progress[index + 1].id : null;
  };

  /* Which step should be open after the state changed. The open step that has just become done hands over to the
     next step after it that is not done; if there is none the step stays open. Anything else keeps the choice.
     Steps in `stay` never hand over by themselves (the user may want to add more, e.g. several scenes). */
  const advance = (before, now, openId, stay = []) => {
    if (!before || !openId || stay.includes(openId)) return openId;
    const was = before.find(step => step.id === openId);
    const index = now.findIndex(step => step.id === openId);
    if (!was || index < 0 || was.done || !now[index].done) return openId;
    const following = now.slice(index + 1).find(step => !step.done);
    return following ? following.id : openId;
  };

  /* "3 of 5 done · animation optional" (animation is the only optional step) */
  const progressText = progress => {
    const required = progress.filter(step => !step.optional);
    const done = required.filter(step => step.done).length;
    const animation = progress.find(step => step.optional);
    let text = `${done} of ${required.length} done`;
    if (done === required.length) text += ' · ready to perform';
    if (animation && !animation.done) text += ' · animation optional';
    return text;
  };

  const plural = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;

  /* "main · whole canvas", "left · part of the canvas · off" */
  const describeOutput = output => {
    const region = output.region || {};
    const whole = !region || ((region.x || 0) === 0 && (region.y || 0) === 0 && (region.w ?? 1) === 1 && (region.h ?? 1) === 1);
    return [output.name || 'output', whole ? 'whole canvas' : 'part of the canvas', output.enabled === false ? 'off' : null]
      .filter(Boolean).join(' · ');
  };

  /* One line per step saying what was chosen, shown when the step is collapsed. */
  const summaries = (state, ack) => {
    const { show = {}, projects = [] } = state || {};
    const outputs = show.outputs || [];
    const zones = outputs.reduce((n, output) => n + (output.zones || []).length, 0);
    const tracks = (show.tracks || []).length;
    const acts = outputs.reduce((n, output) => n + (output.zones || []).reduce((m, zone) => m + (zone.acts || []).length, 0), 0);
    const scenes = (show.scenes || []).length;
    const cues = (show.cues || []).length;
    let animate = 'Skipped';
    if (tracks || acts) animate = [tracks ? plural(tracks, 'track') : null, acts ? plural(acts, 'zone act') : null].filter(Boolean).join(', ');
    return {
      event: `Event: "${show.name}"`,
      projector: `${plural(outputs.length, 'output')}, fills the screen`,
      zones: zones ? plural(zones, 'zone') : 'No zones, whole screen',
      looks: `${plural(scenes, 'scene')}, ${plural(cues, 'cue')}`,
      animate,
      save: projects.includes(show.name) ? `Saved as "${show.name}"` : 'Not saved yet',
    };
  };

  /* Shaders matching a search (every word in id, title or author), at most `limit` of them; `total` counts all matches. */
  const matchShaders = (shaders, query, limit) => {
    const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
    const all = (shaders || []).filter(shader => {
      const text = `${shader.title || ''} ${shader.id || ''} ${shader.author || ''}`.toLowerCase();
      return words.every(word => text.includes(word));
    });
    return { items: all.slice(0, Math.max(0, limit)), total: all.length };
  };

  const sceneName = scenes => {
    if (!scenes) return 'Scene 1';
    const used = new Set(scenes.map(scene => scene.name));
    for (let i = 1; ; i++) {
      const name = `Scene ${i}`;
      if (!used.has(name)) return name;
    }
  };

  const validName = (text, max) => {
    if (typeof text !== 'string') return '';
    const trimmed = text.trim();
    if (!trimmed || trimmed.length > max) return '';
    for (const char of trimmed) {
      const code = char.charCodeAt(0);
      if (code < 32 || code === 127 || char === '/' || char === '\\') return '';
    }
    return trimmed;
  };

  const moveCue = (cues, index, offset) => {
    if (index < 0 || index >= cues.length) return [...cues];
    if (offset === 0) return cues.filter((_, i) => i !== index);
    const newIndex = index + offset;
    if (newIndex < 0 || newIndex >= cues.length) return [...cues];
    const newCues = [...cues];
    [newCues[index], newCues[newIndex]] = [newCues[newIndex], newCues[index]];
    return newCues;
  };

  return { blankShow, progress, firstOpen, nextStep, advance, progressText, describeOutput, summaries, matchShaders, sceneName, validName, moveCue };
})();
if (typeof module !== 'undefined') module.exports = WizardLogic;
