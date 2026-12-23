'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../launchpad_logic.js');

const SCHEMA = {
  level: { label: 'Level', group: 'Look', type: 'number', min: 0, max: 1, default: 0.5 },
  speed: { label: 'Speed', group: 'Look', type: 'number', min: -3, max: 3, default: 0 },
  blackout: { label: 'Blackout', group: 'Global', type: 'bool', default: false },
  model: { label: 'Model', group: 'Look', type: 'enum', options: ['cube', 'sphere'], default: 'cube' },
  text: { label: 'Text', group: 'Look', type: 'text', default: '' },
};

test('grid is 9x9 with a blank corner', () => {
  for (const m of ['mini_mk3', 'mini_legacy']) {
    const g = L.grid(m);
    assert.equal(g.length, 9);
    g.forEach(r => assert.equal(r.length, 9));
    assert.equal(g[0][8], null);
  }
});

test('mk3 addressing: row 1 at the bottom, notes 11..88, top CC 91..98, side CC 19..89', () => {
  const g = L.grid('mini_mk3');
  assert.deepEqual(g[8][0], { source: 'midi.note.1.11', kind: 'pad', row: 8, col: 0 });
  assert.equal(g[8][7].source, 'midi.note.1.18');
  assert.equal(g[1][0].source, 'midi.note.1.81');
  assert.equal(g[1][7].source, 'midi.note.1.88');
  assert.deepEqual(g[0][0], { source: 'midi.cc.1.91', kind: 'top', row: 0, col: 0 });
  assert.equal(g[0][7].source, 'midi.cc.1.98');
  assert.deepEqual(g[1][8], { source: 'midi.cc.1.89', kind: 'side', row: 1, col: 8 });
  assert.equal(g[8][8].source, 'midi.cc.1.19');
});

test('legacy addressing: row 0 at the top, note = 16*row+col, top CC 104..111, side note 8+16*row', () => {
  const g = L.grid('mini_legacy');
  assert.equal(g[1][0].source, 'midi.note.1.0');
  assert.equal(g[1][7].source, 'midi.note.1.7');
  assert.equal(g[8][0].source, 'midi.note.1.112');
  assert.equal(g[8][7].source, 'midi.note.1.119');
  assert.equal(g[0][0].source, 'midi.cc.1.104');
  assert.equal(g[0][7].source, 'midi.cc.1.111');
  assert.deepEqual(g[1][8], { source: 'midi.note.1.8', kind: 'side', row: 1, col: 8 });
  assert.equal(g[8][8].source, 'midi.note.1.120');
});

test('all grid sources are unique and valid', () => {
  for (const m of ['mini_mk3', 'mini_legacy']) {
    const s = L.grid(m).flat().filter(Boolean).map(c => c.source);
    assert.equal(new Set(s).size, 80);
    s.forEach(x => assert.match(x, /^midi\.(note|cc)\.1\.(0|[1-9]\d{0,2})$/));
  }
});

test('find helpers', () => {
  const cfg = { model: 'mini_mk3', pads: [{ source: 'a', mode: 'scene', name: 'x' }], sliders: [{ param: 'level', sources: ['b', 'c'] }] };
  assert.equal(L.findPad(cfg, 'a').mode, 'scene');
  assert.equal(L.findPad(cfg, 'z'), null);
  assert.equal(L.findSlider(cfg, 'c').param, 'level');
  assert.equal(L.findSlider(cfg, 'a'), null);
});

test('setPad replaces by source, never mutates, removePad removes', () => {
  const cfg = { model: 'mini_mk3', pads: [{ source: 'a', mode: 'scene', name: 'x' }], sliders: [] };
  const snap = JSON.stringify(cfg);
  const next = L.setPad(cfg, { source: 'a', mode: 'scene', name: 'y' });
  assert.equal(JSON.stringify(cfg), snap);
  assert.equal(next.pads.length, 1);
  assert.equal(next.pads[0].name, 'y');
  assert.equal(L.setPad(next, { source: 'b', mode: 'scene', name: 'z' }).pads.length, 2);
  assert.equal(L.removePad(next, 'a').pads.length, 0);
  assert.equal(L.removePad(next, 'nope').pads.length, 1);
});

test('setPad on a slider cell dissolves that slider', () => {
  const cfg = { model: 'mini_mk3', pads: [], sliders: [{ param: 'level', sources: ['a', 'b', 'c'], color: 'green', label: '' }] };
  const next = L.setPad(cfg, { source: 'b', mode: 'scene', name: 'x' });
  assert.equal(next.sliders.length, 0);
  assert.equal(next.pads.length, 1);
});

