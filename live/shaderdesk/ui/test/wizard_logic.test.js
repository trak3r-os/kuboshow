'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const W = require('../wizard_logic.js');

const show = (extra = {}) => ({
  name: 'Untitled', duration: 60, scenes: [], cues: [], tracks: [],
  outputs: [{ name: 'Main', testPattern: 'off', zones: [] }], ...extra,
});
const state = (s = {}, projects = []) => ({ show: show(s), projects });

test('blankShow without keep only has name and duration', () => {
  assert.deepEqual(W.blankShow('Gala', show(), false), { name: 'Gala', duration: 60 });
});

test('blankShow with keep copies outputs without zones and quality', () => {
  const src = show({ quality: { scale: 0.75 }, outputs: [{ name: 'L', region: { x: 0 }, zones: [{ name: 'Z' }] }, { name: 'R', zones: [] }] });
  const out = W.blankShow('Gala', src, true);
  assert.deepEqual(out, { name: 'Gala', duration: 60, quality: { scale: 0.75 }, outputs: [{ name: 'L', region: { x: 0 } }, { name: 'R' }] });
  assert.equal(src.outputs[0].zones.length, 1, 'does not mutate the source show');
  assert.notEqual(out.outputs[0], src.outputs[0], 'outputs are copies');
});

test('blankShow with keep and no quality omits the key', () => {
  const out = W.blankShow('X', show(), true);
  assert.equal('quality' in out, false);
  assert.deepEqual(out.outputs, [{ name: 'Main', testPattern: 'off' }]);
});

test('progress lists six steps in order, animate optional', () => {
  const p = W.progress(state(), {});
  assert.deepEqual(p.map(s => s.id), ['event', 'projector', 'zones', 'looks', 'animate', 'save']);
  assert.deepEqual(p.map(s => s.optional), [false, false, false, false, true, false]);
  assert.deepEqual(p.map(s => s.done), [false, false, false, false, false, false]);
});

test('progress done flags follow state and ack', () => {
  const st = state({
    name: 'Gala', scenes: [{ name: 'Scene 1', fade: 2 }],
    outputs: [{ zones: [{ name: 'Zone 1', points: [[0, 0], [1, 0], [0, 1]] }] }],
  }, ['Gala']);
  const p = Object.fromEntries(W.progress(st, { fit: true }).map(s => [s.id, s.done]));
  assert.deepEqual(p, { event: true, projector: true, zones: true, looks: true, animate: false, save: true });
});

test('progress: zones done by ack.noZones, animate by tracks, acts or skip', () => {
  const by = (s, ack) => Object.fromEntries(W.progress(state(s), ack).map(x => [x.id, x.done]));
  assert.equal(by({}, { noZones: true }).zones, true);
  assert.equal(by({ tracks: [{ param: 'hue', keys: [] }] }, {}).animate, true);
  assert.equal(by({ outputs: [{ zones: [{ acts: [{ start: 0, end: 4 }] }] }] }, {}).animate, true);
  assert.equal(by({ outputs: [{ zones: [{ acts: [] }] }] }, {}).animate, false);
  assert.equal(by({}, { skipAnimate: true }).animate, true);
  assert.equal(by({ name: 'Gala' }, {}).save, false, 'save needs the name in projects');
});

test('progress tolerates missing fields', () => {
  const p = W.progress({ show: { name: 'A' } }, undefined);
  assert.equal(p.length, 6);
  assert.equal(p[0].done, true);
  assert.equal(W.progress({}, null).length, 6);
});

test('firstOpen returns the first step not done, skipping none, or null', () => {
  const mk = flags => flags.map((done, i) => ({ id: 's' + i, done, optional: false }));
  assert.equal(W.firstOpen(mk([true, false, false])), 's1');
  assert.equal(W.firstOpen(mk([true, true, true])), null);
  assert.equal(W.firstOpen([]), null);
});

test('sceneName picks the first unused Scene N', () => {
  assert.equal(W.sceneName([]), 'Scene 1');
  assert.equal(W.sceneName([{ name: 'Scene 1' }, { name: 'Intro' }]), 'Scene 2');
  assert.equal(W.sceneName([{ name: 'Scene 2' }]), 'Scene 1');
  assert.equal(W.sceneName([{ name: 'Scene 1' }, { name: 'Scene 2' }, { name: 'Scene 4' }]), 'Scene 3');
  assert.equal(W.sceneName(undefined), 'Scene 1');
});

test('validName trims and rejects bad names', () => {
  assert.equal(W.validName('  Gala 2026  ', 64), 'Gala 2026');
  assert.equal(W.validName('', 64), '');
  assert.equal(W.validName('   ', 64), '');
  assert.equal(W.validName('a/b', 64), '');
  assert.equal(W.validName('a\\b', 64), '');
  assert.equal(W.validName('a\nb', 64), '');
  assert.equal(W.validName('x'.repeat(65), 64), '');
  assert.equal(W.validName('x'.repeat(64), 64), 'x'.repeat(64));
  assert.equal(W.validName(null, 64), '');
});

