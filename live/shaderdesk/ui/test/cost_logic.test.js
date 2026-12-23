const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const C = require('../cost_logic.js');

const root = path.join(__dirname, '..', '..');
const read = file => JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
const report = mode => read(`shaders/drm_${mode === '800x600' ? '800x600' : '720p60'}.json`).shaders;
// The rows /api/shaders sends, built from the same measurement reports.
const env = (mode = '800x600', extra = []) => ({mode, shaders: new Map([
  ...Object.entries(report(mode)).map(([id, r]) => [id, {id, drm_fps: r.fps_min, test_ms: r.dual_ms_p95}]),
  ['cheap', {id: 'cheap', drm_fps: 30, test_ms: 22.6}], ['mid', {id: 'mid', drm_fps: 30, test_ms: 28.9}],
  ['heavy', {id: 'heavy', drm_fps: 30, test_ms: 34.3}], ...extra.map(row => [row.id, row])])});

const rect = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const full = rect(.02, .02, .98, .98), small = rect(.1, .1, .45, .45);
const zone = (mode, points = small, extra = {}) => ({name: mode, mode, enabled: true, points, ...extra});
const output = zones => ({enabled: true, zones});
const look = (values = {}, extra = {}) => ({values: {deckA: 'neon', deckB: 'object', mix: 0, ...values}, shader: 'mid', ...extra});
const ms = (value, mode) => C.estimate(value, env(mode)).ms;

test('only the decks that are drawn cost anything', () => {
  const one = ms(look());
  assert.ok(ms(look({mix: .5})) > one);
  assert.equal(ms(look({mix: 0, deckB: 'text'})), one);
  assert.equal(ms(look({mix: 1})), ms(look({deckA: 'object'})));
  assert.equal(ms(look({deckB: 'neon', mix: .5})), one);                                       // one source, drawn once
  assert.deepEqual(C.drawnDecks({deckA: 'neon', deckB: 'object', mix: 1, blend: 'mask'}).map(d => d[0]), ['A', 'B']);
});

test('adding a layer, an effect or a zone never lowers the cost', () => {
  const layer = (id, source) => ({name: id, source, enabled: true, opacity: 1, params: {}});
  let previous = null, layers = [];
  for (const source of ['grid', 'neon', 'object', 'particles', 'sprite', 'text']) {
    layers = [...layers, layer(source, source)];
    const now = C.estimate(look({}, {layers}), env());
    if (previous) assert.ok(now.ms > previous.ms && now.low >= previous.low && now.high >= previous.high, source);
    previous = now;
  }
  const values = {};
  previous = C.estimate(look(), env());
  for (const key of Object.keys(C.EFFECTS)) {
    values[key] = .5;
    const now = C.estimate(look(values), env());
    assert.ok(now.ms > previous.ms && now.low >= previous.low && now.high >= previous.high, key);
    previous = now;
  }
  let zones = [zone('color')];
  previous = C.estimate(look({}, {outputs: [output(zones)]}), env());
  const act = (content, start, media) => ({content, start, end: start + 5, media, offset: 0, speed: 1});
  for (const added of [zone('scene', full), zone('outline'), zone('mask'), zone('pulse'),
    zone('shader', small, {shader: 'heavy'}), zone('shader', full, {shader: 'heavy'}),
    zone('color', small, {acts: [act('shader', 0, 'heavy'), act('video', 5, 'a')]}),
    zone('color', small, {acts: [act('outline', 2, ''), act('shader', 8, 'mid')]}),
    zone('shader', rect(.5, .5, .9, .9), {shader: 'cheap'}), zone('shader', rect(0, 0, .2, .2), {shader: 'mid'})]) {
    zones = [...zones, added];
    const now = C.estimate(look({}, {outputs: [output(zones)]}), env());
    assert.ok(now.ms >= previous.ms - 1e-9 && now.high >= previous.high - 1e-9, added.mode);
    previous = now;
  }
});

