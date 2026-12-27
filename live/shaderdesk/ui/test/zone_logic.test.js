'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../zone_logic.js');

const act = (start, end, extra = {}) => ({name: 'A' + start, start, end, content: 'solid', media: '', color: '#ffffff',
  fit: 'contain', fadeIn: 0, fadeOut: 0, offset: 0, speed: 1, motion: [], ...extra});

test('shapes have 3 to 16 distinct points inside the canvas', () => {
  for (const {id} of L.SHAPES) for (const count of [0, 1, 4, 9]) {
    const points = L.shapePoints(id, {aspect: 16 / 9, count});
    assert.ok(points.length >= 3 && points.length <= 16, id);
    assert.equal(new Set(points.map(p => p.join(','))).size, points.length);
    for (const [x, y] of points) assert.ok(x >= 0 && x <= 1 && y >= 0 && y <= 1, `${id} ${x},${y}`);
  }
  assert.deepEqual(L.shapePoints('full'), [[0, 0], [1, 0], [1, 1], [0, 1]]);
  assert.equal(L.shapePoints('circle').length, 12);
});

test('uniqueName appends a number within the length limit', () => {
  assert.equal(L.uniqueName(['Zone'], 'Zone copy'), 'Zone copy');
  assert.equal(L.uniqueName(['Zone copy'], 'Zone copy'), 'Zone copy 2');
  assert.ok(L.uniqueName(['x'.repeat(32)], 'x'.repeat(32)).length <= 32);
});

test('duplicate and reorder zones', () => {
  const zones = [{name: 'A', points: [[.1, .1], [.5, .1], [.5, .5]]}, {name: 'B', points: [[.6, .6], [.9, .6], [.9, .9]]}];
  const dup = L.duplicateZone(zones, 1);
  assert.equal(dup.zones.length, 3);
  assert.equal(dup.index, 2);
  assert.equal(dup.zones[2].name, 'B copy');
  assert.ok(dup.zones[2].points.every(([x, y]) => x >= 0 && x <= 1 && y >= 0 && y <= 1));
  assert.equal(L.moveZone(zones, 0, -1), null);
  const moved = L.moveZone(zones, 0, 1);
  assert.deepEqual(moved.zones.map(z => z.name), ['B', 'A']);
  assert.equal(moved.index, 1);
  assert.equal(L.duplicateZone(Array(16).fill(zones[0]), 0), null);
});

test('budget stays quiet for a light set-up and warns for heavy ones', () => {
  const sq = [[0, 0], [1, 0], [1, 1], [0, 1]], small = [[0, 0], [.2, 0], [.2, .2], [0, .2]];
  assert.equal(L.budget([{mode: 'color', points: sq}, {mode: 'shader', points: small, enabled: true}]).level, 'ok');
  const heavy = {mode: 'outline', points: sq, outline: {style: 'lightning', halo: 40}};
  assert.match(L.budget([heavy]).notes[0], /half of the Pi/);
  assert.equal(L.budget([{...heavy, enabled: false}]).level, 'ok');
  const shaders = Array.from({length: 4}, () => ({mode: 'shader', points: sq}));
  assert.equal(L.budget(shaders).shaderZones, 4);
  assert.equal(L.budget(shaders).level, 'warn');
  assert.equal(L.budget([{mode: 'mask', points: sq}]).level, 'ok');
});

test('fade presets build valid acts relative to the playhead', () => {
  let result = L.buildAct('fade-in', {playhead: 3, duration: 20, acts: []});
  assert.deepEqual([result.act.start, result.act.end, result.act.content, result.act.fadeOut], [3, 5, 'black', 2]);
  result = L.buildAct('fade-out', {playhead: 10, duration: 20, acts: []});
  assert.deepEqual([result.act.start, result.act.end, result.act.fadeIn], [10, 20, 2]);
  result = L.buildAct('show', {playhead: 0, duration: 20, acts: [], color: '#112233'});
  assert.deepEqual([result.act.start, result.act.end, result.act.fadeIn, result.act.color], [0, 4, .5, '#112233']);
  result = L.buildAct('outline', {playhead: 1, duration: 20, acts: []});
  assert.equal(result.act.content, 'outline');
  assert.equal(result.act.outline.style, 'chase');
});

