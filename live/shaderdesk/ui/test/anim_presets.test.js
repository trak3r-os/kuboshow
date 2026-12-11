'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('../anim_presets.js');

const NUM = { type: 'number', min: 0, max: 1, step: 0.01 };
const WIDE = { type: 'number', min: -3, max: 3, step: 0.01 };
const OPTS = { type: 'enum', options: ['a', 'b', 'c', 'd', 'e'] };
const BOOL = { type: 'bool' };

/* What model._validate_track and validate() demand of a track. */
function assertValid(keys, spec, duration) {
  assert.ok(keys.length >= 1 && keys.length <= 256, 'key count ' + keys.length);
  let prev = -1;
  for (const k of keys) {
    assert.ok(Number.isFinite(k.t) && k.t >= 0 && k.t <= duration + 1e-9, 't in range: ' + k.t);
    assert.ok(k.t > prev, 'strictly increasing t: ' + k.t + ' after ' + prev);
    prev = k.t;
    assert.ok(['linear', 'hold'].includes(k.curve), 'curve ' + k.curve);
    if (spec.type === 'number') assert.ok(typeof k.value === 'number' && k.value >= spec.min && k.value <= spec.max, 'value ' + k.value);
    else if (spec.type === 'bool') assert.equal(typeof k.value, 'boolean');
    else assert.ok(spec.options.includes(k.value), 'option ' + k.value);
  }
}

test('every preset on a number control gives valid keys', () => {
  for (const p of A.presetsFor(NUM)) for (const spec of [NUM, WIDE]) {
    const r = A.generate({ preset: p.id, spec, low: spec.min, high: spec.max, start: 2, length: 20, duration: 30 });
    assertValid(r.keys, spec, 30);
    assert.equal(r.keys[0].t, 2, p.id + ' starts at start');
    assert.ok(r.keys[r.keys.length - 1].t <= 22 + 1e-9);
  }
});

test('every preset on option and bool controls gives valid keys', () => {
  for (const spec of [OPTS, BOOL]) for (const p of A.presetsFor(spec)) {
    const r = A.generate({ preset: p.id, spec, low: spec.type === 'bool' ? false : 'a', high: spec.type === 'bool' ? true : 'e', start: 0, length: 10, duration: 10 });
    assertValid(r.keys, spec, 10);
    assert.ok(r.keys.every(k => k.curve === 'hold'), p.id + ' is stepped');
  }
});

test('presets are limited to what suits the kind of control', () => {
  const num = A.presetsFor(NUM).map(p => p.id), disc = A.presetsFor(OPTS).map(p => p.id);
  assert.ok(num.includes('wave') && num.includes('fadeIn') && !num.includes('cycle'));
  assert.deepEqual(disc.sort(), ['blink', 'bounce', 'cycle', 'hold', 'random']);
  assert.deepEqual(A.presetsFor({ type: 'text' }), []);
  assert.equal(A.kindOf({ type: 'enum', options: [] }), null);
  assert.throws(() => A.generate({ preset: 'wave', spec: OPTS, start: 0, length: 5 }), /does not apply/);
  assert.throws(() => A.generate({ preset: 'cycle', spec: NUM, start: 0, length: 5 }), /does not apply/);
  assert.throws(() => A.generate({ preset: 'nope', spec: NUM, start: 0, length: 5 }), /Unknown preset/);
  assert.throws(() => A.generate({ preset: 'wave', spec: { type: 'text' }, start: 0, length: 5 }), /cannot be animated/);
});

test('fade in and fade out go between the two values', () => {
  const i = A.generate({ preset: 'fadeIn', spec: NUM, low: 0.2, high: 0.9, start: 1, length: 4 }).keys;
  assert.deepEqual(i, [{ t: 1, value: 0.2, curve: 'linear' }, { t: 5, value: 0.9, curve: 'linear' }]);
  const o = A.generate({ preset: 'fadeOut', spec: NUM, low: 0.2, high: 0.9, start: 1, length: 4 }).keys;
  assert.deepEqual(o.map(k => k.value), [0.9, 0.2]);
  const r = A.generate({ preset: 'ramp', spec: NUM, low: 0.8, high: 0.1, start: 0, length: 3 }).keys;
  assert.deepEqual(r.map(k => k.value), [0.8, 0.1]);
});

test('values are clamped to the control range', () => {
  const r = A.generate({ preset: 'wave', spec: NUM, low: -5, high: 7, start: 0, length: 8 });
  assertValid(r.keys, NUM, 8);
  assert.equal(Math.min(...r.keys.map(k => k.value)), 0);
  assert.equal(Math.max(...r.keys.map(k => k.value)), 1);
});

