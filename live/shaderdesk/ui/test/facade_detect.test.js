'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
const {Worker, isMainThread, parentPort, workerData} = require('node:worker_threads');
const {MARKERS, MARKER_SIZE, findMarkers, straighten, findSurfaces, roleOf, windowsNotDoors} = require('../facade_detect.js');

/* ---- synthetic night photos ---- */

function random(seed) {
  let s = seed * 2654435761 % 4294967296;
  return () => {
    s = (s + 0x6D2B79F5) % 4294967296;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const DARK = [0, 0, 0];
const inside = (x, y, points) => {
  let hit = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [ax, ay] = points[i], [bx, by] = points[j];
    if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) hit = !hit;
  }
  return hit;
};
const box = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];

// A facade in projector coordinates: windows, an arched door and a round window.
function facade(rand, aspect) {
  const between = (a, b) => a + rand() * (b - a);
  const things = [];
  const window = (cx, cy, w, h) => {
    const x = cx + between(-.012, .012), y = cy + between(-.012, .012);
    const lit = rand() < .2;
    things.push({
      kind: 'window', points: box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), box: [x, y, w, h], lit,
      frame: rand() < .5 ? [.78, .76, .72] : [.16, .1, .07], glass: [.07, .08, .11], bars: rand() < .7,
    });
  };
  const w = between(.1, .13), h = between(.17, .22);
  for (const cx of [.265, .5, .735]) window(cx, .27, w, h);
  for (const cx of [.22, .78]) window(cx, .57, w, h);
  if (rand() < .5) window(.075, .45, .08, h * .8);             // between the two left markers
  if (rand() < .5) window(.925, .5, .08, h * .8);
  if (rand() < .5) window(.355, .57, .09, h);
  // Arched door.
  const dw = between(.12, .15), top = between(.62, .66), cx = .5 + between(-.01, .01);
  const rise = dw / 2 * aspect, spring = top + rise, arch = [];
  for (let i = 0; i <= 12; i++) {
    const a = Math.PI + Math.PI * i / 12;
    arch.push([cx + dw / 2 * Math.cos(a), spring + rise * Math.sin(a)]);
  }
  things.push({kind: 'door', points: [...arch, [cx + dw / 2, .985], [cx - dw / 2, .985]],
    frame: [.2, .1, .05], glass: [.2, .1, .05]});
  // Round window.
  const r = between(.055, .068), ox = between(.62, .66), oy = between(.53, .57), round = [];
  for (let i = 0; i < 32; i++) {
    round.push([ox + r / aspect * Math.cos(i * Math.PI / 16), oy + r * Math.sin(i * Math.PI / 16)]);
  }
  things.push({kind: 'round', points: round, frame: [.72, .7, .66], glass: [.08, .09, .14]});
  for (const t of things) {
    const us = t.points.map(p => p[0]), vs = t.points.map(p => p[1]);
    t.bounds = [Math.min(...us), Math.min(...vs), Math.max(...us), Math.max(...vs)];
  }
  return things;
}