test('presets skip over existing acts and respect the next act', () => {
  const acts = [act(0, 4), act(6, 8)];
  let result = L.buildAct('show', {playhead: 1, duration: 20, acts});
  assert.deepEqual([result.act.start, result.act.end], [4, 6]);
  assert.equal(result.acts.length, 3);
  result = L.buildAct('show', {playhead: 9, duration: 10, acts});
  assert.deepEqual([result.act.start, result.act.end], [9, 10]);
  const full = L.buildAct('show', {playhead: 0, duration: 8, acts});
  assert.equal(full.acts.length, 3);
  assert.match(L.buildAct('show', {playhead: 0, duration: 8, acts: [act(0, 8)]}).error, /No free time/);
});

test('cross-fade preset adds a touching act with a valid crossfade', () => {
  assert.match(L.buildAct('crossfade', {playhead: 0, duration: 20, acts: []}).error, /Add an act first/);
  const acts = [act(2, 6, {color: '#ff4fa3'})];
  const result = L.buildAct('crossfade', {playhead: 0, duration: 20, acts, selectedStart: 2});
  assert.deepEqual([result.act.start, result.act.end, result.act.crossfade], [6, 10, 1]);
  assert.notEqual(result.act.color, '#ff4fa3');
  assert.match(L.buildAct('crossfade', {playhead: 0, duration: 6, acts, selectedStart: 2}).error, /free time/);
});

test('dragAct moves and resizes between the neighbours', () => {
  const acts = [act(0, 2), act(3, 5, {fadeIn: 1, fadeOut: 1}), act(6, 8)];
  let result = L.dragAct(acts, 1, 'move', 10, 20);
  assert.deepEqual([result.acts[1].start, result.acts[1].end], [4, 6]);
  result = L.dragAct(acts, 1, 'move', -5, 20);
  assert.deepEqual([result.acts[1].start, result.acts[1].end], [2, 4]);
  result = L.dragAct(acts, 1, 'end', 5.5, 20);
  assert.equal(result.acts[1].end, 5.5);
  result = L.dragAct(acts, 1, 'end', 3.05, 20);
  assert.equal(result.acts[1].end, 3.1);
  assert.ok(result.acts[1].fadeIn + result.acts[1].fadeOut <= .1 + 1e-9);
  assert.equal(L.dragAct(acts, 1, 'start', 3, 20), null);
  result = L.dragAct(acts, 2, 'end', 99, 10);
  assert.equal(result.acts[2].end, 10);
});

test('dragging drops a crossfade when the acts stop touching and trims motion keys', () => {
  const acts = [act(0, 2), act(2, 5, {crossfade: 1, motion: [{t: 0}, {t: 2.5}]})];
  let result = L.dragAct(acts, 1, 'move', 3, 20);
  assert.equal('crossfade' in result.acts[1], false);
  result = L.dragAct(acts, 1, 'end', 3, 20);
  assert.equal(result.acts[1].crossfade, 1);
  assert.deepEqual(result.acts[1].motion, [{t: 0}]);
  result = L.dragAct(acts, 0, 'end', 1, 20);
  assert.equal('crossfade' in result.acts[1], false);
});

test('Media placement preserves existing acts and protects masks', () => {
  const zone = {mode:'scene', acts:[act(2,4)]};
  const item = {content:'image',media:'wall',label:'Wall'};
  const result = L.withMedia(zone,item,0,10);
  assert.equal(result.acts[0].end, 2);
  assert.equal(result.acts[0].media, 'wall');
  assert.equal(result.acts[1], zone.acts[0]);
  assert.equal(L.withMedia(zone,item,3,10).acts[1].start, 4);
  assert.ok(L.withMedia(zone,item,4,4).error);
  assert.ok(L.withMedia({mode:'mask'},item,0,10).error);
  assert.equal(L.withMedia(zone,{...item,content:'shader'},0,10).shader,'wall');
});
test('Span keeps gaps and skips disabled surfaces', () => {
  const zones = [0,.6,.75].map(x => ({enabled:x<.7,mode:'scene',points:[[x,0],[x+.2,0],[x+.2,1],[x,1]]}));
  const next = L.distribute(zones);
  assert.equal(next[0].source.w,.25);
  assert.ok(Math.abs(next[1].source.x-.75)<1e-8);
  assert.equal(next[2],zones[2]);
});

const near = (actual, expected, gap = 2e-6) => actual.forEach((value, i) =>
  assert.ok(Math.abs(value - expected[i]) <= gap, `${actual} != ${expected}`));