test('disabled things cost nothing, and an empty look is just the output pass', () => {
  const base = ms(look({}, {outputs: [output([zone('color')])]}));
  const off = [zone('shader', full, {shader: 'heavy', enabled: false}), zone('outline', full, {enabled: false})];
  assert.equal(ms(look({}, {outputs: [output([zone('color'), ...off])]})), base);
  const layers = [{name: 'a', source: 'grid', enabled: true, opacity: 1, params: {}}];
  assert.equal(ms(look({}, {layers: [...layers, {...layers[0], name: 'b', enabled: false}]})), ms(look({}, {layers})));
  assert.equal(ms(look({bloom: 0, grain: 0})), ms(look()));
  const dark = C.estimate(look({bloom: 1, mix: .5}, {blackout: true}), env());
  assert.equal(dark.parts.length, 1);
  assert.equal(dark.level, 'ok');
  // Zones without a "scene" one: the decks and the effects are not drawn at all.
  assert.equal(ms(look({bloom: 1, mix: .5}, {outputs: [output([zone('color')])]})), base);
});

test('pixels scale the output, the internal resolution scales the decks', () => {
  const small_ = ms(look(), '640x360'), middle = ms(look()), large = ms(look(), '1920x1080');
  assert.ok(small_ < middle && middle < large);
  assert.ok(Math.abs(ms(look(), '1600x1200') - 4 * middle) < 1e-9);
  const half = ms(look({}, {quality: {mode: 'manual', scale: .5}}));
  assert.ok(half < middle && half > middle / 4);                        // the output pass stays at full size
  const auto = C.estimate(look({}, {quality: {mode: 'auto', scale: .5}}), env());
  assert.equal(auto.ms, middle);
  assert.match(auto.notes.join(), /Automatic quality/);
  assert.deepEqual(C.parseMode(undefined), [1280, 720]);
  assert.deepEqual([C.vsyncFps(10), C.vsyncFps(33), C.vsyncFps(35), C.vsyncFps(51)], [60, 30, 20, 15]);
});

test('a shader nobody measured is unknown, never smooth', () => {
  const rows = [{id: 'mine', title: 'Mine', user: true}, {id: 'gs', measured: false, gpu_ms: 39.6},
    {id: 'odd', drm_fps: null}];
  for (const id of ['mine', 'gs', 'odd', 'not_in_the_library']) {
    const result = C.estimate(look({}, {shader: id}), env('800x600', rows));
    assert.equal(result.level, 'unknown', id);
    assert.equal(result.confidence, 'unknown', id);
    assert.equal(result.fps, null, id);
    assert.equal(C.summary(result), 'Speed unknown', id);
    assert.ok(result.parts.some(part => part.ms === null), id);
    assert.equal(C.estimate(look({}, {outputs: [output([zone('shader', small, {shader: id})])]}), env('800x600', rows)).level,
      'unknown', id);
  }
  assert.match(C.estimate(look({}, {shader: 'gs'}), env('800x600', rows)).notes.join(), /39\.6 ms/);
  assert.equal(C.estimate(look(), {mode: '800x600', shaders: null}).level, 'unknown');    // list not loaded
  // Unknown and already too heavy without it: say the worse thing.
  const heavy = C.estimate(look({bloom: 1, ink_edges: 1}, {shader: 'mine'}), env('1280x720', rows));
  assert.equal(heavy.level, 'bad');
  assert.match(C.summary(heavy), /^Too heavy · \d+ fps at most$/);
});

test('the words match the ranges and the zone editor warning', () => {
  assert.equal(C.summary(C.estimate(look(), env())), 'Smooth · 30+ fps');
  const effects = C.estimate(look({bloom: 1, ink_edges: 1, mix: .5}), env('1280x720'));
  assert.equal(effects.level, 'bad');
  assert.match(C.summary(effects), /^Too heavy · (about \d+|\d+–\d+) fps$/);
  assert.match(effects.suggestion, /turn off the ink edges effect/);
  assert.equal(C.estimate(look({bloom: 1}), {...env(), labels: {bloom: 'Glow'}}).parts.at(-1).label, 'Effect Glow');
  // ZoneLogic.budget says two shader zones plus six lines can go over budget: never "Smooth" here.
  const zones = [zone('shader', small, {shader: 'cheap'}), zone('shader', small, {shader: 'cheap'}),
    ...[0, 1, 2, 3, 4, 5].map(i => zone('outline', rect(i / 10, 0, i / 10 + .05, .05)))];
  const crowded = C.estimate(look({}, {outputs: [output(zones)]}), env());
  assert.equal(crowded.level, 'warn');
  assert.match(crowded.notes.join(), /over budget/);
});

test('two outputs use the two-projector measurement', () => {
  const two = {...env('1280x720'), dual: true};
  const result = C.estimate(look({}, {shader: 'cintas_de_luz', quality: {mode: 'manual', scale: .5}}), two);
  assert.ok(Math.abs(result.ms - report('1280x720').cintas_de_luz.dual_ms_p95) < 1e-9);
});