// Reflectance and own light of the wall at (u, v), also outside the projector frame.
function material(u, v, things, wall, grain, aspect) {
  for (const t of things) {
    const [x0, y0, x1, y1] = t.bounds;
    if (u < x0 || u > x1 || v < y0 || v > y1 || !inside(u, v, t.points)) continue;
    let colour = t.glass;
    if (t.kind === 'window') {
      const [x, y, w, h] = t.box, dx = (u - x) / w, dy = (v - y) / h;
      const rim = Math.abs(dx) > .42 || Math.abs(dy) > .44;
      const bar = t.bars && (Math.abs(dx) < .025 || Math.abs(dy) < .018);
      if (rim || bar) colour = t.frame;
      else if (t.lit) return {reflect: [.3, .25, .2], glow: [.95, .68, .3]};
    } else if (t.kind === 'door') {
      return {reflect: t.glass.map(c => c * (1 + .25 * Math.sin(u * 260))), glow: DARK};
    } else {
      const [cx, cy] = t.points.reduce(([a, b], p) => [a + p[0] / 32, b + p[1] / 32], [0, 0]);
      const radius = t.points[8][1] - cy;
      if (Math.hypot((u - cx) * aspect, v - cy) > radius * .84) colour = t.frame;
    }
    return {reflect: colour, glow: DARK};
  }
  const x = u * aspect, row = Math.floor(v / wall.brick), shift = x / (wall.brick * 2.6) + (row % 2) / 2;
  const mortar = v / wall.brick - row < .14 || shift - Math.floor(shift) < .05;
  const tone = mortar ? wall.mortar : 1 + wall.vary * (grain(Math.floor(shift), row) - .5);
  const fine = 1 + wall.stain * (grain(Math.floor(x * 90), Math.floor(v * 90)) - .5);
  const k = tone * fine, [r, g, b] = wall.colour;
  return {reflect: [r * k, g * k, b * k], glow: DARK};
}

const LEVELS = {
  easy: {tilt: .03, turn: 4, blur: .6, noise: 2, falloff: .2, ambient: .08, balance: .04, fill: [.72, .82], brick: .05, mortar: 1.1, vary: .08},
  medium: {tilt: .07, turn: 9, blur: 1.1, noise: 4, falloff: .35, ambient: .12, balance: .1, fill: [.62, .76], brick: .045, mortar: 1.22, vary: .16},
  hard: {tilt: .12, turn: 15, blur: 1.6, noise: 7, falloff: .5, ambient: .18, balance: .18, fill: [.52, .66], brick: .04, mortar: 1.3, vary: .24},
};

// Homography from four points to four points.
function solve4(from, to) {
  const rows = [];
  from.forEach(([u, v], i) => {
    const [x, y] = to[i];
    rows.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x], [0, 0, 0, u, v, 1, -u * y, -v * y, y]);
  });
  for (let c = 0; c < 8; c++) {
    let p = c;
    for (let r = c + 1; r < 8; r++) if (Math.abs(rows[r][c]) > Math.abs(rows[p][c])) p = r;
    [rows[c], rows[p]] = [rows[p], rows[c]];
    for (let r = 0; r < 8; r++) {
      if (r === c) continue;
      const f = rows[r][c] / rows[c][c];
      for (let k = c; k < 9; k++) rows[r][k] -= f * rows[c][k];
    }
  }
  return rows.map((row, i) => row[8] / row[i]);
}
const map = (h, u, v) => {
  const d = h[6] * u + h[7] * v + 1;
  return [(h[0] * u + h[1] * v + h[2]) / d, (h[3] * u + h[4] * v + h[5]) / d];
};

function gaussian(data, width, height, sigma) {
  const reach = Math.ceil(sigma * 2.5), kernel = [];
  for (let i = -reach; i <= reach; i++) kernel.push(Math.exp(-i * i / (2 * sigma * sigma)));
  const total = kernel.reduce((a, b) => a + b);
  const source = new Float32Array(data.length);
  for (const [stride, length, lines, gap] of [[3, width, height, width * 3], [width * 3, height, width, 3]]) {
    source.set(data);
    for (let line = 0; line < lines; line++) for (let c = 0; c < 3; c++) {
      const base = line * gap + c;
      for (let p = 0; p < length; p++) {
        let sum = 0;
        for (let i = -reach; i <= reach; i++) {
          const q = p + i < 0 ? 0 : p + i >= length ? length - 1 : p + i;
          sum += source[base + q * stride] * kernel[i + reach];
        }
        data[base + p * stride] = sum / total;
      }
    }
  }
}

