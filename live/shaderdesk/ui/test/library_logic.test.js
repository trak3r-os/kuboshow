'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../library_logic.js');

const shaders = [
  { id: 'a', title: 'Alpha', author: 'Ann', cost: 'low', license_note: 'MIT' },
  { id: 'b', title: 'Beta Waves', author: 'Bob', cost: 'high', license_note: 'CC BY-NC-SA 3.0' },
  { id: 'c', title: 'Gamma', author: 'Cy', cost: 'low' },
  { id: 'd', title: 'Delta', author: 'Ann', cost: 'medium' },
];
const ids = list => list.map(s => s.id).join('');

test('filter by text, cost, license', () => {
  assert.equal(ids(L.filterShaders(shaders, { q: 'ann' })), 'ad');
  assert.equal(ids(L.filterShaders(shaders, { q: ' waves ' })), 'b');
  assert.equal(ids(L.filterShaders(shaders, { cost: 'low' })), 'ac');
  assert.equal(ids(L.filterShaders(shaders, { license: 'commercial' })), 'a');
  assert.equal(ids(L.filterShaders(shaders, { q: 'zzz' })), '');
});

test('favourites come first and favOnly narrows', () => {
  const favs = new Set(['c', 'b']);
  assert.equal(ids(L.filterShaders(shaders, { favs })), 'bcad');
  assert.equal(ids(L.filterShaders(shaders, { favs, favOnly: true })), 'bc');
  assert.equal(ids(L.filterShaders(shaders, { favs, cost: 'low' })), 'cad'.slice(0, 1) + 'a');
});

test('isCommercial', () => {
  assert.equal(L.isCommercial('MIT'), true);
  assert.equal(L.isCommercial('CC BY-NC-SA 3.0'), false);
  assert.equal(L.isCommercial(''), false);
});

test('countByCost', () => {
  assert.deepEqual(L.countByCost(shaders), { low: 2, medium: 1, high: 1 });
});

test('hasContent and replacesText', () => {
  assert.equal(L.hasContent({ name: 'Untitled', scenes: [], cues: [], tracks: [], outputs: [{ zones: [] }] }), false);
  assert.equal(L.hasContent({ scenes: [{}] }), true);
  assert.equal(L.hasContent({ outputs: [{ zones: [{}] }] }), true);
  assert.equal(L.replacesText({ scenes: [] }), 'the empty show');
  assert.equal(L.replacesText({ name: 'Gala', scenes: [{}, {}] }), 'the open show "Gala" (2 scenes)');
  assert.equal(L.replacesText({ name: 'Untitled', scenes: [{}] }), 'the open show (1 scene)');
});

test('nextChunk never passes the total', () => {
  assert.equal(L.nextChunk(0, 100), 36);
  assert.equal(L.nextChunk(90, 100), 100);
  assert.equal(L.nextChunk(0, 5), 5);
});

test('filterShaders can keep only shaders that name their knobs', () => {
  const list = [{ id: 'a', controls: { mando1: 'speed' } }, { id: 'b', controls: {} }, { id: 'c', controls: { mando2: ' ' } }, { id: 'd' }];
  assert.deepEqual(L.filterShaders(list, { knobsOnly: true }).map(s => s.id), ['a']);
  assert.equal(L.filterShaders(list, {}).length, 4);
});
