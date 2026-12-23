// Pure logic of the "Morph" section: the shapes an outline can turn into, its motions and copying a morph to other
// zones. No DOM here; zone_morph.js calls it and ui/test/morph_logic.test.js covers it. The rules of the server are in
// zone_morph.py. Shapes are drawn in the box of the zone: 0..1 across its width and height.
(() => {
  'use strict';
  const zoneLogic = () => (typeof module !== 'undefined' ? require('./zone_logic.js') : window.ZoneLogic);
  const round = (value, places = 4) => Math.round(value * 10 ** places) / 10 ** places;
  const copy = value => JSON.parse(JSON.stringify(value));
  const MAX_SHAPES = 6;
  const DEFAULTS = {shapes: [], period: 8, hold: .4, phase: 0, ease: 'smooth', order: 'loop', motion: 'none', amount: .3,
    speed: .3, count: 3, react: 0};

  const ring = (count, radius, start = -Math.PI / 2) => Array.from({length: count}, (_, i) => {
    const angle = start + i * 2 * Math.PI / count, r = radius(i, angle);
    return [.5 + r * Math.cos(angle), .5 + r * Math.sin(angle)];
  });
  // `stretch` shapes fill the box; the others keep their proportions, centred in it.
  const SHAPES = [
    {id: 'circle', label: 'Circle', points: ring(24, () => .5)},
    {id: 'star', label: 'Star', points: ring(10, i => i % 2 ? .22 : .5)},
    {id: 'diamond', label: 'Diamond', points: ring(4, () => .5)},
    {id: 'triangle', label: 'Triangle', points: [[.5, .03], [1, .93], [0, .93]]},
    {id: 'hexagon', label: 'Hexagon', points: ring(6, () => .5)},
    {id: 'flower', label: 'Flower', points: ring(30, (_, angle) => .38 + .12 * Math.cos(5 * (angle + Math.PI / 2)))},
    {id: 'heart', label: 'Heart', points: Array.from({length: 24}, (_, i) => {
      const a = i * Math.PI / 12;
      return [.5 + .5 * Math.sin(a) ** 3,
        .44 - (13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)) / 34];
    })},
    {id: 'cross', label: 'Cross', points: [[.34, 0], [.66, 0], [.66, .34], [1, .34], [1, .66], [.66, .66], [.66, 1],
      [.34, 1], [.34, .66], [0, .66], [0, .34], [.34, .34]]},
    {id: 'bolt', label: 'Bolt', points: [[.58, 0], [.2, .56], [.46, .56], [.36, 1], [.8, .4], [.53, .4], [.74, 0]]},
    {id: 'arch', label: 'Arch', stretch: true, points: [[0, 1], [0, .4], ...ring(12, () => .5, Math.PI).slice(1, 6)
      .map(([x, y]) => [x, y * .8]), [1, .4], [1, 1]]},
  ];
  const MOTIONS = [
    {id: 'none', label: 'Still', hint: 'Only the shapes above.'},
    {id: 'breathe', label: 'Breathing', hint: 'Shrinks and grows back.', settings: {amount: .35, speed: .2}},
    {id: 'wave', label: 'Ripples', hint: 'Waves run along the outline.', settings: {amount: .35, speed: .4, count: 5}},
    {id: 'jelly', label: 'Jelly', hint: 'Wobbles like jelly.', settings: {amount: .5, speed: .35}},
    {id: 'spin', label: 'Spin', hint: 'Turns round and round. It can leave its surface.', settings: {speed: .1}},
    {id: 'swing', label: 'Swing', hint: 'Rocks from side to side.', settings: {amount: .3, speed: .3}},
    {id: 'shiver', label: 'Shiver', hint: 'Corners jump about.', settings: {amount: .3, speed: 1}},
  ];
  const ORDERS = [{id: 'together', label: 'Together'}, {id: 'left', label: 'Left to right'},
    {id: 'centre', label: 'From the centre'}];

  // Width over height of the box of a zone, as seen on the wall.
  function ratioOf(zone, aspect) {
    const box = zoneLogic().boundsOf(zone.points);
    return (box.right - box.left) * aspect / (box.bottom - box.top);
  }

  function libraryShape(id, ratio) {
    const {label, stretch, points} = SHAPES.find(shape => shape.id === id);
    const [w, h] = stretch ? [1, 1] : ratio > 1 ? [1 / ratio, 1] : [1, ratio];
    return {name: label, points: points.map(([x, y]) => [round(.5 + (x - .5) * w), round(.5 + (y - .5) * h)])};
  }

  // The outline of another zone, stretched to the box of the one that will take it.
  function zoneShape(zone) {
    const box = zoneLogic().boundsOf(zone.points);
    return {name: zone.name.slice(0, 24).trim(), points: zone.points.map(([x, y]) =>
      [round((x - box.left) / (box.right - box.left)), round((y - box.top) / (box.bottom - box.top))])};
  }

  const defaultMorph = (zone, aspect) => ({...DEFAULTS,
    shapes: ['circle', 'star'].map(id => libraryShape(id, ratioOf(zone, aspect)))});

  const withMotion = (morph, id) => ({...morph, motion: id, ...MOTIONS.find(item => item.id === id).settings});

  // Where the shapes of a zone fall on the picture, in the perspective of a four-point zone.
  function shapesOnScreen(zone) {
    const logic = zoneLogic(), quad = logic.convexQuad(zone.points), box = logic.boundsOf(zone.points);
    const place = quad ? logic.homography(quad) :
      (x, y) => [box.left + x * (box.right - box.left), box.top + y * (box.bottom - box.top)];
    return (zone.morph?.shapes || []).map(shape => shape.points.map(([x, y]) => place(x, y)));
  }

  /* Copy the morph of zone `source` to every enabled zone. In order, one cycle is spread over the zones, so the change
     travels across the wall. Library shapes keep their proportions on each zone. Returns {zones, count} or {error}. */
  function applyMorph(zones, source, order, aspect) {
    const morph = zones[source]?.morph;
    if (!morph) return {error: 'This zone has no morph to copy.'};
    const group = zones.flatMap((zone, index) => zone.enabled !== false || index === source ? [index] : []);
    const ranks = order === 'together' ? new Map() : zoneLogic().rippleRanks(zones, group, order, aspect);
    const steps = Math.max(0, ...ranks.values()) + 1;
    return {count: group.length, zones: zones.map((zone, index) => {
      if (!group.includes(index)) return zone;
      const next = copy(morph);
      const phase = round((((morph.phase - (ranks.get(index) || 0) / steps) % 1) + 1) % 1);
      next.phase = phase >= 1 ? 0 : phase;
      if (index !== source) {
        next.shapes = next.shapes.map(shape => {
          const known = SHAPES.find(item => item.label === shape.name);
          return known ? libraryShape(known.id, ratioOf(zone, aspect)) : shape;
        });
      }
      return {...zone, morph: next};
    })};
  }

  // A morph nobody asked for: two or three shapes and a motion.
  function surprise(zone, aspect, random = Math.random) {
    const pool = SHAPES.map(shape => shape.id), shapes = [];
    for (let n = 2 + Math.floor(random() * 2); n > 0; n--) {
      shapes.push(libraryShape(pool.splice(Math.floor(random() * pool.length), 1)[0], ratioOf(zone, aspect)));
    }
    const motion = MOTIONS[Math.floor(random() * (MOTIONS.length - 1))].id;       // no shiver: it hides the shapes
    return withMotion({...DEFAULTS, shapes, period: 6 + Math.floor(random() * 9), ease: random() < .4 ? 'elastic' : 'smooth'},
      motion);
  }

  const api = {SHAPES, MOTIONS, ORDERS, DEFAULTS, MAX_SHAPES, ratioOf, libraryShape, zoneShape, defaultMorph, withMotion,
    shapesOnScreen, applyMorph, surprise};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.MorphLogic = api;
})();
