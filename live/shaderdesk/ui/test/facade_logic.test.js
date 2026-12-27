'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../facade_logic.js');

const run = (events, state = L.initial()) => events.reduce(L.reduce, state);
const box = (l, t, r, b) => [[l, t], [r, t], [r, b], [l, b]];
const surface = (id, points, role = 'window') => ({id, role, points});
const two = [surface('s1', box(.1, .1, .3, .3)), surface('s2', box(.5, .5, .6, .9), 'door')];
const scanned = () => run([{type: 'lit'}, {type: 'scanned', surfaces: two}]);
const onWall = () => run([{type: 'chooseLook'}, {type: 'applied', kit: 'embers', steps: 1}, {type: 'adjust'}], scanned());

test('the five steps in order, and the marks only while a photo is wanted', () => {
  let state = L.initial();
  const seen = [];
  for (const event of [{type: 'lit'}, {type: 'scanned', surfaces: two}, {type: 'chooseLook'},
    {type: 'applied', kit: 'embers', steps: 1}, {type: 'adjust'}]) {
    seen.push([state.step, L.stepNumber(state.step), L.wantsChart(state)]);
    state = L.reduce(state, event);
  }
  assert.deepEqual(seen, [['light', 1, false], ['photo', 2, true], ['surfaces', 3, false], ['looks', 4, false], ['looks', 4, false]]);
  assert.equal(state.step, 'adjust');
  assert.equal(L.wantsChart(state), false);
});

test('marks not found, corners by hand, and an unexpected failure', () => {
  const missed = run([{type: 'lit'}, {type: 'noMarks'}]);
  assert.equal(missed.step, 'photo');
  assert.equal(missed.trouble, 'nomarks');
  assert.equal(L.wantsChart(missed), true);
  const hand = L.reduce(missed, {type: 'byHand'});
  assert.deepEqual([hand.step, L.stepNumber(hand.step), L.wantsChart(hand), hand.trouble], ['corners', 2, true, null]);
  assert.equal(L.reduce(hand, {type: 'back'}).step, 'photo');
  const failed = L.reduce(hand, {type: 'failed'});
  assert.deepEqual([failed.step, failed.trouble, L.wantsChart(failed)], ['light', 'failed', false]);
});

test('going back keeps the progress', () => {
  const state = onWall();
  const back = run([{type: 'back'}, {type: 'back'}, {type: 'back'}, {type: 'back'}], state);
  assert.equal(back.step, 'light');
  assert.equal(back.applied, 'embers');
  assert.deepEqual(back.surfaces, two);
  assert.equal(L.reduce(back, {type: 'back'}).step, 'light');
  assert.equal(run([{type: 'lit'}, {type: 'keep'}], back).step, 'surfaces');
  assert.equal(L.reduce(back, {type: 'goto', step: 'adjust'}).step, 'adjust');
});

test('a step that is not ready cannot be opened', () => {
  for (const step of ['surfaces', 'looks', 'adjust']) assert.equal(L.reduce(L.initial(), {type: 'goto', step}).step, 'light');
  assert.equal(L.reduce(scanned(), {type: 'goto', step: 'adjust'}).step, 'surfaces');
  assert.equal(L.reduce(L.initial(), {type: 'keep'}).step, 'light');
});

test('shapes can be changed, deleted, added and brought back; the look on the wall goes out of date', () => {
  let state = L.reduce(onWall(), {type: 'goto', step: 'surfaces'});
  state = L.reduce(state, {type: 'role', id: 's1', role: 'sign'});
  assert.equal(state.surfaces[0].role, 'sign');
  assert.equal(state.stale, true);
  assert.equal(L.canGo(state, 'adjust'), false);
  state = L.reduce(state, {type: 'remove', id: 's2'});
  assert.equal(state.surfaces.length, 1);
  state = L.reduce(state, {type: 'add', surface: surface('s3', box(.7, .1, .8, .2))});
  assert.equal(state.selected, 's3');
  state = run([{type: 'undoShape'}, {type: 'undoShape'}, {type: 'undoShape'}], state);
  assert.deepEqual(state.surfaces, two);
  assert.equal(L.reduce(state, {type: 'undoShape'}), state);
});

