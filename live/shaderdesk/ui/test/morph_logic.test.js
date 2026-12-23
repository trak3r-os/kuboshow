'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const M = require('../morph_logic.js');
const L = require('../zone_logic.js');

const rect = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const zone = (name, x, extra = {}) => ({name, mode: 'color', enabled: true, points: rect(x, .3, x + .1, .6), ...extra});
const size = points => { const box = L.boundsOf(points); return [box.right - box.left, box.bottom - box.top]; };

test('library shapes are valid contours inside the box and keep their proportions', () => {
  for (const {id, stretch} of M.SHAPES) for (const ratio of [.3, 1, 2.6]) {
    const {name, points} = M.libraryShape(id, ratio);
    assert.ok(name.length <= 24 && points.length >= 3 && points.length <= 32, id);
    assert.ok(L.valid(points), `${id} at ${ratio}`);
    assert.ok(points.flat().every(value => value >= 0 && value <= 1), id);
    const [w, h] = size(points), [w1, h1] = size(M.libraryShape(id, 1).points);
    if (stretch) assert.ok(w > .99 && h > .99);
    else assert.ok(Math.abs(w * ratio / h - w1 / h1) < .01, `${id} at ${ratio}`);
  }
});

test('the default morph and every surprise are complete', () => {
  const made = M.defaultMorph(zone('A', .1), 16 / 9);
  assert.deepEqual(Object.keys(made).sort(), Object.keys(M.DEFAULTS).sort());
  assert.deepEqual(made.shapes.map(shape => shape.name), ['Circle', 'Star']);
  let n = 0;
  for (let i = 0; i < 40; i++) {
    const morph = M.surprise(zone('A', .1), 1.5, () => (n = (n * 16807 + 11) % 2147483647) / 2147483647);
    assert.ok(morph.shapes.length >= 2 && morph.shapes.length <= 3);
    assert.equal(new Set(morph.shapes.map(shape => shape.name)).size, morph.shapes.length);
    assert.ok(M.MOTIONS.some(item => item.id === morph.motion));
  }
});

test('the outline of another zone fills the box', () => {
  const shape = M.zoneShape(zone('A very long name for a zone here', .2, {points: [[.2, .2], [.6, .2], [.4, .8]]}));
  assert.deepEqual(shape.points, [[0, 0], [1, 0], [.5, 1]]);
  assert.ok(shape.name.length <= 24);
});

test('shapes land in the box of the zone, in its perspective', () => {
  const shapes = [{name: 'All', points: rect(0, 0, 1, 1)}];
  const near = (a, b) => a.flat().forEach((value, i) => assert.ok(Math.abs(value - b.flat()[i]) < 1e-9));
  const leaning = [[.2, .2], [.6, .3], [.6, .5], [.2, .6]];
  near(M.shapesOnScreen({points: leaning, morph: {shapes}})[0], leaning);
  near(M.shapesOnScreen({points: [[.2, .2], [.6, .2], [.4, .8]], morph: {shapes}})[0], rect(.2, .2, .6, .8));
  assert.deepEqual(M.shapesOnScreen({points: leaning}), []);
});

test('copying a morph spreads one cycle over the zones', () => {
  const wide = {points: rect(.4, .3, .8, .5)};
  const zones = [zone('C', .85), zone('A', .1), zone('B', .4, wide), zone('Off', .6, {enabled: false})];
  zones[1].morph = M.withMotion(M.defaultMorph(zones[1], 1), 'wave');
  const {zones: made, count} = M.applyMorph(zones, 1, 'left', 1);
  assert.equal(count, 3);
  assert.deepEqual(made.map(item => item.morph?.phase), [.3333, 0, .6667, undefined]);
  assert.deepEqual(made[1].morph.shapes, zones[1].morph.shapes);
  const [w, h] = size(made[2].morph.shapes[0].points);                 // a circle again on a wide zone
  assert.ok(Math.abs(w * M.ratioOf(zones[2], 1) - h) < .01);
  assert.ok(M.applyMorph(zones, 1, 'together', 1).zones[2].morph.phase === 0);
  assert.ok(M.applyMorph(zones, 0, 'left', 1).error);
});