test('moveCue moves up, down, removes, and never mutates', () => {
  const cues = ['A', 'B', 'C'];
  assert.deepEqual(W.moveCue(cues, 1, -1), ['B', 'A', 'C']);
  assert.deepEqual(W.moveCue(cues, 1, 1), ['A', 'C', 'B']);
  assert.deepEqual(W.moveCue(cues, 1, 0), ['A', 'C']);
  assert.deepEqual(W.moveCue(cues, 0, -1), ['A', 'B', 'C'], 'out of range is a no-op copy');
  assert.deepEqual(W.moveCue(cues, 2, 1), ['A', 'B', 'C']);
  assert.deepEqual(cues, ['A', 'B', 'C']);
  assert.notEqual(W.moveCue(cues, 0, -1), cues);
});

const prog = flags => flags.map((done, i) => ({ id: 's' + i, done, optional: i === 3 }));

test('nextStep returns the following id or null', () => {
  const p = prog([false, false, false, false]);
  assert.equal(W.nextStep(p, 's1'), 's2');
  assert.equal(W.nextStep(p, 's3'), null);
  assert.equal(W.nextStep(p, 'nope'), null);
});

test('advance hands over only when the open step becomes done', () => {
  const before = prog([true, false, false, false]);
  assert.equal(W.advance(before, prog([true, true, false, false]), 's1'), 's2', 'opens the next step that is not done');
  assert.equal(W.advance(before, prog([true, true, true, false]), 's1'), 's3', 'skips steps already done');
  assert.equal(W.advance(before, prog([true, false, false, false]), 's1'), 's1', 'nothing changed');
  assert.equal(W.advance(before, prog([true, true, false, false]), 's2'), 's2', 'another step is open: do not move it');
  assert.equal(W.advance(before, prog([true, true, false, false]), null), null, 'collapsed stays collapsed');
  assert.equal(W.advance(null, prog([true, true, false, false]), 's1'), 's1', 'no previous snapshot');
});

test('advance never moves a step listed in stay', () => {
  const before = prog([true, false, false, false]);
  assert.equal(W.advance(before, prog([true, true, false, false]), 's1', ['s1']), 's1');
  assert.equal(W.advance(before, prog([true, true, false, false]), 's1', ['s2']), 's2');
});

test('advance stays on the last step and never jumps back', () => {
  const before = prog([true, false, true, true]);
  assert.equal(W.advance(before, prog([true, true, true, true]), 's1'), 's1', 'nothing later is pending');
  const late = prog([false, true, true, false]);
  assert.equal(W.advance(late, prog([false, true, true, true]), 's3'), 's3', 'earlier pending steps are not reopened');
});

test('progressText counts required steps and mentions optional animation', () => {
  const p = ids => ['event', 'projector', 'zones', 'looks', 'animate', 'save'].map(id => ({ id, done: ids.includes(id), optional: id === 'animate' }));
  assert.equal(W.progressText(p(['event', 'projector', 'zones'])), '3 of 5 done · animation optional');
  assert.equal(W.progressText(p([])), '0 of 5 done · animation optional');
  assert.equal(W.progressText(p(['event', 'projector', 'zones', 'looks', 'save'])), '5 of 5 done · ready to perform · animation optional');
  assert.equal(W.progressText(p(['event', 'projector', 'zones', 'looks', 'animate', 'save'])), '5 of 5 done · ready to perform');
});

test('describeOutput says where on the canvas an output sits', () => {
  assert.equal(W.describeOutput({ name: 'main', region: { x: 0, y: 0, w: 1, h: 1 } }), 'main · whole canvas');
  assert.equal(W.describeOutput({ name: 'left', region: { x: 0, y: 0, w: 0.5, h: 1 }, enabled: false }), 'left · part of the canvas · off');
  assert.equal(W.describeOutput({}), 'output · whole canvas');
});

test('summaries give one line per step', () => {
  const st = state({
    name: 'Full run', scenes: [{ name: 'Scene 1' }], cues: ['Scene 1'], tracks: [{ param: 'hue' }, { param: 'level' }],
    outputs: [{ name: 'main', zones: [{ name: 'Z', acts: [{}] }, { name: 'Y' }] }],
  }, ['Full run']);
  const s = W.summaries(st, {});
  assert.equal(s.event, 'Event: "Full run"');
  assert.equal(s.projector, '1 output, fills the screen');
  assert.equal(s.zones, '2 zones');
  assert.equal(s.looks, '1 scene, 1 cue');
  assert.equal(s.animate, '2 tracks, 1 zone act');
  assert.equal(s.save, 'Saved as "Full run"');
  const empty = W.summaries(state({ name: 'A' }), {});
  assert.equal(empty.zones, 'No zones, whole screen');
  assert.equal(empty.animate, 'Skipped');
  assert.equal(empty.save, 'Not saved yet');
});

test('matchShaders filters by every word and limits the page', () => {
  const list = [
    { id: 'a_plasma', title: 'Plasma Ball', author: 'ann' },
    { id: 'b_ball', title: 'Bouncy', author: 'bob' },
    { id: 'c', title: 'Plasma Wave', author: 'cy' },
  ];
  assert.deepEqual(W.matchShaders(list, '', 2).items.map(s => s.id), ['a_plasma', 'b_ball']);
  assert.equal(W.matchShaders(list, '', 2).total, 3);
  assert.deepEqual(W.matchShaders(list, 'plasma ball', 10).items.map(s => s.id), ['a_plasma']);
  assert.deepEqual(W.matchShaders(list, 'BOB', 10).items.map(s => s.id), ['b_ball'], 'case-insensitive, author too');
  assert.deepEqual(W.matchShaders(null, 'x', 5), { items: [], total: 0 });
});