test('no more shapes than the desk takes', () => {
  const full = Array.from({length: L.MAX_SURFACES}, (_, i) => surface('s' + (i + 1), box(.1, .1, .2, .2)));
  const state = run([{type: 'scanned', surfaces: full}, {type: 'add', surface: surface('s99', box(.5, .5, .6, .6))}]);
  assert.equal(state.surfaces.length, 14);
});

test('a held button is one entry of Undo, and Undo restores what was there', () => {
  let state = run([{type: 'nudged', nudge: {dx: .002, dy: 0}, gesture: 'a'},
    {type: 'nudged', nudge: {dx: .002, dy: 0}, gesture: 'a'},
    {type: 'nudged', nudge: {scale: 1.03}, gesture: 'b'}], onWall());
  assert.equal(state.undo.length, 3);                      // the look, the move, the size
  assert.deepEqual(state.tuned, [{dx: .004, dy: 0}, {scale: 1.03}]);
  state = L.reduce(state, {type: 'undone'});
  assert.deepEqual(state.tuned, [{dx: .004, dy: 0}]);
  state = L.reduce(state, {type: 'undone'});
  assert.deepEqual(state.tuned, []);
  assert.equal(state.step, 'adjust');
  state = L.reduce(state, {type: 'undone'});               // the look itself
  assert.deepEqual([state.step, state.applied, state.undo.length], ['looks', null, 0]);
  assert.equal(L.reduce(state, {type: 'undone'}), state);
});

test('another look keeps the line-up; a new photo forgets it', () => {
  let state = L.reduce(onWall(), {type: 'nudged', nudge: {rotate: 2}, gesture: 'a'});
  state = run([{type: 'back'}, {type: 'applied', kit: 'frost', steps: 2}], state);
  assert.equal(state.applied, 'frost');
  assert.deepEqual(state.tuned, [{rotate: 2}]);
  assert.equal(state.undo[state.undo.length - 1].steps, 2);
  assert.equal(L.reduce(state, {type: 'undone'}).applied, 'embers');
  state = L.reduce(state, {type: 'scanned', surfaces: two});
  assert.deepEqual(state.tuned, []);
  assert.equal(state.stale, true);
});

test('saved until something moves again', () => {
  const state = L.reduce(onWall(), {type: 'saved', name: 'Town hall'});
  assert.equal(state.saved, 'Town hall');
  assert.equal(L.reduce(state, {type: 'keepAdjusting'}).saved, null);
  assert.equal(L.reduce(state, {type: 'nudged', nudge: {dx: .1, dy: 0}, gesture: 'z'}).saved, null);
});

test('a reload keeps the progress', () => {
  const state = onWall();
  assert.deepEqual(L.restore(JSON.stringify(state)), state);
  assert.equal(L.restore(JSON.stringify(run([{type: 'lit'}, {type: 'byHand'}]))).step, 'photo');
  for (const bad of [null, '', 'nonsense', '{}', '{"step":"elsewhere","surfaces":[]}']) assert.deepEqual(L.restore(bad), L.initial());
});

test('photo and frame sizes', () => {
  assert.deepEqual(L.fitSize(4000, 3000), [1280, 960]);
  assert.deepEqual(L.fitSize(3000, 4000), [960, 1280]);
  assert.deepEqual(L.fitSize(640, 480), [640, 480]);
  assert.equal(L.projectorAspect(null), 16 / 9);
  assert.equal(L.projectorAspect({canvasWidth: 800, canvasHeight: 600}), 4 / 3);
  assert.equal(L.projectorAspect({projectionWidth: 1024, projectionHeight: 768, canvasWidth: 1, canvasHeight: 2}), 4 / 3);
  assert.deepEqual(L.frameSize(16 / 9), [1280, 720]);
  assert.deepEqual(L.frameSize(.5), [640, 1280]);
  assert.deepEqual(L.boxSize([1280, 720], 360, 400), [360, 202]);
  assert.deepEqual(L.boxSize([960, 1280], 360, 400), [300, 400]);
});

