'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../camera_logic.js');

const USB = { id: '046d:0825', name: 'HD Webcam', kind: 'usb' }, HDMI = { id: '534d:2109', name: 'HDMI input', kind: 'hdmi' };
const status = over => ({ chosen: 'auto', using: USB, devices: [USB, HDMI], live: true, error: null, size: [640, 480], fps: 29.7, ...over });
const byId = (s, names) => Object.fromEntries(C.cards(s, names).map(c => [c.id, c]));
const WALL = { deckA: 'neon', deckB: 'object', mix: 0, blend: 'normal', video: 'loop', clip: '', key: 'off', vhold: false };

test('what is happening to the camera in use, in words', () => {
  assert.deepEqual(C.liveness(status()), { dot: 'ok', text: 'Live · 640×480 · 30 per second' });
  assert.deepEqual(C.liveness(status({ live: false })), { dot: 'busy', text: 'Looking…' });
  assert.deepEqual(C.liveness(status({ live: false, error: 'Another program is using the camera.' })),
    { dot: 'err', text: 'Another program is using the camera.' });
  assert.deepEqual(C.liveness(status({ using: { id: 'practice', kind: 'practice' }, size: null, fps: null })), { dot: 'ok', text: 'On' });
});

test('one card per device, then the practice figure and no camera', () => {
  const list = C.cards(status());
  assert.deepEqual(list.map(c => c.id), ['auto', USB.id, HDMI.id, 'practice', 'none']);
  const c = byId(status());
  assert.ok(c.auto.chosen && !c.auto.inUse && c[USB.id].inUse && !c[USB.id].chosen);
  assert.equal(c.auto.state, 'Using: HD Webcam');
  assert.equal(c[HDMI.id].state, 'Plugged in');
  assert.match(c[HDMI.id].note, /where the Amiga goes/);
  assert.deepEqual(C.cards(null), []);
});

test('a chosen camera that was unplugged keeps its card and its name', () => {
  const s = status({ chosen: USB.id, using: null, devices: [HDMI], live: false });
  const card = byId(s, { [USB.id]: 'HD Webcam' })[USB.id];
  assert.equal(card.title, 'HD Webcam');
  assert.equal(card.dot, 'err');
  assert.match(card.state, /Not plugged in/);
  assert.equal(C.noPicture(s), 'That camera is not plugged in.');
  assert.match(byId(status({ using: null, devices: [], live: false })).auto.state, /Nothing is plugged in/);
});

test('why there is no picture', () => {
  assert.equal(C.noPicture(status()), '');
  assert.match(C.noPicture(status({ chosen: 'none', using: null, live: false })), /No camera/);
  assert.equal(C.noPicture(status({ live: false, error: 'The camera sent no picture.' })), 'The camera sent no picture.');
  assert.match(C.noPicture(status({ live: false })), /Looking/);
});

test('a tap is placed on the picture, not on its black bars', () => {
  assert.deepEqual(C.pickPoint(200, 100, 400, 200, 320, 160), { x: .5, y: .5 });
  // a square picture in a wide box: bars left and right
  assert.deepEqual(C.pickPoint(100, 0, 400, 200, 100, 100), { x: 0, y: 0 });
  assert.equal(C.pickPoint(99, 10, 400, 200, 100, 100), null);
  // a wide picture in a tall box: bars above and below; y grows downwards
  assert.deepEqual(C.pickPoint(50, 150, 200, 200, 200, 100), { x: .25, y: 1 });
  assert.equal(C.pickPoint(50, 10, 200, 200, 200, 100), null);
  assert.equal(C.pickPoint(1, 1, 200, 200, 0, 0), null);
});

test('countdown and swatch', () => {
  assert.equal(C.countdown(null), null);
  assert.equal(C.countdown({ phase: 'wait', remaining: 4.2 }).big, '5');
  assert.equal(C.countdown({ phase: 'wait', remaining: 0 }).big, '1');
  assert.equal(C.countdown({ phase: 'collect', remaining: 0 }).big, '');
  assert.equal(C.colorCss([0, .5, 2]), 'rgb(0, 128, 255)');
});

