// Pure logic of the frame times in Projection → Zones → Animate: editing and dragging them, and the one-click
// "Frame, then content" sequence. No DOM here; zone_acts.js and zone_frame_times.js call it and
// ui/test/frame_times_logic.test.js covers it. The rules of the server are in zone_frame.py and zone_timeline.py.
(() => {
  'use strict';
  const ZoneLogic = typeof window !== 'undefined' ? window.ZoneLogic : require('./zone_logic.js');
  const FrameLogic = typeof window !== 'undefined' ? window.FrameLogic : require('./frame_logic.js');
  const EPS = 1e-6;
  const snap = value => Math.round(value * 100) / 100;
  const ceil = value => Math.ceil(value * 100 - 1e-6) / 100 + 0;      // + 0: never -0
  const floor = value => Math.floor(value * 100 + 1e-6) / 100;
  const MAX_TIMES = 16, MAX_ACTS = 48, MIN_LENGTH = .1;
  const FULL = 12, SHORTEST = 3;       // the sequence is 12 s long, scaled down to fit, never under 3 s
  // Names of the black acts the sequence makes. A later sequence may cut these (only these) where they are fully dark.
  const DARK = {reveal: 'Dark, then reveal', cover: 'Fade to dark', between: 'Dark between frames'};
  // A steady line with a soft halo: with a chase the drawing and erasing would not be seen.
  const LOOK = {style: 'solid', width: 3, halo: 12, glow: .5, pulse: 0, speed: .5, length: .18, phase: 0, count: 8, hold: .1};

  // The frame "Frame zones" would add (same colour and distance), with the steady look.
  const newFrame = zone => ({...FrameLogic.defaultFrame(zone), outline: {...LOOK}});
  const byStart = (a, b) => a.start - b.start;

  // Latest end of any act or frame time of the whole show: the duration cannot be shorter.
  const lastEnd = outputs => Math.max(0, ...outputs.flatMap(output => (output.zones || []).flatMap(zone =>
    [...(zone.acts || []), ...(zone.frame?.times || [])].map(item => item.end))));

  // ---- frame times ----
  // Shrink draw in and erase in proportion when the frame time became too short for them.
  function fitTime(time) {
    const length = time.end - time.start, drawIn = time.drawIn || 0, drawOut = time.drawOut || 0;
    if (drawIn + drawOut <= length + EPS) return {...time, drawIn, drawOut};
    const k = length / (drawIn + drawOut);
    return {...time, drawIn: floor(drawIn * k), drawOut: floor(drawOut * k)};
  }

  // Drag a frame bar, with the limits and snapping of act bars. Returns {times, select} or null.
  function dragTime(times, index, mode, target, duration, step) {
    const plain = times.map(({start, end}) => ({start, end, fadeIn: 0, fadeOut: 0, motion: []}));
    const result = ZoneLogic.dragAct(plain, index, mode, target, duration, step);
    if (!result) return null;
    const {start, end} = result.acts[index];
    return {times: times.map((time, at) => at === index ? fitTime({...time, start, end}) : time), select: start};
  }

  // First start at or after `after` with `length` seconds free.
  function gap(times, after, length) {
    let start = Math.max(0, ceil(after));
    for (const time of times) {
      if (time.end <= start + EPS) continue;
      if (time.start >= start + length - EPS) break;
      start = ceil(time.end);
    }
    return start;
  }

  function editTime(times, index, change, duration) {
    let next = {...times[index], ...change};
    const length = next.end - next.start;
    if (!(next.start >= 0 && next.end <= duration + EPS)) return {error: 'A frame time must stay inside the show.'};
    if (!(length >= MIN_LENGTH - EPS)) return {error: 'A frame must stay lit for at least 0.1 seconds.'};
    if (times.some((other, at) => at !== index && other.start < next.end - EPS && next.start < other.end - EPS)) {
      return {error: 'Frame times cannot overlap.'};
    }
    if ('start' in change || 'end' in change) next = fitTime(next);
    else if (!(next.drawIn >= 0 && next.drawOut >= 0 && next.drawIn + next.drawOut <= length + EPS)) {
      return {error: 'Draw in and erase together cannot be longer than the frame time.'};
    }
    return {times: times.map((time, at) => at === index ? next : time).sort(byStart), select: next.start};
  }

  function addTime(times, {playhead, duration}) {
    if (times.length >= MAX_TIMES) return {error: `A frame takes up to ${MAX_TIMES} times.`};
    let start = gap(times, playhead, .5);
    if (start + .5 > duration + EPS) start = gap(times, 0, .5);
    if (start + .5 > duration + EPS) return {error: 'No free time for another frame time.'};
    const after = times.find(time => time.start > start + EPS);
    const end = floor(Math.min(duration, after ? after.start : duration, start + 4));
    const draw = floor(Math.min(1, (end - start) / 3));
    return {times: [...times, {start, end, drawIn: draw, drawOut: draw}].sort(byStart), select: start};
  }

  function duplicateTime(times, index, duration) {
    if (times.length >= MAX_TIMES) return {error: `A frame takes up to ${MAX_TIMES} times.`};
    const length = times[index].end - times[index].start;
    const start = gap(times, times[index].end, length);
    if (start + length > duration + EPS) return {error: 'No free time after it. Make the show longer.'};
    const copy = fitTime({...times[index], start, end: snap(start + length)});
    return {times: [...times, copy].sort(byStart), select: start};
  }

  // ---- frame, then content ----
  const ownDark = act => act.content === 'black' && Object.values(DARK).includes(act.name) &&
    !act.crossfade && !act.motion?.length;
  const darkAt = (act, time) => act.start + act.fadeIn - EPS <= time && time <= act.end - act.fadeOut + EPS;
  const actsOf = zone => zone.mode === 'mask' ? [] : zone.acts || [];

  // A clip or picture that fills the whole show makes room: the sequence moves its start.
  const movable = (zone, duration) => !!ZoneLogic.soleMedia(zone) && !!ZoneLogic.fullMedia(zone, duration);

  // Stretches where a sequence cannot go: frame times, the user's acts and the fades of the sequence's own dark acts.
  function taken(zone, duration) {
    const spans = (zone.frame?.times || []).map(time => [time.start, time.end]);
    for (const act of movable(zone, duration) ? [] : actsOf(zone)) {
      if (!ownDark(act)) spans.push([act.start, act.end]);
      else {
        if (act.fadeIn) spans.push([act.start, act.start + act.fadeIn]);
        if (act.fadeOut) spans.push([act.end - act.fadeOut, act.end]);
      }
    }
    return spans.sort((a, b) => a[0] - b[0]);
  }

  // The free stretch at or after `from`, as [start, end].
  function freeAt(spans, from, duration) {
    let start = ceil(Math.max(0, from));
    for (const [a, b] of spans) if (a <= start + EPS && b > start + EPS) start = ceil(b);
    const next = spans.find(([a, b]) => a >= start - EPS && b > start + EPS);
    return [start, floor(Math.min(duration, next ? next[0] : duration))];
  }

  // What stops the sequence on this zone, whatever the time.
  function refusal(zone) {
    if ((zone.frame?.times.length || 0) >= MAX_TIMES) return `"${zone.name}" already has ${MAX_TIMES} frame times.`;
    if (zone.mode !== 'mask' && actsOf(zone).length > MAX_ACTS - 2) return `"${zone.name}" has no room for two more acts.`;
    return '';
  }

  // How much of a free stretch the sequence takes: a clip or a picture plays on to its end.
  const lengthIn = (zone, free) => ZoneLogic.soleMedia(zone) ? free : Math.min(FULL, free);

  // The fields to change on one zone for a sequence from `start` to `start + length` (that stretch must be free).
  function place(zone, start, length, duration) {
    const k = Math.min(1, length / FULL), end = snap(start + length), fade = snap(1.5 * k);
    const time = {start, end, drawIn: snap(2 * k), drawOut: fade};
    const old = zone.frame || newFrame(zone);
    const frame = {...old, level: old.level || 1, times: [...old.times, time].sort(byStart)};
    if (zone.mode === 'mask') return {frame};
    const media = ZoneLogic.soleMedia(zone);
    if (media) {                      // over black already, so it only has to fade in after the frame is drawn
      const rest = movable(zone, duration) ? [] : zone.acts;
      const shown = {...media, start: snap(start + 2.5 * k), end, fadeIn: fade, fadeOut: fade};
      return {frame, acts: [...rest, ZoneLogic.fitAct(shown)].sort(byStart)};
    }
    const acts = actsOf(zone), bare = !acts.length;
    const before = acts.find(act => ownDark(act) && darkAt(act, start));
    const after = acts.find(act => ownDark(act) && darkAt(act, end));
    const black = (from, to, fadeIn, fadeOut) => ({
      name: fadeIn && fadeOut ? DARK.between : fadeOut ? DARK.reveal : DARK.cover, start: from, end: to,
      content: 'black', media: '', color: '#ffffff', fit: 'contain', fadeIn, fadeOut, offset: 0, speed: 1, motion: [],
    });
    const rest = acts.filter(act => act !== before && act !== after &&
      !(ownDark(act) && act.start < end - EPS && act.end > start + EPS));
    // Black until the frame is drawn and half a second more, then the content fades up; it fades out with the erasing.
    // A zone without acts is also kept dark before and after, or the content would show and spoil the reveal.
    return {frame, acts: [...rest,
      black(before ? before.start : bare ? 0 : start, snap(start + 4 * k), before?.fadeIn || 0, fade),
      black(snap(end - fade), after ? after.end : bare ? duration : end, fade, after?.fadeOut || 0),
    ].sort(byStart)};
  }

  const longer = (spans, from, extra) => Math.min(86400, Math.ceil(Math.max(from, ...spans.map(span => span[1])) + extra));

  // "Frame, then content" for one zone, from the playhead. Returns {patch, select, start, end} or {error, need},
  // where `need` is the show duration that would make room.
  function sequence(zone, {playhead, duration}) {
    const problem = refusal(zone);
    if (problem) return {error: problem};
    const spans = taken(zone, duration);
    for (let from = playhead; from < duration;) {
      const [start, end] = freeAt(spans, from, duration);
      if (end - start >= SHORTEST - EPS) {
        const length = lengthIn(zone, end - start);
        return {patch: place(zone, start, length, duration), select: start, start, end: snap(start + length)};
      }
      const next = spans.find(([a, b]) => a <= end + .011 && b > end + EPS);
      if (!next) break;
      from = next[1];
    }
    const need = longer(spans, playhead, FULL);
    return {error: `There is less than ${SHORTEST} s free after the playhead. Move the playhead earlier or make the ` +
      'show longer.', need: need > duration ? need : undefined};
  }

  // Step of every enabled zone from left to right; surfaces at about the same x share a step.
  function ranks(zones) {
    const middles = zones.map((zone, index) => {
      const box = ZoneLogic.boundsOf(zone.points);
      return {index, x: (box.left + box.right) / 2, enabled: zone.enabled !== false};
    }).filter(item => item.enabled).sort((a, b) => a.x - b.x);
    let rank = 0, first = middles[0]?.x;
    return new Map(middles.map(item => {
      if (item.x - first > .02) { rank++; first = item.x; }
      return [item.index, rank];
    }));
  }

  // The same sequence on every enabled zone, `delay` seconds per step. Returns {zones, starts, start, end} or
  // {error, need}.
  function sequenceAll(zones, {playhead, duration, delay}) {
    if (!(delay >= 0 && delay <= 60)) return {error: 'The delay must be from 0 to 60 seconds.'};
    const steps = ranks(zones);
    if (!steps.size) return {error: 'There is no enabled zone.'};
    const group = [...steps].map(([index, rank]) => ({index, zone: zones[index], shift: rank * delay}));
    const problem = group.map(item => refusal(item.zone)).find(Boolean);
    if (problem) return {error: problem};
    for (const item of group) item.spans = taken(item.zone, duration);
    const last = Math.max(...group.map(item => item.shift));
    const tries = [ceil(Math.max(0, playhead)), ...group.flatMap(item => item.spans.map(span => ceil(span[1] - item.shift)))]
      .filter(time => time >= playhead - .011).sort((a, b) => a - b);
    for (const base of tries) {
      let length = FULL;
      for (const item of group) {
        const wanted = ceil(base + item.shift), [start, end] = freeAt(item.spans, wanted, duration);
        item.start = wanted;
        item.free = end - wanted;
        length = start > wanted + EPS ? 0 : Math.min(length, end - wanted);
      }
      if (length < SHORTEST - EPS) continue;
      const next = zones.slice();
      for (const item of group) {
        item.length = ZoneLogic.soleMedia(item.zone) ? item.free : length;
        next[item.index] = {...item.zone, ...place(item.zone, item.start, item.length, duration)};
      }
      return {zones: next, starts: new Map(group.map(item => [item.index, item.start])),
        start: base, end: snap(Math.max(...group.map(item => item.start + item.length)))};
    }
    const need = longer(group.flatMap(item => item.spans), playhead, FULL + last);
    return {error: `Every zone one after another needs at least ${snap(SHORTEST + last)} s free from the playhead. ` +
      'Move the playhead earlier, use a shorter delay or make the show longer.', need: need > duration ? need : undefined};
  }

  const api = {MAX_TIMES, LOOK, DARK, newFrame, lastEnd, fitTime, dragTime, editTime, addTime, duplicateTime,
    ranks, sequence, sequenceAll};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.FrameTimes = api;
})();
