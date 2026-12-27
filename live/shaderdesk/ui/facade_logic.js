// Pure logic of the phone page at /facade: the step machine, photo scaling, the shapes on the photo, the four
// corners and the nudges. No DOM and no network here; ui/facade.js calls it, ui/test/facade_logic.test.js covers it.
(() => {
  'use strict';
  const Z = typeof require === 'function' ? require('./zone_logic.js') : window.ZoneLogic;
  const clamp = (value, lo, hi) => Math.max(lo, Math.min(hi, value));
  const round = (value, places = 5) => Math.round(value * 10 ** places) / 10 ** places;

  const areaOf = points => Math.abs(points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0)) / 2;

  // ---- steps ----
  const STEPS = ['light', 'photo', 'surfaces', 'looks', 'adjust'];
  const stepNumber = step => (step === 'corners' ? 2 : STEPS.indexOf(step) + 1);
  const initial = () => ({
    step: 'light', trouble: null, scanned: false, surfaces: [], past: [], selected: null,
    applied: null,          // id of the look that is on the wall
    stale: false,           // the shapes changed since that look was fitted to them
    tuned: [],              // the nudges so far, to repeat them when a look is put on again
    undo: [],               // one entry for each change on the wall
    saved: null,
  });
  // The projector shows the marks while a photo is being taken or its corners are tapped, and at no other time.
  const wantsChart = state => state.step === 'photo' || state.step === 'corners';
  const canGo = (state, step) => {
    if (step === 'light' || step === 'photo') return true;
    if (step === 'surfaces' || step === 'looks') return state.scanned;
    return step === 'adjust' && !!state.applied && !state.stale;
  };
  const BACK = {photo: 'light', corners: 'photo', surfaces: 'photo', looks: 'surfaces', adjust: 'looks'};
  const move = (state, step) => ({...state, step, trouble: null, selected: null});
  // A change of the shapes: remembered for Undo, and the look on the wall no longer matches them.
  const shapes = (state, surfaces, selected = null) =>
    ({...state, surfaces, selected, past: [...state.past.slice(-29), state.surfaces], stale: !!state.applied, saved: null});

  function reduce(state, event) {
    switch (event.type) {
      case 'lit': return move(state, 'photo');
      case 'noMarks': return {...state, step: 'photo', trouble: 'nomarks'};
      case 'badPhoto': return {...state, step: 'photo', trouble: 'badphoto'};
      case 'looking': return {...state, trouble: null};
      case 'failed': return {...move(state, 'light'), trouble: 'failed'};
      case 'byHand': return move(state, 'corners');
      case 'scanned':            // a new photo: new shapes, and nudges made for the old ones mean nothing
        return {...move(state, 'surfaces'), surfaces: event.surfaces, scanned: true, past: [], tuned: [],
          stale: !!state.applied, saved: null};
      case 'keep': return state.scanned ? move(state, 'surfaces') : state;
      case 'select': return {...state, selected: event.id};
      case 'add':
        return state.surfaces.length >= MAX_SURFACES ? state :
          shapes(state, [...state.surfaces, event.surface], event.surface.id);
      case 'role':
        return shapes(state, state.surfaces.map(s => (s.id === event.id ? {...s, role: event.role} : s)), event.id);
      case 'remove': return shapes(state, state.surfaces.filter(s => s.id !== event.id));
      case 'undoShape':
        return state.past.length ? {...state, surfaces: state.past[state.past.length - 1], past: state.past.slice(0, -1),
          selected: null, stale: !!state.applied} : state;
      case 'chooseLook': return state.scanned ? move(state, 'looks') : state;
      case 'applied':
        return {...state, applied: event.kit, stale: false, saved: null,
          undo: [...state.undo, {steps: event.steps, gesture: null, tuned: state.tuned, applied: state.applied, stale: state.stale}]};
      case 'adjust': return canGo(state, 'adjust') ? move(state, 'adjust') : state;
      case 'nudged': {          // one request reached the wall; a held button is one entry
        const last = state.undo[state.undo.length - 1];
        const same = last && last.gesture === event.gesture;
        return {...state, tuned: addNudge(state.tuned, event.nudge), saved: null,
          undo: same ? state.undo : [...state.undo,
            {steps: 1, gesture: event.gesture, tuned: state.tuned, applied: state.applied, stale: state.stale}]};
      }
      case 'undone': {
        const entry = state.undo[state.undo.length - 1];
        if (!entry) return state;
        const next = {...state, undo: state.undo.slice(0, -1), tuned: entry.tuned, applied: entry.applied,
          stale: entry.stale, saved: null};
        return !next.applied && next.step === 'adjust' ? move(next, 'looks') : next;
      }
      case 'historyEmpty': return {...state, undo: []};
      case 'saved': return {...state, saved: event.name};
      case 'keepAdjusting': return {...state, saved: null};
      case 'back': return BACK[state.step] ? move(state, BACK[state.step]) : state;
      case 'goto': return canGo(state, event.step) ? move(state, event.step) : state;
      default: return state;
    }
  }

  // What survives a reload (a phone may drop the page while the camera is open).
  function restore(text) {
    try {
      const saved = JSON.parse(text);
      if (!saved || !stepNumber(saved.step) || !Array.isArray(saved.surfaces)) return initial();
      const state = {...initial(), ...saved, trouble: null, selected: null};
      return state.step === 'corners' ? {...state, step: 'photo'} : state;
    } catch (_) { return initial(); }
  }

  // ---- the photo ----
  function fitSize(width, height, max = 1280) {
    const scale = Math.min(1, max / Math.max(width, height));
    return [Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale))];
  }
  function projectorAspect(performance) {
    const p = performance || {};
    if (p.projectionWidth > 0 && p.projectionHeight > 0) return p.projectionWidth / p.projectionHeight;
    return p.canvasWidth > 0 && p.canvasHeight > 0 ? p.canvasWidth / p.canvasHeight : 16 / 9;
  }
  const frameSize = (aspect, long = 1280) =>
    (aspect >= 1 ? [long, Math.round(long / aspect)] : [Math.round(long * aspect), long]);
  // The largest size of the same shape inside a box, for showing a picture on screen.
  function boxSize([width, height], boxWidth, boxHeight) {
    const scale = Math.min(boxWidth / width, boxHeight / height);
    return [Math.floor(width * scale), Math.floor(height * scale)];
  }

  // ---- the shapes on the straightened photo ----
  const MAX_SURFACES = 14;
  const ROLES = [
    {id: 'window', label: 'Window', plural: 'windows', color: '#38d5ff'},
    {id: 'door', label: 'Door', plural: 'doors', color: '#ffb347'},
    {id: 'round', label: 'Round window', short: 'Round', plural: 'round windows', color: '#c58bff'},
    {id: 'sign', label: 'Sign', plural: 'signs', color: '#4ade80'},
    {id: 'pillar', label: 'Pillar', plural: 'pillars', color: '#ff6bcb'},
    {id: 'ledge', label: 'Ledge', plural: 'ledges', color: '#f5e663'},
    {id: 'other', label: 'Other', plural: 'other shapes', color: '#f0f4f8'},
  ];
  const role = id => ROLES.find(r => r.id === id) || ROLES[ROLES.length - 1];
  function summary(surfaces) {
    const counts = ROLES.map(r => [r, surfaces.filter(s => role(s.role) === r).length]).filter(([, n]) => n);
    if (!counts.length) return 'No shapes yet';
    return counts.map(([r, n]) => n + ' ' + (n > 1 ? r.plural : r.label.toLowerCase())).join(', ');
  }
  const nextId = surfaces => 's' + (1 + surfaces.reduce((max, s) => Math.max(max, +String(s.id).slice(1) || 0), 0));

  // Points the desk accepts (inside the picture, no crossing), or null.
  function cleanPoints(points) {
    if (!Array.isArray(points)) return null;
    const out = [];
    for (const point of points) {
      if (!Array.isArray(point) || !Number.isFinite(point[0]) || !Number.isFinite(point[1])) return null;
      const p = [round(clamp(point[0], 0, 1), 4), round(clamp(point[1], 0, 1), 4)];
      if (!out.some(q => q[0] === p[0] && q[1] === p[1])) out.push(p);
    }
    return out.length >= 3 && out.length <= 16 && Z.valid(out) ? out : null;
  }
  // What the detector found, as surfaces the desk accepts.
  function toSurfaces(found, roleOf) {
    const out = [];
    for (const item of found || []) {
      const points = cleanPoints(item.points);
      if (!points || out.length >= MAX_SURFACES) continue;
      const id = ROLES.some(r => r.id === item.role) ? item.role : roleOf(points);
      out.push({id: 's' + (out.length + 1), role: role(id).id, points});
    }
    return out;
  }
  const rectangle = (l, t, r, b) => [[l, t], [r, t], [r, b], [l, b]];
  // A traced patch that nearly fills its bounds is a rectangle with ragged edges.
  function squareUp(points) {
    const b = Z.boundsOf(points), box = Z.areaOf(points);
    return box > 0 && areaOf(points) / box > .87 ? rectangle(b.left, b.top, b.right, b.bottom) : points;
  }
  /* The shape under a tap. trace(tolerance) follows the area of even colour; the first tolerance that gives something
     of a believable size wins. */
  function traceShape(trace) {
    for (const tolerance of [28, 20, 40, 14, 56]) {
      const raw = trace(tolerance), points = raw && cleanPoints(squareUp(raw));
      if (points && areaOf(points) >= .0008 && areaOf(points) <= .4) return points;
    }
    return null;
  }
  // A plain box where nothing could be traced.
  function boxAt([x, y], aspect = 16 / 9) {
    const w = .05, h = w * aspect * 1.3;
    const cx = clamp(x, w, 1 - w), cy = clamp(y, h / 2, 1 - h / 2);
    return rectangle(cx - w, cy - h / 2, cx + w, cy + h / 2).map(p => [round(p[0], 4), round(p[1], 4)]);
  }

  const inside = ([x, y], points) => points.reduce((hit, [ax, ay], i) => {
    const [bx, by] = points[(i + 1) % points.length];
    return (ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax ? !hit : hit;
  }, false);
  function edgeDistance([x, y], points) {
    return Math.min(...points.map(([ax, ay], i) => {
      const [bx, by] = points[(i + 1) % points.length];
      const vx = bx - ax, vy = by - ay;
      const t = clamp(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy || 1), 0, 1);
      return Math.hypot(x - ax - t * vx, y - ay - t * vy);
    }));
  }
  /* The id of the shape under a finger: the smallest one that contains it, else the nearest within `slop` screen
     pixels of its line. `size` is the picture on screen; point and shapes are 0..1. */
  function hitSurface(surfaces, point, [width, height], slop = 16) {
    const scale = ([x, y]) => [x * width, y * height], at = scale(point);
    let best = null, bestArea = Infinity;
    for (const s of surfaces) {
      const area = areaOf(s.points);
      if (area < bestArea && inside(at, s.points.map(scale))) { best = s.id; bestArea = area; }
    }
    if (best) return best;
    let near = slop;
    for (const s of surfaces) {
      const distance = edgeDistance(at, s.points.map(scale));
      if (distance <= near) { best = s.id; near = distance; }
    }
    return best;
  }

  // ---- the four corners by hand, in the photo (0..1), order top left, top right, bottom right, bottom left ----
  const CORNER_NAMES = ['top left', 'top right', 'bottom right', 'bottom left'];
  const defaultCorners = () => [[.2, .25], [.8, .25], [.8, .75], [.2, .75]];
  function cornersProblem(corners) {
    const turns = corners.map((a, i) => {
      const b = corners[(i + 1) % 4], c = corners[(i + 2) % 4];
      return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
    });
    if (turns.some(t => !(t > 1e-5)) || areaOf(corners) < .01) {
      return 'The dots are crossed. Put 1 top left, 2 top right, 3 bottom right and 4 bottom left.';
    }
    return '';
  }
  // Index of the dot to drag, or -1. Positions are screen pixels.
  function nearestDot(dots, [x, y], reach = 64) {
    let best = -1;
    dots.forEach(([dx, dy], i) => {
      const distance = Math.hypot(dx - x, dy - y);
      if (distance <= reach) { best = i; reach = distance; }
    });
    return best;
  }
  // The dot follows the movement of the finger, not its position, so it can be placed finely.
  const dragDot = (start, from, to, [width, height]) =>
    [clamp(start[0] + (to[0] - from[0]) / width, 0, 1), clamp(start[1] + (to[1] - from[1]) / height, 0, 1)];
  // Centre of the magnifier in window pixels: above the finger, or beside it near the top of the screen.
  function loupeSpot([x, y], size, width) {
    const half = size / 2, above = y - half - 48;
    if (above >= half) return [clamp(x, half, width - half), above];
    const side = x < width / 2 ? x + half + 48 : x - half - 48;
    return [clamp(side, half, width - half), Math.max(half, y)];
  }

  // ---- nudges ----
  const STEP_SIZES = {
    fine: {move: .002, scale: 1.005, rotate: .25},
    big: {move: .015, scale: 1.03, rotate: 2},
  };
  const ARROWS = {up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0]};
  /* What one press of a button means: exactly one of move, scale, rotate or corners, so that the opposite press
     returns exactly. corner is 0..3 in corner mode, null when the whole picture moves. */
  function nudge(button, size = 'fine', corner = null) {
    const step = STEP_SIZES[size];
    if (ARROWS[button]) {
      const offset = ARROWS[button].map(d => d * step.move || 0);
      if (corner === null) return {dx: offset[0], dy: offset[1]};
      return {corners: [0, 1, 2, 3].map(i => (i === corner ? [...offset] : [0, 0]))};
    }
    if (corner !== null) return null;
    if (button === 'bigger') return {scale: step.scale};
    if (button === 'smaller') return {scale: 1 / step.scale};
    if (button === 'left-turn') return {rotate: -step.rotate};
    if (button === 'right-turn') return {rotate: step.rotate};
    return null;
  }
  const kind = n => (n.corners ? 'corners' : n.scale !== undefined ? 'scale' : n.rotate !== undefined ? 'rotate' : 'move');
  // Two nudges of the same kind as one.
  function mergeNudge(a, b) {
    switch (kind(a)) {
      case 'corners': return {corners: a.corners.map((c, i) => [round(c[0] + b.corners[i][0]), round(c[1] + b.corners[i][1])])};
      case 'scale': return {scale: a.scale * b.scale};
      case 'rotate': return {rotate: round(a.rotate + b.rotate)};
      default: return {dx: round(a.dx + b.dx), dy: round(a.dy + b.dy)};
    }
  }
  const still = n => ({
    corners: () => n.corners.every(c => !c[0] && !c[1]),
    scale: () => Math.abs(n.scale - 1) < 1e-9,
    rotate: () => !n.rotate,
    move: () => !n.dx && !n.dy,
  })[kind(n)]();
  // The list of nudges with one more, merged with the last one when both are of the same kind. Order is kept.
  function addNudge(list, next) {
    const last = list[list.length - 1];
    if (!last || kind(last) !== kind(next)) return [...list, next];
    const merged = mergeNudge(last, next);
    return still(merged) ? list.slice(0, -1) : [...list.slice(0, -1), merged];
  }

  /* Sends nudges at most once every `interval` ms, one request at a time. Presses that arrive meanwhile are added
     together. send(nudge, gesture) resolves to true when the desk took it; a refusal drops what is waiting. */
  function createSender({send, now, wait, interval = 100}) {
    let queue = [], running = null, last = -Infinity;
    async function pump() {
      while (queue.length) {
        const pause = last + interval - now();
        if (pause > 0) await wait(pause);
        const item = queue.shift();
        if (!item) break;
        last = now();
        if (!still(item.nudge) && !await send(item.nudge, item.gesture)) queue = [];
      }
      running = null;
    }
    return {
      push(next, gesture) {
        const tail = queue[queue.length - 1];
        if (tail && tail.gesture === gesture && kind(tail.nudge) === kind(next)) tail.nudge = mergeNudge(tail.nudge, next);
        else queue.push({nudge: next, gesture});
        running ||= Promise.resolve().then(pump);
      },
      idle: () => running || Promise.resolve(),
    };
  }

  // ---- request bodies ----
  const chartBody = on => ({action: 'calibrate', index: 0, zone: on ? 'markers' : null});
  const applyBody = (kit, surfaces) =>
    ({action: 'apply', index: 0, kit, surfaces: surfaces.map(({id, role, points}) => ({id, role, points}))});
  const adjustBody = (next, gesture) => ({action: 'adjust', index: 0, ...next, gesture});
  const saveBody = name => ({action: 'save', name: name.trim()});
  const cardPaint = colors => {
    const safe = colors.filter(c => /^#[0-9a-fA-F]{6}$/.test(c));
    if (!safe.length) return '#263446';
    return 'linear-gradient(115deg, ' + safe.map((c, i) =>
      c + ' ' + Math.round(i * 100 / safe.length) + '% ' + Math.round((i + 1) * 100 / safe.length) + '%').join(', ') + ')';
  };

  const api = {STEPS, stepNumber, initial, wantsChart, canGo, reduce, restore, fitSize, projectorAspect, frameSize, boxSize,
    MAX_SURFACES, ROLES, role, summary, nextId, cleanPoints, toSurfaces, squareUp, traceShape, boxAt, hitSurface,
    CORNER_NAMES, defaultCorners, cornersProblem, nearestDot, dragDot, loupeSpot, STEP_SIZES, nudge, mergeNudge, addNudge,
    createSender, chartBody, applyBody, adjustBody, saveBody, cardPaint};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.FacadeLogic = api;
})();
