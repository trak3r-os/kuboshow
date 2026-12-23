'use strict';
const test = require('node:test');
const assert = require('node:assert');
const {execFileSync} = require('node:child_process');
const path = require('node:path');
const F = require('../frame_times_logic.js');

const square = (x, w = .2) => [[x, .2], [x + w, .2], [x + w, .6], [x, .6]];
const zone = (extra = {}) => ({name: 'Door', mode: 'color', enabled: true, color: '#ff0000', points: square(.1), ...extra});
const act = (start, end, extra = {}) => ({name: 'Mine', start, end, content: 'solid', media: '', color: '#ffffff',
  fit: 'contain', fadeIn: 0, fadeOut: 0, offset: 0, speed: 1, motion: [], ...extra});
const brief = acts => acts.map(a => [a.name, a.start, a.end, a.fadeIn, a.fadeOut]);
const times = frame => frame.times.map(t => [t.start, t.end, t.drawIn, t.drawOut]);

// The server's own validators (zone_frame.py and zone_timeline.py) accept what the logic builds.
function serverAccepts(zones) {
  const code = 'import json,sys\nfrom zone_frame import validate_frame\nfrom zone_timeline import validate_acts\n' +
    'for zone in json.load(sys.stdin):\n    validate_frame(zone["frame"]); validate_acts(zone.get("acts", []))\n';
  execFileSync('python3', ['-c', code], {cwd: path.join(__dirname, '..', '..'), input: JSON.stringify(zones),
    stdio: ['pipe', 'pipe', 'pipe']});
}

test('on an empty zone the sequence also keeps it dark before and after', () => {
  const result = F.sequence(zone(), {playhead: 10, duration: 60});
  assert.deepStrictEqual([result.start, result.end, result.select], [10, 22, 10]);
  assert.deepStrictEqual(times(result.patch.frame), [[10, 22, 2, 1.5]]);
  assert.deepStrictEqual(brief(result.patch.acts),
    [['Dark, then reveal', 0, 14, 0, 1.5], ['Fade to dark', 20.5, 60, 1.5, 0]]);
  assert.ok(result.patch.acts.every(a => a.content === 'black'));
  assert.deepStrictEqual(result.patch.frame.outline, F.LOOK);
  serverAccepts([result.patch]);
});

test('a new frame can be seen over its zone and an existing frame keeps its look', () => {
  for (const color of ['#000010', '#ff4fa3']) {
    const made = F.sequence(zone({color}), {playhead: 0, duration: 60}).patch.frame;
    assert.notStrictEqual(made.color, color);
    assert.strictEqual(made.offset, 0);
  }
  assert.strictEqual(F.sequence(zone({mode: 'shader'}), {playhead: 0, duration: 60}).patch.frame.color, '#ff0000');
  assert.ok(F.sequence(zone({mode: 'mask'}), {playhead: 0, duration: 60}).patch.frame.offset > 0);
  const frame = {color: '#00ff00', level: 0, offset: 5, outline: {...F.LOOK, style: 'chase'}, times: []};
  const made = F.sequence(zone({frame}), {playhead: 0, duration: 60}).patch.frame;
  assert.deepStrictEqual([made.color, made.level, made.offset, made.outline.style], ['#00ff00', 1, 5, 'chase']);
});

test('with acts only the free slot is used and the rest is left alone', () => {
  const acts = [act(0, 2), act(30, 34)];
  const result = F.sequence(zone({acts}), {playhead: 1, duration: 60});
  assert.deepStrictEqual(brief(result.patch.acts), [['Mine', 0, 2, 0, 0], ['Dark, then reveal', 2, 6, 0, 1.5],
    ['Fade to dark', 12.5, 14, 1.5, 0], ['Mine', 30, 34, 0, 0]]);
  assert.strictEqual(result.patch.acts[0], acts[0]);
  serverAccepts([result.patch]);
});

test('scales down in proportion when there is less than 12 s and refuses below 3 s', () => {
  const half = F.sequence(zone({acts: [act(6, 8)]}), {playhead: 0, duration: 8});
  assert.deepStrictEqual(times(half.patch.frame), [[0, 6, 1, .75]]);
  assert.deepStrictEqual(brief(half.patch.acts).slice(0, 2),
    [['Dark, then reveal', 0, 2, 0, .75], ['Fade to dark', 5.25, 6, .75, 0]]);
  const tight = F.sequence(zone(), {playhead: 0, duration: 3});
  assert.deepStrictEqual(times(tight.patch.frame), [[0, 3, .5, .38]]);
  serverAccepts([half.patch, tight.patch]);
  const refused = F.sequence(zone(), {playhead: 6, duration: 8});
  assert.match(refused.error, /less than 3 s/);
  assert.strictEqual(refused.need, 18);
  // a short gap is skipped for the next one that is long enough
  assert.strictEqual(F.sequence(zone({acts: [act(2, 4)]}), {playhead: 0, duration: 30}).start, 4);
});