const quadZone = (points, extra = {}) => ({name: 'Wall', mode: 'scene', enabled: true, points,
  source: {x: 0, y: 0, w: 1, h: 1}, phase: 0, period: 2, ...extra});
const SQUARE = [[.2, .2], [.8, .2], [.8, .8], [.2, .8]];
const TRAPEZOID = [[.4, .2], [.6, .2], [.8, .8], [.2, .8]];

test('homography follows the perspective of a trapezoid, not bilinear interpolation', () => {
  const map = L.homography(L.convexQuad(TRAPEZOID));
  [[0, 0], [1, 0], [1, 1], [0, 1]].forEach(([u, v], i) => near(map(u, v), TRAPEZOID[i]));
  // The far (short) edge is a third of the near one: the middle of the surface is where the diagonals cross.
  near(map(.5, .5), [.5, .35]);
  const tiles = L.splitQuad(TRAPEZOID, 2, 2);
  near(tiles[0][2], [.5, .35]);
  near(tiles[0][3], [.35, .35]);      // on the slanted left edge, at the same height
});

test('split tiles touch with exactly equal coordinates and keep the content orientation', () => {
  const tiles = L.splitQuad([[.11, .13], [.87, .2], [.93, .9], [.07, .71]], 3, 2);
  assert.equal(tiles.length, 6);
  for (const r of [0, 1]) for (const c of [0, 1]) {
    assert.deepEqual(tiles[r * 3 + c][1], tiles[r * 3 + c + 1][0]);
    assert.deepEqual(tiles[r * 3 + c][2], tiles[r * 3 + c + 1][3]);
  }
  for (const c of [0, 1, 2]) {
    assert.deepEqual(tiles[c][3], tiles[3 + c][0]);
    assert.deepEqual(tiles[c][2], tiles[3 + c][1]);
  }
  for (const tile of tiles) assert.ok(L.valid(tile) && L.convexQuad(tile));
  // A rectangle stays made of exact rectangles (the renderer's fast path).
  for (const tile of L.splitQuad(SQUARE, 3, 3)) {
    assert.equal(new Set(tile.map(p => p[0])).size, 2);
    assert.equal(new Set(tile.map(p => p[1])).size, 2);
  }
  // A counter-clockwise contour is read the way the renderer reads it: columns run towards vertex 4.
  const turned = L.splitQuad([SQUARE[0], SQUARE[3], SQUARE[2], SQUARE[1]], 2, 1);
  near(turned[0][1], [.5, .2]);
  assert.equal(L.convexQuad([[0, 0], [1, 0], [.2, .2], [0, 1]]), null);
  assert.equal(L.convexQuad([[0, 0], [1, 1], [1, 0], [0, 1]]), null);
  assert.equal(L.splitQuad([[0, 0], [1, 0], [0, 1]], 2, 2), null);
});

test('splitZone replaces the zone, repeats or spans the source and respects the limits', () => {
  const other = quadZone(SQUARE, {name: 'Door', mode: 'color'});
  const wall = quadZone(SQUARE, {source: {x: .25, y: 0, w: .75, h: .5}});
  const span = L.splitZone([other, wall], 1, 3, 2, 'span');
  assert.equal(span.zones.length, 7);
  assert.equal(span.index, 1);
  assert.equal(span.zones[0], other);
  assert.deepEqual(span.zones.slice(1).map(z => z.name),
    ['Wall 1.1', 'Wall 1.2', 'Wall 1.3', 'Wall 2.1', 'Wall 2.2', 'Wall 2.3']);
  assert.deepEqual(span.zones[1].source, {x: .25, y: 0, w: .25, h: .25});
  assert.deepEqual(span.zones[6].source, {x: .75, y: .25, w: .25, h: .25});
  for (const tile of L.splitZone([quadZone(SQUARE)], 0, 7, 2, 'span').zones) {
    assert.ok(tile.source.x + tile.source.w <= 1 && tile.source.y + tile.source.h <= 1 && tile.source.w > 0);
  }
  const repeat = L.splitZone([wall], 0, 2, 2, 'repeat');
  assert.ok(repeat.zones.every(z => z.source.w === .75 && z.source.x === .25));
  const full = Array.from({length: 13}, () => other);
  assert.match(L.splitZone(full, 0, 3, 2).error, /needs 6 zones, but only 4 fit/);
  assert.equal(L.splitZone(full, 0, 2, 2).zones.length, 16);
  assert.match(L.splitZone([wall], 0, 1, 1).error, /at least 2/);
  assert.match(L.splitZone([wall], 0, 2.5, 2).error, /whole numbers/);
  assert.match(L.splitZone([quadZone([[0, 0], [1, 0], [0, 1]])], 0, 2, 2).error, /four points/);
  const shader = quadZone(SQUARE, {mode: 'shader', shader: 'neon'});
  assert.equal(L.splitZone([shader], 0, 2, 2).zones.length, 4);
  assert.match(L.splitZone([shader], 0, 3, 2).error, /6 shader zones/);
  const video = quadZone(SQUARE, {acts: [act(0, 4, {content: 'video', media: 'a.mp4'})]});
  assert.equal(L.splitZone([video], 0, 2, 2).zones.length, 4);
  assert.match(L.splitZone([video], 0, 3, 2).error, /MP4/);
});

