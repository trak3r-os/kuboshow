'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {rectifyPhoto, traceRegion, PhotoEdges} = require('../photo_map.js');

function picture(width, height, value) {
  const data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const n = value(x, y);
    data.set([n, n, n, 255], (y * width + x) * 4);
  }
  return {data, width, height};
}
const square = [[0,0],[1,0],[1,1],[0,1]];
test('Rectification preserves pixel centres and crops accurately', () => {
  const ramp = picture(4,4,(x,y) => y*40 + x);
  assert.deepEqual(rectifyPhoto(ramp, square, 4,4), ramp.data);
  const cropped = square.map(p => p.map(n => .25 + .5*n));
  assert.deepEqual(rectifyPhoto(ramp, cropped, 2,2), picture(2,2,(x,y) => 41 + y*40+x).data);
  // Diagonals of this trapezoid intersect at (.5, 1/3).
  const wall = picture(90,90,(x,y) => 2*y+1);
  assert.equal(rectifyPhoto(wall, [[.25,0],[.75,0],[1,1],[0,1]], 1,1)[0], 60);
  for (const bad of [square.slice().reverse(), [[0,0],[1,1],[1,0],[0,1]],
    [[0,0],[1,0],[.2,.2],[0,1]], [[0,0],[1,0],[1,0],[0,1]], [[NaN,0],...square.slice(1)]]) {
    assert.throws(() => rectifyPhoto(ramp, bad, 4,4), RangeError);
  }
});

test('Trace follows a component around holes without crossing gaps', () => {
  const photo = picture(100,50,(x,y) => ((x>=10 && x<30 && y>=5 && y<25 && x!==y) || x>60) ? 255 : 0);
  const rect = picture(100,50,(x,y) => ((x>=10 && x<30 && y>=5 && y<25 && !(x===17 && y===8)) || x>60) ? 255 : 0);
  assert.deepEqual(traceRegion(rect, 14.7, 9.1, 10), [[.1,.1],[.3,.1],[.3,.5],[.1,.5]]);
  assert.ok(traceRegion(photo, 11, 23, 10).every(([x]) => x <= .25));
  const l = picture(50,50,(x,y) => x<10 || y>=40 ? 255 : 0);
  assert.equal(traceRegion(l, 0, 0, 10).length, 6);
  const disc = picture(200,200,(x,y) => Math.hypot(x-100,y-100)<85 ? 220 : 0);
  const points = traceRegion(disc, 100,100,10);
  assert.ok(points.length <=16 && points.length>=8);
  assert.equal(traceRegion(rect, 17,8,2), null);
  assert.equal(traceRegion(rect, -1,8,2), null);
  assert.equal(traceRegion(picture(100,50,()=>55), 30,10,5), null);
});
test('Snap works at fractional pointer positions and respects the radius', () => {
  const img = picture(100,100,(x,y) => x>=20 && x<=80 && y>=20 && y<=80 ? 255 : 0);
  const edges = PhotoEdges.build(img.data,100,100);
  assert.deepEqual(PhotoEdges.snap(edges, 23,23,8), [20,20]);
  assert.deepEqual(PhotoEdges.snap(edges, 23.2,55.1,6.25), [20,55]);
  assert.deepEqual(PhotoEdges.snap(edges, 23.2,55,3), [23.2,55]);
  assert.deepEqual(PhotoEdges.snap(edges, 0,0,9), [0,0]);
});