test('wave: sine shape, repeats, key budget', () => {
  const r = A.generate({ preset: 'wave', spec: NUM, low: 0, high: 1, start: 0, length: 8, repeats: 2 });
  assert.equal(r.repeats, 2);
  assert.equal(r.keys.length, 2 * 12 + 1);
  assert.equal(r.keys[0].value, 0);
  const mid = r.keys.find(k => k.t === 2);
  assert.equal(mid.value, 1, 'peak half way through the first cycle');
  assert.equal(r.keys[r.keys.length - 1].value, 0);
  const big = A.generate({ preset: 'wave', spec: NUM, low: 0, high: 1, start: 0, length: 120, repeats: 60 });
  assert.ok(big.keys.length <= 256);
  assert.equal(big.repeats, 60);
  const huge = A.generate({ preset: 'wave', spec: NUM, low: 0, high: 1, start: 0, length: 600, repeats: 500 });
  assert.ok(huge.keys.length <= 256 && huge.repeats < 500 && huge.warnings.length);
});

test('too many repeats for a short length are reduced', () => {
  const r = A.generate({ preset: 'pulse', spec: NUM, low: 0, high: 1, start: 0, length: 1, repeats: 50 });
  assert.ok(r.repeats <= 10);
  assertValid(r.keys, NUM, 1);
});

test('pulse, bounce, sawtooth, blink, steps shapes', () => {
  const g = (preset, extra) => A.generate(Object.assign({ preset, spec: NUM, low: 0, high: 1, start: 0, length: 4, repeats: 2 }, extra)).keys;
  const pulse = g('pulse');
  assert.deepEqual(pulse.map(k => k.value), [0, 1, 0, 1, 0]);
  assert.ok(pulse[1].t < 0.5, 'the rise is quick');
  assert.deepEqual(g('bounce').map(k => [k.t, k.value]), [[0, 0], [1, 1], [2, 0], [3, 1], [4, 0]]);
  const saw = g('sawtooth');
  assert.deepEqual(saw.map(k => k.value), [0, 1, 0, 1, 0]);
  assert.equal(saw[1].curve, 'hold');
  assert.ok(saw[2].t - saw[1].t < 0.1, 'the drop is quick');
  const blink = g('blink');
  assert.deepEqual(blink.map(k => k.value), [0, 1, 0, 1, 0]);
  assert.ok(blink.every(k => k.curve === 'hold'));
  const steps = g('steps', { levels: 4, repeats: 1 });
  assert.deepEqual(steps.map(k => k.value), [0, 1 / 3, 2 / 3, 1, 1].map(v => Math.round(v * 1e4) / 1e4));
  assert.ok(steps.every(k => k.curve === 'hold'));
  assert.deepEqual(steps.map(k => k.t), [0, 1, 2, 3, 4]);
});

test('hold keeps a value for the whole stretch', () => {
  const r = A.generate({ preset: 'hold', spec: NUM, low: 0.4, high: 0.9, start: 3, length: 5 }).keys;
  assert.deepEqual(r, [{ t: 3, value: 0.4, curve: 'linear' }, { t: 8, value: 0.4, curve: 'linear' }]);
  const o = A.generate({ preset: 'hold', spec: OPTS, low: 'c', start: 0, length: 5 }).keys;
  assert.deepEqual(o.map(k => k.value), ['c', 'c']);
});

test('random walk is reproducible and seed dependent', () => {
  const g = seed => A.generate({ preset: 'random', spec: WIDE, low: -1, high: 2, start: 0, length: 16, points: 10, seed }).keys;
  assert.deepEqual(g(5), g(5));
  assert.notDeepEqual(g(5), g(6));
  assert.equal(g(5).length, 10);
  assert.ok(g(5).every(k => k.value >= -1 && k.value <= 2));
  assert.equal(g(5)[9].t, 16);
  const steps = A.generate({ preset: 'random', spec: NUM, low: 0, high: 1, start: 0, length: 8, points: 4, smooth: false, seed: 3 }).keys;
  assert.equal(steps.length, 5);
  assert.ok(steps.every(k => k.curve === 'hold'));
  assert.equal(steps[4].t, 8);
  assert.equal(steps[4].value, steps[3].value);
});

test('rng is deterministic', () => {
  const a = A.rng(42), b = A.rng(42);
  for (let i = 0; i < 5; i++) assert.equal(a(), b());
  const v = A.rng(1)(); assert.ok(v >= 0 && v < 1);
});

