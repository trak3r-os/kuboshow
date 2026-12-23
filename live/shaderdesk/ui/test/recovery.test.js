'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { model, when } = require('../recovery.js');

const at = new Date(2026, 11, 23, 15, 20);
const session = (extra = {}) => ({ name: 'Gala', scene: 'Intro', savedAt: at / 1000, unsaved: true, ...extra });
const state = (recovery, projects = []) => ({ projects, recovery: { error: null, restored: null, offer: null, ...recovery } });

test('quiet without autosave or without news', () => {
  assert.equal(model(null), null);
  assert.equal(model({ recovery: null }), null);
  assert.equal(model(state({})), null);
});

test('a restored session says what came back and what can be undone', () => {
  const saved = model(state({ restored: session() }, ['Gala']), at);
  assert.match(saved.text, /“Gala”, scene “Intro”, from .*20/);
  assert.match(saved.text, /not saved/);
  assert.equal(saved.no, 'Open the saved version');
  assert.equal(model(state({ restored: session() }), at).no, 'Start an empty show');
  const clean = model(state({ restored: session({ unsaved: false, scene: null }) }, ['Gala']), at);
  assert.equal(clean.no, '');
  assert.doesNotMatch(clean.text, /scene|not saved/);
});

test('an offer explains why it was not restored', () => {
  assert.match(model(state({ offer: session({ reason: 'crash' }) }), at).text, /stopped several times/);
  assert.match(model(state({ offer: session({ reason: 'other' }) }), at).text, /another project/);
});

test('a failing autosave comes first', () => {
  const notice = model(state({ error: 'No space left on device', restored: session(), offer: session() }), at);
  assert.equal(notice.kind, 'error');
  assert.match(notice.text, /^No space left on device\. /);
});

test('the date is shown only for another day', () => {
  assert.equal(when(undefined), '');
  assert.ok(when(at / 1000, new Date(2026, 11, 24)).length > when(at / 1000, at).length);
});