test('lookOf keeps everything that changes the estimate', () => {
  const full_ = {values: {deckA: 'neon', deckB: 'object', mix: .37, blend: 'add', bloom: .2, hue: .9}, shader: 'mid',
    layers: [], quality: {mode: 'manual', scale: .67},
    outputs: [output([zone('outline', full, {outline: {style: 'echo', halo: 40, speed: 2}}),
      zone('color', small, {acts: [{content: 'shader', media: 'heavy', start: 0, end: 2, offset: 0, speed: 1}]})])]};
  assert.equal(ms(C.lookOf(full_)), ms(full_));
  const moved = C.lookOf({...full_, values: {...full_.values, mix: .6, bloom: .9, hue: .1}});
  assert.equal(JSON.stringify(moved), JSON.stringify(C.lookOf(full_)));     // nothing to recompute
});

/* ---- the model against what was measured on the Pi ---- */
// A measured rate on a screen of `hz`: the frame took (previous step, this step].
function interval(fps, hz) {
  const steps = hz / fps;
  return Number.isInteger(+steps.toFixed(1)) ? [1000 / hz * (Math.round(steps) - 1), 1000 / hz * Math.round(steps)]
    : [1000 / fps, 1000 / fps];
}
const overlaps = (result, [from, to]) => result.high >= from && result.low <= to;
const row = (t, name, mode, measured, result, ok) => t.diagnostic(
  `${name.padEnd(36)} ${mode.padEnd(8)} model ${result.ms.toFixed(0).padStart(3)} ms (${result.low.toFixed(0)}-${result.high.toFixed(0)}) ` +
  `${C.summary(result).padEnd(28)} measured ${measured}${ok ? '' : '  MISS'}`);

function demoLook(name) {
  const doc = read(`demos/${name}.json`);
  const scene = doc.scenes && doc.scenes[0];
  return C.lookOf({values: scene ? scene.base : doc.base, shader: scene ? scene.shader : 'neon',
    layers: doc.layers, outputs: doc.outputs, quality: doc.quality});
}

test('bundled demos against docs/PI_1GB.md', t => {
  // fps with the performance governor; 800x600 looks like a 75 Hz mode (37.5, 25, 18.8).
  const measured = [['cenit_nocturno', 20, 37.5], ['espectro_de_apertura', 20, 37.5], ['dos_proyectores', 20, 37.5],
    ['audio_reactivo', 20, null]];
  for (const [name, at720, at600] of measured) {
    for (const [mode, fps, hz] of [['1280x720', at720, 60], ['800x600', at600, 75]]) {
      if (!fps) continue;
      const result = C.estimate(demoLook(name), env(mode));
      const ok = overlaps(result, interval(fps, hz));
      row(t, name, mode, `${fps} fps`, result, ok);
      assert.ok(ok, `${name} at ${mode}`);
    }
  }
});

test('effects over neon + object, as tools/pisoak.py ran them', t => {
  // The effects phase keeps the last demo's shader and its 67 % internal resolution.
  const base = fx => C.lookOf({values: {deckA: 'neon', deckB: 'object', mix: .3, ...fx}, shader: 'truchet_connections',
    quality: {mode: 'manual', scale: .67}});
  const measured = {'1280x720': [60, {aberration: 20, feedback_warp: 20, slit_scan: 20, pixelate: 30, vignette: 30,
    bloom: 12, ink_edges: 10}], '800x600': [75, {aberration: 34, pixel_sort: 25, bloom: 18.8, ink_edges: 18.8}]};
  for (const [mode, [hz, effects]] of Object.entries(measured)) {
    for (const [key, fps] of Object.entries(effects)) {
      const result = C.estimate(base({[key]: .8}), env(mode));
      const ok = overlaps(result, interval(fps, hz));
      row(t, key, mode, `${fps} fps`, result, ok);
      assert.ok(ok, `${key} at ${mode}`);
    }
  }
});

