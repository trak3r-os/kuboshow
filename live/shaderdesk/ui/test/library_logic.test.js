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

test('measured only hides repository shaders without a measurement, never imports', () => {
  const list = [{ id: 'a', drm_fps: 30 }, { id: 'b', measured: true }, { id: 'c', measured: false },
    { id: 'u', measured: false, user: true }];
  assert.equal(ids(L.filterShaders(list, { measuredOnly: true })), 'abu');
  assert.equal(ids(L.filterShaders(list)), 'abcu');
  assert.equal(ids(L.filterShaders(list, { userOnly: true, measuredOnly: true })), 'u');
});

test('chips of an unmeasured shader', () => {
  assert.deepEqual(L.measureChips({ id: 'a' }), []);
  assert.deepEqual(L.measureChips({ measured: false, gpu_ms: null }).map(c => c.text), ['Not measured on the Pi']);
  const chips = L.measureChips({ measured: false, gpu_ms: 34, note: 'n' });
  assert.deepEqual(chips.map(c => c.text), ['Not measured on the Pi', 'Pi GPU test: 34 ms at 640x360']);
  assert.equal(chips[1].title, 'n');
});

test('import checks before sending', () => {
  assert.equal(L.titleFromFile('my_cool-wave.frag'), 'my cool wave');
  assert.match(L.importProblem('  ', 'x'), /Paste/);
  assert.match(L.importProblem('a'.repeat(L.MAX_SHADER_BYTES + 1), 'x'), /128 KB/);
  assert.match(L.importProblem('é'.repeat(70000), 'x'), /128 KB/);          // bytes, not characters
  assert.match(L.importProblem('void main(){}', ' '), /title/);
  assert.equal(L.importProblem('void main(){}', 'x'), '');
});
