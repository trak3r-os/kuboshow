'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../scenes_logic.js');

test('suggestName counts up and skips names in use', () => {
  assert.equal(L.suggestName([]), 'Scene 1');
  assert.equal(L.suggestName([{ name: 'Intro' }, { name: 'Finale' }]), 'Scene 3');
  assert.equal(L.suggestName([{ name: 'Scene 2' }]), 'Scene 3');
  assert.equal(L.suggestName([{ name: 'Scene 3' }, { name: 'x' }]), 'Scene 4');
});

test('copyName adds and bumps a copy suffix', () => {
  const s = n => n.map(name => ({ name }));
  assert.equal(L.copyName(s(['A']), 'A'), 'A copy');
  assert.equal(L.copyName(s(['A', 'A copy']), 'A'), 'A copy 2');
  assert.equal(L.copyName(s(['A', 'A copy']), 'A copy'), 'A copy 2');
  assert.ok(L.copyName(s(['x'.repeat(64)]), 'x'.repeat(64)).length <= 64);
});

test('fadeLabel', () => {
  assert.equal(L.fadeLabel(0), 'Cut');
  assert.equal(L.fadeLabel(2), '2 s fade');
  assert.equal(L.fadeLabel(1.25), '1.3 s fade');
});

test('move reorders without mutating', () => {
  const a = ['a', 'b', 'c', 'd'];
  assert.deepEqual(L.move(a, 0, 2), ['b', 'c', 'a', 'd']);
  assert.deepEqual(L.move(a, 3, 0), ['d', 'a', 'b', 'c']);
  assert.deepEqual(L.move(a, 1, 99), ['a', 'c', 'd', 'b']);
  assert.deepEqual(L.move(a, 9, 0), a);
  assert.deepEqual(a, ['a', 'b', 'c', 'd']);
});

test('nextCue', () => {
  assert.equal(L.nextCue(null, 3), 0);
  assert.equal(L.nextCue(0, 3), 1);
  assert.equal(L.nextCue(2, 3), null);
  assert.equal(L.nextCue(null, 0), null);
});

test('cueSteps: where Previous and Go lead, null when there is nowhere to go', () => {
  assert.deepEqual(L.cueSteps(null, 3), { next: 0, previous: null });
  assert.deepEqual(L.cueSteps(0, 3), { next: 1, previous: null });
  assert.deepEqual(L.cueSteps(2, 3), { next: null, previous: 1 });
  assert.deepEqual(L.cueSteps(null, 0), { next: null, previous: null });
  assert.deepEqual(L.cueSteps(null, 3, 1), { next: 2, previous: 1 });      // a look took the wall from cue 2
});

test('dropIndex counts rows above the pointer, ignoring the dragged one', () => {
  const centers = [10, 30, 50, 70];
  assert.equal(L.dropIndex(centers, 0, 0), 0);
  assert.equal(L.dropIndex(centers, 0, 60), 2);
  assert.equal(L.dropIndex(centers, 3, 20), 1);
  assert.equal(L.dropIndex(centers, 1, 500), 3);
});

test('cuePositions and lookSummary', () => {
  assert.deepEqual(L.cuePositions(['a', 'b', 'a']), { a: [1, 3], b: [2] });
  assert.deepEqual(L.lookSummary({ base: { deckA: 'neon', deckB: 'live' } }, { live: 'Video', neon: 'Shader' }),
    { shaderDeck: true, decks: ['Shader', 'Video'] });
  assert.equal(L.lookSummary({ base: { deckA: 'live', deckB: 'object' } }).shaderDeck, false);
});

test('fadeLabel names a transition style', () => {
  assert.equal(L.fadeLabel(2, 'wipe-up'), '2 s wipe up');
  assert.equal(L.fadeLabel(2, 'crossfade'), '2 s fade');
  assert.equal(L.fadeLabel(0, 'iris'), 'Cut');
  assert.equal(L.TRANSITIONS[0][0], 'crossfade');
});

test('transition styles match the server list', () => {
  const source = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../scenes.py'), 'utf8');
  const server = source.match(/^TRANSITIONS = \(([^)]*)\)/m)[1].match(/"[^"]+"/g).map(s => s.slice(1, -1));
  assert.deepEqual(L.TRANSITIONS.map(t => t[0]), server);
});

test('autoLabel', () => {
  assert.equal(L.autoLabel({ on: false }), '');
  assert.equal(L.autoLabel({ on: true, waiting: true }), 'Waiting for the musical clock');
  assert.equal(L.autoLabel({ on: true, unit: 'seconds', remaining: 3.2 }), 'Next cue in 4 s');
  assert.equal(L.autoLabel({ on: true, unit: 'bars', remaining: 1 }), 'Next cue in 1 bar');
  assert.equal(L.autoLabel({ on: true, unit: 'bars', remaining: 2 }), 'Next cue in 2 bars');
});
