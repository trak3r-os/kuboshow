'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../inputs_logic.js');

test('friendly source names', () => {
  assert.equal(L.describe('audio.bass').label, 'Bass');
  assert.equal(L.describe('audio.high').label, 'Treble');
  assert.equal(L.describe('audio.b3').label, 'Sound band 3 (160-320 Hz)');
  assert.equal(L.describe('audio.o2').label, 'Hit in sound band 2');
  assert.equal(L.describe('midi.cc.1.7').label, 'MIDI knob 7');
  assert.equal(L.describe('midi.cc.3.7').label, 'MIDI knob 7 (channel 3)');
  assert.equal(L.describe('lfo.2').label, 'Slow wave 2');
  assert.equal(L.describe('clock.phase.4').label, 'Phrase phase, 4 bars');
  assert.equal(L.describe('osc.fader1').label, 'OSC /fader1');
  assert.equal(L.describe('adc.0').label, 'Analog knob 1');
  assert.equal(L.describe('camera.motion').label, 'Camera: movement');
  assert.equal(L.describe('camera.y').label, 'Camera: where, bottom to top');
  assert.equal(L.familyOf('camera.x'), 'camera');
  assert.equal(L.describe('mystery.x').familyLabel, 'Other');
});

test('families and grouping', () => {
  assert.equal(L.familyOf('audio.bass'), 'audio');
  assert.equal(L.familyOf('audio.b4'), 'bands');
  assert.equal(L.familyOf('clock.beat'), 'clock');
  assert.equal(L.familyOf('nope'), 'other');
  const g = L.groupSources(['midi.cc.1.10', 'audio.bass', 'midi.cc.1.2', 'lfo.1']);
  assert.deepEqual(g.map(x => x.family.id), ['audio', 'midi', 'lfo']);
  assert.deepEqual(g[1].ids, ['midi.cc.1.2', 'midi.cc.1.10']);
});

test('source validation matches the server rules', () => {
  for (const ok of ['audio.beat', 'audio.b8', 'midi.cc.1.7', 'midi.pitch.2', 'osc.fader1', 'osc.a.b', 'gpio.3', 'pad.b.31', 'dmx.512', 'adc.7', 'clock.phase.16', 'lfo.4', 'camera.motion', 'camera.x', 'camera.y'])
    assert.ok(L.isSource(ok), ok);
  for (const bad of ['', 'audio.x', 'midi.cc.1', 'dmx.513', 'pad.a.16', 'lfo.5', 'camera.z', 'osc./x', 'gpio.', null])
    assert.ok(!L.isSource(bad), String(bad));
});

test('recipes follow the schema and show their state', () => {
  const has = p => ['level', 'hue', 'pulse'].includes(p);
  const bindings = [{ source: 'audio.bass', param: 'level', low: 0, high: 1 }, { source: 'midi.cc.1.1', param: 'hue', low: 0, high: 1 }];
  const r = L.recipeStates(bindings, has);
  assert.deepEqual(r.map(x => x.id), ['bass-level', 'beat-pulse', 'treble-hue']);
  assert.equal(r[0].active, true);
  assert.equal(r[1].active, false);
  assert.equal(r[2].active, false);
  assert.equal(r[2].taken, 'midi.cc.1.1');
});

test('recipe binding uses the full range unless the recipe narrows it', () => {
  const spec = { type: 'number', min: -3, max: 3 };
  const wave = L.RECIPES.find(x => x.id === 'wave-speed');
  assert.deepEqual(L.recipeBinding(wave, spec), { source: 'lfo.1', param: 'speed', low: 0.3, high: 1.5 });
  const beat = L.RECIPES.find(x => x.id === 'beat-pulse');
  const b = L.recipeBinding(beat, { type: 'number', min: 0, max: 1 });
  assert.deepEqual(b, { source: 'audio.beat', param: 'pulse', low: 0, high: 1, response: { release: 250 } });
  b.response.release = 1;
  assert.equal(beat.response.release, 250, 'the recipe is not shared with the binding');
});

test('smoothing presets round-trip and custom is detected', () => {
  for (const s of L.SMOOTHING) assert.equal(L.smoothingOf({ attack: s.attack, release: s.release }), s.id);
  assert.equal(L.smoothingOf(undefined), 'off');
  assert.equal(L.smoothingOf({ attack: 7, release: 9 }), 'custom');
});

test('makeResponse drops defaults and clamps', () => {
  assert.deepEqual(L.makeResponse({ threshold: 0, attack: 0, release: 0, curve: 'linear' }), {});
  assert.deepEqual(L.makeResponse({ threshold: 2, attack: 9999, release: 12.4, curve: 'square' }),
    { threshold: 1, attack: 5000, release: 12, curve: 'square' });
});

test('invert swaps the range only for numbers', () => {
  assert.deepEqual(L.invertRange({ low: 0, high: 1, param: 'x' }), { low: 1, high: 0, param: 'x' });
  assert.ok(L.isInverted({ low: 1, high: 0 }));
  assert.ok(!L.isInverted({ low: 'a', high: 'b' }));
});

test('norm places a value inside the parameter range', () => {
  const spec = { type: 'number', min: -3, max: 3 };
  assert.equal(L.norm(0, spec), 0.5);
  assert.equal(L.norm(9, spec), 1);
  assert.equal(L.norm(1, { type: 'enum' }), 0);
});

test('trigger phrases and test sequences', () => {
  assert.equal(L.condPhrase({ type: 'above', level: 0.6 }), 'is above 60%');
  assert.equal(L.condPhrase({ type: 'every', n: 4 }), 'pulses, every 4 times');
  assert.equal(L.condPhrase({ type: 'every', n: 1 }), 'pulses (every time)');
  assert.deepEqual(L.testSequence({ cond: { type: 'rise' } }), [0, 1]);
  assert.deepEqual(L.testSequence({ cond: { type: 'below' } }), [1, 0]);
  assert.equal(L.testSequence({ cond: { type: 'every', n: 3 } }).length, 6);
});

test('device status distinguishes off, silent and receiving', () => {
  assert.equal(L.deviceStatus('audio', false, true, [], null).state, 'off');
  assert.equal(L.deviceStatus('audio', true, false, [], null).state, 'stopped');
  assert.equal(L.deviceStatus('audio', true, true, [], null).state, 'waiting');
  assert.equal(L.deviceStatus('audio', true, true, ['audio.rms'], 0.001).state, 'quiet');
  assert.equal(L.deviceStatus('audio', true, true, ['audio.rms'], 0.3).state, 'receiving');
  assert.equal(L.deviceStatus('midi', true, true, ['audio.rms'], null).state, 'waiting');
  assert.equal(L.deviceStatus('midi', true, true, ['midi.cc.1.1', 'midi.cc.1.2'], null).text, 'Receiving data (2 signals)');
  assert.equal(L.deviceStatus('artnet', true, true, ['dmx.1'], null).state, 'receiving');
});