/* A hand-held photo of the chart on the facade. `chart(u, v)` is the projected light (0..1). */
function shoot(seed, level, {aspect = 4 / 3, chart = markerChart(aspect), width = 1280, height = 960} = {}) {
  const rand = random(seed), L = LEVELS[level], between = (a, b) => a + rand() * (b - a);
  const things = facade(rand, aspect);
  const noiseSeed = Math.floor(rand() * 1e6);
  const grain = (a, b) => {
    const n = Math.sin(a * 127.1 + b * 311.7 + noiseSeed) * 43758.5453;
    return n - Math.floor(n);
  };
  const stone = rand() < .5;
  const wall = {colour: stone ? [.62, .58, .5] : [.6, .36, .27], brick: L.brick, mortar: stone ? 2 - L.mortar : L.mortar,
    vary: L.vary, stain: L.vary};
  // Where the frame's corners land in the photo: rotated, keystoned, off centre.
  let fw = between(...L.fill) * width, fh = fw / aspect;
  if (fh > .84 * height) { fh = .84 * height; fw = fh * aspect; }
  const angle = between(-L.turn, L.turn) * Math.PI / 180;
  const centre = [width / 2 + between(-.04, .04) * width, height / 2 + between(-.03, .03) * height];
  const keystone = between(-L.tilt, L.tilt), lean = between(-L.tilt, L.tilt) * .7;
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sy]) => {
    const x = sx * fw / 2 * (1 + keystone * sy) + between(-.01, .01) * fw;
    const y = sy * fh / 2 * (1 + lean * sx) + between(-.01, .01) * fh;
    return [centre[0] + x * Math.cos(angle) - y * Math.sin(angle), centre[1] + x * Math.sin(angle) + y * Math.cos(angle)];
  });
  const frame = box(0, 0, 1, 1), toPhoto = solve4(frame, corners), toFrame = solve4(corners, frame);
  const balance = [1 + between(-L.balance, L.balance), 1, 1 + between(-L.balance, L.balance)];
  const lamps = [0, 1, 2].map(() => {
    let x, y;
    do { x = rand() * width; y = rand() * height; } while (inside(x, y, corners));
    return [x, y, between(6, 22)];
  });
  const linear = new Float32Array(width * height * 3), H = toFrame;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const px = x + .5, py = y + .5, d = H[6] * px + H[7] * py + 1;
    const u = (H[0] * px + H[1] * py + H[2]) / d, v = (H[3] * px + H[4] * py + H[5]) / d;
    const m = material(u, v, things, wall, grain, aspect);
    const lit = u >= 0 && u <= 1 && v >= 0 && v <= 1;
    const fall = 1 - L.falloff * ((u - .5) ** 2 + (v - .45) ** 2) * 2;
    const light = (L.ambient + (lit ? .03 + .97 * chart(u, v) * fall : 0)) * 1.35;
    const at = (y * width + x) * 3;
    for (let c = 0; c < 3; c++) linear[at + c] = (m.reflect[c] * light + m.glow[c] * .8) * balance[c] * 255;
  }
  for (const [lx, ly, r] of lamps) {
    for (let y = Math.max(0, Math.floor(ly - 3 * r)); y < Math.min(height, ly + 3 * r); y++) {
      for (let x = Math.max(0, Math.floor(lx - 3 * r)); x < Math.min(width, lx + 3 * r); x++) {
        const d = Math.hypot(x - lx, y - ly);
        if (d >= r * 3) continue;
        const glow = (d < r ? 1 : ((3 * r - d) / (2 * r)) ** 3) * 255;
        for (let c = 0; c < 3; c++) linear[(y * width + x) * 3 + c] += [1.2, 1, .7][c] * glow;
      }
    }
  }
  gaussian(linear, width, height, L.blur);
  const data = new Uint8ClampedArray(width * height * 4);
  for (let i = 0; i < width * height; i++) {
    const g = Math.sqrt(-2 * Math.log(rand() || 1e-9)) * Math.cos(2 * Math.PI * rand()) * L.noise;
    for (let c = 0; c < 3; c++) data[i * 4 + c] = linear[i * 3 + c] + g + (rand() - .5) * L.noise;
    data[i * 4 + 3] = 255;
  }
  return {photo: {data, width, height}, things, toPhoto, toFrame,
    truth: MARKERS.map(([u, v]) => map(toPhoto, u, v))};
}