test('welded corners move together and an invalid peer rejects the move', () => {
  const zones = L.splitZone([quadZone(SQUARE)], 0, 2, 2).zones;
  const peers = L.weldPeers(zones, 0, 2);                   // the centre of the grid
  assert.deepEqual(peers, [{index: 1, vertex: 3}, {index: 2, vertex: 1}, {index: 3, vertex: 0}]);
  const moved = zones[0].points.map((p, i) => i === 2 ? [.55, .45] : p);
  const next = L.moveCorner(zones, 0, moved, 2, peers);
  assert.deepEqual([next[0].points[2], next[1].points[3], next[2].points[1], next[3].points[0]],
    Array(4).fill([.55, .45]));
  assert.deepEqual(zones[1].points[3], [.5, .5]);           // the originals are untouched
  const alone = L.moveCorner(zones, 0, moved, 2);
  assert.equal(alone[1], zones[1]);
  // Past the peer's own corner the peer folds over, although the dragged zone alone would still be fine.
  const far = zones[0].points.map((p, i) => i === 2 ? [.85, .5] : p);
  assert.ok(L.valid(far));
  assert.equal(L.moveCorner(zones, 0, far, 2, peers), null);
  assert.deepEqual(L.weldPeers(zones, 0, 0), []);
});

test('ripple steps pulse phases and act starts, and is stable when applied again', () => {
  const pulse = (x, extra = {}) => quadZone([[x, .2], [x + .1, .2], [x + .1, .4], [x, .4]],
    {mode: 'pulse', period: 2, ...extra});
  const zones = [pulse(.7), pulse(.1, {period: 4}), pulse(.4, {period: 9}), {...pulse(.2), enabled: false}];
  let result = L.ripple(zones, {order: 'list', delay: .5, duration: 20});
  assert.deepEqual(result.zones.map(z => z.phase), [0, .75, .5, 0]);
  assert.deepEqual(result.zones.map(z => z.period), [2, 2, 2, 2]);
  assert.equal(result.zones[3], zones[3]);
  result = L.ripple(zones, {order: 'left', delay: 1, duration: 20});
  assert.deepEqual([result.zones[1].phase, result.zones[2].phase, result.zones[0].phase], [0, .75, .5]);
  assert.equal(result.zones[0].period, 4);
  result = L.ripple(zones, {order: 'centre', delay: 1, duration: 20});
  assert.deepEqual(result.zones.slice(0, 3).map(z => z.phase), [.888889, .888889, 0]);   // the outer two together
  assert.equal(result.zones[0].period, 9);                // the period of the zone that leads

  const timed = x => pulse(x, {mode: 'color', acts: [act(2, 4, {fadeOut: 2}), act(4, 6, {crossfade: 1})]});
  const lanes = [timed(.1), timed(.4), timed(.7)];
  result = L.ripple(lanes, {order: 'list', delay: .3, duration: 20});
  assert.deepEqual(result.zones.map(z => z.acts[0].start), [2, 2.3, 2.6]);
  assert.ok(result.zones.every(z => z.acts[1].start === z.acts[0].end && z.phase === 0));
  assert.ok(result.zones.every(z => Math.abs(z.acts[0].end - z.acts[0].start - 2) < 1e-9));
  assert.deepEqual(L.ripple(result.zones, {order: 'list', delay: .3, duration: 20}).zones, result.zones);
  assert.match(L.ripple(lanes, {delay: 9, duration: 20}).error, /after the show/);
  assert.match(L.ripple([lanes[0], quadZone(SQUARE)], {delay: 1, duration: 20}).error, /two or more/);
  assert.match(L.ripple(lanes, {delay: NaN, duration: 20}).error, /delay/);
});