test('roles have a label and a colour; unknown ones are "other"', () => {
  assert.equal(new Set(L.ROLES.map(r => r.color)).size, 7);
  assert.equal(L.role('door').label, 'Door');
  assert.equal(L.role('chimney').id, 'other');
  assert.equal(L.summary([]), 'No shapes yet');
  assert.equal(L.summary([...two, surface('s3', box(0, 0, .1, .1))]), '2 windows, 1 door');
});

test('detector results become surfaces the desk accepts', () => {
  const bow = [[.1, .1], [.3, .3], [.3, .1], [.1, .3]];
  const out = L.toSurfaces([
    {points: bow, role: 'window'},
    {points: [[-.1, .2], [.2, .2], [.2, .2], [.2, .4], [-.1, .4]], role: 'sign'},
    {points: box(.4, .4, .5, .5), role: 'gargoyle'},
    {points: [[0, 0], [1, 1]], role: 'window'},
  ], () => 'pillar');
  assert.deepEqual(out, [{id: 's1', role: 'sign', points: box(0, .2, .2, .4)}, {id: 's2', role: 'pillar', points: box(.4, .4, .5, .5)}]);
  assert.equal(L.toSurfaces(null).length, 0);
  assert.equal(L.nextId(out), 's3');
  assert.equal(L.nextId([]), 's1');
});

test('tracing tries other tolerances, squares up rectangles and refuses the whole wall', () => {
  const ragged = [[.2, .2], [.3, .2], [.4, .2], [.4, .398], [.3, .4], [.2, .4]];
  const tried = [];
  assert.deepEqual(L.traceShape(t => { tried.push(t); return t === 40 ? ragged : null; }), box(.2, .2, .4, .4));
  assert.deepEqual(tried, [28, 20, 40]);
  assert.equal(L.traceShape(() => box(0, 0, .9, .9)), null);
  assert.equal(L.traceShape(() => null), null);
  const triangle = [[.2, .2], [.4, .2], [.3, .4]];
  assert.deepEqual(L.squareUp(triangle), triangle);
  const added = L.boxAt([.99, .5]);
  assert.ok(L.cleanPoints(added));
  assert.ok(added.every(([x, y]) => x >= 0 && x <= 1 && y >= 0 && y <= 1));
});

test('a finger picks the smallest shape under it, or one close by', () => {
  const list = [surface('big', box(.1, .1, .9, .9)), surface('small', box(.4, .4, .5, .5))];
  const size = [360, 200];
  assert.equal(L.hitSurface(list, [.45, .45], size), 'small');
  assert.equal(L.hitSurface(list, [.2, .2], size), 'big');
  assert.equal(L.hitSurface(list, [.92, .5], size), 'big');
  assert.equal(L.hitSurface(list, [.99, .5], size), null);
  assert.equal(L.hitSurface([], [.5, .5], size), null);
});

test('corners by hand: order, picking a dot, fine dragging and the magnifier', () => {
  assert.equal(L.cornersProblem(L.defaultCorners()), '');
  assert.notEqual(L.cornersProblem([[.2, .2], [.8, .8], [.8, .2], [.2, .8]]), '');
  assert.notEqual(L.cornersProblem([[.8, .2], [.2, .2], [.2, .8], [.8, .8]]), '');
  assert.notEqual(L.cornersProblem([[.5, .5], [.52, .5], [.52, .52], [.5, .52]]), '');
  const dots = [[10, 10], [100, 10], [100, 100], [10, 100]];
  assert.equal(L.nearestDot(dots, [90, 30]), 1);
  assert.equal(L.nearestDot(dots, [200, 200]), -1);
  assert.deepEqual(L.dragDot([.5, .5], [100, 100], [136, 80], [360, 200]), [.6, .4]);
  assert.deepEqual(L.dragDot([0, 1], [50, 50], [0, 100], [360, 200]), [0, 1]);
  assert.deepEqual(L.loupeSpot([200, 400], 120, 390), [200, 292]);
  assert.deepEqual(L.loupeSpot([5, 400], 120, 390), [60, 292]);
  assert.deepEqual(L.loupeSpot([50, 90], 120, 390), [158, 90]);
  assert.deepEqual(L.loupeSpot([350, 90], 120, 390), [242, 90]);
});

