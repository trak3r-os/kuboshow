'use strict';
const test = require('node:test');
const assert = require('node:assert');
const H = require('../health_logic.js');

const item = (id, level) => ({ id, level, label: id, value: level + ' value', hint: '' });
const health = (...items) => ({ level: 'ok', items });

test('nothing is shown without a sampler or without readings', () => {
  for (const h of [null, undefined, {}, health()]) assert.deepStrictEqual(H.model(h), { visible: false });
});

test('the worst reading decides, and it comes first', () => {
  const m = H.model(health(item('temp', 'ok'), item('disk', 'warn'), item('hub', 'bad'), item('memory', 'ok')));
  assert.strictEqual(m.level, 'bad');
  assert.strictEqual(m.text, 'Problem');
  assert.deepStrictEqual(m.items.map(i => i.id), ['hub', 'disk', 'temp', 'memory']);
  assert.strictEqual(m.label, 'System health: Problem. hub: bad value. disk: warn value');
});

test('all fine says OK and names nothing', () => {
  const m = H.model(health(item('temp', 'ok')));
  assert.deepStrictEqual([m.level, m.text, m.label], ['ok', 'OK', 'System health: OK']);
});

test('an item is announced when it turns bad, not while it stays bad or merely warns', () => {
  const alerts = H.alerter();
  const ids = (h, at) => alerts(h, at).map(i => i.id);
  assert.deepStrictEqual(ids(health(item('temp', 'warn')), 0), []);
  assert.deepStrictEqual(ids(health(item('temp', 'bad')), 5000), ['temp']);
  assert.deepStrictEqual(ids(health(item('temp', 'bad')), 10000), []);
  assert.deepStrictEqual(ids(null, 15000), []);
});

test('at most one announcement per item every few minutes; other items are independent', () => {
  const alerts = H.alerter();
  const ids = (level, at, id = 'temp') => alerts(health(item(id, level)), at).map(i => i.id);
  assert.deepStrictEqual(ids('bad', 1000), ['temp']);
  ids('warn', 2000);
  assert.deepStrictEqual(ids('bad', 3000), []);
  assert.deepStrictEqual(ids('bad', 4000, 'disk'), ['disk']);
  ids('ok', 5000);
  assert.deepStrictEqual(ids('bad', 1000 + H.REPEAT_MS), ['temp']);
});

test('a slow frame rate lights up without a toast', () => {
  const alerts = H.alerter(), slow = { items: [{ id: 'fps', level: 'bad', label: 'Frame rate', value: '9 fps', hint: '' }] };
  assert.deepEqual(alerts(slow, 0), []);
  assert.equal(H.model(slow).level, 'bad');
});