test('addSlider takes the cells over from pads and other sliders', () => {
  let cfg = { model: 'mini_mk3', pads: [{ source: 'a', mode: 'scene', name: 'x' }, { source: 'z', mode: 'scene', name: 'y' }], sliders: [] };
  cfg = L.addSlider(cfg, 'level', ['a', 'b', 'c'], 'cyan');
  assert.deepEqual(cfg.pads.map(p => p.source), ['z']);
  assert.deepEqual(cfg.sliders[0], { param: 'level', sources: ['a', 'b', 'c'], color: 'cyan', label: '' });
  cfg = L.addSlider(cfg, 'speed', ['c', 'd'], 'red');
  assert.equal(cfg.sliders.length, 2);          // the first slider keeps a, b
  assert.deepEqual(cfg.sliders[0].sources, ['a', 'b']);
  assert.deepEqual(cfg.sliders[1].param, 'speed');
  cfg = L.addSlider(cfg, 'level', ['b', 'x'], 'red');
  assert.equal(cfg.sliders.filter(s => s.sources.includes('a')).length, 0);  // [a] alone is dropped
  cfg = L.addSlider({ model: 'mini_mk3', pads: [], sliders: [{ param: 'level', sources: ['a', 'b', 'c', 'd'] }] }, 'speed', ['d', 'e'], 'red');
  assert.deepEqual(cfg.sliders[0].sources, ['a', 'b', 'c']);
  assert.equal(cfg.sliders.length, 2);
  assert.equal(L.removeSlider(cfg, 0).sliders.length, 1);
});

test('rowSources: consecutive cells of a grid row between two columns, inclusive, either direction', () => {
  assert.deepEqual(L.rowSources('mini_mk3', 8, 0, 3), ['midi.note.1.11', 'midi.note.1.12', 'midi.note.1.13', 'midi.note.1.14']);
  assert.deepEqual(L.rowSources('mini_mk3', 8, 2, 0), ['midi.note.1.13', 'midi.note.1.12', 'midi.note.1.11']);
  assert.deepEqual(L.rowSources('mini_mk3', 0, 0, 1), ['midi.cc.1.91', 'midi.cc.1.92']);
});

test('paramsFor by mode', () => {
  const keys = (mode) => L.paramsFor(SCHEMA, mode).map(p => p.key);
  assert.deepEqual(keys('step'), ['level', 'speed']);
  assert.deepEqual(keys('toggle'), ['level', 'speed', 'blackout']);
  assert.deepEqual(keys('momentary'), ['level', 'speed', 'blackout']);
  assert.deepEqual(keys('set'), ['level', 'speed', 'blackout', 'model']);
  assert.deepEqual(keys('slider'), ['level', 'speed']);
  assert.deepEqual(keys('scene'), []);
  assert.equal(L.paramsFor(SCHEMA, 'step')[0].label, 'Level');
});

test('defaultPad picks a valid param for the mode and fills the mode fields', () => {
  const p = L.defaultPad('s', SCHEMA, 'toggle');
  assert.deepEqual(p, { source: 's', mode: 'toggle', param: 'level', color: 'green', label: '' });
  const q = L.defaultPad('s', SCHEMA, 'set', ['Drop']);
  assert.equal(q.param, 'level');
  assert.equal(q.value, 0.5);
  const sc = L.defaultPad('s', SCHEMA, 'scene', ['Drop', 'Calm']);
  assert.deepEqual(sc, { source: 's', mode: 'scene', name: 'Drop', color: 'green', label: '' });
  assert.equal(L.defaultPad('s', SCHEMA, 'scene', []).name, '');
  assert.equal(L.defaultPad('s', SCHEMA, 'step').delta, 0.1);
});

test('retarget keeps source, colour and label, resets mode fields', () => {
  const p = { source: 's', mode: 'toggle', param: 'blackout', color: 'red', label: 'BO', on: true, off: false };
  const q = L.retarget(p, 'step', SCHEMA, []);
  assert.deepEqual(q, { source: 's', mode: 'step', param: 'level', color: 'red', label: 'BO', delta: 0.1 });
});

test('describe gives short human text', () => {
  assert.equal(L.describe({ mode: 'toggle', param: 'blackout' }, SCHEMA), 'Toggle Blackout');
  assert.equal(L.describe({ mode: 'step', param: 'level', delta: 0.25 }, SCHEMA), 'Level +0.25');
  assert.equal(L.describe({ mode: 'step', param: 'speed', delta: -0.5 }, SCHEMA), 'Speed -0.5');
  assert.equal(L.describe({ mode: 'set', param: 'model', value: 'cube' }, SCHEMA), 'Model = cube');
  assert.equal(L.describe({ mode: 'scene', name: 'Drop' }, SCHEMA), 'Scene Drop');
  assert.equal(L.describe({ mode: 'momentary', param: 'blackout' }, SCHEMA), 'Hold Blackout');
  assert.equal(L.describe({ mode: 'toggle', param: 'blackout', label: 'BO' }, SCHEMA), 'BO');
  assert.equal(L.describe({ param: 'level', sources: ['a', 'b'] }, SCHEMA), 'Slider Level');
});