test('ripple steps outline zones by their phase at the speed of the first one', () => {
  const line = (x, outline = {}) => quadZone([[x, .2], [x + .1, .2], [x + .1, .4], [x, .4]],
    {mode: 'outline', outline: {...L.ZONE_NEON, ...outline}});
  const zones = [line(.7, {speed: 2}), line(.1, {speed: .5, phase: .3}), line(.4, {style: 'draw', speed: -1})];
  const result = L.ripple(zones, {order: 'left', delay: .4, duration: 20});
  assert.deepEqual(result.zones.map(z => z.outline.speed), [.5, .5, .5]);
  assert.deepEqual(result.zones.map(z => z.outline.phase), [.6, 0, .8]);
  assert.deepEqual(L.ripple(result.zones, {order: 'left', delay: .4, duration: 20}).zones, result.zones);
  const backwards = L.ripple([line(.1, {speed: -.5}), line(.4), line(.7, {style: 'trace'})],
    {order: 'list', delay: .4, duration: 20});
  assert.deepEqual(backwards.zones.map(z => z.outline.phase), [0, .2, .6]);     // the pen runs forwards
  assert.deepEqual(L.rippleGroup([line(.1), {...line(.4), enabled: false}, quadZone(SQUARE)]), [0]);
});

test('budget counts the frames of any zone', () => {
  const sq = [[0, 0], [1, 0], [1, 1], [0, 1]], small = [[0, 0], [.2, 0], [.2, .2], [0, .2]];
  const frame = {level: 1, outline: {style: 'echo', halo: 40}};
  assert.equal(L.budget([{mode: 'mask', points: sq, frame}]).over, true);
  assert.equal(L.budget([{mode: 'color', points: sq, frame: {...frame, level: 0}}]).over, false);
  assert.equal(L.budget([{mode: 'color', points: sq, frame, enabled: false}]).over, false);
  const shaders = [{mode: 'shader', points: small}, {mode: 'shader', points: small}];
  const framed = Array.from({length: 6}, () => ({mode: 'color', points: small, frame: {level: 1, outline: {style: 'chase'}}}));
  assert.match(L.budget([...shaders, ...framed]).notes.join(), /frames/);
  assert.equal(L.budget([...shaders, ...framed.slice(1)]).over, false);
});

test('duplicate and split carry the frame to every copy', () => {
  const frame = {color: '#4eeaff', level: 1, offset: 4, outline: L.ZONE_NEON, times: [{start: 1, end: 3, drawIn: 1, drawOut: 0}]};
  const zones = [quadZone(SQUARE, {frame})];
  assert.deepEqual(L.duplicateZone(zones, 0).zones[1].frame, frame);
  const tiles = L.splitZone(zones, 0, 4, 4).zones;
  assert.equal(tiles.length, 16);
  assert.ok(tiles.every(tile => tile.frame !== frame && JSON.stringify(tile.frame) === JSON.stringify(frame)));
});

test('ripple moves the frame times of a zone with its acts', () => {
  const zone = start => quadZone(SQUARE, {acts: [{name: 'Dark', start, end: start + 2, content: 'black', motion: []}],
    frame: {color: '#4eeaff', level: 1, offset: 0, outline: L.ZONE_NEON, times: [{start: start + 1, end: start + 3, drawIn: 1, drawOut: 0}]}});
  const {zones} = L.ripple([zone(1), zone(1)], {order: 'list', delay: .5, duration: 10});
  assert.deepEqual(zones.map(z => [z.acts[0].start, z.frame.times[0].start, z.frame.times[0].end]), [[1, 2, 4], [1.5, 2.5, 4.5]]);
  assert.match(L.ripple([zone(1), zone(1)], {order: 'list', delay: 6.5, duration: 10}).error, /frame.*outside the show/);
});