function markerChart(aspect) {
  return (u, v) => {
    for (const [U, V] of MARKERS) {
      const i = Math.floor((u - U) / (MARKER_SIZE / aspect) * 7 + 3.5), j = Math.floor((v - V) / MARKER_SIZE * 7 + 3.5);
      if (i < 0 || j < 0 || i > 6 || j > 6) continue;
      const ring = Math.max(Math.abs(i - 3), Math.abs(j - 3));
      return ring === 2 ? 1 : 0;
    }
    return 1;
  };
}

/* ---- measures ---- */

const worstMarker = (found, shot) => Math.max(...found.corners.map((c, i) =>
  Math.hypot(c[0] * shot.photo.width - shot.truth[i][0], c[1] * shot.photo.height - shot.truth[i][1])
)) / shot.photo.width;

// straighten() applied to a picture whose red and green say where in the frame each photo pixel is.
function straightenError(found, shot) {
  const {width, height} = shot.photo, data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const [u, v] = map(shot.toFrame, x + .5, y + .5);
    data.set([u * 255, v * 255, 0, 255], (y * width + x) * 4);
  }
  const out = straighten({data, width, height}, found.corners, 200, 150);
  let worst = 0;
  for (let y = 15; y < 150; y += 20) for (let x = 20; x < 200; x += 20) {
    const k = (y * 200 + x) * 4;
    assert.equal(out.data[k + 3], 255);
    worst = Math.max(worst, Math.abs(out.data[k] / 255 - (x + .5) / 200), Math.abs(out.data[k + 1] / 255 - (y + .5) / 150));
  }
  return worst;
}

// A polygon painted once on a 400 x 300 grid, row by row.
function paint(points) {
  const pixels = [];
  for (let y = 0; y < 300; y++) {
    const v = (y + .5) / 300, cuts = [];
    points.forEach(([ax, ay], i) => {
      const [bx, by] = points[(i + 1) % points.length];
      if ((ay > v) !== (by > v)) cuts.push((bx - ax) * (v - ay) / (by - ay) + ax);
    });
    cuts.sort((p, q) => p - q);
    for (let i = 0; i + 1 < cuts.length; i += 2) {
      for (let x = Math.ceil(cuts[i] * 400 - .5); x < cuts[i + 1] * 400 - .5; x++) pixels.push(y * 400 + x);
    }
  }
  return new Set(pixels);
}
function iou(a, b) {
  let both = 0;
  for (const pixel of a) if (b.has(pixel)) both++;
  return both ? both / (a.size + b.size - both) : 0;
}

function score(found, things) {
  const truth = things.map(t => paint(t.points));
  const table = found.map(f => {
    const own = paint(f.points);
    return truth.map(other => iou(own, other));
  });
  const hits = things.map((_, j) => Math.max(0, ...table.map(row => row[j])));
  return {
    recall: hits.filter(v => v > .75).length / things.length,
    missed: things.filter((_, j) => hits[j] <= .75).map(t => t.kind),
    false: table.filter(row => Math.max(...row) < .5).length,
    mean: hits.reduce((a, b) => a + b, 0) / hits.length,
  };
}

const validPolygon = f => {
  assert.ok(f.points.length >= 3 && f.points.length <= 16);
  assert.ok(f.points.every(p => p.every(n => n >= 0 && n <= 1)));
  assert.equal(new Set(f.points.map(String)).size, f.points.length);
};

/* ---- cases ---- */

