const test = require('node:test');
const assert = require('node:assert');
const L = require('../draw_logic.js');

test('the page speaks Spanish to Spanish phones and English to the rest', () => {
  assert.equal(L.language(['es-ES', 'en']), 'es');
  assert.equal(L.language(['ca']), 'es');
  assert.equal(L.language(['en-GB']), 'en');
  assert.equal(L.language(['fr-FR', 'es']), 'en');
  assert.equal(L.language([]), 'en');
  assert.deepEqual(Object.keys(L.WORDS.es).sort(), Object.keys(L.WORDS.en).sort());
  assert.equal(L.words('es')('wait', { n: 7 }), 'Mandar en 7 s');
});

test('a phone id is what the desk accepts', () => {
  const id = L.phoneId(new Uint8Array([0, 35, 36, 255, 9, 10, 11, 12, 13, 14, 15, 16]));
  assert.ok(L.validPhone(id), id);
  assert.ok(!L.validPhone('../etc'));
  assert.ok(!L.validPhone(null));
});

test('what the person reads when the desk says no', () => {
  const t = L.words('en');
  assert.deepEqual(L.refusal(t, 429, { code: 'wait', retry: 9 }), { text: 'Send in 9 s', seconds: 9 });
  assert.equal(L.refusal(t, 429, { code: 'full', retry: 30 }).text, L.WORDS.en.full);
  assert.equal(L.refusal(t, 400, { code: 'empty' }).text, L.WORDS.en.empty);
  assert.equal(L.refusal(t, 403, null).text, L.WORDS.en.reload);
  assert.equal(L.refusal(t, 500, null).text, L.WORDS.en.failed);
  assert.ok(L.refusal(t, 429, { code: 'wait', retry: 1e9 }).seconds <= 120);
});

test('the last screen follows the drawing', () => {
  assert.deepEqual(L.verdict('wall', true), { title: 'onWall', note: 'wallNote', jump: true });
  assert.deepEqual(L.verdict('wall', false), { title: 'onWall', note: 'offNote', jump: false });
  assert.equal(L.verdict('waiting', true).jump, false);
  assert.equal(L.verdict('no', true).title, 'no');
  assert.equal(L.verdict('gone', true).title, 'gone');
});

// a 40 x 40 page with a closed square outline, 4 thick, around (14..26)
function page() {
  const data = new Uint8ClampedArray(40 * 40 * 4);
  for (let y = 10; y < 31; y++) for (let x = 10; x < 31; x++) if (x < 14 || x > 26 || y < 14 || y > 26) data.set([0, 0, 0, 255], (y * 40 + x) * 4);
  return data;
}
const red = (data, x, y) => data[(y * 40 + x) * 4] === 255 && data[(y * 40 + x) * 4 + 3] === 255;

test('the bucket fills a closed shape and stays inside it', () => {
  const data = page();
  const filled = L.floodFill(data, 40, 40, 20, 20, [255, 0, 0], () => true);
  assert.ok(filled > 13 * 13 && filled < 20 * 20, String(filled));
  assert.ok(red(data, 20, 20) && red(data, 12, 20), 'and a little under the line, so no halo stays');
  assert.ok(!red(data, 2, 2), 'not outside');
});

test('the bucket keeps to the piece it was told, and will not flood a blank page', () => {
  const data = page();
  assert.equal(L.floodFill(data, 40, 40, 2, 2, [255, 0, 0], () => true, false), 0, 'it would reach the border');
  assert.ok(!red(data, 2, 2));
  L.floodFill(data, 40, 40, 2, 2, [255, 0, 0], i => i % 40 < 5);
  assert.ok(red(data, 2, 30) && red(data, 7, 2) && !red(data, 8, 2), 'its piece and the 3 of the grow step');
  assert.equal(L.floodFill(data, 40, 40, 99, 0, [0, 0, 0], () => true), 0);
});

test('a sticker restyles the eyes first and adds one the next time', () => {
  const home = [{ x: 100, y: 100, r: 30 }, { x: 200, y: 100, r: 30 }];
  let faces = [{ type: 'round', x: 100, y: 100, r: 30 }, { type: 'round', x: 200, y: 100, r: 30 }, { type: 'smile', x: 150, y: 200, r: 60 }];
  faces = L.applySticker(faces, 'sleepy', home);
  assert.deepEqual(faces.map(f => f.type), ['sleepy', 'sleepy', 'smile']);
  faces = L.applySticker(faces, 'sleepy', home);
  assert.equal(faces.length, 4);
  faces = L.applySticker(faces, 'teeth', [{ x: 1, y: 1, r: 1 }]);
  assert.equal(faces[2].type, 'teeth');
  let none = L.applySticker([], 'round', home);
  assert.deepEqual([none[0].x, none[0].y], [100, 100], 'the first goes in its place');
  for (let i = 0; i < 30; i++) none = L.applySticker(none, 'round', home);
  assert.ok(none.length <= 12);
});

test('the finger catches the sticker on top', () => {
  const faces = [{ type: 'round', x: 100, y: 100, r: 30 }, { type: 'round', x: 120, y: 100, r: 30 }];
  assert.equal(L.stickerAt(faces, 110, 100), 1);
  assert.equal(L.stickerAt(faces, 70, 100), 0);
  assert.equal(L.stickerAt(faces, 300, 300), -1);
});