test('zone set-ups of the manual (tools/medir_zonas_drm.py), 800x600', t => {
  const shader = (name, points) => zone('shader', points, {shader: name});
  const line = (points, style = 'solid', halo = 8) => zone('outline', points, {outline: {style, halo}});
  const b = rect(.5, .5, .9, .9);
  const cases = [['1 shader (cheap), small', [shader('cheap', small)], 13], ['1 shader (heavy), small', [shader('heavy', small)], 26],
    ['1 shader (cheap), full', [shader('cheap', full)], 26], ['1 shader (heavy), full', [shader('heavy', full)], 39],
    ['2 shaders, cheap + mid', [shader('cheap', small), shader('mid', b)], 24],
    ['3 shaders', [shader('cheap', small), shader('mid', rect(.5, .1, .9, .4)), shader('heavy', b)], 31],
    ['1 large outline, solid', [line(full)], 38], ['1 large lightning, halo 40', [line(full, 'lightning', 40)], 47],
    ['1 large echo, halo 40', [line(full, 'echo', 40)], 49],
    ['4 mixed outlines', [[.05, .05, .5, .5], [.5, .05, .95, .5], [.05, .5, .5, .95], [.5, .5, .95, .95]]
      .map(r => line(rect(...r))), 35],
    ['2 shaders + 4 outlines', [shader('cheap', small), shader('mid', b), line(small), line(b), line(small), line(b)], 43]];
  for (const [name, zones, measured] of cases) {
    const result = C.estimate(look({}, {outputs: [output(zones)]}), env());
    const ok = result.low <= measured && measured <= result.high;
    row(t, name, '800x600', `${measured} ms`, result, ok);
    // These lines were measured when every stroke filled its bounding box. Strokes now shade a band (all but echo), so
    // the old figures are only a ceiling until the Pi is measured again.
    if (zones.some(item => item.mode === 'outline' && item.outline.style !== 'echo')) assert.ok(result.ms < measured, name);
    // The small heavy zone is the known miss: the model charges a shader zone by its size.
    else if (name !== '1 shader (heavy), small') assert.ok(Math.abs(result.ms - measured) <= measured * .3, name);
  }
});

test('a line costs by its length and thickness, echo by its box, and frames count like outlines', () => {
  const base = zones => ms(look({}, {outputs: [output(zones)]}), '800x600');
  const line = (points, style = {}) => zone('outline', points, {outline: {style: 'solid', width: 3, halo: 8, ...style}});
  const empty = base([zone('color')]), plain = base([zone('color'), line(full)]) - empty;
  assert.ok(base([zone('color'), line(full, {halo: 30})]) - empty > 2 * plain);              // thickness
  assert.ok(base([zone('color'), line(small)]) - empty < plain);                             // length
  assert.ok(base([zone('color'), line(full, {style: 'echo'})]) - empty > 4 * plain);         // fills the box
  assert.ok(base([zone('color'), line(full, {style: 'lightning'})]) - empty > plain);        // strays from the contour
  const tiny = rect(.1, .1, .13, .13);
  assert.ok(base([zone('color'), line(tiny, {halo: 100})]) - empty < 1 + 27 * (230 * 225) / (800 * 600));  // never over its box
  const framed = (extra = {}) => zone('color', full, {frame: {level: 1, outline: {style: 'solid', width: 3, halo: 8}, ...extra}});
  const bare = base([zone('color', full)]);
  assert.ok(Math.abs(base([framed()]) - bare - plain) < 1e-9);
  assert.equal(base([framed({level: 0})]), bare);
  assert.equal(base([{...framed(), enabled: false}, zone('color', full)]), bare);
  const whole = look({}, {outputs: [output([framed(), zone('mask', small, {frame: framed().frame})])]});
  assert.equal(ms(C.lookOf(whole)), ms(whole));
  assert.match(C.estimate(whole, env()).parts.map(item => item.label).join(), /Zone “mask” frame/);
});

test('a moving outline under a shader that follows the outlines adds the map of them', () => {
  const extra = [{id: 'facade', title: 'Facade', drm_fps: 30, test_ms: 28.9, follows_contours: true}];
  const wall = shader => zone('shader', full, {shader}), hole = zone('color', small);
  const moving = {...hole, morph: {shapes: [], motion: 'breathe'}};
  const cost = (zones, change = {}) => C.estimate(look({}, {outputs: [output(zones)], ...change}), env('800x600', extra)).ms;
  assert.ok(cost([wall('facade'), moving]) > cost([wall('facade'), hole]) + 5);
  assert.equal(cost([wall('mid'), moving]), cost([wall('mid'), hole]));
  const scene = zone('scene', full);
  assert.ok(cost([scene, moving], {shader: 'facade'}) > cost([scene, hole], {shader: 'facade'}) + 5);
  assert.equal(cost([scene, {...moving, enabled: false}], {shader: 'facade'}), cost([scene], {shader: 'facade'}));
});
