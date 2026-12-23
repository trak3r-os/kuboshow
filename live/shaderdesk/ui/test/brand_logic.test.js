'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../brand_logic.js');

test('file kind, size and type', () => {
  assert.deepEqual(L.checkFile('Acme.SVG', 100), { kind: 'logos', ext: 'svg' });
  assert.deepEqual(L.checkFile('a.otf', 100), { kind: 'fonts', ext: 'otf' });
  assert.match(L.checkFile('a.png', 100).error, /SVG/);
  assert.match(L.checkFile('a.svg', 0).error, /empty/);
  assert.match(L.checkFile('a.svg', 1024 * 1024 + 1).error, /1 MB/);
  assert.match(L.checkFile('a.ttf', 6 * 1024 * 1024).error, /5 MB/);
});

test('the upload name prefers what was typed and has no path characters', () => {
  assert.equal(L.uploadName('', 'My logo v2.svg', 'svg'), 'My logo v2.svg');
  assert.equal(L.uploadName(' Gala/2026? ', 'x.svg', 'svg'), 'Gala 2026.svg');
  assert.equal(L.uploadName('a'.repeat(99), 'x.ttf', 'ttf').length, 52);
});

test('preview path closes every contour', () => {
  assert.equal(L.previewPath([[[0, 0], [1, 0], [1, 1]], [[.2, .2], [.4, .2], [.4, .4]]]),
    'M0 0L1 0L1 1ZM0.2 0.2L0.4 0.2L0.4 0.4Z');
});

test('finds a logo or font wherever a show names it', () => {
  const id = 'logo_acme';
  assert.equal(L.usesAsset({ base: { model: id } }, id), true);
  assert.equal(L.usesAsset({ scenes: [{ layers: [{ params: { font: 'user_a' } }] }] }, 'user_a'), true);
  assert.equal(L.usesAsset({ tracks: [{ param: 'model', keys: [{ t: 0, value: id }] }] }, id), true);
  assert.equal(L.usesAsset({ bindings: [{ param: 'model', low: 'torus', high: id }] }, id), true);
  assert.equal(L.usesAsset({ triggers: [{ action: { type: 'object', name: id } }] }, id), true);
  assert.equal(L.usesAsset({ base: { model: 'torus', text: id }, scenes: [{ name: id }] }, id), false);
});

test('mask and object looks go to deck B facing front', () => {
  const mask = L.maskPatch('logo_a', { deckA: 'neon', material: 'alambre' });
  assert.deepEqual([mask.deckB, mask.model, mask.blend, mask.mix, mask.spin, mask.rotY, mask.material],
    ['object', 'logo_a', 'mask', 1, 0, 0, 'cromo']);
  assert.equal('deckA' in mask, false);
  assert.equal(L.maskPatch('logo_a', { deckA: 'object' }).deckA, 'neon');
  const object = L.objectPatch('logo_a', { deckA: 'text' });
  assert.deepEqual([object.blend, object.spin, 'deckA' in object], ['over', 0.3, false]);
  assert.deepEqual(L.textPatch('user_a', { deckA: 'text' }),
    { deckA: 'neon', deckB: 'text', mix: 1, font: 'user_a', blend: 'over' });
});

test('aspect of the projector picture', () => {
  assert.equal(L.aspectOf({ projectionWidth: 800, projectionHeight: 600 }), 4 / 3);
  assert.equal(L.aspectOf({ canvasWidth: 1280, canvasHeight: 720 }), 16 / 9);
  assert.equal(L.aspectOf(undefined), 16 / 9);
});
