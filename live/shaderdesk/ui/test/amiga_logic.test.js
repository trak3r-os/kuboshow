'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('../amiga_logic.js');

const STATUS = { enabled: true, online: true, host: '10.0.0.5', now: { effect: 'plasma', fps: 50, speed: 100, text: 'HOLA' },
  params: [{ name: 'zoom', value: 4, min: 1, max: 12 }, { name: 'velocidad', value: 3, min: 0, max: 20 }] };
const SHOW = { amiga: { scenes: { Intro: { effect: 'boing', params: { giro: 3 }, text: 'hi' } },
  links: [{ source: 'audio.bass', param: 'zoom', low: 0, high: 1 }] } };

test('the headline follows the connection', () => {
  assert.equal(A.headline(null).dot, 'busy');
  assert.equal(A.headline({ enabled: false }).title, 'Not connected');
  assert.equal(A.headline({ enabled: true, online: false, host: 'x', error: '' }).dot, 'busy');
  assert.match(A.headline({ enabled: true, online: false, error: 'timed out' }).sub, /goes on without it/);
  assert.match(A.headline({ enabled: true, online: false, error: 'timed out', waiting: true }).sub, /when it is back/);
  assert.deepEqual(A.headline(STATUS), { dot: 'ok', title: 'Playing plasma', sub: '50 frames per second' });
  assert.equal(A.headline({ ...STATUS, now: { effect: 'x', stopped: true, line: 7, error: 'bad' } }).sub, 'Line 7: bad');
  assert.equal(A.headline({ ...STATUS, now: { effect: 'x', paused: true } }).sub, 'Paused');
});

test('letters the Amiga cannot draw', () => {
  assert.deepEqual(A.missingLetters('¡Año nuevo! ñÑçé'), []);
  assert.deepEqual(A.missingLetters('love ♥ ♥ € 😀'), ['♥', '€', '😀']);
});

test('links are added, changed and removed without touching the show in place', () => {
  const before = JSON.stringify(SHOW);
  assert.deepEqual(A.withLink(SHOW, 'zoom', 'audio.beat', .2, .8).links, [{ source: 'audio.beat', param: 'zoom', low: .2, high: .8 }]);
  assert.equal(A.withLink(SHOW, 'giro', 'lfo.1').links.length, 2);
  assert.deepEqual(A.withLink(SHOW, 'zoom', '').links, []);
  assert.deepEqual(A.withLink({}, 'zoom', ''), { scenes: {}, links: [] });
  assert.equal(JSON.stringify(SHOW), before);
});

test('scene cues: a new effect drops the controls of the old one, and an empty cue goes away', () => {
  assert.deepEqual(A.withScene(SHOW, 'Intro', { effect: 'fuego' }).scenes.Intro, { effect: 'fuego', text: 'hi' });
  assert.deepEqual(A.withScene(SHOW, 'Intro', { text: 'yo' }).scenes.Intro, { effect: 'boing', params: { giro: 3 }, text: 'yo' });
  assert.deepEqual(A.withScene(SHOW, 'Intro', { effect: '', text: '' }).scenes, {});
  assert.deepEqual(A.withScene(SHOW, 'Intro', null).scenes, {});
  assert.deepEqual(A.withScene({}, 'Drop', A.snapshot(STATUS)).scenes.Drop,
    { effect: 'plasma', speed: 100, params: { zoom: 4, velocidad: 3 }, text: 'HOLA' });
  assert.equal(A.snapshot({ now: null }), null);
});

test('cues read as a sentence', () => {
  assert.equal(A.describe(null), 'Leaves the Amiga as it is');
  assert.equal(A.describe({ effect: 'boing', params: { giro: 1 }, speed: 50, text: 'hi' }), 'Plays boing, 1 control set, speed 50%, text “hi”');
});

test('sources keep the one in use even when it is silent', () => {
  const s = A.sources(['midi.cc.1.10', 'midi.cc.1.9', 'audio.bass'], 'osc.fader1');
  assert.deepEqual(s.now, ['audio.bass', 'midi.cc.1.9', 'midi.cc.1.10']);
  assert.equal(s.rest[0], 'osc.fader1');
  assert.equal(s.rest.includes('audio.bass'), false);
});
