const test = require('node:test');
const assert = require('node:assert/strict');
const P = require('../play_logic.js');

const catalogue = {
  moods: [{ id: 'party', label: 'Party' }, { id: 'walls', label: 'Your walls' }],
  looks: [{ id: 'party_1', name: 'Disco', mood: 'party', shader: 'a' }, { id: 'walls_1', name: 'Fire', mood: 'walls', shader: 'b' }],
};
const state = (play = {}, show = {}) => ({
  show: { name: 'Untitled', outputs: [{}], scenes: [], ...show }, scene: { current: null }, values: { blackout: false },
  play: { look: null, music: true, beat: null, autopilot: { on: false, mood: 'all', seconds: 30, remaining: null }, ...play },
});

test('walls and scenes are offered only when the show has them', () => {
  assert.deepEqual(P.moods(catalogue, state()).map(m => m.id), ['party']);
  const full = state({}, { outputs: [{ zones: [{ enabled: false }, {}] }], scenes: [{ name: 'Mine', shader: 'neon' }] });
  assert.deepEqual(P.moods(catalogue, full).map(m => m.id), ['scenes', 'party', 'walls']);     // the show's own come first
  const withCamera = { ...catalogue, moods: [...catalogue.moods, { id: 'camera', label: 'Camera' }] };
  assert.deepEqual(P.moods(withCamera, full).map(m => m.id), ['scenes', 'party', 'walls']);     // no camera, no tab
  assert.deepEqual(P.moods(withCamera, { ...full, camera: { present: true } }).map(m => m.id), ['scenes', 'party', 'walls', 'camera']);
  assert.deepEqual(P.moods(catalogue, state({}, { outputs: [{ zones: [{ enabled: false }] }] })).map(m => m.id), ['party']);
});

test('tiles say which one is on', () => {
  const s = state({ look: 'party_1' }, { scenes: [{ name: 'Mine', shader: 'neon' }] });
  assert.deepEqual(P.tiles(catalogue, s, 'party'), [{ key: 'party_1', name: 'Disco', thumb: 'look_party_1', on: true, look: 'party_1' }]);
  assert.deepEqual(P.tiles(catalogue, s, 'scenes').map(t => [t.scene, t.thumb, t.on]), [['Mine', 'neon', false]]);
});

test('the scenes of a show come in cue order, with their number and what they miss', () => {
  const s = state({}, { scenes: [{ name: 'A', shader: 'x' }, { name: 'B', shader: 'y' }, { name: 'C', shader: 'z' }], cues: ['C', 'A', 'C'] });
  s.missing = { A: ['snow.mp4'] };
  assert.deepEqual(P.tiles(catalogue, s, 'scenes').map(t => [t.scene, t.cue, t.missing]),
    [['C', 1, null], ['A', 2, ['snow.mp4']], ['B', null, null]]);
});

test('now playing follows blackout, look, scene and show', () => {
  assert.equal(P.nowPlaying(catalogue, state()).title, 'Your show');
  assert.equal(P.nowPlaying(catalogue, state({ look: 'party_1' })).title, 'Disco');
  assert.equal(P.nowPlaying(catalogue, { ...state(), scene: { current: 'Mine' } }).title, 'Mine');
  assert.equal(P.nowPlaying(catalogue, { ...state({ look: 'party_1' }), values: { blackout: true } }).title, 'Blackout');
});

test('autopilot text and progress', () => {
  const on = P.autopilot(catalogue, state({ autopilot: { on: true, mood: 'party', seconds: 20, remaining: 4.2 } }));
  assert.equal(on.note, 'Next look in 5 s · Party');
  assert.ok(Math.abs(on.progress - .79) < 1e-9);
  assert.equal(P.autopilot(catalogue, state()).progress, 0);
  assert.equal(P.every(45), 30);
  assert.equal(P.every(500), 600);
});

test('the speed slider has normal speed in the middle and round-trips', () => {
  assert.equal(P.speedToSlider(1), .5);
  assert.equal(P.sliderToSpeed(0), 0);
  assert.equal(P.sliderToSpeed(1), 3);
  for (const v of [0, .2, .5, .7, 1]) assert.ok(Math.abs(P.speedToSlider(P.sliderToSpeed(v)) - v) < .01);
});

test('keys', () => {
  assert.deepEqual(P.key('1'), { tile: 0 });
  assert.deepEqual(P.key('K'), { hit: 7 });
  assert.deepEqual(P.key('r'), { action: 'surprise' });
  for (const other of ['b', '9', 'Enter', ' ', '']) assert.equal(P.key(other), null);
});
