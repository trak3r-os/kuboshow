'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const R = require('../shader_rank.js');

const s = (id, extra = {}) => ({ id, title: id, author: 'someone', cost: 'low', thumbnail: '/t/' + id + '.jpg', controls: {}, runnable: true, ...extra });
const knobs = n => Object.fromEntries(['mando1', 'mando2', 'mando3', 'mando4'].slice(0, n).map((k, i) => [k, 'knob ' + i]));

test('made for this desk first, then named knobs (more first), thumbnail, cost, title', () => {
  const list = [
    s('plain_low'), s('plain_high', { cost: 'high' }), s('no_thumb', { thumbnail: null }),
    s('two', { controls: knobs(2) }), s('four', { controls: knobs(4) }),
    s('mine_plain', { author: 'kuboshow' }), s('mine_knobs', { author: 'KuboShow', controls: knobs(1) }),
    s('dead', { runnable: false, author: 'kuboshow', controls: knobs(4) }),
  ];
  assert.deepEqual(R.sort(list).map(x => x.id),
    ['mine_knobs', 'mine_plain', 'four', 'two', 'plain_low', 'plain_high', 'no_thumb', 'dead']);
});

test('ties fall back to title then id, and sorting is stable and does not mutate', () => {
  const list = [s('b', { title: 'Same' }), s('a', { title: 'Same' }), s('c', { title: 'Alpha' })];
  const copy = list.slice();
  assert.deepEqual(R.sort(list).map(x => x.id), ['c', 'a', 'b']);
  assert.deepEqual(list, copy);
  assert.deepEqual(R.sort(R.sort(list)).map(x => x.id), ['c', 'a', 'b']);
});

test('knobNames capitalises, trims and skips empty names', () => {
  assert.deepEqual(R.knobNames({ controls: { mando1: 'rotation speed', mando2: '  ', mando3: 'Zoom', other: 'x' } }),
    { mando1: 'Rotation speed', mando3: 'Zoom' });
  assert.deepEqual(R.knobNames({}), {});
  assert.deepEqual(R.knobNames(null), {});
});

test('knobBadge', () => {
  assert.equal(R.knobBadge(s('x')), '');
  assert.equal(R.knobBadge(s('x', { controls: knobs(1) })), '1 knob');
  assert.equal(R.knobBadge(s('x', { controls: knobs(4) })), '4 knobs');
});
