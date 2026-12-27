'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const S = require('../shell_logic.js');

const ids = layout => layout.map(g => [g.id, g.ids.join(',')]);
const panel = (id, order = 0) => ({ id, order });

test('railLayout groups panels by the job to do and drops empty groups', () => {
  const layout = S.railLayout([panel('lib', 50), panel('guide', 1), panel('mesa', 10), panel('inputs', 30), panel('tempo', 25)]);
  assert.deepEqual(ids(layout), [
    ['start', 'guide'], ['build', 'mesa,lib'], ['connect', 'inputs'], ['advanced', 'tempo'],
  ]);
});

test('railLayout keeps the group order and puts unknown panels last, by order value', () => {
  const layout = S.railLayout([panel('zzz', 60), panel('aaa', 5), panel('devices', 35), panel('timeline', 40), panel('proj', 20)]);
  assert.deepEqual(ids(layout), [['build', 'proj,timeline'], ['connect', 'devices'], ['advanced', 'aaa,zzz']]);
  assert.equal(layout[0].advanced, false);
  assert.equal(layout[2].advanced, true);
});

test('every basic panel is in a non-advanced group', () => {
  const layout = S.railLayout(S.BASIC.map(id => panel(id)));
  assert.equal(layout.some(g => g.advanced), false);
  assert.equal(layout.flatMap(g => g.ids).length, S.BASIC.length);
});

test('validName follows the server rules', () => {
  assert.equal(S.validName('  Gala 2026 '), 'Gala 2026');
  assert.equal(S.validName(''), '');
  assert.equal(S.validName('a/b'), '');
  assert.equal(S.validName('a\\b'), '');
  assert.equal(S.validName('a\u0007b'), '');
  assert.equal(S.validName('..'), '');
  assert.equal(S.validName('x'.repeat(96)).length, 96);
  assert.equal(S.validName('x'.repeat(97)), '');
  assert.equal(S.validName(null), '');
  assert.match(S.nameProblem('x'.repeat(97)), /at most 96/);
  assert.match(S.nameProblem('a/b'), /without/);
  assert.equal(S.nameProblem('ok'), '');
});

test('fingerprint ignores blackout but sees real edits', () => {
  const a = { name: 'A', base: { hue: 0.5, blackout: true }, blackout: true, scenes: [] };
  const b = { name: 'A', base: { hue: 0.5 }, scenes: [] };
  assert.equal(S.fingerprint(a), S.fingerprint(b));
  assert.notEqual(S.fingerprint(b), S.fingerprint({ ...b, base: { hue: 0.6 } }));
  assert.equal(a.base.blackout, true, 'does not mutate its input');
  assert.equal(S.fingerprint(null), '');
});

test('fingerprint ignores what only launching scenes changed', () => {
  const saved = { name: 'A', base: { hue: 0.5, mix: 0 } };
  const launched = { name: 'A', base: { hue: 0.9, mix: 0, vmode: 'pingpong' } };
  assert.equal(S.fingerprint(launched, { hue: 0.5, vmode: null }), S.fingerprint(saved, {}));
  assert.notEqual(S.fingerprint(launched, { hue: 0.5 }), S.fingerprint(saved));     // vmode is then an edit
});

test('digest is stable and sensitive', () => {
  assert.equal(S.digest('abc'), S.digest('abc'));
  assert.notEqual(S.digest('abc'), S.digest('abd'));
});

test('saveStatus tells new, unsaved, dirty and saved apart', () => {
  const base = { projects: ['Gala'], baseline: 'x', current: 'x' };
  assert.equal(S.saveStatus({ ...base, name: 'Untitled' }), 'new');
  assert.equal(S.saveStatus({ ...base, name: 'Untitled', current: 'y' }), 'unsaved');
  assert.equal(S.saveStatus({ ...base, name: 'Gala' }), 'saved');
  assert.equal(S.saveStatus({ ...base, name: 'Gala', current: 'y' }), 'dirty');
  assert.equal(S.saveStatus({ ...base, name: 'Other' }), 'unsaved');
  assert.equal(S.saveStatus({ ...base, name: 'Gala', baseline: null }), 'saved');
});

test('search ranks prefix before word start before substring before keywords', () => {
  const items = [
    { title: 'Master hue' }, { title: 'Hue shift' }, { title: 'Scene hue', keywords: '' },
    { title: 'Tint', keywords: 'hue colour' }, { title: 'Speed' },
  ];
  assert.deepEqual(S.search(items, 'hue').map(i => i.title), ['Hue shift', 'Master hue', 'Scene hue', 'Tint']);
});

test('search needs every word, ignores case and accents, and falls back to subsequences', () => {
  const items = [{ title: 'Projection' }, { title: 'Play / Pause' }, { title: 'Save project' }];
  assert.deepEqual(S.search(items, 'save pro').map(i => i.title), ['Save project']);
  assert.deepEqual(S.search(items, 'PROJECTION').map(i => i.title), ['Projection']);
  assert.deepEqual(S.search(items, 'prjn').map(i => i.title), ['Projection']);
  assert.deepEqual(S.search([{ title: 'Café' }], 'cafe').length, 1);
  assert.equal(S.search(items, 'zzz').length, 0);
  assert.equal(S.search(items, '').length, 3);
  assert.equal(S.search(items, '', 2).length, 2);
});

test('fingerprint: the text and logo that a launched scene brought are not an edit', () => {
  const before = { base: {}, overlay: { text: { text: 'Hi', shown: false } } };
  const after = { base: {}, overlay: { text: { text: 'Hi', shown: true } } };
  const F = S.fingerprint;
  assert.equal(F(after, {}, [before.overlay]), F(before, {}, null));
  assert.notEqual(F(after, {}, null), F(before, {}, null));
  assert.equal(F(after, {}, [null]), F({ base: {} }, {}, null));
});