test('the size slider has the natural size in the middle', () => {
  assert.equal(C.sliderToZoom(0), 1);
  assert.equal(C.sliderToZoom(-1), .2);
  assert.equal(C.sliderToZoom(1), 4);
  for (const z of [.2, .5, 1, 2, 4]) assert.ok(Math.abs(C.sliderToZoom(C.zoomToSlider(z)) - z) < .011, String(z));
});

test('putting me over what is on the wall, and taking me off', () => {
  const { patch, before } = C.overPatch(WALL);
  assert.deepEqual(patch, { deckB: 'live', video: 'camera', blend: 'over', mix: 1 });
  assert.deepEqual(before, { deckB: 'object', video: 'loop', blend: 'normal', mix: 0 });
  const on = { ...WALL, ...patch };
  assert.ok(C.meOver(on) && !C.meOver(WALL));
  assert.deepEqual({ ...on, ...C.takeOffPatch(on, before) }, WALL);
  assert.deepEqual(C.takeOffPatch(on, null), { mix: 0, blend: 'normal' });
});

test('me over keeps what was seen: deck B moves under me', () => {
  const wall = { ...WALL, mix: 1 };
  const { patch, before } = C.overPatch(wall);
  assert.equal(patch.deckA, 'object');
  assert.deepEqual({ ...wall, ...patch, ...C.takeOffPatch({ ...wall, ...patch }, before) }, wall);
});

test('a video on the wall cannot have the camera over it', () => {
  assert.match(C.overPatch({ ...WALL, deckA: 'live' }).blocked, /video/);
  assert.match(C.overPatch({ ...WALL, deckA: 'live', video: 'camera', clip: 'a.mp4' }).blocked, /video/);
  assert.ok(C.overPatch({ ...WALL, deckA: 'live', video: 'camera' }).patch);
  assert.ok(C.overPatch({ ...WALL, deckB: 'live', clip: 'a.mp4' }).patch, 'a video that is not seen does not matter');
});

test('a chosen look is made visible', () => {
  assert.deepEqual(C.lookPatch(WALL), {});
  assert.deepEqual(C.lookPatch({ ...WALL, mix: .5 }), {});
  assert.deepEqual(C.lookPatch({ ...WALL, mix: 1 }), { mix: 0 });
  assert.deepEqual(C.lookPatch({ ...WALL, deckA: 'grid' }), { deckA: 'neon' });
  assert.deepEqual(C.lookPatch({ ...WALL, deckA: 'grid', deckB: 'neon', mix: 1 }), {});
});

test('the camera looks of the catalogue', () => {
  const list = C.looks({ shaders: [{ id: 'cam_trails', title: 'Camera Trails', thumbnail: '/t.jpg' }, { id: 'plasma', title: 'Plasma' }],
    unmeasured: [{ id: 'cam_plain', title: 'Camera Plain' }, { id: 'cam_bad', title: 'Bad', runnable: false }] });
  assert.deepEqual(list, [{ id: 'cam_plain', title: 'Plain', thumbnail: null }, { id: 'cam_trails', title: 'Trails', thumbnail: '/t.jpg' }]);
  assert.deepEqual(C.looks(null), []);
});

test('sliders send at most one message per interval, and always the last value', () => {
  let now = 0, due = [];
  const sent = [];
  const push = C.sender(p => sent.push(p), 100, () => now, (f, wait) => due.push([now + wait, f]));
  const run = () => { for (const [at, f] of due.splice(0)) { now = Math.max(now, at); f(); } };
  push({ a: 1 });
  now = 10; push({ a: 2 }); push({ b: 1 });
  now = 50; push({ a: 3 });
  assert.deepEqual(sent, [{ a: 1 }]);
  run();
  assert.equal(now, 100);
  assert.deepEqual(sent, [{ a: 1 }, { a: 3, b: 1 }]);
  run();
  now = 500; push({ a: 4 });
  assert.equal(sent.length, 3);
});