test('a gap opens only between tiles, the same in pixels across and down, and Span keeps what lies under each', () => {
  const size = [800, 600], wall = [[.1, .2], [.9, .2], [.9, .8], [.1, .8]];    // 640 x 360 px
  assert.deepEqual(L.splitQuad(wall, 3, 2, 0, size), L.splitQuad(wall, 3, 2));
  const tiles = L.splitQuad(wall, 4, 2, 20, size);
  assert.equal(tiles.length, 8);
  const px = (a, b, axis) => Math.abs(a[axis] - b[axis]) * size[axis];
  assert.ok(Math.abs(px(tiles[1][0], tiles[0][1], 0) - 20) < .01);
  assert.ok(Math.abs(px(tiles[4][0], tiles[0][3], 1) - 20) < .01);
  assert.ok(Math.abs(px(tiles[0][1], tiles[0][0], 0) - 145) < .01);      // (640 - 3 * 20) / 4
  assert.deepEqual([tiles[0][0], tiles[3][1], tiles[7][2], tiles[4][3]], wall);
  const zone = quadZone(wall, {source: {x: 0, y: .5, w: 1, h: .5}});
  const span = L.splitZone([zone], 0, 4, 2, 'span', 20, size).zones;
  assert.ok(Math.abs(span[1].source.x - 165 / 640) < 1e-5 && Math.abs(span[1].source.w - 145 / 640) < 1e-5);
  assert.ok(Math.abs(span[4].source.y - (.5 + .5 * 190 / 360)) < 1e-5);
  assert.ok(Math.abs(span[7].source.x + span[7].source.w - 1) < 1e-6);
  assert.equal(L.weldPeers(span, 0, 1).length, 0);
  assert.equal(L.splitZone([zone], 0, 1, 3, 'repeat', 10, size).zones.length, 3);
});

test('the gap follows the perspective of the quad', () => {
  const tiles = L.splitQuad(TRAPEZOID, 2, 2, 10, [640, 360]);
  const gap = row => tiles[row * 2 + 1][0][0] - tiles[row * 2][1][0];
  assert.ok(gap(0) > 0 && gap(1) > gap(0), 'narrower at the far (short) edge');
});

test('a gap that leaves too little, or a negative one, is refused', () => {
  const zones = [quadZone(SQUARE)];
  for (const gap of [200, 500, 1e9]) assert.match(L.splitZone(zones, 0, 4, 1, 'repeat', gap).error, /thinner than 4 px/);
  for (const gap of [-1, NaN, Infinity]) assert.match(L.splitZone(zones, 0, 2, 2, 'repeat', gap).error, /0 or more/);
  assert.ok(L.GRIDS.some(([cols, rows]) => cols === 4 && rows === 2));
});

test('a clip or picture fills the whole show on a zone without acts or with only that', () => {
  const item = {content: 'video', media: 'waves.mp4', label: 'Waves'};
  const zone = L.withMedia({mode: 'shader', shader: 'x', color: '#ff0000'}, item, 8, 10);
  assert.deepEqual([zone.mode, zone.color, zone.shader], ['color', '#000000', '']);
  assert.deepEqual([zone.acts.length, zone.acts[0].start, zone.acts[0].end, zone.acts[0].fit], [1, 0, 10, 'cover']);
  assert.equal(L.fullMedia(zone, 10), zone.acts[0]);
  assert.equal(L.fullMedia(zone, 20), null);
  assert.equal(L.fullMedia({acts: [act(0, 10)]}, 10), null);            // a colour act is not media
  zone.acts[0].fit = 'contain';
  const again = L.withMedia(zone, {content: 'image', media: 'wall', label: 'Wall'}, 0, 10);
  assert.deepEqual([again.acts.length, again.acts[0].media, again.acts[0].fit], [1, 'wall', 'contain']);
  // A card replaces other acts and even a mask; the shelf does not.
  const timed = {mode: 'mask', acts: [act(2, 4), act(5, 6)]};
  assert.equal(L.setMedia(timed, item, 10).acts.length, 1);
  assert.equal(L.setMedia(timed, item, 10).mode, 'color');
  assert.match(L.withMedia({mode: 'color', acts: [act(0, 10)]}, item, 0, 10).error, /Video card/);
});

