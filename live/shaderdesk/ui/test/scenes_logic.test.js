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
