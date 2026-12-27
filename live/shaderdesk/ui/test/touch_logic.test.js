const test = require('node:test');
const assert = require('node:assert');
const L = require('../touch_logic.js');

test('a press is sent down, a move updates it and a lift sends down false once', () => {
  const hand = L.fingers();
  assert.ok(hand.press(41, .5, .25));
  assert.ok(hand.changed);
  assert.deepStrictEqual(hand.take(), [{ id: 0, x: .5, y: .25, down: true }]);
  assert.ok(!hand.changed && hand.waiting);
  hand.move(41, .5, .25);
  assert.ok(!hand.changed);
  hand.move(41, .75, 1.4);
  assert.deepStrictEqual(hand.take(), [{ id: 0, x: .75, y: 1, down: true }]);
  hand.lift(41);
  assert.deepStrictEqual(hand.take(), [{ id: 0, x: .75, y: 1, down: false }]);
  assert.ok(!hand.waiting);
  assert.deepStrictEqual(hand.take(), []);
});

test('a tap shorter than a message is still a press and then a release', () => {
  const hand = L.fingers();
  hand.press(7, .1, .1);
  hand.lift(7);
  assert.strictEqual(hand.take()[0].down, true);
  assert.ok(hand.changed, 'the release goes without waiting');
  assert.strictEqual(hand.take()[0].down, false);
  assert.ok(!hand.waiting);
});

test('a new press does not take the number of a finger the desk has not heard of', () => {
  const hand = L.fingers();
  hand.press(1, .1, .1);
  hand.lift(1);
  hand.press(1, .9, .9);
  assert.deepStrictEqual(hand.take().map(p => [p.id, p.x, p.down]), [[0, .1, true], [1, .9, true]]);
  assert.deepStrictEqual(hand.take().map(p => [p.id, p.down]), [[0, false], [1, true]]);
  assert.strictEqual(hand.down.length, 1);
});

test('eight fingers and no more', () => {
  const hand = L.fingers();
  for (let i = 0; i < 8; i++) assert.ok(hand.press(i, .5, .5));
  assert.ok(!hand.press(8, .5, .5));
  assert.ok(!hand.press(3, .5, .5), 'the same pointer is one finger');
  assert.strictEqual(hand.take().length, 8);
  hand.liftAll();
  assert.ok(hand.take().every(p => !p.down));
  assert.ok(!hand.waiting);
});

test('20 messages a second while moving, a heartbeat while resting, nothing without fingers', () => {
  const hand = L.fingers();
  assert.ok(!L.due(hand, 1000));
  hand.press(1, .5, .5);
  assert.ok(!L.due(hand, L.GAP - 1));
  assert.ok(L.due(hand, L.GAP));
  hand.take();
  assert.ok(!L.due(hand, L.GAP));
  assert.ok(L.due(hand, L.BEAT));
  assert.ok(L.BEAT < 1000);
});

test('the pad has the shape of the picture', () => {
  assert.deepStrictEqual(L.fit(390, 600, 4 / 3), { width: 390, height: 292 });
  assert.deepStrictEqual(L.fit(800, 300, 4 / 3), { width: 400, height: 300 });
  assert.strictEqual(L.fit(160, 900, undefined).height, 90);
});

test('the line above the pad says when the wall does not answer, and offers a look that does', () => {
  const info = { name: 'Disco tunnel', answers: false, dark: false, frozen: false, looks: [{ id: 'touch_1', name: 'Light Paint' }] };
  const state = L.status(info, true);
  assert.strictEqual(state.tone, 'warn');
  assert.match(state.text, /Disco tunnel.*does not answer to touch/);
  assert.deepStrictEqual(state.offer, info.looks[0]);
  assert.strictEqual(L.status({ ...info, answers: true }, true).offer, null);
  assert.match(L.status({ ...info, dark: true }, true).text, /blackout/);
  assert.match(L.status({ ...info, frozen: true }, true).text, /frozen/);
  assert.strictEqual(L.status(info, false).tone, 'bad');
});

test('undo puts the look of before back, or the show', () => {
  assert.deepStrictEqual(L.undo('party_2'), { action: 'look', id: 'party_2' });
  assert.deepStrictEqual(L.undo(null), { action: 'back' });
});

test('colours go round and match the hue the wall gets', () => {
  assert.strictEqual(L.colour(L.COLOURS.length + 1), L.COLOURS[1]);
  assert.strictEqual(L.colour(NaN), L.COLOURS[0]);
  assert.ok(L.COLOURS.every(c => c.hue >= 0 && c.hue <= 1 && c.css.includes(String(Math.round(c.hue * 360)))));
});

test('the trail under a finger is short', () => {
  assert.deepStrictEqual(L.trim([{ at: 0 }, { at: 900 }], 1000), [{ at: 900 }]);
});