test('whole-show media follows a new show length, other acts stay', () => {
  const media = L.setMedia({mode: 'color'}, {content: 'image', media: 'wall', label: 'Wall'}, 60);
  const other = {mode: 'color', acts: [act(0, 4)]};
  for (const to of [90, 2.5]) {
    const [first, second] = L.stretchMedia([media, other], 60, to);
    assert.equal(first.acts[0].end, to);
    assert.equal(second, other);
  }
  const faded = {acts: [{...media.acts[0], fadeIn: 5, fadeOut: 5, motion: [{t: 30}]}]};
  const [short] = L.stretchMedia([faded], 60, 8);
  assert.ok(short.acts[0].fadeIn + short.acts[0].fadeOut <= 8);
  assert.deepEqual(short.acts[0].motion, []);
  const outputs = [{name: 'a'}, {name: 'b', zones: [media]}];
  assert.equal(L.stretchOutputs(outputs, 60, 30)[0], outputs[0]);
  assert.equal(L.stretchOutputs(outputs, 60, 30)[1].zones[0].acts[0].end, 30);
});

test('only a very short show with nothing timed grows for a clip or picture', () => {
  const zone = L.setMedia({mode: 'color'}, {content: 'video', media: 'a.mp4', label: 'a'}, 1);
  const show = {duration: 1, tracks: [], outputs: [{zones: [zone, {mode: 'pulse'}]}, {}]};
  assert.equal(L.mediaShowLength(show), 60);
  assert.equal(L.mediaShowLength(show, 93.2), 94);
  assert.equal(L.mediaShowLength(show, 1e6), 86400);
  assert.equal(L.mediaShowLength({...show, duration: 10}), null);
  for (const timed of [{tracks: [{}]}, {song: {id: 'x'}}, {projectionCues: [{}]},
    {outputs: [{zones: [{acts: [act(0, .5)]}]}]}, {outputs: [{zones: [{keys: [{t: 0, value: 1}]}]}]},
    {outputs: [{zones: [{frame: {times: [{start: 0, end: 1}]}}]}]}]) {
    assert.equal(L.mediaShowLength({...show, ...timed}), null, JSON.stringify(timed));
  }
});

test('media names and the first shader of a zone', () => {
  assert.equal(L.mediaLabel('upload_team_photo_1a2b3c4d'), 'team photo');
  assert.equal(L.mediaLabel('My-loop.mp4'), 'My-loop');
  assert.equal(L.mediaLabel('circuitos'), 'circuitos');
  const items = [{id: 'heavy', cost: 'high'}, {id: 'light', cost: 'low'}, {id: 'plasma_clasico', cost: 'low'}];
  assert.equal(L.defaultShader(items), 'plasma_clasico');
  assert.equal(L.defaultShader(items.slice(0, 2)), 'light');
  assert.equal(L.defaultShader(items.slice(0, 1)), 'heavy');
  assert.equal(L.defaultShader([]), 'neon');
});

test('quick animations in a very short slot have fades the desk accepts', () => {
  for (const id of ['show', 'outline', 'dark']) {
    for (let duration = .1; duration <= 1.5; duration = Math.round((duration + .01) * 100) / 100) {
      const made = L.buildAct(id, {duration}).act;
      assert.ok(made.fadeIn + made.fadeOut <= made.end - made.start + 1e-9, `${id} ${duration}`);
    }
  }
});

test('a ripple leaves whole-show media where it is', () => {
  const media = L.setMedia({name: 'M', mode: 'color', points: [[0, 0], [.1, 0], [.1, .1]]},
    {content: 'image', media: 'wall', label: 'Wall'}, 10);
  const pulse = name => ({name, mode: 'pulse', period: 2, points: [[.5, 0], [.6, 0], [.6, .1]]});
  assert.deepEqual(L.rippleGroup([media, pulse('A'), pulse('B')], 10), [1, 2]);
  assert.equal(L.ripple([media, pulse('A'), pulse('B')], {delay: .5, duration: 10}).zones[0], media);
});

