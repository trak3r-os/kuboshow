// Photo calibration and tracing run locally on the operator's device.
'use strict';
const PhotoMap = (() => {
  const PhotoEdges = (() => {
    // Precompute Sobel edges with noise rejection
    const build = (data, width, height) => {
      const edges = new Uint16Array(width * height);
      const luma = new Uint8Array(width * height);

      // Compute luma once
      for (let i = 0; i < width * height; i++) {
        const idx = i * 4;
        if (data[idx + 3] === 0) continue; // Skip transparent
        luma[i] = (data[idx] + data[idx + 1] + data[idx + 2]) / 3;
      }

      // Unrolled Sobel
      for (let y = 1; y < height - 1; y++) {
        for (let x = 1; x < width - 1; x++) {
          const idx = y * width + x;
          if (data[idx * 4 + 3] === 0) continue;

          // Unrolled Sobel kernel
          const p0 = luma[(y-1)*width + (x-1)];
          const p1 = luma[(y-1)*width + x];
          const p2 = luma[(y-1)*width + (x+1)];
          const p3 = luma[y*width + (x-1)];
          const p5 = luma[y*width + (x+1)];
          const p6 = luma[(y+1)*width + (x-1)];
          const p7 = luma[(y+1)*width + x];
          const p8 = luma[(y+1)*width + (x+1)];

          const gx = -p0 + p2 - 2*p3 + 2*p5 - p6 + p8;
          const gy = -p0 - 2*p1 - p2 + p6 + 2*p7 + p8;

          const magnitude = Math.sqrt(gx * gx + gy * gy);
          edges[idx] = magnitude > 30 ? magnitude + Math.min(Math.abs(gx), Math.abs(gy)) : 0;
        }
      }

      return {edges, width, height};
    };

    // Snap to nearest edge point within radius
    const snap = (image, x, y, radius) => {
      const {edges, width, height} = image;
      if (radius <= 0) return [x, y];
      const radiusSq = radius * radius;
      let best = null;
      let bestScore = Infinity;

      // Scan only the square around the point
      const startX = Math.max(0, Math.ceil(x - radius));
      const endX = Math.min(width - 1, x + radius);
      const startY = Math.max(0, Math.ceil(y - radius));
      const endY = Math.min(height - 1, y + radius);

      for (let cy = startY; cy <= endY; cy++) {
        for (let cx = startX; cx <= endX; cx++) {
          const idx = cy * width + cx;
          const edgeScore = edges[idx];
          if (edgeScore === 0) continue;

          const dx = cx - x;
          const dy = cy - y;
          const distSq = dx * dx + dy * dy;
          if (distSq > radiusSq) continue;

          // A corner has a response on both axes. Prefer it to a slightly closer straight edge.
          const score = distSq / radiusSq - edgeScore / 1024;
          if (score < bestScore) {
            bestScore = score;
            best = {x: cx, y: cy};
          }
        }
      }

      return best ? [best.x, best.y] : [x, y];
    };

    return {build, snap};
  })();

  function rectifyPhoto({data, width, height}, corners, w, h) {
    // Validate corners: must be 4 pairs, finite, non-collinear, and convex (positive cross products)
    if (corners.length !== 4 || !corners.every(c => c.length === 2 && c.every(n => Number.isFinite(n) && n >= 0 && n <= 1))) {
      throw new RangeError("Invalid corners");
    }
    const [tl, tr, br, bl] = corners;
    const cross1 = (tr[0] - tl[0]) * (br[1] - tl[1]) - (tr[1] - tl[1]) * (br[0] - tl[0]);
    const cross2 = (br[0] - tr[0]) * (bl[1] - tr[1]) - (br[1] - tr[1]) * (bl[0] - tr[0]);
    const cross3 = (bl[0] - br[0]) * (tl[1] - br[1]) - (bl[1] - br[1]) * (tl[0] - br[0]);
    const cross4 = (tl[0] - bl[0]) * (tr[1] - bl[1]) - (tl[1] - bl[1]) * (tr[0] - bl[0]);
    if (Math.min(cross1, cross2, cross3, cross4) < 1e-6) {
      throw new RangeError("Invalid quadrilateral");
    }

    // Precompute homography coefficients: solve [dx1 dx2; dy1 dy2] * [g h] = [sx sy]
    const dx1 = tr[0] - br[0], dx2 = bl[0] - br[0];
    const dy1 = tr[1] - br[1], dy2 = bl[1] - br[1];
    const sx = tl[0] - tr[0] + br[0] - bl[0];
    const sy = tl[1] - tr[1] + br[1] - bl[1];
    const det = dx1 * dy2 - dx2 * dy1;
    if (det === 0) throw new RangeError("Degenerate quadrilateral");
    const g = (sx * dy2 - dx2 * sy) / det;
    const k = (dx1 * sy - sx * dy1) / det;

    // Precompute numerator coefficients for x and y
    const x0 = tl[0] * width, y0 = tl[1] * height;
    const x1 = tr[0] * width, y1 = tr[1] * height;
    const x3 = bl[0] * width, y3 = bl[1] * height;
    const xCoeff = (1 + g) * x1 - x0;
    const yCoeff = (1 + g) * y1 - y0;
    const xCoeff2 = (1 + k) * x3 - x0;
    const yCoeff2 = (1 + k) * y3 - y0;

    // Create output buffer
    const output = new Uint8ClampedArray(w * h * 4);

    // Process each pixel
    for (let y = 0; y < h; y++) {
      const v = (y + .5) / h; // Normalized y coordinate
      for (let x = 0; x < w; x++) {
        const u = (x + .5) / w; // Normalized x coordinate
        const denom = 1 + g * u + k * v;
        const srcX = (x0 + u * xCoeff + v * xCoeff2) / denom - 0.5;
        const srcY = (y0 + u * yCoeff + v * yCoeff2) / denom - 0.5;

        // Clamp to source image bounds
        const clampX = Math.max(0, Math.min(width - 1, Math.floor(srcX)));
        const clampY = Math.max(0, Math.min(height - 1, Math.floor(srcY)));
        const srcIdx = (clampY * width + clampX) * 4;

        // Bilinear interpolation
        const xFrac = Math.max(0, srcX - clampX);
        const yFrac = Math.max(0, srcY - clampY);
        const x1Frac = 1 - xFrac;
        const y1Frac = 1 - yFrac;

        const idx = (y * w + x) * 4;
        for (let i = 0; i < 4; i++) {
          const idx00 = srcIdx + i;
          const idx10 = idx00 + (clampX + 1 < width ? 4 : 0);
          const idx01 = idx00 + (clampY + 1 < height ? width * 4 : 0);
          const idx11 = idx10 + (idx01 - idx00);

          const val = (
            data[idx00] * x1Frac * y1Frac +
            data[idx10] * xFrac * y1Frac +
            data[idx01] * x1Frac * yFrac +
            data[idx11] * xFrac * yFrac
          );
          output[idx + i] = val;
        }
      }
    }

    return output;
  }

  // `seen` (optional, one byte per pixel) gets a mark on every pixel of the region.
  function traceRegion({data, width, height}, x, y, tolerance, limit = 16, seen = null) {
    if (!(x >= 0 && x < width && y >= 0 && y < height)) return null;
    const size = width * height;
    const seed = Math.floor(y) * width + Math.floor(x);
    const r = data[seed*4], g = data[seed*4+1], b = data[seed*4+2];
    if (!data[seed*4+3]) return null;

    // Mark on enqueue so that each pixel is considered at most once.
    const queue = new Int32Array(size);
    const visited = new Uint8Array(size);
    let head = 0, tail = 0;
    function visit(i) {
      if (visited[i]) return;
      visited[i] = 1;
      const k = i * 4;
      if (data[k+3] && Math.abs(data[k]-r) <= tolerance &&
          Math.abs(data[k+1]-g) <= tolerance && Math.abs(data[k+2]-b) <= tolerance) {
        visited[i] = 2;
        queue[tail++] = i;
      }
    }
    visit(seed);
    while (head < tail) {
      const i = queue[head++], col = i % width;
      if (col > 0) visit(i-1);
      if (col < width-1) visit(i+1);
      if (i >= width) visit(i-width);
      if (i < size-width) visit(i+width);
    }
    if (seen) for (let i = 0; i < tail; i++) seen[queue[i]] = 1;
    if (tail < 16 || tail > .95 * size) return null;

    // Follow pixel boundaries clockwise from the topmost row. Keep the region on
    // the right, turning right first at a diagonal contact. Holes stay separate.
    const start = visited.indexOf(2);
    const startX = start % width, startY = Math.floor(start / width);
    const vertices = [];
    let px = startX, py = startY, dir = 3, steps = 0;
    const inside = (a, b) => a >= 0 && a < width && b >= 0 && b < height && visited[b * width + a] === 2;
    const dx = [1,0,-1,0], dy = [0,1,0,-1];
    do {
      if (++steps > tail * 4 || vertices.length > 32768) return null;
      const se = inside(px, py), sw = inside(px-1, py);
      const nw = inside(px-1, py-1), ne = inside(px, py-1);
      const exits = (se && !ne) | ((sw && !se) << 1) | ((nw && !sw) << 2) | ((ne && !nw) << 3);
      let next = (dir + 1) % 4;
      if (!(exits & (1 << next))) next = dir;
      if (!(exits & (1 << next))) next = (dir + 3) % 4;
      if (!(exits & (1 << next))) return null;
      if (dir !== next) vertices.push([px, py]);
      px += dx[next];
      py += dy[next];
      dir = next;
    } while (px !== startX || py !== startY);

    // Split the arc with the largest deviation until the polygon fits the zone
    // budget or every remaining step is within one pixel of its segment.
    const kept = [0, vertices.length];
    while (kept.length <= limit) {
      let best = kept.length <= 3 ? 0 : 1, at = -1, split;
      for (let k = 1; k < kept.length; k++) {
        const [ax, ay] = vertices[kept[k-1]], [bx, by] = vertices[kept[k] % vertices.length];
        const vx = bx-ax, vy = by-ay, length2 = vx*vx + vy*vy || 1;
        for (let i = kept[k-1]+1; i < kept[k]; i++) {
          const ux = vertices[i][0]-ax, uy = vertices[i][1]-ay;
          const t = Math.min(1, Math.max(0, (ux*vx + uy*vy) / length2));
          const d2 = (ux-t*vx)**2 + (uy-t*vy)**2;
          if (d2 > best) { best = d2; at = i; split = k; }
        }
      }
      if (at < 0) break;
      kept.splice(split, 0, at);
    }
    kept.pop();
    return kept.length < 3 ? null : kept.map(i => [vertices[i][0] / width, vertices[i][1] / height]);
  }

  // Average blocks of pixels: fewer to search, and less camera noise.
  function reduce({data, width, height}, side) {
    const step = Math.max(1, Math.ceil(Math.max(width, height) / side));
    const w = Math.floor(width / step), h = Math.floor(height / step), small = new Uint8ClampedArray(w * h * 4);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 4; c++) {
      let sum = 0;
      for (let j = 0; j < step; j++) for (let i = 0; i < step; i++) sum += data[((y * step + j) * width + x * step + i) * 4 + c];
      small[(y * w + x) * 4 + c] = sum / (step * step);
    }
    return {data: small, width: w, height: h};
  }

  const areaOf = points => Math.abs(points.reduce((sum, [x, y], i) => {
    const [nx, ny] = points[(i + 1) % points.length];
    return sum + x * ny - nx * y;
  }, 0)) / 2;
  function hullArea(points) {
    const sorted = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const half = list => list.reduce((hull, p) => {
      while (hull.length > 1) {
        const [a, b] = hull.slice(-2);
        if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break;
        hull.pop();
      }
      return [...hull, p];
    }, []);
    return areaOf([...half(sorted).slice(0, -1), ...half(sorted.reverse()).slice(0, -1)]);
  }

  /* Contours of the surfaces that stand out in the photo (windows, doors, signs), the largest first: patches of even
     colour that are neither specks nor the wall itself, and compact enough to be a thing. */
  function findRegions(image, tolerance, max = 16) {
    const small = reduce(image, 320), {width, height} = small;
    const seen = new Uint8Array(width * height), found = [];
    for (let y = 2; y < height; y += 4) for (let x = 2; x < width; x += 4) {
      if (seen[y * width + x]) continue;
      const rough = traceRegion(small, x, y, tolerance, 16, seen);
      const area = rough ? areaOf(rough) : 0;
      if (area < .003 || area > .4 || area < .72 * hullArea(rough)) continue;
      const sides = [0, 1].flatMap(axis => [Math.min(...rough.map(p => p[axis])) < .01, Math.max(...rough.map(p => p[axis])) > .985]);
      if (sides.filter(Boolean).length > 1) continue;                  // sky, ground or a neighbour's wall
      found.push({area, rough, seed: [(x + .5) / width, (y + .5) / height]});
    }
    found.sort((a, b) => b.area - a.area);
    const inside = ([x, y], points) => points.reduce((hit, [ax, ay], i) => {
      const [bx, by] = points[(i + 1) % points.length];
      return (ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax ? !hit : hit;
    }, false);
    const kept = [];
    for (const item of found) {
      if (kept.length >= max) break;
      if (kept.some(other => inside(item.seed, other))) continue;      // a pane or a knob of something already found
      // The full photo gives sharper corners, unless its noise breaks the patch up.
      const fine = traceRegion(image, item.seed[0] * image.width, item.seed[1] * image.height, tolerance, 8);
      kept.push(fine && Math.abs(areaOf(fine) - item.area) < .12 * item.area ? fine : item.rough);
    }
    return kept;
  }
  return {PhotoEdges, rectifyPhoto, traceRegion, findRegions};
})();
if (typeof module !== 'undefined') module.exports = PhotoMap;