test('a mask only gets the frame time', () => {
  const result = F.sequence(zone({mode: 'mask'}), {playhead: 2, duration: 60});
  assert.deepStrictEqual(Object.keys(result.patch), ['frame']);
  serverAccepts([result.patch]);
});

test('a second press at a later playhead cuts its own dark acts', () => {
  const first = zone(F.sequence(zone(), {playhead: 0, duration: 60}).patch);
  const second = F.sequence(first, {playhead: 30, duration: 60});
  assert.deepStrictEqual(times(second.patch.frame), [[0, 12, 2, 1.5], [30, 42, 2, 1.5]]);
  assert.deepStrictEqual(brief(second.patch.acts), [['Dark, then reveal', 0, 4, 0, 1.5],
    ['Dark between frames', 10.5, 34, 1.5, 1.5], ['Fade to dark', 40.5, 60, 1.5, 0]]);
  serverAccepts([second.patch]);
  // same playhead: it goes right after the first one
  assert.strictEqual(F.sequence(first, {playhead: 0, duration: 60}).start, 12);
  // before the first sequence, inside the dark lead-in
  const later = zone(F.sequence(zone(), {playhead: 30, duration: 60}).patch);
  const earlier = F.sequence(later, {playhead: 5, duration: 60});
  assert.deepStrictEqual(brief(earlier.patch.acts), [['Dark, then reveal', 0, 9, 0, 1.5],
    ['Dark between frames', 15.5, 34, 1.5, 1.5], ['Fade to dark', 40.5, 60, 1.5, 0]]);
  serverAccepts([earlier.patch]);
  // an act the user renamed is theirs and is not cut
  const mine = {...first, acts: first.acts.map(a => ({...a, name: 'Keep'}))};
  assert.match(F.sequence(mine, {playhead: 30, duration: 60}).error, /less than 3 s/);
});

test('up to 16 frame times, then a refusal; every press stays valid', () => {
  let one = zone();
  for (let i = 0; i < 16; i++) one = {...one, ...F.sequence(one, {playhead: i * 13 + .37, duration: 600}).patch};
  assert.strictEqual(one.frame.times.length, 16);
  serverAccepts([one]);
  assert.match(F.sequence(one, {playhead: 300, duration: 600}).error, /16 frame times/);
});

test('every zone one after another, left to right', () => {
  const zones = [zone({name: 'Right', points: square(.7)}), zone({name: 'Left', points: square(.05)}),
    zone({name: 'Left below', points: square(.06)}), zone({name: 'Off', enabled: false, points: square(.4)}),
    zone({name: 'Hole', mode: 'mask', points: square(.4)})];
  const result = F.sequenceAll(zones, {playhead: 3, duration: 60, delay: .5});
  assert.deepStrictEqual(result.zones.map(z => z.frame?.times[0].start), [4, 3, 3, undefined, 3.5]);
  assert.ok(result.zones.every(z => !z.frame || z.frame.times[0].end - z.frame.times[0].start === 12));
  assert.strictEqual(result.zones[3], zones[3]);
  assert.strictEqual(result.zones[4].acts, undefined);
  assert.strictEqual(result.end, 16);
  serverAccepts(result.zones.filter(z => z.frame));
  // a second press lands after the first on all of them
  const again = F.sequenceAll(result.zones, {playhead: 3, duration: 60, delay: .5});
  assert.strictEqual(again.start, 15);
  serverAccepts(again.zones.filter(z => z.frame));
  // shortened to fit the show, the same length everywhere
  const short = F.sequenceAll(zones, {playhead: 0, duration: 10, delay: 1});
  assert.ok(short.zones.filter(z => z.frame).every(z => Math.abs(z.frame.times[0].end - z.frame.times[0].start - 8) < 1e-9));
  serverAccepts(short.zones.filter(z => z.frame));
});

test('all zones refuses what does not fit and offers a longer show', () => {
  const zones = [zone({points: square(.1)}), zone({points: square(.5)})];
  const result = F.sequenceAll(zones, {playhead: 0, duration: 8, delay: 6});
  assert.match(result.error, /needs at least 9 s/);
  assert.strictEqual(result.need, 18);
  assert.ok(F.sequenceAll(zones, {playhead: 0, duration: result.need, delay: 6}).zones);
  assert.match(F.sequenceAll(zones, {playhead: 0, duration: 60, delay: NaN}).error, /delay/);
  assert.match(F.sequenceAll([zone({enabled: false})], {playhead: 0, duration: 60, delay: 0}).error, /no enabled zone/);
});

test('dragging a frame time keeps to neighbours and the show, and shrinks the draws', () => {
  const list = [{start: 2, end: 6, drawIn: 1, drawOut: 1}, {start: 10, end: 20, drawIn: 4, drawOut: 2}];
  assert.deepStrictEqual(F.dragTime(list, 1, 'move', 0, 30, .05).times[1], {...list[1], start: 6, end: 16});
  assert.deepStrictEqual(F.dragTime(list, 1, 'move', 99, 30, .05).times[1], {...list[1], start: 20, end: 30});
  assert.deepStrictEqual(F.dragTime(list, 0, 'end', 99, 30, .05).times[0].end, 10);
  const short = F.dragTime(list, 1, 'end', 13, 30, .05).times[1];
  assert.deepStrictEqual(short, {start: 10, end: 13, drawIn: 2, drawOut: 1});
  const tiny = F.dragTime(list, 1, 'start', 99, 30, .05).times[1];
  assert.strictEqual(tiny.start, 19.9);
  assert.ok(tiny.drawIn + tiny.drawOut <= .1 + 1e-9);
  assert.strictEqual(F.dragTime(list, 0, 'move', 2.01, 30, .05), null);
  serverAccepts([{frame: {...F.newFrame(zone()), times: [list[0], tiny]}}]);
});

