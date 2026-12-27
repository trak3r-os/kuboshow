const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../overlay_logic.js');

const state = (overlay, values = {}, output = {}) => ({ values, render: {}, show: { overlay,
  outputs: [{ crop: { l: 0, r: 0, t: 0, b: 0 }, region: { x: 0, y: 0, w: 1, h: 1 }, ...output }] } });

test('the quick button appears only when there is something to show', () => {
  assert.equal(L.quick(state(undefined), 'text'), null);
  assert.equal(L.quick(state({ text: { text: '  ', shown: false } }), 'text'), null);
  assert.deepEqual(L.quick(state({ text: { text: 'Hola', shown: true } }), 'text'), { shown: true, label: 'Hide text' });
  assert.deepEqual(L.quick(state({ logo: { image: 'upload_a', shown: false } }), 'logo'), { shown: false, label: 'Show logo' });
});

test('a finger on the monitor is a place on the picture, through crop and region', () => {
  assert.deepEqual(L.placeAt(state(), 0.25, 0.5), { x: 0.25, y: 0.5 });
  const cropped = state({}, {}, { crop: { l: 0.2, r: 0, t: 0, b: 0.5 } });
  assert.deepEqual(L.placeAt(cropped, 0.6, 0.25), { x: 0.5, y: 0.5 });
  assert.deepEqual(L.placeAt(cropped, 0, 1), { x: 0, y: 1 });
  const half = state({}, {}, { region: { x: 0.5, y: 0, w: 0.5, h: 1 } });
  assert.deepEqual(L.placeAt(half, 0.5, 0.5), { x: 0.75, y: 0.5 });
  assert.deepEqual(L.onMonitor(half, [0.75, 0.5, 0.25, 0.2]), { left: 25, top: 40, width: 50, height: 20 });
});

test('the outline stays inside the picture, as the desk places the block', () => {
  assert.deepEqual(L.kept([0.5, 0.5, 0.4, 0.2], { x: 1, y: 0 }), [0.78, 0.12000000000000001, 0.4, 0.2]);
  assert.equal(L.kept([0.5, 0.5, 1, 0.2], { x: 0.1, y: 0.5 })[0], 0.5);
});

test('the title field says how many letters the wall shows', () => {
  const three = state({}, { deckA: 'text' });
  assert.deepEqual([L.titleNote(three, 'A'.repeat(30)).count, L.titleNote(three, 'A'.repeat(30)).over], ['30/24', true]);
  assert.match(L.titleNote(three, 'A'.repeat(30)).note, /first 24 letters/);
  assert.match(L.titleNote(state({}, { deckA: 'neon' }), 'Hi').note, /small title in the corner/);
});

test('the corner title is offered for removal only while it is drawn', () => {
  assert.equal(L.cornerTitle(state({}, { text: 'KuboShow', deckA: 'neon' })), 'KuboShow');
  assert.equal(L.cornerTitle(state({}, { text: 'KuboShow', deckB: 'text' })), '');
  assert.equal(L.cornerTitle(state({}, { text: '' })), '');
});
