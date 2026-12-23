// Pure logic of zone frames: what a new frame looks like, the same frame staggered over several zones, and the offset
// contour the editor draws. No DOM here; zone_frame.js calls it and ui/test/frame_logic.test.js covers it.
(() => {
  'use strict';
  const zoneLogic = () => (typeof module !== 'undefined' ? require('./zone_logic.js') : window.ZoneLogic);
  const round = (value, places = 6) => Math.round(value * 10 ** places) / 10 ** places;
  const wrap = value => { const phase = round(((value % 1) + 1) % 1); return phase >= 1 ? 0 : phase; };
  const copy = value => JSON.parse(JSON.stringify(value));
  const close = (a, b) => Math.abs(a - b) < 1e-4;

  const LIGHT_ORDERS = [
    {id: 'together', label: 'Together'},
    {id: 'alternate', label: 'Alternate'},
    {id: 'left', label: 'Left to right'},
    {id: 'centre', label: 'From the centre'},
  ];
  const ACCENTS = ['#4eeaff', '#ff4fa3', '#ffd24f', '#8fe388', '#be9fff'];
  const FILLS = ['color', 'gradient', 'pulse', 'outline'];     // modes that already paint the surface in zone.color
  const MASK_OFFSET = 6;                                       // the whole line outside the dark opening
  const BREATHE = {style: 'breathe', pulse: .85, speed: .3};

  const rgb = hex => [1, 3, 5].map(at => parseInt(hex.slice(at, at + 2), 16));
  const gap = (a, b) => { const other = rgb(b); return Math.hypot(...rgb(a).map((value, i) => value - other[i])); };

  // The zone's own colour over dark or picture content, else the accent furthest from what the zone paints.
  function frameColor(zone) {
    const own = zone.color || '#ffffff';
    if (!FILLS.includes(zone.mode) && Math.max(...rgb(own)) >= 96) return own;
    const painted = ['gradient', 'pulse'].includes(zone.mode) ? [own, zone.color2 || '#000000'] : [own];
    const contrast = accent => Math.min(...painted.map(color => gap(accent, color)));
    return ACCENTS.reduce((best, accent) => contrast(accent) > contrast(best) ? accent : best);
  }

  const defaultFrame = zone => ({color: frameColor(zone), level: 1, offset: zone.mode === 'mask' ? MASK_OFFSET : 0,
    outline: {...zoneLogic().ZONE_NEON}, times: []});

  const steady = outline => outline.style === 'solid' || !(outline.pulse > 0) || !outline.speed;
  // Loops per second as the phase sees them: the pen styles run forwards whatever the sign.
  const pace = outline => ['draw', 'trace'].includes(outline.style) ? Math.abs(outline.speed) : outline.speed;

  // Same windows, apart from when the first one starts.
  const sameRhythm = (a, b) => a.length === b.length && a.every((item, i) =>
    close(item.start - a[0].start, b[i].start - b[0].start) && close(item.end - item.start, b[i].end - b[i].start) &&
    close(item.drawIn, b[i].drawIn) && close(item.drawOut, b[i].drawOut));

  /* Put the frame of zone `source` (or a default one) on the zones `targets`, lit in `order`: the zone of rank r runs
     r * delay seconds late ('alternate': every other one half a loop late). A looping frame steps its phase, keeping
     the source zone as it is; a timed one moves its times, from the earliest start of the set. Zones at the same
     position share a rank. Returns {zones, count, breathing} or {error}. */
  function applyFrames(zones, {source, targets, order = 'together', delay = 0, duration, aspect = 16 / 9}) {
    const group = targets.filter(index => zones[index]);
    if (!group.length) return {error: 'Tick at least one zone.'};
    const stepped = order === 'left' || order === 'centre';
    if (stepped && !(delay >= 0 && delay <= 60)) return {error: 'The delay must be from 0 to 60 seconds.'};
    const own = zones[source]?.frame;
    const base = copy(own || defaultFrame(zones[source] || zones[group[0]]));
    const timed = base.times.length > 0;
    const breathing = !timed && order !== 'together' && steady(base.outline);
    if (breathing) base.outline = {...base.outline, ...BREATHE};
    const ranks = order === 'together' ? new Map(group.map(index => [index, 0])) :
      zoneLogic().rippleRanks(zones, group, stepped ? order : 'left', aspect);
    const step = order === 'alternate' ? .5 / (Math.abs(base.outline.speed) || .5) : stepped ? delay : 0;
    const lag = index => (order === 'alternate' ? ranks.get(index) % 2 : ranks.get(index) || 0) * step;
    if (timed) {
      // Applying again must not push the times later each time: find where the staggered set already starts.
      const first = base.times[0].start, span = (group.length - 1) * Math.max(step, 2);
      const starts = group.map(index => zones[index].frame?.times).filter(times => times?.length &&
        sameRhythm(times, base.times) && first - times[0].start >= 0 && first - times[0].start <= span + 1e-6)
        .map(times => times[0].start);
      const back = first - Math.min(first, ...starts);
      base.times = base.times.map(item => ({...item, start: round(item.start - back), end: round(item.end - back)}));
    }
    const kept = ranks.has(source) ? lag(source) : 0;
    const next = zones.slice();
    for (const index of group) {
      const frame = copy(base);
      if (!own) frame.offset = zones[index].mode === 'mask' ? MASK_OFFSET : 0;
      if (timed) {
        const late = round(lag(index));
        frame.times = frame.times.map(item => ({...item, start: round(item.start + late), end: round(item.end + late)}));
        if (frame.times[frame.times.length - 1].end > duration + 1e-6) {
          return {error: `The frame of "${zones[index].name}" would end after the show. ` +
            'Use a shorter delay or make the show longer.'};
        }
      } else if (order !== 'together') {
        frame.outline.phase = wrap(frame.outline.phase - (lag(index) - kept) * pace(frame.outline));
      }
      next[index] = {...zones[index], frame};
    }
    return {zones: next, count: group.length, breathing};
  }

  function removeFrames(zones, targets) {
    let count = 0;
    const next = zones.map((zone, index) => {
      if (!targets.includes(index) || !zone.frame) return zone;
      const {frame, ...rest} = zone;
      count++;
      return rest;
    });
    return {zones: next, count};
  }

  // A polygon moved `distance` outwards (negative inwards), each corner along its mitre. Isotropic coordinates with y
  // down. Sharp corners are clamped, and a large inward move may cross itself: enough for a picture in the editor.
  function offsetPoints(points, distance) {
    const n = points.length;
    const turn = points.reduce((sum, [x, y], i) => sum + x * points[(i + 1) % n][1] - points[(i + 1) % n][0] * y, 0) < 0 ? -1 : 1;
    const normals = points.map(([x, y], i) => {
      const [bx, by] = points[(i + 1) % n];
      const length = Math.hypot(bx - x, by - y) || 1;
      return [turn * (by - y) / length, -turn * (bx - x) / length];
    });
    return points.map(([x, y], i) => {
      const [ax, ay] = normals[(i + n - 1) % n], [bx, by] = normals[i];
      const reach = distance / Math.max(.25, 1 + ax * bx + ay * by);
      return [x + (ax + bx) * reach, y + (ay + by) * reach];
    });
  }

  const api = {LIGHT_ORDERS, frameColor, defaultFrame, applyFrames, removeFrames, offsetPoints};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.FrameLogic = api;
})();