// Drawing a photo takes longer than reading it, so each case runs on a thread of its own.
function runCase({kind, seed, level, hidden}) {
  if (kind === 'blank') return {found: findMarkers(shoot(seed, level, {chart: () => 1}).photo)};
  if (kind === 'hidden') {
    const whole = markerChart(4 / 3), [U, V] = MARKERS[hidden];
    // Somebody's head in front of one marker: that light never reaches the wall.
    const chart = (u, v) => Math.hypot((u - U) * 4 / 3, v - V) < .13 ? .05 : whole(u, v);
    const shot = shoot(seed, level, {chart}), found = findMarkers(shot.photo);
    return {off: found ? worstMarker(found, shot) : null};
  }
  const aspect = seed % 3 === 0 ? 16 / 9 : 4 / 3;
  const shot = shoot(seed * 17 + level.length, level, {aspect});
  const found = findMarkers(shot.photo);
  if (!found) return {found: false};
  const surfaces = findSurfaces(straighten(shot.photo, found.corners, Math.round(600 * aspect), 600));
  return {found: true, confidence: found.confidence, off: worstMarker(found, shot), drift: straightenError(found, shot),
    surfaces, count: shot.things.length, ...score(surfaces, shot.things)};
}

/* ---- tests ---- */

let free = Math.max(2, os.availableParallelism() - 1);
const waiting = [];
async function inThread(job) {
  if (free) free--;
  else await new Promise(resolve => waiting.push(resolve));
  try {
    return await new Promise((resolve, reject) => {
      const worker = new Worker(__filename, {workerData: {facadeCase: job}, stdout: true, stderr: true});
      worker.once('message', resolve);
      worker.once('error', reject);
      worker.once('exit', code => reject(new Error(`case ended with ${code}`)));
    });
  } finally {
    const next = waiting.shift();
    if (next) next();
    else free++;
  }
}