test('COLORS match the backend palette and CSS maps every one', () => {
  assert.deepEqual(L.COLORS, ['white', 'red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'violet', 'pink']);
  for (const c of L.COLORS) assert.match(L.CSS_COLOR[c], /^#[0-9a-f]{6}$/i);
});

const CATALOG = {
  looks: [{ id: 'party_1', name: 'Confetti', mood: 'party' }],
  moods: [{ id: 'party', name: 'Party' }],
  hits: [{ id: 'flash', name: 'Flash' }],
};

test('play pads are described by what they launch', () => {
  assert.equal(L.commandName({ action: 'look', id: 'party_1' }, CATALOG), 'Confetti');
  assert.equal(L.commandName({ action: 'hit', id: 'flash' }, CATALOG), 'Flash');
  assert.equal(L.commandName({ action: 'autopilot', mood: 'all' }, CATALOG), 'Auto all');
  assert.equal(L.commandName({ action: 'autopilot', mood: 'party' }, CATALOG), 'Auto Party');
  assert.equal(L.commandName({ action: 'autopilot' }, CATALOG), 'Autopilot');
  assert.equal(L.describe({ source: 'a', mode: 'play', command: { action: 'next' }, label: '' }, SCHEMA), 'Next look');
  assert.equal(L.describe({ source: 'a', mode: 'play', command: { action: 'next' }, label: 'Go' }, SCHEMA), 'Go');
  assert.deepEqual(L.defaultPad('a', SCHEMA, 'play').command, { action: 'next' });
});

test('withCommand keeps only the keys of the action and picks a first id', () => {
  assert.deepEqual(L.withCommand({ action: 'look' }, CATALOG), { action: 'look', id: 'party_1' });
  assert.deepEqual(L.withCommand({ action: 'hit', id: 'flash', mood: 'party' }, CATALOG), { action: 'hit', id: 'flash' });
  assert.deepEqual(L.withCommand({ action: 'tap', id: 'x' }, CATALOG), { action: 'tap' });
});

test('slider cells show the value they set', () => {
  const sources = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];
  const speed = { param: 'speed', sources, low: 0.25, high: 2 };
  assert.equal(L.sliderCell(speed, 0, SCHEMA), '0.25×');
  assert.equal(L.sliderCell(speed, 3, SCHEMA), '1×');
  assert.equal(L.sliderCell({ param: 'level', sources, label: '' }, 2, SCHEMA), 'Level 3');
});

test('a slider keeps its label and range when rebuilt', () => {
  const next = L.addSlider({ model: 'mini_mk3', pads: [], sliders: [] }, 'speed', ['a', 'b'], 'red', { label: 'S', low: 1, high: 2 });
  assert.deepEqual(next.sliders[0], { param: 'speed', sources: ['a', 'b'], color: 'red', label: 'S', low: 1, high: 2 });
});

test('convert moves every pad to the same place on the other model', () => {
  const g = L.grid('mini_mk3'), legacy = L.grid('mini_legacy');
  const cfg = {
    model: 'mini_mk3', pads: [{ source: g[1][0].source, mode: 'play', command: { action: 'next' } }],
    sliders: [{ param: 'level', sources: [g[8][0].source, g[8][1].source] }],
  };
  const out = L.convert(cfg, 'mini_legacy');
  assert.equal(out.model, 'mini_legacy');
  assert.equal(out.pads[0].source, legacy[1][0].source);
  assert.deepEqual(out.sliders[0].sources, [legacy[8][0].source, legacy[8][1].source]);
  assert.equal(cfg.pads[0].source, g[1][0].source);
  assert.deepEqual(L.convert(out, 'mini_mk3'), cfg);
});

test('knob profiles bind documented CCs and replace only what they take over', () => {
  const schema = {};
  ['hue', 'level', 'mix', 'mando1', 'mando2', 'mando3', 'mando4'].forEach(k => { schema[k] = { type: 'number', min: 0, max: 1 }; });
  schema.speed = { type: 'number', min: -3, max: 3 };
  const [nano, apc] = L.KNOB_PROFILES;
  const before = [
    { source: 'midi.cc.1.16', param: 'spin', low: 0, high: 1 },
    { source: 'audio.bass', param: 'level', low: 0, high: 1 },
    { source: 'audio.high', param: 'spin', low: 0, high: 1 },
  ];
  const after = L.applyProfile(before, nano, schema);
  assert.equal(after.length, 9);
  assert.deepEqual(after[0], before[2]);
  assert.deepEqual(after.find(b => b.param === 'speed'), { source: 'midi.cc.1.17', param: 'speed', low: 0, high: 2 });
  assert.equal(L.applyProfile([], apc, schema).find(b => b.param === 'level').source, 'midi.cc.1.56');
  assert.ok(nano.match.test('nanoKONTROL2 · nanoKONTROL2 nanoKONTROL2 _ CTR'));
  assert.ok(apc.match.test('APC mini mk2 · APC mini mk2 APC mini mk2 Contr'));
});
