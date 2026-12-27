// Facade setup: find the four projected markers in a phone photo, straighten it to the
// projector frame and trace the surfaces of the wall. Runs on the operator's device.
'use strict';
const FacadeDetect = (() => {
  const Photo = typeof PhotoMap !== 'undefined' ? PhotoMap : require('./photo_map.js');

  // Same geometry as the chart in zone_calibration_gl.py.
  const MARKERS = [[.1, .13], [.9, .13], [.9, .87], [.1, .87]];
  const MARKER_SIZE = .16;                        // of the frame height
  const ASPECTS = [4 / 3, 16 / 9, 1.6, 1.25, 1.5];

  /* ---- markers ---- */

  function luminance({data, width, height}) {
    const gray = new Float32Array(width * height);
    for (let i = 0, k = 0; i < gray.length; i++, k += 4) gray[i] = .299 * data[k] + .587 * data[k + 1] + .114 * data[k + 2];
    return gray;
  }

  // 3x3 box blur: single noisy pixels would break the runs.
  function blur(gray, width, height) {
    const out = Float32Array.from(gray), row = new Float32Array(gray.length);
    for (let y = 0; y < height; y++) for (let x = 1; x < width - 1; x++) {
      const i = y * width + x;
      row[i] = (gray[i - 1] + gray[i] + gray[i + 1]) / 3;
    }
    for (let y = 1; y < height - 1; y++) for (let x = 1; x < width - 1; x++) {
      const i = y * width + x;
      out[i] = (row[i - width] + row[i] + row[i + width]) / 3;
    }
    return out;
  }

  function integral(gray, width, height) {
    const sum = new Float64Array((width + 1) * (height + 1));
    for (let y = 0; y < height; y++) {
      let line = 0;
      for (let x = 0; x < width; x++) {
        line += gray[y * width + x];
        sum[(y + 1) * (width + 1) + x + 1] = sum[y * (width + 1) + x + 1] + line;
      }
    }
    return sum;
  }

  // Dark where a pixel is well below the mean of the window around it.
  function threshold(gray, sum, width, height, radius, ratio) {
    const dark = new Uint8Array(width * height), stride = width + 1;
    for (let y = 0; y < height; y++) {
      const y0 = Math.max(0, y - radius), y1 = Math.min(height, y + radius + 1);
      for (let x = 0; x < width; x++) {
        const x0 = Math.max(0, x - radius), x1 = Math.min(width, x + radius + 1);
        const mean = (sum[y1 * stride + x1] - sum[y0 * stride + x1] - sum[y1 * stride + x0] + sum[y0 * stride + x0])
          / ((x1 - x0) * (y1 - y0));
        const v = gray[y * width + x];
        dark[y * width + x] = v < mean * ratio && mean - v > 7 ? 1 : 0;
      }
    }
    return dark;
  }

  // Five runs dark, light, dark, light, dark as 1:1:3:1:1; returns the module or 0.
  function finderModule(r) {
    const total = r[0] + r[1] + r[2] + r[3] + r[4], m = total / 7;
    if (m < 1.3) return 0;
    for (let i = 0; i < 5; i++) {
      const want = i === 2 ? 3 : 1;
      if (Math.abs(r[i] - want * m) > (i === 2 ? 1.3 : .7) * m) return 0;
    }
    return m;
  }

  // Walk both ways from a dark pixel of the centre square along one axis.
  function crossCheck(dark, width, height, x, y, dx, dy, limit) {
    const at = i => {
      const cx = x + dx * i, cy = y + dy * i;
      return cx >= 0 && cy >= 0 && cx < width && cy < height ? dark[cy * width + cx] : -1;
    };
    if (at(0) !== 1) return null;
    const runs = [0, 0, 0, 0, 0];
    let low = 0, high = 0;
    for (const dir of [-1, 1]) {
      let i = dir < 0 ? 0 : 1;
      for (let part = 2; part >= 0 && part <= 4; part += dir) {
        const colour = part % 2 ? 0 : 1;
        while (at(dir * i) === colour && runs[part] <= limit) { runs[part]++; i++; }
        if (!runs[part] && part !== 2) return null;
        if (runs[part] > limit) return null;
        if (part === 2) { if (dir < 0) low = i - 1; else high = i - 1; }
      }
    }
    const m = finderModule(runs);
    return m ? {module: m, centre: (high - low) / 2} : null;
  }

  // Candidate centres in one binary picture: row runs, then column and row again through the hit.
  function scan(dark, width, height, found) {
    for (let y = 1; y < height; y += 2) {
      const starts = [0];
      for (let x = 1; x < width; x++) if (dark[y * width + x] !== dark[y * width + x - 1]) starts.push(x);
      starts.push(width);
      for (let k = 0; k + 5 < starts.length; k++) {
        if (!dark[y * width + starts[k]]) continue;
        const runs = [0, 1, 2, 3, 4].map(i => starts[k + i + 1] - starts[k + i]);
        const m = finderModule(runs);
        if (!m) continue;
        let x = Math.floor((starts[k + 2] + starts[k + 3]) / 2);
        const column = crossCheck(dark, width, height, x, y, 0, 1, m * 6);
        if (!column || column.module > m * 2.2 || column.module < m / 2.2) continue;
        const cy = Math.round(y + column.centre);
        const row = crossCheck(dark, width, height, x, cy, 1, 0, m * 6);
        if (!row) continue;
        add(found, x + row.centre, cy, row.module, column.module);
      }
    }
  }

  function add(found, x, y, mx, my) {
    for (const c of found) {
      if (Math.abs(c.x - x) < c.mx * 2 && Math.abs(c.y - y) < c.my * 2) {
        const n = c.count++;
        c.x = (c.x * n + x) / (n + 1);
        c.y = (c.y * n + y) / (n + 1);
        c.mx = (c.mx * n + mx) / (n + 1);
        c.my = (c.my * n + my) / (n + 1);
        return;
      }
    }
    found.push({x, y, mx, my, count: 1});
  }

  // The connected centre square: {x, y, area} in pixel indices, or null when it leaks out.
  function blob(width, height, x, y, rx, ry, inside) {
    const x0 = Math.round(x), y0 = Math.round(y);
    if (x0 < 0 || y0 < 0 || x0 >= width || y0 >= height || !inside(y0 * width + x0)) return null;
    const seen = new Set([y0 * width + x0]), queue = [y0 * width + x0];
    let sx = 0, sy = 0;
    for (let head = 0; head < queue.length; head++) {
      const i = queue[head], cx = i % width, cy = (i - cx) / width;
      if (Math.abs(cx - x0) > rx || Math.abs(cy - y0) > ry) return null;
      sx += cx; sy += cy;
      for (const [nx, ny] of [[cx + 1, cy], [cx - 1, cy], [cx, cy + 1], [cx, cy - 1]]) {
        const n = ny * width + nx;
        if (nx < 0 || ny < 0 || nx >= width || ny >= height || seen.has(n) || !inside(n)) continue;
        seen.add(n);
        queue.push(n);
      }
    }
    return {x: sx / queue.length, y: sy / queue.length, area: queue.length};
  }

  // Homography taking the four `from` points to the four `to` points, as 8 coefficients.
  function homography(from, to) {
    const rows = [];
    from.forEach(([u, v], i) => {
      const [x, y] = to[i];
      rows.push([u, v, 1, 0, 0, 0, -u * x, -v * x, x], [0, 0, 0, u, v, 1, -u * y, -v * y, y]);
    });
    for (let c = 0; c < 8; c++) {
      let p = c;
      for (let r = c + 1; r < 8; r++) if (Math.abs(rows[r][c]) > Math.abs(rows[p][c])) p = r;
      if (Math.abs(rows[p][c]) < 1e-12) return null;
      [rows[c], rows[p]] = [rows[p], rows[c]];
      for (let r = 0; r < 8; r++) {
        if (r === c) continue;
        const f = rows[r][c] / rows[c][c];
        for (let k = c; k < 9; k++) rows[r][k] -= f * rows[c][k];
      }
    }
    return rows.map((row, i) => row[8] / row[i]);
  }
  const apply = (h, u, v) => {
    const d = h[6] * u + h[7] * v + 1;
    return [(h[0] * u + h[1] * v + h[2]) / d, (h[3] * u + h[4] * v + h[5]) / d, d];
  };

  // Correlation of the photo with one finder pattern and its quiet ring, seen through `h`.
  function readMarker(gray, width, height, h, [U, V], aspect) {
    const du = MARKER_SIZE / 7 / aspect, dv = MARKER_SIZE / 7;
    let n = 0, sv = 0, sw = 0, svv = 0, sww = 0, svw = 0, dark = 0, light = 0, darks = 0;
    for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) {
      const [x, y] = apply(h, U + i * du, V + j * dv);
      const px = Math.floor(x), py = Math.floor(y);
      if (!(px >= 0 && py >= 0 && px < width && py < height)) return null;
      const ring = Math.max(Math.abs(i), Math.abs(j)), want = ring === 3 || ring <= 1 ? -1 : 1;
      const value = gray[py * width + px];
      n++; sv += value; sw += want; svv += value * value; sww += 1; svw += value * want;
      if (want < 0) { dark += value; darks++; } else light += value;
    }
    const cov = svw - sv * sw / n, spread = Math.sqrt(Math.max(0, svv - sv * sv / n) * (sww - sw * sw / n));
    return {score: spread ? cov / spread : 0, level: (dark / darks + light / (n - darks)) / 2};
  }

  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  // Order TL TR BR BL and reject what cannot be the chart seen by a hand-held phone.
  function arrange(four) {
    const cx = four.reduce((s, c) => s + c.x, 0) / 4, cy = four.reduce((s, c) => s + c.y, 0) / 4;
    const ring = four.slice().sort((a, b) => Math.atan2(a.y - cy, a.x - cx) - Math.atan2(b.y - cy, b.x - cx));
    let first = 0;
    ring.forEach((c, i) => { if (c.x + c.y < ring[first].x + ring[first].y) first = i; });
    const q = [0, 1, 2, 3].map(i => ring[(first + i) % 4]);
    for (let i = 0; i < 4; i++) {
      const a = q[i], b = q[(i + 1) % 4], c = q[(i + 2) % 4];
      if ((b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x) <= 0) return null;
    }
    const size = q.map(c => Math.sqrt(c.mx * c.my));
    if (Math.max(...size) > 2.2 * Math.min(...size)) return null;
    const [tl, tr, br, bl] = q;
    for (const [a, b] of [[tl, tr], [bl, br]]) {
      const modules = distance(a, b) * 2 / (a.mx + b.mx);
      if (modules < 24 || modules > 100 || Math.abs(b.y - a.y) > .8 * Math.abs(b.x - a.x)) return null;
    }
    for (const [a, b] of [[tl, bl], [tr, br]]) {
      const modules = distance(a, b) * 2 / (a.my + b.my);
      if (modules < 17 || modules > 65 || Math.abs(b.x - a.x) > .8 * Math.abs(b.y - a.y)) return null;
    }
    return q;
  }

  function bestQuad(candidates, gray, width, height) {
    const list = candidates.slice().sort((a, b) => b.count - a.count).slice(0, 36), quads = [];
    for (let a = 0; a < list.length; a++) for (let b = a + 1; b < list.length; b++)
      for (let c = b + 1; c < list.length; c++) for (let d = c + 1; d < list.length; d++) {
        const q = arrange([list[a], list[b], list[c], list[d]]);
        if (q) quads.push({q, weight: q.reduce((s, m) => s + Math.min(m.count, 8), 0)});
      }
    quads.sort((a, b) => b.weight - a.weight);
    let best = null;
    for (const {q} of quads.slice(0, 600)) {
      const to = q.map(c => [c.x + .5, c.y + .5]), h = homography(MARKERS, to);
      if (!h) continue;
      for (const aspect of ASPECTS) {
        const read = [];
        for (const marker of MARKERS) {
          const one = readMarker(gray, width, height, h, marker, aspect);
          if (!one || one.score < .55) break;
          read.push(one);
        }
        if (read.length < 4) continue;
        const score = read.reduce((s, r) => s + r.score, 0) / 4;
        if (!best || score > best.score) best = {q, score, read};
      }
    }
    return best;
  }

  function findMarkers(imageData) {
    const {width, height} = imageData;
    const raw = luminance(imageData), gray = blur(raw, width, height), sum = integral(gray, width, height);
    const side = Math.max(width, height), candidates = [];
    let best = null;
    // Further passes only when the first one does not give a clean reading.
    for (const [part, ratio] of [[20, .85], [48, .9], [10, .7], [20, .95]]) {
      const dark = threshold(gray, sum, width, height, Math.max(8, Math.round(side / part)), ratio);
      const found = [];
      scan(dark, width, height, found);
      for (const c of found) {
        if (c.count < 2) continue;
        const centre = blob(width, height, c.x, c.y, c.mx * 3, c.my * 3, i => dark[i] === 1);
        const share = centre ? centre.area / (9 * c.mx * c.my) : 0;
        if (share < .45 || share > 1.7) continue;
        const same = candidates.find(o => Math.abs(o.x - centre.x) < c.mx * 2 && Math.abs(o.y - centre.y) < c.my * 2);
        if (same) same.count = Math.max(same.count, c.count);
        else candidates.push({x: centre.x, y: centre.y, mx: c.mx, my: c.my, count: c.count});
      }
      if (candidates.length >= 4) best = bestQuad(candidates, gray, width, height);
      if (best && best.score > .8) break;
    }
    if (!best || best.score < .62) return null;
    // The centre again, halfway between the black and the white of that very marker.
    const corners = best.q.map((c, i) => {
      const level = best.read[i].level;
      const fine = blob(width, height, c.x, c.y, c.mx * 3, c.my * 3, k => raw[k] < level) || c;
      const point = Math.hypot(fine.x - c.x, fine.y - c.y) < c.mx ? fine : c;
      return [(point.x + .5) / width, (point.y + .5) / height];
    });
    return {corners, confidence: Math.min(1, Math.max(0, best.score))};
  }

  /* ---- straightening ---- */

  // The whole projector frame as w x h pixels; transparent where the photo does not reach.
  function straighten({data, width, height}, markerCentres, w, h) {
    const turn = (a, b, c) => (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
    if (!Array.isArray(markerCentres) || markerCentres.length !== 4
        || !markerCentres.every(p => p.length === 2 && p.every(Number.isFinite))
        || !markerCentres.every((p, i) => turn(p, markerCentres[(i + 1) % 4], markerCentres[(i + 2) % 4]) > 1e-9)) {
      throw new RangeError('Invalid corners');
    }
    const H = homography(MARKERS, markerCentres.map(([x, y]) => [x * width, y * height]));
    if (!H) throw new RangeError('Degenerate quadrilateral');
    const out = new Uint8ClampedArray(w * h * 4);
    for (let y = 0; y < h; y++) {
      const v = (y + .5) / h;
      for (let x = 0; x < w; x++) {
        const u = (x + .5) / w, d = H[6] * u + H[7] * v + 1;
        const sx = (H[0] * u + H[1] * v + H[2]) / d, sy = (H[3] * u + H[4] * v + H[5]) / d;
        if (!(d > 0 && sx >= 0 && sy >= 0 && sx <= width && sy <= height)) continue;
        const px = Math.max(0, Math.min(width - 1, sx - .5)), py = Math.max(0, Math.min(height - 1, sy - .5));
        const x0 = Math.floor(px), y0 = Math.floor(py), fx = px - x0, fy = py - y0;
        const x1 = Math.min(width - 1, x0 + 1), y1 = Math.min(height - 1, y0 + 1);
        const a = (y0 * width + x0) * 4, b = (y0 * width + x1) * 4, c = (y1 * width + x0) * 4, e = (y1 * width + x1) * 4;
        const at = (y * w + x) * 4;
        for (let k = 0; k < 3; k++) {
          out[at + k] = (data[a + k] * (1 - fx) + data[b + k] * fx) * (1 - fy) + (data[c + k] * (1 - fx) + data[e + k] * fx) * fy;
        }
        out[at + 3] = 255;
      }
    }
    return typeof ImageData !== 'undefined' ? new ImageData(out, w, h) : {data: out, width: w, height: h};
  }

  /* ---- roles ---- */

  const areaOf = points => Math.abs(points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0)) / 2;

  /* The rules of facade_kits.role_of, on 0..1 coordinates. `aspect` (frame width / height,
     optional) measures the shape in true pixels: a circle is otherwise narrow on a wide frame. */
  function roleOf(points, aspect = 1) {
    const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
    const wide = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys), a = areaOf(points);
    const w = wide * aspect, fill = a / (wide * h);
    if (points.length >= 8 && fill >= .7 && fill <= .86 && w / h >= .75 && w / h <= 1.33) return 'round';
    if (h >= 4 * w) return 'pillar';
    if (w >= 5 * h) return 'ledge';
    if (Math.max(...ys) > .72 && h >= w) return 'door';
    if (w >= 1.8 * h) return 'sign';
    return a >= .001 && a <= .12 ? 'window' : 'other';
  }

  /* A door stands on the ground and a window has a sill: seen together, what ends clearly higher
     than the lowest door is a window of the ground floor. */
  function windowsNotDoors(surfaces) {
    const foot = s => Math.max(...s.points.map(p => p[1]));
    const ground = Math.max(...surfaces.filter(s => s.role === 'door').map(foot));
    return surfaces.map(s => (s.role === 'door' && foot(s) < ground - .035 ? {...s, role: 'window'} : s));
  }

  /* ---- surfaces ---- */

  // Average blocks: fewer pixels to search and less noise. `known` marks what can be judged.
  function shrink({data, width, height}) {
    const step = Math.max(1, Math.round(Math.max(width, height) / 400));
    const w = Math.floor(width / step), h = Math.floor(height / step);
    const rgb = [0, 1, 2].map(() => new Float32Array(w * h)), known = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let r = 0, g = 0, b = 0, n = 0;
      for (let j = 0; j < step; j++) for (let i = 0; i < step; i++) {
        const k = ((y * step + j) * width + x * step + i) * 4;
        if (data[k + 3] < 255) continue;
        r += data[k]; g += data[k + 1]; b += data[k + 2]; n++;
      }
      const at = y * w + x;
      if (n !== step * step) continue;
      rgb[0][at] = r / n; rgb[1][at] = g / n; rgb[2][at] = b / n;
      known[at] = 1;
    }
    return {rgb, known, w, h};
  }

  function median(values) {
    const sorted = Float32Array.from(values).sort();
    return sorted.length ? sorted[sorted.length >> 1] : 0;
  }

  // 3x3 median (a sorting network): takes out mortar lines and sensor noise, keeps edges.
  function median3(channel, w, h) {
    const out = Float32Array.from(channel), v = new Float32Array(9);
    const pairs = [1, 2, 4, 5, 7, 8, 0, 1, 3, 4, 6, 7, 1, 2, 4, 5, 7, 8, 0, 3, 5, 8, 4, 7, 3, 6, 1, 4, 2, 5, 4, 7, 4, 2,
      6, 4, 4, 2];
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
      for (let j = 0, n = 0; j < 3; j++) for (let i = 0; i < 3; i++) v[n++] = channel[(y + j - 1) * w + x + i - 1];
      for (let k = 0; k < pairs.length; k += 2) {
        const a = v[pairs[k]], b = v[pairs[k + 1]];
        if (a > b) { v[pairs[k]] = b; v[pairs[k + 1]] = a; }
      }
      out[y * w + x] = v[4];
    }
    return out;
  }

  function solve(matrix, vector) {
    const n = vector.length;
    for (let c = 0; c < n; c++) {
      for (let r = c + 1; r < n; r++) {
        const f = matrix[r][c] / matrix[c][c];
        for (let k = c; k < n; k++) matrix[r][k] -= f * matrix[c][k];
        vector[r] -= f * vector[c];
      }
    }
    const x = new Array(n).fill(0);
    for (let r = n - 1; r >= 0; r--) {
      let sum = vector[r];
      for (let k = r + 1; k < n; k++) sum -= matrix[r][k] * x[k];
      x[r] = sum / matrix[r][r];
    }
    return x;
  }

  /* How the wall would look with nothing on it: a smooth surface per channel (the projector's
     hot spot, the street light), fitted again and again to the pixels that agree with it.
     Returns how far every pixel is from that wall, in brightness or in hue, counted in
     tolerances (above 1 is not wall), and the brightness against the wall (`light`). */
  function wallModel(rgb, usable, w, h) {
    const powers = size => Array.from({length: size}, (_, i) => {
      const t = i / (size - 1) * 2 - 1;
      return [1, t, t * t, t ** 3, t ** 4];
    });
    const px = powers(w), py = powers(h);
    const luma = i => rgb[0][i] + rgb[1][i] + rgb[2][i];
    const samples = [];
    for (let y = 0; y < h; y += 4) for (let x = 0; x < w; x += 4) if (usable[y * w + x]) samples.push(y * w + x);
    const start = median(samples.map(luma));
    let inliers = samples.filter(i => luma(i) > start * .8 && luma(i) < start * 1.3);
    // The fitted wall at every pixel of one row: a polynomial in y folded into one in x.
    let used = [], coefficients = [];
    const row = y => coefficients.map(list => {
      const folded = [0, 0, 0, 0, 0];
      used.forEach(([i, j], k) => { folded[i] += list[k] * py[y][j]; });
      return folded;
    });
    const value = (folded, x) => {
      const p = px[x];
      return Math.max(8, folded[0] + folded[1] * p[1] + folded[2] * p[2] + folded[3] * p[3] + folded[4] * p[4]);
    };
    const rows = () => {
      const cache = new Array(h);
      return y => cache[y] || (cache[y] = row(y));
    };
    let wallAt = null;
    for (let round = 0; round < 7; round++) {
      const degree = round < 3 ? 2 : 4;
      used = [];
      for (let i = 0; i <= degree; i++) for (let j = 0; i + j <= degree; j++) used.push([i, j]);
      const n = used.length;
      const matrix = Array.from({length: n}, () => new Array(n).fill(0)), vectors = [0, 1, 2].map(() => new Array(n).fill(0));
      const term = new Float64Array(n);
      for (const at of inliers) {
        const x = at % w, y = (at - x) / w;
        for (let a = 0; a < n; a++) term[a] = px[x][used[a][0]] * py[y][used[a][1]];
        for (let a = 0; a < n; a++) {
          for (let b = a; b < n; b++) matrix[a][b] += term[a] * term[b];
          for (let c = 0; c < 3; c++) vectors[c][a] += term[a] * rgb[c][at];
        }
      }
      for (let a = 0; a < n; a++) {
        matrix[a][a] += 1e-3 * inliers.length / 100;
        for (let b = 0; b < a; b++) matrix[a][b] = matrix[b][a];
      }
      coefficients = vectors.map(v => solve(matrix.map(r => r.slice()), v.slice()));
      wallAt = rows();
      const off = samples.map(at => {
        const x = at % w, folded = wallAt((at - x) / w);
        let worst = 0;
        for (let c = 0; c < 3; c++) worst = Math.max(worst, Math.abs(rgb[c][at] / value(folded[c], x) - 1));
        return worst;
      });
      const noise = 1.48 * median(off.filter(v => v < .5));
      const limit = Math.min(.3, Math.max(.09, 2 * noise));
      const next = samples.filter((_, k) => off[k] < limit);
      if (next.length < samples.length * .15) break;
      inliers = next;
    }
    // Brightness varies from brick to brick; hue much less, so each has its own tolerance.
    const out = [0, 0, 0];
    const measure = at => {
      const x = at % w, folded = wallAt((at - x) / w);
      const r = value(folded[0], x), g = value(folded[1], x), b = value(folded[2], x);
      const sum = rgb[0][at] + rgb[1][at] + rgb[2][at] + 30, total = r + g + b + 30;
      out[0] = Math.max(Math.abs(rgb[0][at] / r - 1), Math.abs(rgb[1][at] / g - 1), Math.abs(rgb[2][at] / b - 1));
      out[1] = Math.max(Math.abs((rgb[0][at] + 10) / sum - (r + 10) / total), Math.abs((rgb[2][at] + 10) / sum - (b + 10) / total));
      out[2] = sum / total - 1;
      return out;
    };
    const wallness = inliers.map(at => measure(at).slice(0, 2));
    const bright = Math.min(.3, Math.max(.11, 3.2 * median(wallness.map(m => m[0]))));
    const hue = Math.min(.07, Math.max(.028, 3.5 * median(wallness.map(m => m[1]))));
    const diff = new Float32Array(w * h), light = new Float32Array(w * h);
    for (let at = 0; at < w * h; at++) {
      measure(at);
      diff[at] = usable[at] ? Math.max(out[0] / bright, out[1] / hue) : 0;
      light[at] = out[2];
    }
    return {diff, light};
  }

  // Grow (value 1) or shrink (value 0) a mask by `r` pixels in a square; separable.
  function morph(mask, w, h, r, value) {
    let source = mask;
    for (const [stride, length, lines, gap] of [[1, w, h, w], [w, h, w, 1]]) {
      const out = Uint8Array.from(source);
      for (let line = 0; line < lines; line++) {
        const base = line * gap;
        let last = -1e9;
        for (let i = 0; i < length; i++) {
          if (source[base + i * stride] === value) last = i;
          if (i - last <= r) out[base + i * stride] = value;
        }
        last = 1e9;
        for (let i = length - 1; i >= 0; i--) {
          if (source[base + i * stride] === value) last = i;
          if (last - i <= r) out[base + i * stride] = value;
        }
      }
      source = out;
    }
    return source;
  }

  function hull(points) {
    const sorted = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const half = list => {
      const out = [];
      for (const p of list) {
        while (out.length > 1) {
          const [a, b] = out.slice(-2);
          if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break;
          out.pop();
        }
        out.push(p);
      }
      out.pop();
      return out;
    };
    return [...half(sorted), ...half(sorted.reverse())];
  }

  // Connected patches of the mask, holes filled: {x0, y0, w, h, mask, area, hull} in pixels.
  function components(mask, w, h, smallest) {
    const label = new Uint8Array(w * h), found = [];
    for (let start = 0; start < w * h; start++) {
      if (!mask[start] || label[start]) continue;
      const queue = [start];
      label[start] = 1;
      let x0 = w, x1 = 0, y0 = h, y1 = 0;
      for (let head = 0; head < queue.length; head++) {
        const i = queue[head], x = i % w, y = (i - x) / w;
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        for (const n of [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) {
          if (n >= 0 && n < w * h && mask[n] && !label[n]) { label[n] = 1; queue.push(n); }
        }
      }
      if (queue.length < smallest) continue;
      // Fill what the outside of the box (one pixel around) cannot reach.
      const bw = x1 - x0 + 3, bh = y1 - y0 + 3, box = new Uint8Array(bw * bh);
      for (const i of queue) box[(Math.floor(i / w) - y0 + 1) * bw + (i % w) - x0 + 1] = 1;
      const out = [0];
      box[0] = 2;
      for (let head = 0; head < out.length; head++) {
        const i = out[head], x = i % bw;
        for (const n of [x > 0 ? i - 1 : -1, x < bw - 1 ? i + 1 : -1, i - bw, i + bw]) {
          if (n >= 0 && n < box.length && !box[n]) { box[n] = 2; out.push(n); }
        }
      }
      let area = 0;
      const ends = [];
      for (let y = 0; y < bh; y++) {
        let first = -1, last = -1;
        for (let x = 0; x < bw; x++) {
          const i = y * bw + x;
          box[i] = box[i] === 2 ? 0 : 1;
          if (box[i]) { area++; last = x; if (first < 0) first = x; }
        }
        if (first >= 0) {
          const px = x0 - 1, py = y0 - 1 + y;
          ends.push([px + first, py], [px + first, py + 1], [px + last + 1, py], [px + last + 1, py + 1]);
        }
      }
      found.push({x0: x0 - 1, y0: y0 - 1, w: bw, h: bh, mask: box, area, hull: hull(ends)});
    }
    return found;
  }

  // Smallest rectangle around a hull, at any angle: {angle, lo, hi} in the turned axes.
  function minRect(points) {
    let best = null;
    for (let i = 0; i < points.length; i++) {
      const [ax, ay] = points[i], [bx, by] = points[(i + 1) % points.length];
      let angle = Math.atan2(by - ay, bx - ax) % (Math.PI / 2);
      if (angle > Math.PI / 4) angle -= Math.PI / 2;
      if (angle < -Math.PI / 4) angle += Math.PI / 2;
      const c = Math.cos(angle), s = Math.sin(angle);
      const u = points.map(([x, y]) => x * c + y * s), v = points.map(([x, y]) => y * c - x * s);
      const lo = [Math.min(...u), Math.min(...v)], hi = [Math.max(...u), Math.max(...v)];
      const area = (hi[0] - lo[0]) * (hi[1] - lo[1]);
      if (!best || area < best.area) best = {angle, lo, hi, area};
    }
    return best;
  }

  /* Four corners for a near-rectangle: a line fitted to each side of the outline, then the
     crossings. Null when a corner of the result is empty (an arch, a circle, an L). */
  function asQuad(part, hidden, width) {
    const {mask, x0, y0, w, h} = part;
    const rect = minRect(part.hull), c = Math.cos(rect.angle), s = Math.sin(rect.angle);
    const at = (x, y) => x >= 0 && y >= 0 && x < w && y < h && mask[y * w + x];
    const edge = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      if (!at(x, y)) continue;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        if (!at(x + dx, y + dy)) edge.push([x0 + x + .5 + dx / 2, y0 + y + .5 + dy / 2, dx, dy]);
      }
    }
    const size = [rect.hi[0] - rect.lo[0], rect.hi[1] - rect.lo[1]], reach = Math.min(...size);
    // Sides: top, right, bottom, left as [axis, direction] in the turned frame.
    const lines = [[1, -1], [0, 1], [1, 1], [0, -1]].map(([axis, sign]) => {
      const wall = sign < 0 ? rect.lo[axis] : rect.hi[axis], other = 1 - axis, margin = .18 * size[other];
      const near = [];
      for (const [x, y, dx, dy] of edge) {
        const turned = [x * c + y * s, y * c - x * s], normal = [dx * c + dy * s, dy * c - dx * s];
        if (normal[axis] * sign > .7 && Math.abs(turned[axis] - wall) < .22 * size[axis]
            && turned[other] > rect.lo[other] + margin && turned[other] < rect.hi[other] - margin) {
          near.push([turned[other], turned[axis]]);
        }
      }
      if (near.length < 3) return {axis, a: 0, b: wall};
      // Median position and a least-squares tilt, ignoring what strays (sills, handles).
      const middle = median(near.map(p => p[1])), keep = near.filter(p => Math.abs(p[1] - middle) < Math.max(3, .1 * size[axis]));
      const n = keep.length, mt = keep.reduce((sum, p) => sum + p[0], 0) / n, mv = keep.reduce((sum, p) => sum + p[1], 0) / n;
      let tt = 0, tv = 0;
      for (const [t, v] of keep) { tt += (t - mt) ** 2; tv += (t - mt) * (v - mv); }
      const a = tt ? Math.max(-.2, Math.min(.2, tv / tt)) : 0;
      return {axis, a, b: mv - a * mt};
    });
    const corners = [[3, 0], [0, 1], [1, 2], [2, 3]].map(([i, j]) => {
      const [across, along] = lines[i].axis === 0 ? [lines[i], lines[j]] : [lines[j], lines[i]];
      // across: u = a v + b; along: v = a u + b.
      const u = (across.a * along.b + across.b) / (1 - across.a * along.a), v = along.a * u + along.b;
      return [u * c - v * s, u * s + v * c];
    });
    const centre = [0, 1].map(k => corners.reduce((sum, p) => sum + p[k], 0) / 4);
    for (const [x, y] of corners) {
      const length = Math.hypot(centre[0] - x, centre[1] - y) || 1, gap = Math.max(3.2, .12 * reach);
      let empty = true;
      for (let d = 0; d <= gap && empty; d++) {
        const tx = Math.floor(x + (centre[0] - x) * d / length), ty = Math.floor(y + (centre[1] - y) * d / length);
        if (at(tx - x0, ty - y0) || (tx >= 0 && ty >= 0 && tx < width && hidden[ty * width + tx])) empty = false;
      }
      if (empty) return null;
    }
    return corners;
  }

  /* A round opening: 16 points on the ellipse of its box, widened over any surround of one tone.
     Null when the patch does not fill that ellipse. */
  function asRound(part, light, known, w, h) {
    const bw = part.w - 2, bh = part.h - 2, cx = part.x0 + 1 + bw / 2, cy = part.y0 + 1 + bh / 2;
    const fill = part.area / (Math.PI / 4 * bw * bh);
    if (fill < .93 || fill > 1.06 || bw < .72 * bh || bw > 1.4 * bh) return null;
    const ring = (rx, ry) => Array.from({length: 16}, (_, i) =>
      [cx + rx * Math.cos(i * Math.PI / 8), cy + ry * Math.sin(i * Math.PI / 8)]);
    const reach = Math.max(3, Math.round(.16 * Math.min(bw, bh)));
    let grown = 0;
    for (const tone of [1, -1]) {
      let last = 0;
      for (let d = 1; d <= reach + 1; d++) {
        let hits = 0, n = 0;
        for (let i = 0; i < 64; i++) {
          const a = i * Math.PI / 32;
          const x = Math.floor(cx + (bw / 2 + d + .5) * Math.cos(a)), y = Math.floor(cy + (bh / 2 + d + .5) * Math.sin(a));
          if (x < 0 || y < 0 || x >= w || y >= h || !known[y * w + x]) continue;
          n++;
          if (tone > 0 ? light[y * w + x] > .075 : light[y * w + x] < -.1) hits++;
        }
        if (n > 32 && hits > .7 * n) last = d + 1;
        else if (d > last + 1) break;
      }
      if (last <= reach + 1 && last > grown) grown = last;
    }
    return ring(bw / 2 + grown, bh / 2 + grown);
  }

  /* A painted or stone surround differs too little from the wall to be a patch of its own.
     It shows as a line of one tone running along three or four sides of the rectangle. */
  function surround(quad, light, known, w, h) {
    const sides = quad.map((a, i) => {
      const b = quad[(i + 1) % 4], length = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return {a, b, length, nx: (b[1] - a[1]) / length, ny: (a[0] - b[0]) / length};
    });
    const reach = Math.max(3, Math.round(.16 * Math.min(...sides.map(s => s.length))));
    const toneAt = ({a, b, length, nx, ny}, d) => {
      let up = 0, down = 0, n = 0;
      for (let t = .1; t <= .9; t += 1 / length) {
        const x = Math.floor(a[0] + (b[0] - a[0]) * t + nx * d), y = Math.floor(a[1] + (b[1] - a[1]) * t + ny * d);
        if (x < 0 || y < 0 || x >= w || y >= h || !known[y * w + x]) continue;
        n++;
        if (light[y * w + x] > .075) up++;
        if (light[y * w + x] < -.1) down++;
      }
      return n < 4 ? 0 : up > .84 * n ? 1 : down > .84 * n ? -1 : 0;
    };
    const grown = [1, -1].map(tone => sides.map(side => {
      let last = 0;
      for (let d = 1; d <= reach + 1; d++) {
        if (toneAt(side, d + .5) === tone) last = d + 1;
        else if (d > last + 1) break;
      }
      return last > reach + 1 ? 0 : last;                  // a line that goes on is not a surround
    })).map(list => ({list, sides: list.filter(d => d > 1).length}));
    const best = grown[0].sides >= grown[1].sides ? grown[0] : grown[1];
    if (best.sides < 3) return quad;
    const width = median(best.list.filter(d => d > 1));
    const centre = [0, 1].map(k => quad.reduce((sum, p) => sum + p[k], 0) / 4);
    return quad.map((p, i) => {
      const moved = [p[0], p[1]];
      for (const side of [sides[i], sides[(i + 3) % 4]]) { moved[0] += side.nx * width; moved[1] += side.ny * width; }
      return Math.hypot(moved[0] - centre[0], moved[1] - centre[1]) > Math.hypot(p[0] - centre[0], p[1] - centre[1]) ? moved : p;
    });
  }

  // Outline of a patch that is not a rectangle, up to 16 points.
  function outline(part) {
    const {mask, x0, y0, w, h} = part, data = new Uint8ClampedArray(w * h * 4);
    for (let i = 0; i < w * h; i++) data.set([mask[i] * 255, 0, 0, 255], i * 4);
    let seed = 0;
    while (!mask[seed]) seed++;
    const points = Photo.traceRegion({data, width: w, height: h}, seed % w, Math.floor(seed / w), 10, 16);
    return points && points.map(([x, y]) => [x0 + x * w, y0 + y * h]);
  }

  // No two edges cross or touch: what the zones accept.
  function simple(points) {
    const n = points.length;
    const side = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
    const boxes = (a, b, c, d) => [0, 1].every(k => Math.max(Math.min(a[k], b[k]), Math.min(c[k], d[k]))
      <= Math.min(Math.max(a[k], b[k]), Math.max(c[k], d[k])));
    if (n < 3 || new Set(points.map(String)).size !== n || areaOf(points) < 1e-5) return false;
    for (let i = 0; i < n; i++) for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      const a = points[i], b = points[i + 1], c = points[j], d = points[(j + 1) % n];
      if (boxes(a, b, c, d) && side(a, b, c) * side(a, b, d) <= 0 && side(c, d, a) * side(c, d, b) <= 0) return false;
    }
    return true;
  }

  /* Surfaces of a straightened photo (see straighten): what differs from the bare wall.
     Several tolerances are tried; a patch that keeps its shape across them counts for more. */
  function findSurfaces(straightImage) {
    const {rgb, known, w, h} = shrink(straightImage);
    const usable = Uint8Array.from(known), hidden = new Uint8Array(w * h);
    const half = MARKER_SIZE / 2 + .01, edge = Math.max(2, Math.round(.008 * w));
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const u = (x + .5) / w, v = (y + .5) / h, at = y * w + x;
      if (MARKERS.some(([U, V]) => Math.abs(u - U) < half * h / w && Math.abs(v - V) < half)) hidden[at] = 1;
      if (hidden[at] || x < edge || y < edge || x >= w - edge || y >= h - edge) usable[at] = 0;
    }
    let count = 0;
    for (const v of usable) count += v;
    if (count < .05 * w * h) return [];
    const clean = rgb.map(channel => median3(channel, w, h));
    const {diff, light} = wallModel(clean, usable, w, h);
    const seen = known.map((v, i) => v && !hidden[i] ? 1 : 0);
    const grow = Math.max(2, Math.round(w / 180));
    const found = [];
    // The last pass closes wider gaps: panes of a lit window split by bright glazing bars.
    for (const [limit, close] of [[1, grow], [1.4, grow], [2, grow], [2.8, grow], [1.4, 3 * grow]]) {
      let mask = new Uint8Array(w * h);
      for (let i = 0; i < w * h; i++) mask[i] = usable[i] && diff[i] > limit ? 1 : 0;
      mask = morph(morph(mask, w, h, 1, 0), w, h, 1, 1);                 // open: drops mortar and specks
      mask = morph(morph(mask, w, h, close, 1), w, h, close, 0);           // close: joins panes across glazing bars
      for (const part of components(mask, w, h, .0016 * w * h)) {
        if (part.area > .3 * w * h) continue;
        const bw = part.w - 2, bh = part.h - 2;
        if (Math.min(bw, bh) < .018 * h) continue;
        const rect = minRect(part.hull), rectArea = rect.area || 1;
        const solidity = part.area / (areaOf(part.hull) || 1);
        if (solidity < .8) continue;
        // Leftovers of the wall itself (a brick, a stain) barely differ from it.
        let contrast = 0, pixels = 0;
        for (let y = 1; y < part.h - 1; y++) for (let x = 1; x < part.w - 1; x++) {
          if (!part.mask[y * part.w + x]) continue;
          const at = (part.y0 + y) * w + part.x0 + x;
          if (usable[at]) { contrast += diff[at]; pixels++; }
        }
        contrast /= pixels || 1;
        if (contrast < 1.25) continue;
        const wide = close > grow;
        let common = false, points = wide ? null : asRound(part, light, seen, w, h);
        if (!points) {
          let quad = part.area / rectArea > .72 ? asQuad(part, hidden, w) : null;
          if (quad && areaOf(quad) > 1.2 * part.area) quad = null;
          const framed = quad && surround(quad, light, seen, w, h);
          common = framed !== quad;
          points = framed || outline(part);
        }
        if (!points) continue;
        points = points.map(([x, y]) => [Math.min(1, Math.max(0, x / w)), Math.min(1, Math.max(0, y / h))]);
        if (!simple(points)) points = hull(points);
        if (!simple(points) || points.length > 16) continue;
        found.push({points, part, contrast, solidity, limit, wide, common});
      }
    }
    // Bounding boxes are enough to tell the same thing seen at two tolerances, or one inside another.
    const box = f => [f.part.x0 + 1, f.part.y0 + 1, f.part.x0 + f.part.w - 1, f.part.y0 + f.part.h - 1];
    const size = ([x0, y0, x1, y1]) => Math.max(0, x1 - x0) * Math.max(0, y1 - y0);
    const overlap = (a, b) => {
      const p = box(a), q = box(b);
      const both = size([Math.max(p[0], q[0]), Math.max(p[1], q[1]), Math.min(p[2], q[2]), Math.min(p[3], q[3])]);
      return {iou: both / (size(p) + size(q) - both), within: both / Math.min(size(p), size(q))};
    };
    for (const f of found) {
      f.seen = new Set(found.filter(g => !g.wide && overlap(f, g).iou > .75).map(g => g.limit)).size;
      f.score = f.solidity ** 4 * Math.min(1, f.contrast / 2.5) * (1 + .35 * f.seen) * (1 + Math.sqrt(f.part.area / (w * h)));
    }
    // A wide-closed patch stands only for panes it gathers: it then replaces them.
    for (const f of found) {
      if (!f.wide) continue;
      const panes = [];
      for (const g of found.filter(g => !g.wide).sort((a, b) => b.part.area - a.part.area)) {
        if (g.part.area < .5 * f.part.area && overlap(f, g).within > .9 && !panes.some(p => overlap(p, g).iou > .1)) panes.push(g);
      }
      const covered = panes.reduce((sum, p) => sum + p.part.area, 0);
      // Two neighbours are two windows unless one surround holds them; three or four tight panes are one.
      const tiled = panes.length > 2 && covered > .62 * f.part.area;
      f.score = f.solidity > .85 && (tiled || (f.common && panes.length > 1 && covered > .55 * f.part.area))
        ? 1.05 * Math.max(...panes.map(p => p.score)) : 0;
    }
    found.sort((a, b) => b.score - a.score);
    const kept = [];
    for (const f of found) {
      if (kept.length >= 14 || !f.score) break;
      if (kept.some(o => { const {iou, within} = overlap(f, o); return iou > .2 || within > .55; })) continue;
      kept.push(f);
    }
    const aspect = straightImage.width / straightImage.height;
    return windowsNotDoors(kept.map(f => {
      const points = f.points.map(p => p.map(n => Math.round(n * 1e4) / 1e4));
      return {points, role: roleOf(points, aspect), confidence: Math.round(100 * Math.min(1, f.score / 2.5)) / 100};
    }));
  }

  return {MARKERS, MARKER_SIZE, findMarkers, straighten, findSurfaces, roleOf, windowsNotDoors};
})();
if (typeof module !== 'undefined') module.exports = FacadeDetect;