function tests() {
  const SEEDS = [2, 3, 4];
  const started = [];
  const start = job => {
    const running = inThread(job);
    running.catch(() => {});                                // reported by the test that awaits it
    started.push(running);
    return running;
  };

  for (const level of Object.keys(LEVELS)) {
    const cases = SEEDS.map(seed => [seed, start({kind: 'level', seed, level})]);
    test(`Markers, straightening and surfaces in ${level} photos`, async t => {
      const failures = [];
      for (const [seed, running] of cases) {
        const r = await running;
        if (!r.found) { failures.push(`seed ${seed}: no markers`); continue; }
        r.surfaces.forEach(validPolygon);
        t.diagnostic(`seed ${seed}: markers ${(r.off * 100).toFixed(2)} % (conf ${r.confidence.toFixed(2)}), straighten `
          + `${(r.drift * 100).toFixed(2)} %, surfaces ${Math.round(r.recall * 100)} % of ${r.count}, `
          + `false ${r.false}, mean IoU ${r.mean.toFixed(2)}` + (r.missed.length ? `, missed ${r.missed}` : ''));
        if (r.off > .006) failures.push(`seed ${seed}: marker off ${(r.off * 100).toFixed(2)} %`);
        if (r.drift > .01) failures.push(`seed ${seed}: straighten off ${(r.drift * 100).toFixed(2)} %`);
        if (r.recall < .8 || r.false > 2) failures.push(`seed ${seed}: recall ${r.recall.toFixed(2)}, false ${r.false}`);
      }
      assert.deepEqual(failures, []);
    });
  }

  const blanks = [[3, 'easy'], [4, 'medium'], [5, 'hard']].map(([seed, level]) => start({kind: 'blank', seed, level}));
  test('ground-floor windows are not doors, and two doors stay doors', () => {
    const at = (x, foot, role = 'door') => ({role, points: box(x, foot - .3, x + .1, foot)});
    const roles = list => windowsNotDoors(list).map(s => s.role);
    assert.deepEqual(roles([at(.1, .80), at(.45, .95), at(.8, .80), at(.1, .4, 'window')]), ['window', 'door', 'window', 'window']);
    assert.deepEqual(roles([at(.1, .94), at(.45, .95)]), ['door', 'door']);
    assert.deepEqual(roles([at(.1, .4, 'window')]), ['window']);
    assert.deepEqual(roles([]), []);
  });

  test('A photo without the chart gives no markers', async () => {
    for (const running of blanks) assert.equal((await running).found, null);
  });

  const covered = [[11, 0], [12, 1], [13, 2], [14, 3]].map(([seed, hidden]) =>
    [hidden, start({kind: 'hidden', seed, level: 'medium', hidden})]);
  test('With one marker hidden the answer is nothing or the right one', async t => {
    for (const [hidden, running] of covered) {
      const {off} = await running;
      t.diagnostic(`corner ${hidden}: ${off === null ? 'null' : 'found, off ' + (off * 100).toFixed(2) + ' %'}`);
      if (off !== null) assert.ok(off <= .006);
    }
  });

  test('A 1280x960 photo is read in under 1.5 s', async t => {
    await Promise.all(started);                             // alone on the machine
    const shot = shoot(2, 'hard');
    const clock = run => {
      const from = performance.now(), result = run();
      return [result, performance.now() - from];
    };
    const [found, markers] = clock(() => findMarkers(shot.photo));
    const [flat, warp] = clock(() => straighten(shot.photo, found.corners, 800, 600));
    const [, surfaces] = clock(() => findSurfaces(flat));
    t.diagnostic(`findMarkers ${Math.round(markers)} ms, straighten ${Math.round(warp)} ms, `
      + `findSurfaces ${Math.round(surfaces)} ms (first run, not warmed up)`);
    assert.ok(markers + warp + surfaces < 1500);
  });

  test('The chart the projector really draws is read back', t => {
    const [width, height] = [800, 600];
    const run = spawnSync('python3', ['-c', 'import sys; from zone_calibration_gl import marker_pixels; '
      + `sys.stdout.buffer.write(marker_pixels(${width}, ${height}))`],
    {cwd: path.join(__dirname, '../..'), maxBuffer: 1 << 24});
    if (run.error || run.status !== 0) return t.skip('python3 with Pillow is not available');
    const data = new Uint8ClampedArray(run.stdout);
    assert.equal(data.length, width * height * 4);
    const found = findMarkers({data, width, height});
    assert.ok(found.confidence > .9);
    found.corners.forEach((c, i) => c.forEach((n, k) => assert.ok(Math.abs(n - MARKERS[i][k]) < .002, `marker ${i}: ${c}`)));
  });

  test('Roles follow shape and position', () => {
    const round = Array.from({length: 12}, (_, i) => [.5 + .05 * Math.cos(i * Math.PI / 6), .3 + .05 * Math.sin(i * Math.PI / 6)]);
    assert.equal(roleOf(round), 'round');
    assert.equal(roleOf(round.map(([x, y]) => [.5 + (x - .5) * 9 / 16, y]), 16 / 9), 'round');
    assert.equal(roleOf(box(.45, .65, .55, .98)), 'door');
    assert.equal(roleOf(box(.1, .1, .15, .5)), 'pillar');
    assert.equal(roleOf(box(.2, .5, .8, .55)), 'ledge');
    assert.equal(roleOf(box(.3, .1, .7, .25)), 'sign');
    assert.equal(roleOf(box(.2, .2, .32, .4)), 'window');
    assert.equal(roleOf(box(.1, .1, .6, .6)), 'other');
  });

  test('Straighten refuses corners that are not a quadrilateral', () => {
    const photo = {data: new Uint8ClampedArray(16 * 16 * 4).fill(255), width: 16, height: 16};
    assert.throws(() => straighten(photo, [[0, 0], [1, 1], [1, 0], [0, 1]], 8, 8), RangeError);
    assert.throws(() => straighten(photo, box(0, 0, 1, 1).slice(1), 8, 8), RangeError);
    // A frame larger than the photo leaves transparent pixels.
    const out = straighten(photo, box(.05, .05, .95, .95), 40, 40);
    assert.equal(out.data[3], 0);                                   // the top left corner is off the photo
    assert.equal(out.data[(20 * 40 + 20) * 4 + 3], 255);
  });
}

if (isMainThread) tests();
else parentPort.postMessage(runCase(workerData.facadeCase));
