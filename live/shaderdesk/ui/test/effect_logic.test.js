'use strict';
const test = require('node:test');
const assert = require('node:assert');
const L = require('../effect_logic.js');

const tile = id => L.TILES.find(t => t.id === id);
const state = (values = {}, extra = {}) => ({
  values, show: { bindings: [], scenes: [], tracks: [], outputs: [], tempo: { lfos: [{ id: 1, wave: 'ramp', beats: 1 }, { id: 2, wave: 'sine', beats: 4 }] }, ...extra },
  scene: { current: null },
});

test('twelve tiles, each with its own effect, named like the Play pads', () => {
  assert.equal(L.TILES.length, 12);
  assert.equal(new Set(L.TILES.map(t => Object.keys(t.params)[0])).size, 12);
  for (const name of ['Glitch', 'Kaleido', 'Swirl', 'Trails', 'Pixels', 'Heat', 'Strobe']) assert.ok(L.TILES.some(t => t.label === name), name);
});

test('a tile shows the truth of the desk: on, strength and what moves it', () => {
  assert.deepEqual(L.tileState(tile('glow'), state({ bloom: 0 })), { on: false, strength: 0, link: null, beat: false, track: false });
  assert.equal(L.tileState(tile('glow'), state({ bloom: .4 })).strength, .4);
  // a second effect of the tile does not turn it on by itself
  assert.equal(L.tileState(tile('glitch'), state({ glitch: 0, aberration: .5 })).on, false);
  const beating = L.tileState(tile('glow'), state({ bloom: .2 }, { bindings: [{ source: 'lfo.1', param: 'bloom', low: .8, high: .08 }] }));
  assert.equal(beating.on, true);
  assert.equal(beating.strength, .8);     // the top of the swing, not the momentary value
  assert.equal(beating.beat, true);
  const knob = L.tileState(tile('glow'), state({ bloom: 0 }, { bindings: [{ source: 'midi.cc.1.7', param: 'bloom', low: 0, high: 1 }] }));
  assert.equal(knob.on, false);           // a knob that has not been touched moves nothing
});

test('the scene on air puts its links over the ones of the show', () => {
  const s = state({}, { bindings: [{ source: 'audio.bass', param: 'bloom', low: 0, high: 1 }],
    scenes: [{ name: 'A', bindings: [{ source: 'lfo.2', param: 'bloom', low: 0, high: 1 }] }] });
  assert.equal(L.linkFor(s, 'bloom').source, 'audio.bass');
  s.scene.current = 'A';
  assert.equal(L.linkFor(s, 'bloom').source, 'lfo.2');
});

test('links in plain words', () => {
  const s = state();
  const describe = () => ({ label: 'Bass' });
  assert.equal(L.linkName(s, 'lfo.1').short, 'On the beat');
  assert.equal(L.linkName(s, 'clock.beat').short, 'On the beat');
  assert.equal(L.linkName(s, 'lfo.2').short, 'Moving by itself');
  assert.equal(L.linkName(s, 'audio.bass', describe).short, 'Follows the sound: Bass');
  assert.equal(L.linkName(s, 'midi.cc.1.7', () => ({ label: 'MIDI knob 7' })).short, 'Linked to MIDI knob 7');
  assert.equal(L.stopText(s, 'lfo.2'), 'Stop moving by itself');
  assert.equal(L.ended(s, 'audio.bass'), 'follows the sound');
});

test('only what moves by itself is taken away, in the show and in the scene on air', () => {
  assert.ok(['lfo.1', 'clock.beat', 'audio.bass', 'camera.motion'].every(L.selfMoving));
  assert.ok(!['midi.cc.1.7', 'osc.fader1', 'gpio.3', 'pad.a.0', 'dmx.1', 'adc.0'].some(L.selfMoving));
  const doc = { bindings: [{ source: 'lfo.1', param: 'glitch' }, { source: 'midi.cc.1.1', param: 'glitch' }, { source: 'lfo.1', param: 'hue' }],
    scenes: [{ name: 'A', bindings: [{ source: 'audio.beat', param: 'glitch' }] }, { name: 'B', bindings: [{ source: 'audio.beat', param: 'glitch' }] }] };
  const removed = L.unlink(doc, ['glitch'], L.selfMoving, 'A');
  assert.deepEqual(removed.map(b => b.source), ['lfo.1', 'audio.beat']);
  assert.deepEqual(doc.bindings.map(b => b.source), ['midi.cc.1.1', 'lfo.1']);
  assert.equal(doc.scenes[0].bindings.length, 0);
  assert.equal(doc.scenes[1].bindings.length, 1);
});

test('strength and links to the beat', () => {
  assert.deepEqual(L.values(tile('glitch'), .5), { glitch: .5, aberration: .35 });
  assert.deepEqual(L.values(tile('glitch'), 0), { glitch: 0, aberration: 0 });
  assert.deepEqual(L.beatLinks(tile('glow'), .8, 'lfo.1'), [{ source: 'lfo.1', param: 'bloom', low: .8, high: .08 }]);
  assert.deepEqual(L.rescale({ source: 'lfo.1', param: 'bloom', low: .8, high: .08 }, .4), { source: 'lfo.1', param: 'bloom', low: .4, high: .04 });
});

test('effects no tile shows are still told, and zones that hide them', () => {
  const s = state({ vignette: .5, bloom: .5, aberration: .2 });
  assert.deepEqual(L.otherEffects(s, ['bloom', 'aberration', 'vignette']), ['aberration', 'vignette']);
  s.values.glitch = 1;
  assert.deepEqual(L.otherEffects(s, ['bloom', 'aberration', 'vignette', 'glitch']), ['vignette']);
  assert.equal(L.hidden(s), false);
  s.show.outputs = [{ zones: [{ mode: 'shader' }] }];
  assert.equal(L.hidden(s), true);
  s.show.outputs[0].zones.push({ mode: 'scene' });
  assert.equal(L.hidden(s), false);
});
