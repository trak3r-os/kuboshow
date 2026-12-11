'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { model } = require('../display_status.js');

const none = { display: 'none', displayReason: 'No projector detected.' };

test('no notice on a screen, headless or hand-started --mesa desk', () => {
  assert.equal(model({ display: 'screen', displayReason: null }, null, false).visible, false);
  assert.equal(model({ display: 'none', displayReason: null }, null, false).visible, false);
  assert.equal(model({}, null, false).visible, false);
  assert.equal(model(null, null, false).visible, false);
});

test('notice without a rig has no switch button', () => {
  const m = model(none, null, false);
  assert.deepEqual([m.visible, m.canSwitch, m.hint, m.detail], [true, false, '', '']);
});

test('dismissed notice stays hidden', () => {
  assert.equal(model(none, null, true).visible, false);
});

test('a reason other than the generic one is shown as detail', () => {
  assert.equal(model({ display: 'none', displayReason: 'The projector output could not be opened.' }, null, false).detail,
    'The projector output could not be opened.');
});

test('switch button only when the rig says a restart is needed', () => {
  assert.equal(model(none, { screenDetected: false, needsRestart: false }, false).canSwitch, false);
  const ready = model(none, { screenDetected: true, needsRestart: true, switchBlocked: null }, false);
  assert.equal(ready.canSwitch, true);
  assert.match(ready.hint, /by itself/);
});

test('unsaved changes ask for a save and a second click', () => {
  const m = model(none, { screenDetected: true, needsRestart: true, switchBlocked: 'unsaved' }, false);
  assert.equal(m.unsaved, true);
  assert.match(m.hint, /Save your show/);
});
