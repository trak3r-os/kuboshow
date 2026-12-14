// Pure logic of the Projection zone editor: ready-made shapes, act presets, act dragging, zone list helpers and
// the "zone budget" hint. No DOM here; the editors (projection_zones.js, zone_acts.js) call it and
// ui/test/zone_logic.test.js covers it.
(() => {
  'use strict';
  const round = (value, places = 4) => Math.round(value * 10 ** places) / 10 ** places;
  const clamp = (value, lo, hi) => Math.max(lo, Math.min(hi, value));
  const snap = value => Math.round(value * 100) / 100;
  const EPS = 1e-9;
  const MAX_ACTS = 48;
  const MAX_ZONES = 16;
  const SHADER_LIMIT = 4;

  // ---- ready-made contours (normalised coordinates, canvas aspect = width / height) ----
  const SHAPES = [
    {id: 'rectangle', label: 'Rectangle', hint: 'Walls, doors, screens.'},
    {id: 'rounded', label: 'Rounded panel', hint: 'Signs and soft corners.'},
    {id: 'hexagon', label: 'Hexagon', hint: 'Tiles and light panels.'},
    {id: 'triangle', label: 'Triangle', hint: 'Gables and roofs.'},
    {id: 'circle', label: 'Circle', hint: 'Round windows, domes.'},
    {id: 'full', label: 'Full screen', hint: 'The whole projector image.'},
  ];

  function shapePoints(kind, {aspect = 16 / 9, count = 0} = {}) {
    const shift = kind === 'full' ? 0 : (count % 5) * 0.035;   // new shapes cascade instead of stacking exactly
    let points;
    if (kind === 'full') points = [[0, 0], [1, 0], [1, 1], [0, 1]];
    else if (kind === 'triangle') points = [[.5, .2], [.78, .75], [.22, .75]];
    else if (kind === 'rounded') {
      const rx = Math.min(.12, .08 / aspect);
      points = [];
      for (const [cx, cy, start] of [[.2+rx,.33,2],[.8-rx,.33,3],[.8-rx,.67,0],[.2+rx,.67,1]]) {
        for (let i=0; i<=3; i++) {
          const a = (start + i/3) * Math.PI/2;
          points.push([cx + rx*Math.cos(a), cy + .08*Math.sin(a)]);
        }
      }
    } else if (kind === 'circle' || kind === 'hexagon') {
      const ry = .3, rx = Math.min(.45, ry / aspect);
      const length = kind === 'circle' ? 12 : 6;
      points = Array.from({length}, (_, i) => {
        const angle = -Math.PI / 2 + i * Math.PI * 2 / length;
        return [.5 + rx * Math.cos(angle), .5 + ry * Math.sin(angle)];
      });
    } else points = [[.2, .25], [.8, .25], [.8, .75], [.2, .75]];
    return points.map(([x, y]) => [round(clamp(x + shift, 0, 1)), round(clamp(y + shift, 0, 1))]);
  }

  function boundsOf(points) {
    const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
    return {left: Math.min(...xs), top: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys)};
  }
  const areaOf = points => {
    const box = boundsOf(points);
    return (box.right - box.left) * (box.bottom - box.top);
  };

  // ---- zone list ----
  function uniqueName(names, base, max = 32) {
    const taken = new Set(names);
    const stem = base.slice(0, max);
    if (!taken.has(stem)) return stem;
    for (let n = 2; n < 1000; n++) {
      const suffix = ' ' + n;
      const name = base.slice(0, max - suffix.length) + suffix;
      if (!taken.has(name)) return name;
    }
    return stem;
  }

  function duplicateZone(zones, index) {
    if (zones.length >= MAX_ZONES || !zones[index]) return null;
    const source = zones[index];
    const box = boundsOf(source.points);
    const dx = box.right + .04 <= 1 ? .04 : -.04, dy = box.bottom + .04 <= 1 ? .04 : -.04;
    const copy = JSON.parse(JSON.stringify(source));
    copy.name = uniqueName(zones.map(z => z.name), source.name.slice(0, 27) + ' copy');
    copy.points = source.points.map(([x, y]) => [round(clamp(x + dx, 0, 1)), round(clamp(y + dy, 0, 1))]);
    if (new Set(copy.points.map(p => p.join(','))).size !== copy.points.length) copy.points = source.points;
    return {zones: [...zones.slice(0, index + 1), copy, ...zones.slice(index + 1)], index: index + 1};
  }

  function moveZone(zones, index, step) {
    const target = index + step;
    if (!zones[index] || target < 0 || target >= zones.length) return null;
    const next = zones.slice();
    [next[index], next[target]] = [next[target], next[index]];
    return {zones: next, index: target};
  }

  // ---- zone budget (from the manual: "Zone budget on the Pi"; only data the UI already has) ----
  const HEAVY_OUTLINE = new Set(['lightning', 'echo']);

  function budget(zones) {
    const live = zones.filter(zone => zone.enabled !== false && zone.mode !== 'mask');
    const shaderZones = live.filter(zone => zone.mode === 'shader');
    const shaderActs = live.reduce((sum, zone) => sum + (zone.acts || []).filter(act => act.content === 'shader').length, 0);
    const outlines = live.filter(zone => zone.mode === 'outline');
    const notes = [];
    const used = shaderZones.length;
    if (used >= SHADER_LIMIT) {
      notes.push(`${used} shader zones is the maximum, and each one costs frame time. On the Pi, keep to 3 with light shaders.`);
    } else if (used === 3) {
      notes.push('3 shader zones is about 31 ms per frame on the Pi: still smooth, but there is no room for more.');
    }
    const bigShaders = shaderZones.filter(zone => areaOf(zone.points) > .5);
    if (bigShaders.length && used >= 2) {
      notes.push('Several shader zones, one of them large: a large shader zone costs in proportion to its size. Make them smaller or use fewer.');
    }
    if (shaderActs && used + shaderActs > SHADER_LIMIT) {
      notes.push(`Shader acts count too: only ${SHADER_LIMIT} different shader renders run at once, the rest stay dark.`);
    }
    const heavy = outlines.filter(zone => {
      const style = {halo: 0, ...(zone.outline || {})};
      return HEAVY_OUTLINE.has(style.style) && style.halo > 20 && areaOf(zone.points) > .25;
    });
    if (heavy.length) {
      notes.push('A large lightning or echo outline with a big halo is over budget on the Pi (about 47 ms). Reduce the halo or use Chase or Solid.');
    }
    if (used >= 2 && outlines.length >= 4) {
      notes.push('2 or more shader zones plus 4 outlines is about 43 ms on the Pi, over budget. Expect a lower frame rate.');
    }
    return {level: notes.length ? 'warn' : 'ok', notes, shaderZones: used, shaderLimit: SHADER_LIMIT};
  }

  // ---- acts ----
  const PRESETS = [
    {id: 'fade-in', label: 'Fade in', hint: 'Starts dark and fades up to the normal content (2 s).'},
    {id: 'fade-out', label: 'Fade out', hint: 'Fades to black and stays dark until the next act or the end of the show.'},
    {id: 'show', label: 'Show from A to B', hint: 'Shows a colour for a few seconds, fading in and out. Then pick its content.'},
    {id: 'outline', label: 'Animated outline', hint: 'Draws a glowing line around the zone for a few seconds.'},
    {id: 'dark', label: 'Go dark', hint: 'Blacks the zone out for 2 seconds.'},
    {id: 'crossfade', label: 'Cross-fade to next', hint: 'Adds an act right after the selected one and dissolves into it.'},
  ];
  const ACCENTS = ['#ff4fa3', '#4eeaff', '#ffb347', '#8fe388', '#be9fff'];

  const baseAct = (name, start, end, content, extra = {}) => ({
    name, start: snap(start), end: snap(end), content, media: '', color: '#ffffff', fit: 'contain',
    fadeIn: 0, fadeOut: 0, offset: 0, speed: 1, motion: [], ...extra,
  });

  // Free time at or after `from`: [start, end] with end limited by the next act, the show and `max` length.
  function freeSlot(acts, from, duration, max) {
    let start = snap(Math.max(0, from));
    for (const act of acts) if (act.end > start + EPS && act.start <= start + EPS) start = act.end;
    if (start >= duration - .09) return null;
    const next = acts.find(act => act.start > start + EPS);
    const end = Math.min(duration, next ? next.start : duration, start + max);
    return end - start >= .1 ? [start, snap(end)] : null;
  }

  function buildAct(id, {playhead = 0, duration, acts = [], selectedStart = null, color = '#ffffff'}) {
    if (acts.length >= MAX_ACTS) return {error: 'This zone already has the maximum number of acts.'};
    const stamp = () => acts.length + 1;
    const where = (max, from = playhead) => freeSlot(acts, from, duration, max) || freeSlot(acts, 0, duration, max);
    const none = {error: 'No free time at the playhead. Move the playhead to a gap or make the show longer.'};
    let act;
    if (id === 'fade-in') {
      const slot = where(2); if (!slot) return none;
      const length = slot[1] - slot[0];
      act = baseAct('Fade in', slot[0], slot[1], 'black', {fadeOut: snap(length)});
    } else if (id === 'fade-out') {
      const slot = where(1e9); if (!slot) return none;
      act = baseAct('Fade out', slot[0], slot[1], 'black', {fadeIn: snap(Math.min(2, slot[1] - slot[0]))});
    } else if (id === 'show' || id === 'outline') {
      const slot = where(4); if (!slot) return none;
      const length = slot[1] - slot[0], fade = snap(Math.min(.5, length / 2));
      act = baseAct(id === 'show' ? 'Show ' + stamp() : 'Outline ' + stamp(), slot[0], slot[1],
        id === 'show' ? 'solid' : 'outline', {color, fadeIn: fade, fadeOut: fade,
          ...(id === 'outline' ? {outline: {...ZONE_NEON}} : {})});
    } else if (id === 'dark') {
      const slot = where(2); if (!slot) return none;
      const fade = snap(Math.min(.3, (slot[1] - slot[0]) / 2));
      act = baseAct('Dark', slot[0], slot[1], 'black', {fadeIn: fade, fadeOut: fade});
    } else if (id === 'crossfade') {
      if (!acts.length) return {error: 'Add an act first, then cross-fade into the next one.'};
      const before = acts.find(item => item.start === selectedStart) ||
        acts.filter(item => item.end <= playhead + EPS).pop() || acts[acts.length - 1];
      const slot = freeSlot(acts, before.end, duration, 4);
      if (!slot || Math.abs(slot[0] - before.end) > EPS) return {error: 'There is no free time right after that act.'};
      const length = slot[1] - slot[0];
      const tint = ACCENTS.find(accent => accent !== before.color) || ACCENTS[0];
      act = baseAct('Cross-fade ' + stamp(), slot[0], slot[1], 'solid',
        {color: tint, crossfade: snap(Math.min(1, length / 2))});
    } else return {error: 'Unknown preset.'};
    return {acts: [...acts, act].sort((a, b) => a.start - b.start), select: act.start, act};
  }

  const ZONE_NEON = {style: 'chase', width: 4, halo: 20, glow: .65, pulse: .9, speed: .45, length: .22, phase: 0, count: 8, hold: .1};

  // Re-fit an act after its times changed: shrink fades and drop motion keys that fall outside, keep crossfades only
  // while the act still touches the previous one.
  function fitAct(act, previous) {
    const length = act.end - act.start;
    let crossfade = act.crossfade || 0;
    if (crossfade && (!previous || Math.abs(act.start - previous.end) > 1e-6)) crossfade = 0;
    crossfade = Math.min(crossfade, length);
    let fadeIn = Math.min(act.fadeIn, length);
    let fadeOut = Math.min(act.fadeOut, length);
    if (Math.max(fadeIn, crossfade) + fadeOut > length + EPS) {
      fadeOut = Math.max(0, length - Math.max(fadeIn, crossfade));
      if (Math.max(fadeIn, crossfade) + fadeOut > length + EPS) { fadeIn = Math.min(fadeIn, length); crossfade = Math.min(crossfade, length); }
    }
    const next = {...act, fadeIn: snap(fadeIn), fadeOut: snap(fadeOut),
      motion: act.motion.filter(key => key.t <= length + EPS)};
    if (crossfade) next.crossfade = snap(crossfade); else delete next.crossfade;
    return next;
  }

  // Drag an act bar: mode 'move' keeps its length, 'start' / 'end' resize it. Times are clamped between the
  // neighbours and the show, and rounded to `step` seconds. Returns {acts, select} or null when nothing changes.
  function dragAct(acts, index, mode, time, duration, step = .05, minLength = .1) {
    const act = acts[index];
    if (!act) return null;
    const before = acts[index - 1], after = acts[index + 1];
    const lo = before ? before.end : 0, hi = after ? after.start : duration;
    const round1 = value => Math.round(value / step) * step;
    let start = act.start, end = act.end;
    if (mode === 'move') {
      const length = act.end - act.start;
      start = clamp(round1(time), lo, hi - length);
      end = start + length;
    } else if (mode === 'start') start = clamp(round1(time), lo, act.end - minLength);
    else end = clamp(round1(time), act.start + minLength, hi);
    start = snap(start); end = snap(end);
    if (start === act.start && end === act.end) return null;
    const next = acts.slice();
    next[index] = fitAct({...act, start, end}, before);
    if (after && after.crossfade) next[index + 1] = fitAct(after, next[index]);
    return {acts: next, select: start};
  }

  function withMedia(zone, item, playhead, duration) {
    if (zone.mode === 'mask') return {error: 'A mask stays dark. Choose a lit zone.'};
    const acts = zone.acts || [];
    if (item.content === 'shader') return {...zone, mode:'shader', shader:item.media, outline:undefined};
    const slot = freeSlot(acts, playhead, duration, duration);
    if (!slot || acts.length >= MAX_ACTS) return {error: 'No free time left. Edit the existing acts in Animate.'};
    const act = baseAct(item.label.slice(0,48), slot[0], slot[1], item.content, {media:item.media, fit:'cover'});
    return {...zone, acts:[...acts, act].sort((a,b) => a.start-b.start)};
  }

  // Use only enabled zones already in the requested mode. Keep unrelated surfaces untouched.
  function distribute(zones, mode) {
    const group = zones.filter(z => z.enabled && z.mode === mode);
    if (group.length < 2) return null;
    const box = boundsOf(group.flatMap(z => z.points));
    const dx = box.right - box.left, dy = box.bottom - box.top;
    return zones.map(zone => {
      const index = group.indexOf(zone);
      if (index < 0) return zone;
      if (mode === 'pulse') return {...zone, period:group[0].period, phase:(1-index/group.length)%1};
      const b = boundsOf(zone.points);
      const x = (b.left-box.left)/dx, y = (b.top-box.top)/dy;
      return {...zone, source:{x, y, w:Math.min(1-x, (b.right-b.left)/dx), h:Math.min(1-y, (b.bottom-b.top)/dy)}};
    });
  }

  const api = {
    withMedia, distribute,
    SHAPES, PRESETS, SHADER_LIMIT, MAX_ZONES, ZONE_NEON, shapePoints, boundsOf, areaOf, uniqueName, duplicateZone,
    moveZone, budget, buildAct, dragAct, fitAct, freeSlot,
  };
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.ZoneLogic = api;
})();