test('options: step through, bounce, blink, random', () => {
  const g = (preset, extra) => A.generate(Object.assign({ preset, spec: OPTS, low: 'b', high: 'd', start: 0, length: 6 }, extra)).keys;
  assert.deepEqual(g('cycle').map(k => k.value), ['b', 'c', 'd', 'd']);
  assert.deepEqual(g('cycle').map(k => k.t), [0, 2, 4, 6]);
  assert.deepEqual(g('cycle', { repeats: 2 }).map(k => k.value), ['b', 'c', 'd', 'b', 'c', 'd', 'd']);
  assert.deepEqual(g('cycle', { low: 'd', high: 'b' }).map(k => k.value), ['d', 'c', 'b', 'b']);
  assert.deepEqual(g('bounce', { repeats: 1 }).map(k => k.value), ['b', 'c', 'd', 'c', 'b']);
  assert.deepEqual(g('blink', { repeats: 2 }).map(k => k.value), ['b', 'd', 'b', 'd', 'b']);
  const r = g('random', { points: 6, seed: 9 });
  assert.deepEqual(r, g('random', { points: 6, seed: 9 }));
  for (let i = 1; i < r.length - 1; i++) assert.notEqual(r[i].value, r[i - 1].value);
  assert.ok(r.every(k => ['b', 'c', 'd'].includes(k.value)));
});

test('options: unknown from/to fall back to the first and last option; a single option works', () => {
  const r = A.generate({ preset: 'cycle', spec: OPTS, low: 'zzz', high: 'zzz2', start: 0, length: 5 }).keys;
  assert.deepEqual(r.map(k => k.value), ['a', 'b', 'c', 'd', 'e', 'e']);
  const one = A.generate({ preset: 'blink', spec: { type: 'enum', options: ['x'] }, low: 'x', high: 'x', start: 0, length: 2 }).keys;
  assertValid(one, { type: 'enum', options: ['x'] }, 2);
});

test('bool: blink and hold', () => {
  const b = A.generate({ preset: 'blink', spec: BOOL, low: false, high: true, start: 0, length: 4, repeats: 2 }).keys;
  assert.deepEqual(b.map(k => k.value), [false, true, false, true, false]);
  const h = A.generate({ preset: 'hold', spec: BOOL, low: true, start: 1, length: 2 }).keys;
  assert.deepEqual(h.map(k => k.value), [true, true]);
});

test('a long option list stays within the key limit', () => {
  const big = { type: 'enum', options: Array.from({ length: 200 }, (_, i) => 'o' + i) };
  const r = A.generate({ preset: 'cycle', spec: big, low: 'o0', high: 'o199', start: 0, length: 400, repeats: 3 });
  assertValid(r.keys, big, 400);
  const r2 = A.generate({ preset: 'cycle', spec: big, low: 'o0', high: 'o10', start: 0, length: 600, repeats: 200 });
  assertValid(r2.keys, big, 600);
});

test('start and length are checked against the show duration', () => {
  const r = A.generate({ preset: 'fadeIn', spec: NUM, low: 0, high: 1, start: 5, length: 10, duration: 8 });
  assert.equal(r.end, 8);
  assert.equal(r.keys[r.keys.length - 1].t, 8);
  assert.ok(r.warnings.length);
  assert.throws(() => A.generate({ preset: 'fadeIn', spec: NUM, start: 8, length: 1, duration: 8 }), /after the end/);
  assert.throws(() => A.generate({ preset: 'fadeIn', spec: NUM, start: 0, length: 0 }), /greater than zero/);
  assert.throws(() => A.generate({ preset: 'fadeIn', spec: NUM, start: 0, length: NaN }), /greater than zero/);
  const neg = A.generate({ preset: 'fadeIn', spec: NUM, low: 0, high: 1, start: -4, length: 2 });
  assert.equal(neg.keys[0].t, 0);
});

test('times are rounded to milliseconds and never repeat', () => {
  const r = A.generate({ preset: 'wave', spec: NUM, low: 0, high: 1, start: 0.1234567, length: 7.777777, repeats: 3 });
  for (const k of r.keys) assert.equal(k.t, Math.round(k.t * 1000) / 1000);
  assertValid(r.keys, NUM, 8);
});

test('merge: replace and range', () => {
  const old = [{ t: 0, value: 0.1, curve: 'linear' }, { t: 5, value: 0.5, curve: 'linear' }, { t: 10, value: 0.9, curve: 'hold' }, { t: 20, value: 0.2, curve: 'linear' }];
  const fresh = [{ t: 4, value: 0, curve: 'linear' }, { t: 12, value: 1, curve: 'linear' }];
  assert.deepEqual(A.merge(old, fresh, { mode: 'replace' }).keys, fresh);
  const m = A.merge(old, fresh, { mode: 'range', start: 4, end: 12 }).keys;
  assert.deepEqual(m.map(k => k.t), [0, 4, 12, 20]);
  assert.equal(m[3].value, 0.2);
  assert.deepEqual(A.merge([], fresh, { mode: 'range', start: 4, end: 12 }).keys, fresh);
  const same = A.merge([{ t: 4, value: 0.7 }], fresh, { mode: 'range', start: 4, end: 12 }).keys;
  assert.equal(same.length, 2);
  assert.equal(same[0].value, 0);
});

