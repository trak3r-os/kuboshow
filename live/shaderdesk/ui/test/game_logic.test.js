'use strict';
const test = require('node:test');
const assert = require('node:assert');
const L = require('../game_logic.js');

test('Spanish phones get Spanish, everyone else English', () => {
  assert.equal(L.language('es-ES'), 'es');
  assert.equal(L.language('en-GB'), 'en');
  assert.equal(L.language('fr'), 'en');
  assert.equal(L.language(undefined), 'en');
  assert.deepEqual(Object.keys(L.WORDS.es), Object.keys(L.WORDS.en));
  assert.deepEqual(Object.keys(L.WORDS.es.you), Object.keys(L.WORDS.en.you));
});

test('the thumb reaches both ends before the edge of the glass', () => {
  const box = { left: 0, top: 100, width: 390, height: 500 };
  assert.equal(L.at('x', 20, 0, box), 0);
  assert.equal(L.at('x', 195, 0, box), .5);
  assert.equal(L.at('x', 370, 0, box), 1);
  assert.equal(L.at('y', 0, 130, box), 0);
  assert.equal(L.at('y', 0, 590, box), 1);
});

test('fast while moving, a heartbeat at rest, slow with no game', () => {
  assert.equal(L.pause({ on: true, every: 66, dirty: true, sinceMove: 9000 }), 66);
  assert.equal(L.pause({ on: true, every: 140, dirty: false, sinceMove: 100 }), 140);
  assert.equal(L.pause({ on: true, every: 66, dirty: false, sinceMove: 9000 }), 400);
  assert.equal(L.pause({ on: false }), 1500);
});

test('the screen follows what the desk says', () => {
  assert.equal(L.screen(false, null), 'join');
  assert.equal(L.screen(true, null), 'wait');
  assert.equal(L.screen(true, { on: false }), 'wait');
  assert.equal(L.screen(true, { on: true }), 'play');
});

test('the score reads as the game counts it', () => {
  assert.equal(L.score(L.WORDS.en, { game: 'pong', score: [3, 1], mine: 3 }), '3 – 1');
  assert.equal(L.score(L.WORDS.es, { game: 'whack', score: [4, 2], mine: 2 }), 'Puntos 2');
  assert.equal(L.score(L.WORDS.en, { game: 'breaker', score: [120], mine: 7 }), 'Score 120 · you 7');
});