test('editing, adding and duplicating frame times', () => {
  const list = [{start: 2, end: 6, drawIn: 1, drawOut: 1}, {start: 10, end: 14, drawIn: 0, drawOut: 0}];
  assert.strictEqual(F.editTime(list, 0, {drawIn: 2.5}, 30).times[0].drawIn, 2.5);
  assert.match(F.editTime(list, 0, {drawIn: 3.5}, 30).error, /longer than/);
  assert.match(F.editTime(list, 0, {end: 11}, 30).error, /overlap/);
  assert.match(F.editTime(list, 1, {end: 31}, 30).error, /inside the show/);
  assert.match(F.editTime(list, 0, {end: 2.05}, 30).error, /0.1/);
  assert.deepStrictEqual(F.editTime(list, 0, {end: 3}, 30).times[0], {start: 2, end: 3, drawIn: .5, drawOut: .5});
  assert.strictEqual(F.editTime(list, 0, {start: 20, end: 24}, 30).select, 20);

  const added = F.addTime(list, {playhead: 3, duration: 30});
  assert.deepStrictEqual(added.times.map(t => [t.start, t.end]), [[2, 6], [6, 10], [10, 14]]);
  assert.strictEqual(added.select, 6);
  assert.strictEqual(F.addTime(list, {playhead: 29.8, duration: 30}).select, 0);
  assert.match(F.addTime([{start: 0, end: 30}], {playhead: 0, duration: 30}).error, /No free time/);
  assert.strictEqual(F.duplicateTime(list, 0, 30).select, 6);
  assert.match(F.duplicateTime(list, 1, 16).error, /No free time/);
});

test('the show cannot end before an act or a frame time', () => {
  assert.strictEqual(F.lastEnd([{zones: [{acts: [act(0, 5)]}, {frame: {times: [{start: 1, end: 9}]}}]}, {}]), 9);
});

const clip = (start, end, extra = {}) => act(start, end, {name: 'Waves', content: 'video', media: 'waves.mp4', fit: 'cover', ...extra});
const onBlack = (acts, extra = {}) => zone({color: '#000000', acts, ...extra});

test('a clip that fills the show starts once the frame is drawn, and plays on to the end', () => {
  const result = F.sequence(onBlack([clip(0, 60)]), {playhead: 0, duration: 60});
  assert.deepStrictEqual([result.start, result.end], [0, 60]);
  assert.deepStrictEqual(times(result.patch.frame), [[0, 60, 2, 1.5]]);
  assert.deepStrictEqual(brief(result.patch.acts), [['Waves', 2.5, 60, 1.5, 1.5]]);
  assert.deepStrictEqual([result.patch.acts[0].media, result.patch.acts[0].fit], ['waves.mp4', 'cover']);
  const tight = F.sequence(onBlack([clip(0, 3)]), {playhead: 0, duration: 3}).patch;
  assert.deepStrictEqual(brief(tight.acts), [['Waves', .63, 3, .38, .38]]);
  const moving = F.sequence(onBlack([clip(0, 10, {motion: [{t: 9}]})]), {playhead: 0, duration: 10}).patch;
  assert.deepStrictEqual(moving.acts[0].motion, []);                       // its act is now 7.92 s long
  serverAccepts([result.patch, tight, moving]);
  // Shorter than the sequence needs: the show can grow, clip included.
  assert.strictEqual(F.sequence(onBlack([clip(0, 1)]), {playhead: 0, duration: 1}).need, 12);
});

test('a clip with its own times is repeated after them; over another look it is left alone', () => {
  const result = F.sequence(onBlack([clip(0, 20)]), {playhead: 5, duration: 60});
  assert.deepStrictEqual(brief(result.patch.acts), [['Waves', 0, 20, 0, 0], ['Waves', 22.5, 60, 1.5, 1.5]]);
  assert.match(F.sequence(zone({acts: [clip(0, 60)]}), {playhead: 0, duration: 60}).error, /less than 3 s/);
});

test('one zone after another: clips play to the end of the show, other zones keep their 12 s', () => {
  const zones = [onBlack([clip(0, 60)]), zone({points: square(.7)})];
  const result = F.sequenceAll(zones, {playhead: 0, duration: 60, delay: 1});
  assert.deepStrictEqual(result.zones.map(z => times(z.frame)[0].slice(0, 2)), [[0, 60], [1, 13]]);
  assert.strictEqual(result.end, 60);
  serverAccepts(result.zones);
});
