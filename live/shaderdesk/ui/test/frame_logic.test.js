'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const F = require('../frame_logic.js');
const L = require('../zone_logic.js');

const rect = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const zone = (name, x, extra = {}) => ({name, mode: 'scene', enabled: true, color: '#ffffff', color2: '#000000',
  points: rect(x, .3, x + .1, .6), ...extra});
const row = () => [zone('C', .7), zone('A', .1), zone('B', .4)];          // left to right: A, B, C
const frame = (outline = {}, extra = {}) => ({color: '#112233', level: .8, offset: 3,
  outline: {...L.ZONE_NEON, ...outline}, times: [], ...extra});
const apply = (zones, options = {}) => F.applyFrames(zones,
  {source: 1, targets: [0, 1, 2], order: 'left', delay: .5, duration: 30, ...options});
const phases = result => result.zones.map(z => z.frame.outline.phase);
const starts = result => result.zones.map(z => z.frame.times[0].start);

test('a new frame is a lit neon line in a colour that shows against the zone', () => {
  const made = F.defaultFrame(zone('A', .1, {mode: 'shader', color: '#ffad57'}));
  assert.deepEqual(made, {color: '#ffad57', level: 1, offset: 0, outline: L.ZONE_NEON, times: []});
  assert.notEqual(made.outline, L.ZONE_NEON);
  assert.equal(F.frameColor(zone('A', .1, {color: '#58a9ff'})), '#58a9ff');            // picture content
  for (const mode of ['color', 'gradient', 'pulse', 'outline']) {
    for (const color of ['#ffad57', '#58a9ff', '#64dfb0', '#ea83ba', '#be9fff', '#4eeaff']) {
      const accent = F.frameColor(zone('A', .1, {mode, color}));
      assert.notEqual(accent, color, mode);
      assert.match(accent, /^#[0-9a-f]{6}$/);
    }
  }
  assert.equal(F.frameColor(zone('A', .1, {mode: 'color', color: '#ffad57'})), '#4eeaff');
  assert.notEqual(F.frameColor(zone('A', .1, {mode: 'pulse', color: '#ffd24f', color2: '#4eeaff'})), '#4eeaff');
  const mask = F.defaultFrame(zone('M', .1, {mode: 'mask', color: '#ea83ba'}));
  assert.equal(mask.offset, 6);
  assert.equal(mask.color, '#ea83ba');
  assert.notEqual(F.frameColor(zone('A', .1, {color: '#000000'})), '#000000');          // a black line shows nothing
});

test('looping looks step the phase so that each rank runs delay seconds later', () => {
  const zones = row();
  zones[1].frame = frame({speed: .5, phase: .1});
  assert.deepEqual(phases(apply(zones)), [.6, .1, .85]);                   // phase - rank * .5 * .5, wrapped
  zones[1].frame = frame({speed: -.5});
  assert.deepEqual(phases(apply(zones)), [.5, 0, .25]);                    // backwards: later is the other way
  for (const style of ['draw', 'trace']) {
    zones[1].frame = frame({style, speed: -.5});
    assert.deepEqual(phases(apply(zones)), [.5, 0, .75], style);           // the pen runs forwards
  }
  for (const style of ['dashes', 'lightning', 'echo', 'sparkle', 'rainbow', 'breathe']) {
    zones[1].frame = frame({style, speed: .2});
    const result = apply(zones);
    assert.deepEqual(phases(result), [.8, 0, .9], style);
    assert.ok(result.zones.every(z => z.frame.outline.style === style));
    assert.equal(result.breathing, false);
  }
});

test('the frame is copied whole, applying again changes nothing and the other zones stay', () => {
  const zones = [...row(), zone('other', .85)];
  zones[1].frame = frame({speed: .5, phase: .1});
  const once = apply(zones);
  assert.equal(once.count, 3);
  assert.equal(once.zones[3], zones[3]);
  for (const z of once.zones.slice(0, 3)) assert.deepEqual([z.frame.color, z.frame.level, z.frame.offset], ['#112233', .8, 3]);
  assert.deepEqual(apply(once.zones).zones, once.zones);
  assert.deepEqual(apply(once.zones, {source: 0}).zones, once.zones);      // from any zone of the set
  assert.equal(zones[0].frame, undefined);                                 // the input is untouched
});

test('same position, same rank; from the centre and alternate', () => {
  const zones = [zone('top', .1), zone('bottom', .1, {points: rect(.1, .7, .2, .9)}), zone('mid', .45), zone('right', .8)];
  zones[0].frame = frame({speed: .5});
  const options = {source: 0, targets: [0, 1, 2, 3]};
  assert.deepEqual(phases(apply(zones, options)), [0, 0, .75, .5]);
  const centre = phases(apply(zones, {...options, order: 'centre', source: 2}));
  assert.equal(centre[0], centre[3]);
  assert.ok(centre[0] !== centre[2]);
  assert.deepEqual(phases(apply(zones, {...options, order: 'alternate'})), [0, 0, .5, 0]);
  assert.deepEqual(phases(apply(zones, {...options, order: 'together'})), [0, 0, 0, 0]);
});

test('a steady line breathes when the order needs movement', () => {
  const zones = row();
  zones[1].frame = frame({style: 'solid', pulse: 0, speed: .5, halo: 12});
  for (const order of ['left', 'centre', 'alternate']) {
    const result = apply(zones, {order});
    assert.equal(result.breathing, true, order);
    assert.ok(result.zones.every(z => z.frame.outline.style === 'breathe' && z.frame.outline.halo === 12 &&
      z.frame.outline.pulse > 0 && z.frame.outline.speed > 0), order);
    assert.equal(apply(result.zones, {order}).breathing, false);
  }
  assert.equal(apply(zones, {order: 'together'}).zones[0].frame.outline.style, 'solid');
});

test('timed frames move their times, not the phase', () => {
  const times = [{start: 2, end: 6, drawIn: 1, drawOut: 1}, {start: 10, end: 12, drawIn: 0, drawOut: 0}];
  const zones = row();
  zones[1].frame = frame({style: 'solid', speed: .5, phase: .2}, {times});
  const result = apply(zones, {delay: 1.5});
  assert.deepEqual(starts(result), [5, 2, 3.5]);
  assert.deepEqual(result.zones[0].frame.times, [{start: 5, end: 9, drawIn: 1, drawOut: 1},
    {start: 13, end: 15, drawIn: 0, drawOut: 0}]);
  assert.deepEqual(phases(result), [.2, .2, .2]);        // the frame clock starts with its time, so that is the delay
  assert.equal(result.breathing, false);
  assert.equal(result.zones[0].frame.outline.style, 'solid');
  // Again, from any zone, with another delay or order: the set starts where it started.
  for (const source of [0, 1, 2]) assert.deepEqual(starts(apply(result.zones, {delay: 1.5, source})), [5, 2, 3.5], source);
  assert.deepEqual(starts(apply(result.zones, {delay: .5, source: 0})), [3, 2, 2.5]);
  assert.deepEqual(starts(apply(result.zones, {order: 'together', source: 0})), [2, 2, 2]);
  // A time moved on purpose, far from the set, is the new start.
  const moved = result.zones.slice();
  moved[1] = {...moved[1], frame: {...moved[1].frame, times: [{...times[0], start: 20, end: 24},
    {...times[1], start: 28, end: 30}]}};
  assert.deepEqual(starts(apply(moved, {delay: .5, source: 1, duration: 60})), [21, 20, 20.5]);
  // Alternate: half a loop of the motion (0.5 loops per second: 1 s).
  assert.deepEqual(starts(apply(zones, {order: 'alternate'})), [2, 2, 3]);
  assert.match(apply(zones, {delay: 20}).error, /"C" would end after the show/);
  assert.match(apply(zones, {delay: NaN}).error, /delay/);
  assert.match(apply(zones, {targets: []}).error, /at least one/);
});

test('without a frame the default one goes to every ticked zone, and masks stand clear', () => {
  const zones = [zone('A', .1, {mode: 'color', color: '#ffad57'}), zone('M', .4, {mode: 'mask'}), zone('C', .7)];
  const result = apply(zones, {source: 0, order: 'together'});
  assert.deepEqual(result.zones.map(z => z.frame.offset), [0, 6, 0]);
  assert.deepEqual(result.zones.map(z => z.frame.color), ['#4eeaff', '#4eeaff', '#4eeaff']);
  assert.ok(result.zones.every(z => z.frame.times.length === 0 && z.frame.outline.phase === 0));
  assert.equal(apply(zones, {source: 1, order: 'together'}).zones[0].frame.offset, 0);
  const sixteen = Array.from({length: L.MAX_ZONES}, (_, i) => zone('Z' + i, i / 20));
  const all = apply(sixteen, {source: 0, targets: [...sixteen.keys()], delay: 60});
  assert.equal(all.count, 16);
  assert.equal(all.zones.length, 16);
  assert.ok(phases(all).every(phase => phase >= 0 && phase < 1));
});

test('remove frames from the ticked zones only', () => {
  const zones = row().map(z => ({...z, frame: frame()}));
  const result = F.removeFrames(zones, [0, 2]);
  assert.equal(result.count, 2);
  assert.deepEqual(result.zones.map(z => 'frame' in z), [false, true, false]);
  assert.equal(F.removeFrames(result.zones, [0, 2]).count, 0);
});

test('the editor offset moves a contour outwards whichever way it winds', () => {
  const square = [[10, 10], [20, 10], [20, 20], [10, 20]];
  assert.deepEqual(F.offsetPoints(square, 2), [[8, 8], [22, 8], [22, 22], [8, 22]]);
  assert.deepEqual(F.offsetPoints(square, -2), [[12, 12], [18, 12], [18, 18], [12, 18]]);
  assert.deepEqual(F.offsetPoints([...square].reverse(), 2), [[8, 22], [22, 22], [22, 8], [8, 8]]);
  assert.deepEqual(F.offsetPoints(square, 0), square);
  const spike = F.offsetPoints([[0, 0], [100, 1], [0, 2]], 5);              // a very sharp corner is clamped
  assert.ok(spike.every(([x, y]) => Number.isFinite(x) && Number.isFinite(y)) && spike[1][0] < 140);
});