test('merge refuses more than 256 keys', () => {
  const old = Array.from({ length: 200 }, (_, i) => ({ t: 100 + i, value: 0.5, curve: 'linear' }));
  const fresh = Array.from({ length: 100 }, (_, i) => ({ t: i * 0.5, value: 0.5, curve: 'linear' }));
  const r = A.merge(old, fresh, { mode: 'range', start: 0, end: 50 });
  assert.match(r.error, /256/);
  assert.equal(A.merge(old, fresh, { mode: 'replace' }).keys.length, 100);
});

test('valueAt matches the server interpolation', () => {
  const keys = [{ t: 1, value: 0, curve: 'linear' }, { t: 3, value: 1, curve: 'hold' }, { t: 5, value: 0.5, curve: 'linear' }];
  assert.equal(A.valueAt(keys, 0.5), null);
  assert.equal(A.valueAt(keys, 1), 0);
  assert.equal(A.valueAt(keys, 2), 0.5);
  assert.equal(A.valueAt(keys, 3), 1);
  assert.equal(A.valueAt(keys, 4), 1);
  assert.equal(A.valueAt(keys, 9), 0.5);
  const o = [{ t: 0, value: 'a', curve: 'hold' }, { t: 2, value: 'b', curve: 'hold' }];
  assert.equal(A.valueAt(o, 1.9), 'a');
  assert.equal(A.valueAt(o, 2), 'b');
});

test('curvePoints and icons', () => {
  for (const p of A.PRESETS) {
    const { keys, spec } = A.iconShape(p.id);
    const pts = A.curvePoints(keys, spec, 0, 1);
    assert.ok(pts.length >= 2, p.id);
    for (const [x, y] of pts) assert.ok(x >= 0 && x <= 1 && y >= 0 && y <= 1, p.id + ' point ' + x + ',' + y);
  }
  const stairs = A.curvePoints([{ t: 0, value: 0, curve: 'hold' }, { t: 1, value: 1, curve: 'hold' }], NUM, 0, 2);
  assert.deepEqual(stairs, [[0, 0], [0.5, 0], [0.5, 1], [1, 1]]);
});

test('defaultRange', () => {
  assert.deepEqual(A.defaultRange(NUM, 0.3, 'wave'), { low: 0, high: 1 });
  assert.deepEqual(A.defaultRange(NUM, 0.6, 'fadeIn'), { low: 0, high: 0.6 });
  assert.deepEqual(A.defaultRange(NUM, 0, 'fadeOut'), { low: 0, high: 1 });
  const w = A.defaultRange(WIDE, 0, 'wave');
  assert.ok(w.low >= -3 && w.high <= 3 && w.low < 0 && w.high > 0);
  const edge = A.defaultRange(WIDE, 3, 'wave');
  assert.equal(edge.high, 3); assert.equal(+(edge.high - edge.low).toFixed(3), 3);
  assert.deepEqual(A.defaultRange(BOOL, false, 'blink'), { low: false, high: true });
  assert.deepEqual(A.defaultRange(OPTS, 'a', 'cycle'), { low: 'a', high: 'd' });
  assert.deepEqual(A.defaultRange(OPTS, 'e', 'cycle'), { low: 'e', high: 'b' });
});

test('toSeconds, fmtLength, summary', () => {
  assert.equal(A.toSeconds(8, 's'), 8);
  assert.equal(A.toSeconds(8, 'beats', { bpm: 120 }), 4);
  assert.equal(A.toSeconds(2, 'bars', { bpm: 120, beatsPerBar: 4 }), 4);
  assert.equal(A.toSeconds(1, 'bars', { bpm: 60 }), 4);
  assert.equal(A.fmtLength(8), '8 s');
  assert.equal(A.fmtLength(2.5), '2.5 s');
  assert.equal(A.fmtLength(90), '1 min 30 s');
  assert.equal(A.fmtLength(180), '3 min');
  assert.equal(A.summary('Hue', 'wave', 8, 4), 'Hue: wave, 8 s × 4');
  assert.equal(A.summary('Hue', 'fadeIn', 8, 1), 'Hue: fade in, 8 s');
});
