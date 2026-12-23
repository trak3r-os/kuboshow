'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const G = require('../clip_gallery.js');

const data = {
  clips: ['gs_a_01_waves.mp4', 'gs_b_02_fire.mp4', 'holiday.mp4'],
  packs: [{ id: 'studies', name: 'Studies', author: 'Ann', license: 'MIT', url: 'https://example.org' }],
  info: {
    'gs_a_01_waves.mp4': { title: 'Blue waves', collection: 'Water', pack: 'studies', poster: true },
    'gs_b_02_fire.mp4': { collection: 'Heat', pack: 'studies', url: 'https://example.org/fire' },
  },
};
const names = list => list.map(item => item.name);

test('every clip gets an entry, with the credits of its pack', () => {
  const list = G.items(data);
  assert.deepEqual(names(list), data.clips);
  assert.equal(list[0].poster, '/media/posters/gs_a_01_waves.jpg');
  assert.equal(list[0].author, 'Ann');
  assert.equal(list[0].url, 'https://example.org');
  assert.equal(list[1].url, 'https://example.org/fire');
  assert.deepEqual([list[2].title, list[2].poster, list[2].author], ['', '', '']);
});

test('a catalog with only names still works', () => {
  assert.deepEqual(names(G.items({ clips: ['a.mp4'] })), ['a.mp4']);
  assert.deepEqual(G.items(undefined), []);
});

test('search covers title, collection and file name; collections filter', () => {
  const list = G.items(data);
  assert.deepEqual(names(G.filter(list, 'BLUE water')), ['gs_a_01_waves.mp4']);
  assert.deepEqual(names(G.filter(list, 'fire')), ['gs_b_02_fire.mp4']);
  assert.deepEqual(names(G.filter(list, 'holi')), ['holiday.mp4']);
  assert.deepEqual(names(G.filter(list, '', 'Heat')), ['gs_b_02_fire.mp4']);
  assert.deepEqual(G.filter(list, 'waves', 'Heat'), []);
  assert.deepEqual(G.collections(list), ['Heat', 'Water']);
});

test('an uploaded clip gets a safe name that is not taken', () => {
  assert.equal(G.uploadName('My loop.MP4'), 'My-loop.mp4');
  assert.match(G.uploadName('../á.mp4'), /^[A-Za-z0-9][A-Za-z0-9._-]*\.mp4$/);
  assert.match(G.uploadName('__-.mp4'), /^[A-Za-z0-9][A-Za-z0-9._-]*\.mp4$/);
  assert.equal(G.uploadName('a.mp4', ['a.mp4', 'a-2.mp4']), 'a-3.mp4');
});
