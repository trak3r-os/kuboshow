const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../live_logic.js');

const state = (over = {}, show = {}) => ({
  show: { tracks: [], outputs: [{ zones: [] }], cues: ['A'], tempo: { bpm: 60 }, ...show },
  scene: { auto: { on: false, unit: 'seconds', interval: 10, remaining: null, waiting: false, interrupted: null } },
  play: { autopilot: { on: false, remaining: null } }, playing: false, position: 0, held: null, musical: { arrangementBeat: 0 }, ...over,
});
const auto = extra => ({ scene: { auto: { on: false, unit: 'seconds', interval: 10, interrupted: null, ...extra } } });

test('what moves over time', () => {
  assert.deepEqual(L.timed(state().show), []);
  const show = state({}, { tracks: [{}], performance: { events: [{}, {}] }, outputs: [{ zones: [{ acts: [{}] }, { keys: [] }] }] }).show;
  assert.deepEqual(L.timed(show).map(L.counted), ['1 animated control', '2 timed events', '1 zone that changes over time']);
  assert.ok(L.hasTimeline(show));
});

test('nobody is changing the picture: no chip', () => {
  assert.equal(L.chip(state()), null);
  assert.equal(L.chip(state({ playing: true })), null);      // playing a show with nothing timed
});

test('the chip says who', () => {
  assert.deepEqual(L.chip(state(auto({ on: true, remaining: 11.2 }))), { kind: 'auto', button: 'Stop', text: 'Auto · next in 12 s' });
  assert.equal(L.chip(state(auto({ on: true, unit: 'bars', remaining: 1 }))).text, 'Auto · next in 1 bar');
  assert.equal(L.chip(state({ play: { autopilot: { on: true, remaining: 3 } } })).text, 'Autopilot · next in 3 s');
  const timed = { performance: { events: [{ scene: 'B', beat: 222 }] } };
  assert.equal(L.chip(state({ playing: true, position: 210 }, timed)).text, 'Timeline 3:30 · next scene in 222 s');
  assert.equal(L.chip(state({ playing: true, position: 5 }, { tracks: [{}] })).text, 'Timeline 0:05');
  const held = L.chip(state({ playing: true, held: { scene: 'A', params: ['hue'] } }, { tracks: [{}] }));
  assert.deepEqual(held, { kind: 'held', button: 'Resume animation', text: 'Held by scene A', more: '' });
  const soon = L.chip(state({ playing: true, held: { scene: 'A', params: ['hue'] } }, timed));
  assert.equal(soon.more, 'The timeline changes it in 222 s');
});

test('a stopped auto-cycle can be taken up again, while there is a list', () => {
  assert.equal(L.chip(state(auto({ interrupted: 'look' }))).text, 'Auto stopped by your look');
  assert.equal(L.chip(state(auto({ interrupted: 'blackout' }))).button, 'Resume');
  assert.equal(L.chip(state(auto({ interrupted: 'look' }), { cues: [] })), null);
});

test('clicker keys', () => {
  assert.equal(L.stepKey('PageDown'), 'next');
  assert.equal(L.stepKey('ArrowLeft'), 'previous');
  for (const other of ['a', ' ', 'Enter', 'toString']) assert.equal(L.stepKey(other), null);
});