test('one press changes one thing, and the opposite press takes it back', () => {
  assert.deepEqual(L.nudge('left'), {dx: -.002, dy: 0});
  assert.deepEqual(L.nudge('down', 'big'), {dx: 0, dy: .015});
  assert.deepEqual(L.nudge('right', 'fine', 2), {corners: [[0, 0], [0, 0], [.002, 0], [0, 0]]});
  assert.equal(L.nudge('bigger', 'fine', 1), null);
  assert.equal(L.nudge('sideways'), null);
  assert.ok(Math.abs(L.nudge('bigger').scale * L.nudge('smaller').scale - 1) < 1e-12);
  assert.equal(L.nudge('left-turn', 'big').rotate, -L.nudge('right-turn', 'big').rotate);
  let list = L.addNudge([], L.nudge('up'));
  list = L.addNudge(list, L.nudge('down'));
  assert.deepEqual(list, []);
  list = L.addNudge(L.addNudge([{rotate: 1}], L.nudge('bigger')), L.nudge('smaller'));
  assert.deepEqual(list, [{rotate: 1}]);
});

// A clock that only moves when somebody waits for it.
function bench(results = () => true) {
  let time = 0;
  const sent = [];
  const sender = L.createSender({
    now: () => time,
    wait: ms => new Promise(resolve => setImmediate(() => { time += ms; resolve(); })),
    send: async (nudge, gesture) => {
      sent.push({time, nudge, gesture});
      return results(sent.length);
    },
  });
  return {sender, sent};
}

test('presses that arrive together go as one request, ten a second at most', async () => {
  const {sender, sent} = bench();
  for (let i = 0; i < 5; i++) sender.push({dx: .002, dy: 0}, 'a');
  await sender.idle();
  assert.deepEqual(sent.map(s => s.nudge), [{dx: .01, dy: 0}]);
  sender.push({dx: .002, dy: 0}, 'a');
  sender.push({scale: 1.005}, 'b');
  sender.push({scale: 1.005}, 'b');
  sender.push({scale: 1.005}, 'c');
  await sender.idle();
  assert.equal(sent.length, 4);
  assert.deepEqual(sent.map(s => s.gesture), ['a', 'a', 'b', 'c']);
  assert.ok(Math.abs(sent[2].nudge.scale - 1.005 ** 2) < 1e-12);
  for (let i = 1; i < sent.length; i++) assert.ok(sent[i].time - sent[i - 1].time >= 100);
});

test('a refusal drops what is waiting; presses that cancel out are not sent', async () => {
  const {sender, sent} = bench(n => n > 1);
  sender.push({dx: .1, dy: 0}, 'a');
  sender.push({rotate: 1}, 'b');
  await sender.idle();
  assert.equal(sent.length, 1);
  sender.push({dx: .1, dy: 0}, 'c');
  sender.push({dx: -.1, dy: 0}, 'c');
  await sender.idle();
  assert.equal(sent.length, 1);
  sender.push({rotate: 1}, 'd');
  await sender.idle();
  assert.equal(sent.length, 2);
});

test('request bodies', () => {
  assert.deepEqual(L.chartBody(true), {action: 'calibrate', index: 0, zone: 'markers'});
  assert.deepEqual(L.chartBody(false), {action: 'calibrate', index: 0, zone: null});
  assert.deepEqual(L.applyBody('embers', [{...two[0], confidence: .5}]),
    {action: 'apply', index: 0, kit: 'embers', surfaces: [two[0]]});
  assert.deepEqual(L.adjustBody({dx: .1, dy: 0}, 'g1'), {action: 'adjust', index: 0, dx: .1, dy: 0, gesture: 'g1'});
  assert.deepEqual(L.saveBody('  Town hall '), {action: 'save', name: 'Town hall'});
});

test('cards are painted with their four colours only', () => {
  assert.equal(L.cardPaint(['#ff0000', '#00ff00']), 'linear-gradient(115deg, #ff0000 0% 50%, #00ff00 50% 100%)');
  assert.equal(L.cardPaint(['url(x)']), '#263446');
});
