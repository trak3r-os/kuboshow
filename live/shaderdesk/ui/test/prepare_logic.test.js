const test = require('node:test');
const assert = require('node:assert/strict');
const P = require('../prepare_logic.js');

const status = (more = {}) => ({ available: true, running: false, ready: false, again: false, report: null, ...more });
const report = (more = {}) => ({ complete: true, now: true, done: 57, total: 57, problems: 0, when: 1, ...more });

test('progress says where it is and how long is left', () => {
  assert.equal(P.progress({ done: 11, total: 57, left: 62 }), '12 of 57, about 1 min left');
  assert.equal(P.progress({ done: 0, total: 57, left: 150 }), '1 of 57, about 3 min left');
  assert.equal(P.progress({ done: 56, total: 57, left: 2 }), '57 of 57, less than a minute left');
  assert.equal(P.progress({ done: 57, total: 57 }), '57 of 57');
});

test('the block follows the state of the desk', () => {
  assert.equal(P.mode(status({ available: false })), 'unavailable');
  assert.equal(P.mode(status()), 'idle');
  assert.equal(P.mode(status({ running: true })), 'running');
  assert.equal(P.mode(status({ report: report({ complete: false }) })), 'stopped');
  assert.equal(P.mode(status({ again: true, report: report({ now: false }) })), 'again');
  assert.equal(P.mode(status({ ready: true, report: report() })), 'ready');
});

test('notes and buttons in plain words', () => {
  assert.match(P.note(status()), /wall keeps its current picture/);
  assert.match(P.note(status({ again: true })), /restarted/);
  assert.equal(P.note(status({ ready: true, report: report() })), 'Ready: all 57 checked, nothing missing.');
  assert.equal(P.button(status()), 'Get the show ready');
  assert.equal(P.button(status({ ready: true, report: report() })), 'Run it again');
  assert.equal(P.summary([{}, {}]), '2 things to look at');
});

test('long lists of scenes are cut, and a new report is noticed', () => {
  assert.deepEqual(P.scenes(['a', 'b', 'c', 'd', 'e', 'f']), { shown: ['a', 'b', 'c', 'd'], more: 2 });
  const state = { show: { name: 'S' }, prepare: status({ report: report() }) };
  assert.notEqual(P.signature(state), P.signature({ ...state, show: { name: 'T' } }));
  assert.equal(P.signature({ show: { name: 'S' }, prepare: status() }), '');
});
