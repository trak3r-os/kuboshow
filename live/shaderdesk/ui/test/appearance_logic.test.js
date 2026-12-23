'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require('../appearance_logic.js');

const css = fs.readFileSync(path.join(__dirname, '..', 'themes.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const GROUPS = [['style', 'STYLES'], ['density', 'DENSITIES'], ['font', 'FONTS'], ['size', 'SIZES']];
const HEX = ['bg', 'bg2', 'panel', 'panel2', 'line', 'line-soft', 'hover', 'field', 'text', 'dim',
  'accent', 'accent-d', 'accent-ink', 'on-bg', 'magenta', 'ok', 'ok-line', 'warn', 'warn-line', 'warn-bg',
  'bad', 'bad-line', 'bad-bg', 'amber', 'amber-d', 'amber-hi', 'amber-ink'];
const OTHER = ['shade', 'scrim', 'r', 'r-sm', 'r-xs', 'style-font', 'color-scheme'];

/* The tokens of one style: every rule whose selector list names exactly [data-style="id"]. */
const tokens = id => {
  const out = {};
  for (const [, selectors, body] of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!selectors.split(',').map(s => s.trim()).includes('[data-style="' + id + '"]')) continue;
    for (const line of body.split(';')) {
      const at = line.indexOf(':');
      if (at > 0) out[line.slice(0, at).trim().replace(/^--/, '')] = line.slice(at + 1).trim();
    }
  }
  return out;
};
const light = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
  .map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
const contrast = (a, b) => { const [low, high] = [light(a), light(b)].sort((x, y) => x - y); return (high + .05) / (low + .05); };

test('every option has an id, a label and a short note, and ids are unique', () => {
  for (const [, list] of GROUPS) {
    assert.ok(L[list].length >= 3, list);
    assert.equal(new Set(L[list].map(o => o.id)).size, L[list].length);
    for (const option of L[list]) {
      assert.match(option.id, /^[a-z]+$/);
      assert.ok(option.label && option.note, option.id);
    }
  }
  assert.deepEqual(L.STYLES.map(s => s.id), ['midnight', 'graphite', 'console', 'neon', 'glass', 'terminal', 'night', 'contrast', 'daylight']);
  assert.deepEqual(L.DENSITIES.map(s => s.id), ['comfortable', 'compact', 'dense']);
  assert.deepEqual(L.FONTS.map(s => s.id), ['auto', 'system', 'condensed', 'tech', 'mono']);
  assert.deepEqual(L.SIZES.map(s => s.id), ['small', 'normal', 'large']);
});

test('the defaults are the look the desk always had', () => {
  assert.deepEqual(L.DEFAULTS, { style: 'midnight', density: 'comfortable', font: 'auto', size: 'normal' });
  assert.ok(Object.isFrozen(L.DEFAULTS));
});

test('normalize keeps what is valid and replaces the rest with the defaults', () => {
  assert.deepEqual(L.normalize({ style: 'neon', density: 'dense', font: 'mono', size: 'large' }),
    { style: 'neon', density: 'dense', font: 'mono', size: 'large' });
  assert.deepEqual(L.normalize({ style: 'neon', density: 'huge', extra: 1 }), { ...L.DEFAULTS, style: 'neon' });
  for (const junk of [null, undefined, 3, 'neon', [], { style: { id: 'neon' } }, { style: 'constructor' }]) assert.deepEqual(L.normalize(junk), { ...L.DEFAULTS });
  assert.notEqual(L.normalize(null), L.DEFAULTS);
});

test('read and write survive a browser without storage and broken content', () => {
  const box = new Map(), storage = { getItem: k => box.has(k) ? box.get(k) : null, setItem: (k, v) => { box.set(k, String(v)); } };
  assert.deepEqual(L.read(storage), { ...L.DEFAULTS });
  assert.equal(L.write(storage, { style: 'glass', density: 'compact', font: 'nope', size: 'small' }), true);
  assert.deepEqual([...box.keys()], [L.KEY]);
  assert.equal(L.KEY, 'desk.appearance');
  assert.deepEqual(L.read(storage), { style: 'glass', density: 'compact', font: 'auto', size: 'small' });
  box.set(L.KEY, '{broken');
  assert.deepEqual(L.read(storage), { ...L.DEFAULTS });
  const blocked = { getItem() { throw new Error('denied'); }, setItem() { throw new Error('full'); } };
  assert.deepEqual(L.read(blocked), { ...L.DEFAULTS });
  assert.equal(L.write(blocked, L.DEFAULTS), false);
  assert.deepEqual(L.read(undefined), { ...L.DEFAULTS });
});

test('apply writes the four choices on the root element and returns them', () => {
  const root = { dataset: { other: 'x' } };
  assert.deepEqual(L.apply(root, { style: 'terminal', density: 'bad' }), { ...L.DEFAULTS, style: 'terminal' });
  assert.deepEqual(root.dataset, { other: 'x', style: 'terminal', density: 'comfortable', font: 'auto', size: 'normal' });
});

test('every option has its rule in themes.css', () => {
  for (const [name, list] of GROUPS) for (const { id } of L[list]) assert.ok(css.includes('[data-' + name + '="' + id + '"]'), name + ' ' + id);
});

for (const { id } of L.STYLES) {
  test('style ' + id + ' defines every token and stays readable', () => {
    const t = tokens(id);
    for (const name of HEX) assert.match(t[name] || '(missing)', /^#[0-9a-f]{6}$/, id + ' --' + name + ' must be #rrggbb');
    for (const name of OTHER) assert.ok(t[name], id + ' lacks ' + name);
    assert.equal(t['color-scheme'], id === 'daylight' ? 'light' : 'dark');
    const need = (fore, back, ratio) => assert.ok(contrast(t[fore], t[back]) >= ratio,
      `${id}: --${fore} ${t[fore]} on --${back} ${t[back]} is ${contrast(t[fore], t[back]).toFixed(2)}, needs ${ratio}`);
    for (const back of ['bg', 'bg2', 'panel', 'panel2', 'hover', 'field']) { need('text', back, 7); need('dim', back, 4.5); }
    for (const back of ['bg', 'panel', 'panel2']) for (const fore of ['accent', 'amber', 'ok', 'warn', 'bad', 'magenta']) need(fore, back, 4.5);
    need('accent', 'on-bg', 4.5); need('text', 'on-bg', 7); need('accent-ink', 'accent', 4.5);
    need('amber-ink', 'amber', 4.5); need('amber-ink', 'amber-hi', 4.5);
    need('text', 'accent-d', 4.3); need('text', 'bad-bg', 7); need('bad', 'bad-bg', 4.5); need('amber', 'warn-bg', 4.5);
  });
}
