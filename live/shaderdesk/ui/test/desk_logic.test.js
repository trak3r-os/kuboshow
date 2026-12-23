'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../desk_logic.js');

const shaders = [
  { id: 'b_wave', title: 'Blue Wave', author: 'ann', cost: 'low', runnable: true },
  { id: 'a_tunnel', title: 'Tunnel', author: 'bob', cost: 'high', runnable: true },
  { id: 'c_plasma', title: 'Wave Plasma', author: 'cy', cost: 'medium', runnable: true },
];

test('usedSources reads the decks, or the visible layers in layers mode', () => {
  assert.deepEqual(L.usedSources({ values: { deckA: 'neon', deckB: 'object' } }), { neon: ['Deck A'], object: ['Deck B'] });
  assert.deepEqual(L.usedSources({ values: { deckA: 'neon', deckB: 'neon' } }), { neon: ['Deck A', 'Deck B'] });
  const layers = { render: { modo: 'layers' }, values: { deckA: 'neon' },
    activeLayers: [{ source: 'text', name: 'Title' }, { source: 'grid', name: 'Hidden', enabled: false }] };
  assert.deepEqual(L.usedSources(layers), { text: ['Title'] });
});

test('groupInfo: core first, used sources next, unused collapsed with a hint', () => {
  const used = L.usedSources({ values: { deckA: 'neon', deckB: 'object' } });
  assert.equal(L.groupInfo('Decks', used).used, true);
  assert.ok(L.groupInfo('Decks', used).tier < L.groupInfo('Shader', used).tier);
  const shader = L.groupInfo('Shader', used);
  assert.equal(shader.used, true);
  assert.equal(shader.hint, 'In use: Deck A');
  const sprite = L.groupInfo('Sprite', used);
  assert.equal(sprite.used, false);
  assert.equal(sprite.hint, 'Used when a deck is set to Sprite');
  assert.ok(sprite.tier > L.groupInfo('Post-processing', used).tier);
  assert.equal(L.groupInfo('Image and video', used).hint, 'Used when a deck is set to Image or Video');
  assert.equal(L.groupInfo('Image and video', used, true).hint, 'Used when a layer uses Image or Video');
  assert.equal(L.groupInfo('Channels', used).advanced, true);
  assert.equal(L.groupInfo('Mystery', used).used, true);
});

test('unitFor prefers the schema unit', () => {
  assert.equal(L.unitFor('rotX', {}), '°');
  assert.equal(L.unitFor('hue', {}), '');
  assert.equal(L.unitFor('hue', { unit: 's' }), 's');
});

test('rankShaders: built-in Neon is always offered', () => {
  const all = L.rankShaders(shaders, {});
  assert.ok(all.some(s => s.id === 'neon'));
  assert.equal(all.length, 4);
});

test('rankShaders without a query: current, recent, favourites, then the shared default order', () => {
  const ids = L.rankShaders(shaders, { current: 'c_plasma', recent: ['a_tunnel'], favs: ['b_wave'] }).map(s => s.id);
  assert.deepEqual(ids, ['c_plasma', 'a_tunnel', 'b_wave', 'neon']);
  const plain = L.rankShaders(shaders, {}).map(s => s.id);
  assert.equal(plain[0], 'neon');                         // made for this desk comes first
  const withKnobs = [{ id: 'z_knobs', title: 'Zed', cost: 'high', runnable: true, controls: { mando1: 'speed' } }, ...shaders];
  assert.equal(L.rankShaders(withKnobs, {})[1].id, 'z_knobs');   // named knobs beat A-Z and cost
  assert.deepEqual(L.rankShaders(withKnobs, { knobs: true }).map(s => s.id), ['z_knobs']);
});

test('rankShaders with a query: title prefix beats later matches; all words must match', () => {
  assert.deepEqual(L.rankShaders(shaders, { query: 'wave' }).map(s => s.id), ['c_plasma', 'b_wave']);
  assert.deepEqual(L.rankShaders(shaders, { query: 'blue wave' }).map(s => s.id), ['b_wave']);
  assert.deepEqual(L.rankShaders(shaders, { query: 'bob' }).map(s => s.id), ['a_tunnel']);
  assert.deepEqual(L.rankShaders(shaders, { query: 'zzz' }), []);
});

test('rankShaders filters by cost, recent and favourites', () => {
  assert.deepEqual(L.rankShaders(shaders, { cost: 'high' }).map(s => s.id), ['a_tunnel']);
  assert.deepEqual(L.rankShaders(shaders, { only: 'recent', recent: ['b_wave'] }).map(s => s.id), ['b_wave']);
  assert.deepEqual(L.rankShaders(shaders, { only: 'favs', favs: new Set(['a_tunnel']) }).map(s => s.id), ['a_tunnel']);
});

test('pushRecent keeps newest first without duplicates', () => {
  assert.deepEqual(L.pushRecent(['a', 'b', 'c'], 'b'), ['b', 'a', 'c']);
  assert.deepEqual(L.pushRecent(['a', 'b'], 'z', 2), ['z', 'a']);
  assert.deepEqual(L.pushRecent(undefined, 'a'), ['a']);
});

test('randomLook stays in range, leaves linked controls alone and picks at most one effect', () => {
  const unit = { min: 0, max: 1 };
  const schema = { mando1: unit, mando2: unit, mando3: unit, mando4: unit, hue: { min: -180, max: 180 }, bloom: unit, vhs: unit, strobe: unit };
  for (let seed = 0; seed < 50; seed++) {
    let n = seed / 50;
    const patch = L.randomLook(schema, ['mando2'], () => (n = (n * 7.13 + 0.31) % 1));
    assert.ok(!('mando2' in patch) && !('strobe' in patch));
    for (const [key, value] of Object.entries(patch)) assert.ok(value >= schema[key].min && value <= schema[key].max, key);
    assert.ok(['bloom', 'vhs'].filter(key => patch[key] > 0).length <= 1);
  }
});