test('quick fades act on a whole-show clip itself, and a clip can be swapped at its times', () => {
  const zone = L.setMedia({mode: 'color'}, {content: 'video', media: 'waves.mp4', label: 'Waves'}, 60);
  const faded = L.buildAct('fade-in', {duration: 60, acts: zone.acts});
  assert.deepEqual([faded.acts.length, faded.act.fadeIn, faded.act.fadeOut, faded.act.end], [1, 2, 0, 60]);
  const both = L.buildAct('fade-out', {duration: 3, acts: [{...zone.acts[0], end: 3, fadeIn: 2}]});
  assert.deepEqual([both.act.fadeIn, both.act.fadeOut], [2, 1]);
  assert.match(L.buildAct('dark', {duration: 60, acts: zone.acts}).error, /No free time/);
  const timed = {...zone, acts: [{...zone.acts[0], start: 2.5, end: 20}, {...zone.acts[0], start: 30, end: 40}]};
  assert.equal(L.fullMedia(timed, 60), null);
  assert.equal(L.soleMedia(timed), timed.acts[0]);
  assert.equal(L.soleMedia({...timed, color: '#ff0000'}), null);
  assert.equal(L.soleMedia({...timed, acts: [timed.acts[0], act(30, 40)]}), null);
  const swapped = L.swapMedia(timed, {content: 'image', media: 'wall', label: 'Wall'});
  assert.deepEqual(swapped.acts.map(a => [a.name, a.content, a.media, a.start, a.end]),
    [['Wall', 'image', 'wall', 2.5, 20], ['Wall', 'image', 'wall', 30, 40]]);
});

test('the same content goes to the windows, or to every surface, within what a projector can do', () => {
  const at = x => [[x, .2], [x + .05, .2], [x + .05, .3], [x, .3]];
  const zone = (name, x, extra = {}) => ({name, mode: 'color', color: '#ffffff', color2: '#000000', shader: '',
    points: at(x), level: 1, period: 2, ...extra});
  const zones = [zone('Wall', 0, {points: [[0, 0], [1, 0], [1, 1], [0, 1]]}), zone('Window 1', .1), zone('Window 2', .2),
    zone('Door', .3), zone('Mask 1', .4, {mode: 'mask'}), zone('Window 3', .5)];
  assert.deepEqual(L.alike(zones, 1), {kind: {key: 'Window', label: 'windows'}, same: [2, 5], all: [2, 3, 5]});
  assert.deepEqual(L.alike(zones, 0).all, []);
  assert.equal(L.kindOf('Zone 4'), null);
  assert.deepEqual(L.kindOf('Zone 1 2.3'), {key: 'tile Zone 1', label: 'tiles'});
  zones[1] = {...zones[1], mode: 'gradient', color: '#ff0000', level: .5};
  const same = L.useOn(zones, 1, [2, 5], 60);
  assert.deepEqual([same.done, same.zones[5].mode, same.zones[5].color, same.zones[5].level], [2, 'gradient', '#ff0000', .5]);
  assert.deepEqual(same.zones[5].points, zones[5].points);
  assert.equal(same.zones[3], zones[3]);
  // Four shader zones: the ones that do not fit keep what they had.
  const many = Array.from({length: 6}, (_, i) => zone('Window ' + i, i / 10));
  many[0] = {...many[0], mode: 'shader', shader: 'plasma'};
  const shaders = L.useOn(many, 0, [1, 2, 3, 4, 5], 60);
  assert.deepEqual([shaders.done, shaders.kept.shader, shaders.zones.filter(z => z.mode === 'shader').length], [3, 2, 4]);
  // A clip for the whole show: four at once, and a zone with its own timeline is left alone.
  const clip = {content: 'video', media: 'waves.mp4', label: 'waves'};
  many[0] = L.setMedia(zone('Window 0', 0), clip, 60);
  many[1] = {...many[1], acts: [{content: 'solid', start: 1, end: 2}]};
  const videos = L.useOn(many, 0, [1, 2, 3, 4, 5], 60);
  assert.deepEqual([videos.done, videos.kept.timed, videos.kept.video], [3, 1, 1]);
  assert.deepEqual(videos.zones[2].acts, many[0].acts);
});

test('a box resizes a shape from its upper left corner, within the picture', () => {
  const diamond = [[.3, .2], [.4, .3], [.3, .4], [.2, .3]];
  const wide = L.resizeBox(diamond, .2, -.1);
  assert.deepEqual(L.boundsOf(wide).left, .2);
  assert.ok(Math.abs(L.boundsOf(wide).right - .6) < 1e-9 && Math.abs(L.boundsOf(wide).bottom - .3) < 1e-9);
  assert.equal(L.boundsOf(L.resizeBox(diamond, 5, 5)).right, 1);
  const tiny = L.boundsOf(L.resizeBox(diamond, -5, -5, [.05, .05]));
  assert.ok(Math.abs(tiny.right - tiny.left - .05) < 1e-9 && L.valid(L.resizeBox(diamond, -5, -5, [.05, .05])));
});
