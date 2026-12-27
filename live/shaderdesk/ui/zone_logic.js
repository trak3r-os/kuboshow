// Pure logic of the Projection zone editor: ready-made shapes, act presets, act dragging, zone list helpers and
// the "zone budget" hint. No DOM here; the editors (projection_zones.js, zone_acts.js) call it and
// ui/test/zone_logic.test.js covers it.
(() => {
  'use strict';
  const round = (value, places = 4) => Math.round(value * 10 ** places) / 10 ** places;
  const clamp = (value, lo, hi) => Math.max(lo, Math.min(hi, value));
  const snap = value => Math.round(value * 100) / 100;
  const EPS = 1e-9;
  const MAX_ACTS = 48;
  const MAX_ZONES = 16;
  const SHADER_LIMIT = 4;          // zones of one output, whether or not they run the same shader
  const SHADER_FULL = `${SHADER_LIMIT} zones already run a shader, the most one projector can do, ` +
    'even with the same shader.';
  const MAX_VIDEO = 4;

  // ---- ready-made contours (normalised coordinates, canvas aspect = width / height) ----
  const SHAPES = [
    {id: 'rectangle', label: 'Rectangle', hint: 'Walls, doors, screens.'},
    {id: 'rounded', label: 'Rounded panel', hint: 'Signs and soft corners.'},
    {id: 'hexagon', label: 'Hexagon', hint: 'Tiles and light panels.'},
    {id: 'triangle', label: 'Triangle', hint: 'Gables and roofs.'},
    {id: 'circle', label: 'Circle', hint: 'Round windows, domes.'},
    {id: 'arch', label: 'Arch', hint: 'Doorways, church windows.'},
    {id: 'star', label: 'Star', hint: 'Signs and decoration.'},
    {id: 'full', label: 'Full screen', hint: 'The whole projector image.'},
  ];

  function shapePoints(kind, {aspect = 16 / 9, count = 0} = {}) {
    const shift = kind === 'full' ? 0 : (count % 5) * 0.035;   // new shapes cascade instead of stacking exactly
    let points;
    if (kind === 'full') points = [[0, 0], [1, 0], [1, 1], [0, 1]];
    else if (kind === 'triangle') points = [[.5, .2], [.78, .75], [.22, .75]];
    else if (kind === 'rounded') {
      const rx = Math.min(.12, .08 / aspect);
      points = [];
      for (const [cx, cy, start] of [[.2+rx,.33,2],[.8-rx,.33,3],[.8-rx,.67,0],[.2+rx,.67,1]]) {
        for (let i=0; i<=3; i++) {
          const a = (start + i/3) * Math.PI/2;
          points.push([cx + rx*Math.cos(a), cy + .08*Math.sin(a)]);
        }
      }
    } else if (kind === 'arch') {
      const rx = Math.min(.3, .22 / aspect), ry = rx * aspect;
      points = [[.5 - rx, .85], ...Array.from({length: 9}, (_, i) => {
        const angle = Math.PI + i * Math.PI / 8;
        return [.5 + rx * Math.cos(angle), .4 + ry * Math.sin(angle)];
      }), [.5 + rx, .85]];
    } else if (kind === 'star') {
      points = Array.from({length: 10}, (_, i) => {
        const angle = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? .14 : .32;
        return [.5 + r * Math.cos(angle) / Math.max(1, aspect), .5 + r * Math.sin(angle)];
      });
    } else if (kind === 'circle' || kind === 'hexagon') {
      const ry = .3, rx = Math.min(.45, ry / aspect);
      const length = kind === 'circle' ? 12 : 6;
      points = Array.from({length}, (_, i) => {
        const angle = -Math.PI / 2 + i * Math.PI * 2 / length;
        return [.5 + rx * Math.cos(angle), .5 + ry * Math.sin(angle)];
      });
    } else points = [[.2, .25], [.8, .25], [.8, .75], [.2, .75]];
    return points.map(([x, y]) => [round(clamp(x + shift, 0, 1)), round(clamp(y + shift, 0, 1))]);
  }

  function boundsOf(points) {
    const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
    return {left: Math.min(...xs), top: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys)};
  }
  const areaOf = points => {
    const box = boundsOf(points);
    return (box.right - box.left) * (box.bottom - box.top);
  };

  // ---- contour geometry ----
  const cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const side = (a, b, c) => {
    const turn = cross(a, b, c);
    return Number(turn > 1e-12) - Number(turn < -1e-12);
  };
  const intersects = (a, b, c, d) => [0, 1].every(n => Math.max(Math.min(a[n], b[n]), Math.min(c[n], d[n])) <=
    Math.min(Math.max(a[n], b[n]), Math.max(c[n], d[n]))) &&
    side(a, b, c) * side(a, b, d) <= 0 && side(c, d, a) * side(c, d, b) <= 0;

  // A simple contour with distinct points and some area (the server applies the same rules).
  function valid(points) {
    if (points.length < 3 || new Set(points.map(point => point.join(','))).size !== points.length) return false;
    const n = points.length;
    let area = 0;
    for (let i = 0; i < n; i++) {
      const a = points[(i + n - 1) % n], b = points[i], c = points[(i + 1) % n];
      if (!side(a, b, c) && (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) < 0) return false;
      for (let j = i + 2; j < (i === 0 ? n - 1 : n); j++) {
        if (intersects(b, c, points[j], points[(j + 1) % n])) return false;
      }
      area += cross(points[0], b, c);
    }
    return Math.abs(area) > 1e-12;
  }

  // The four corners in the order the renderer uses for perspective (top left, top right, bottom right, bottom left
  // of the content, clockwise on screen), or null if the contour is not a strictly convex quad.
  function convexQuad(points) {
    if (points.length !== 4) return null;
    const box = boundsOf(points);
    const w = box.right - box.left, h = box.bottom - box.top;
    if (!(w > 0 && h > 0)) return null;
    let quad = points;
    const local = point => [(point[0] - box.left) / w, (point[1] - box.top) / h];
    if (cross(...quad.slice(0, 3).map(local)) < 0) quad = [quad[0], quad[3], quad[2], quad[1]];
    const unit = quad.map(local);
    return unit.every((a, i) => cross(a, unit[(i + 1) % 4], unit[(i + 2) % 4]) > 1e-9) ? quad : null;
  }

  // Perspective map from the unit square onto a convex quad (Heckbert, as in proyeccion.homografia).
  function homography(quad) {
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = quad;
    const dx1 = x1 - x2, dx2 = x3 - x2, dy1 = y1 - y2, dy2 = y3 - y2;
    const sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3;
    const den = dx1 * dy2 - dx2 * dy1;
    const g = (sx * dy2 - dx2 * sy) / den, h = (dx1 * sy - sx * dy1) / den;
    const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3;
    const d = y1 - y0 + g * y1, e = y3 - y0 + h * y3;
    return (u, v) => {
      const w = g * u + h * v + 1;
      return [(a * u + b * v + x0) / w, (d * u + e * v + y0) / w];
    };
  }

  const pixelsBetween = (a, b, [width, height]) => Math.hypot((a[0] - b[0]) * width, (a[1] - b[1]) * height);

  // A gap in projector pixels as a share of the zone's average width (top and bottom edges) and height (sides).
  function gapShares([a, b, c, d], gap, size) {
    const across = (pixelsBetween(a, b, size) + pixelsBetween(d, c, size)) / 2;
    const down = (pixelsBetween(a, d, size) + pixelsBetween(b, c, size)) / 2;
    return [gap / across, gap / down];
  }
  // Where tile `i` of `n` starts and ends (0..1) when `gap` separates neighbours; the outer ends stay at 0 and 1.
  const tileSpan = (i, n, gap) => [i * (1 + gap) / n, (i + 1) * (1 + gap) / n - gap];

  // Cut a convex quad into cols x rows quads along its perspective, row by row, `gap` pixels apart on a projector of
  // `size` pixels. Without a gap neighbouring tiles share exactly equal coordinates. Null if the contour is not a
  // convex quad, [] if the gap leaves no room for the tiles.
  function splitQuad(points, cols, rows, gap = 0, size = [640, 360]) {
    const quad = convexQuad(points);
    if (!quad) return null;
    const fixed = value => clamp(round(value, 6), 0, 1);
    const corners = quad.map(point => point.map(fixed));
    const map = homography(corners);
    const [gu, gv] = gapShares(corners, gap, size);
    if (gap && !(1 > (cols - 1) * gu && 1 > (rows - 1) * gv)) return [];
    const tiles = [];
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const [left, right] = tileSpan(c, cols, gu), [top, bottom] = tileSpan(r, rows, gv);
      tiles.push([map(left, top), map(right, top), map(right, bottom), map(left, bottom)].map(p => p.map(fixed)));
    }
    const thin = tile => tile.some((point, i) => pixelsBetween(point, tile[(i + 1) % 4], size) < MIN_TILE);
    return gap && tiles.some(thin) ? [] : tiles;
  }

  // At most 4 MP4 acts at once per output (zone_timeline.check_video_capacity).
  function videoFits(zones) {
    const events = [];
    for (const zone of zones) {
      if (zone.enabled === false || zone.mode === 'mask') continue;
      (zone.acts || []).forEach((act, i, acts) => {
        if (act.content !== 'video') return;
        events.push([act.start, 1], [act.end + (acts[i + 1]?.crossfade || 0), -1]);
      });
    }
    events.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    let playing = 0;
    return events.every(([, change]) => (playing += change) <= MAX_VIDEO);
  }

  const GRIDS = [[2, 2], [3, 2], [4, 2], [3, 3], [4, 4]];    // columns, rows
  const MIN_TILE = 4;                                       // projector pixels, the thinnest tile a gap may leave

  // Replace a convex four-point zone by a grid of zones. 'repeat' keeps the source region in every tile; 'span'
  // gives each tile the share of it that lies under the tile, so the picture continues behind a gap.
  // Returns {zones, index} or {error}.
  function splitZone(zones, index, cols, rows, content = 'repeat', gap = 0, size = [640, 360]) {
    const zone = zones[index];
    if (!zone) return {error: 'Select a zone first.'};
    if (![cols, rows].every(n => Number.isInteger(n) && n >= 1) || cols * rows < 2) {
      return {error: 'Choose whole numbers of columns and rows that make at least 2 tiles.'};
    }
    const count = cols * rows, free = MAX_ZONES - zones.length + 1;
    if (count > free) {
      return {error: `A ${cols} × ${rows} grid needs ${count} zones, but only ${free} fit ` +
        `(${MAX_ZONES} zones per output). Use a smaller grid or remove some zones.`};
    }
    if (!(gap >= 0 && gap < Infinity)) return {error: 'The gap must be 0 or more pixels.'};
    const points = splitQuad(zone.points, cols, rows, gap, size);
    if (!points) return {error: 'Only a convex zone with four points can be split.'};
    if (!points.length) {
      return {error: `A ${gap} px gap leaves tiles thinner than ${MIN_TILE} px. Use a smaller gap or fewer tiles.`};
    }
    if (!points.every(tile => valid(tile) && convexQuad(tile))) return {error: 'This zone is too small to split like that.'};
    const source = zone.source || {x: 0, y: 0, w: 1, h: 1};
    const names = zones.filter((_, i) => i !== index).map(item => item.name);
    const [gu, gv] = gapShares(convexQuad(zone.points), gap, size);
    const share = (start, length, i, n, between) => {     // like tileSpan, within the source region
      const a = clamp(round(start + length * i * (1 + between) / n, 6), 0, 1);
      const b = clamp(round(start + length * (i + 1) * (1 + between) / n - length * between, 6), 0, 1);
      return [a, Math.min(b - a, 1 - a)];
    };
    const tiles = points.map((tile, i) => {
      const c = i % cols, r = Math.floor(i / cols), suffix = ` ${r + 1}.${c + 1}`;
      const copy = JSON.parse(JSON.stringify(zone));
      copy.name = uniqueName(names, zone.name.slice(0, 32 - suffix.length).trim() + suffix);
      names.push(copy.name);
      copy.points = tile;
      if (content === 'span') {
        const [x, w] = share(source.x, source.w, c, cols, gu), [y, h] = share(source.y, source.h, r, rows, gv);
        copy.source = {x, y, w, h};
      }
      return copy;
    });
    const next = [...zones.slice(0, index), ...tiles, ...zones.slice(index + 1)];
    const shaderZones = next.filter(item => item.mode === 'shader').length;
    if (shaderZones > SHADER_LIMIT && zone.mode === 'shader') {
      return {error: `That grid would make ${shaderZones} shader zones; at most ${SHADER_LIMIT} are allowed. ` +
        'Use a smaller grid or another content.'};
    }
    if (!videoFits(next)) {
      return {error: `That grid would play more than ${MAX_VIDEO} MP4 acts at once. Use a smaller grid or remove the MP4 act.`};
    }
    return {zones: next, index};
  }

  // ---- welded corners ----
  const WELD_GAP = 1e-5;            // normalised units: well under a tenth of a projector pixel
  const samePoint = (a, b) => Math.abs(a[0] - b[0]) <= WELD_GAP && Math.abs(a[1] - b[1]) <= WELD_GAP;

  // Corners of the other zones that sit on corner `vertex` of zone `index`.
  function weldPeers(zones, index, vertex) {
    const point = zones[index]?.points[vertex];
    if (!point) return [];
    return zones.flatMap((zone, at) => at === index ? [] :
      zone.points.map((other, i) => samePoint(point, other) ? {index: at, vertex: i} : null).filter(Boolean));
  }

  // New zone list with zone `index` set to `points` and the welded `peers` following its corner `vertex`.
  // Null if any resulting contour is invalid.
  function moveCorner(zones, index, points, vertex, peers = []) {
    const next = zones.slice();
    next[index] = {...next[index], points};
    for (const peer of peers) {
      next[peer.index] = {...next[peer.index],
        points: next[peer.index].points.map((old, i) => i === peer.vertex ? points[vertex].slice() : old)};
    }
    return [index, ...peers.map(peer => peer.index)].every(at => valid(next[at].points)) ? next : null;
  }

  // The shape stretched by dragging the lower right corner of its box by (dx, dy): the upper left corner stays, it
  // does not get smaller than `min` [width, height] nor leave the picture.
  function resizeBox(points, dx, dy, min = [.01, .01]) {
    const box = boundsOf(points);
    const scale = (size, delta, least, room) => (size ? clamp(size + delta, Math.min(least, size), room) / size : 1);
    const sx = scale(box.right - box.left, dx, min[0], 1 - box.left);
    const sy = scale(box.bottom - box.top, dy, min[1], 1 - box.top);
    return points.map(([x, y]) => [Math.min(1, box.left + (x - box.left) * sx), Math.min(1, box.top + (y - box.top) * sy)]);
  }

  // ---- ripple ----
  const RIPPLE_ORDERS = [
    {id: 'list', label: 'List order'},
    {id: 'left', label: 'Left to right'},
    {id: 'centre', label: 'From the centre'},
  ];
  const rippleGroup = (zones, duration) => zones.map((zone, index) => ({zone, index})).filter(({zone}) =>
    zone.enabled !== false && zone.mode !== 'mask' && !fullMedia(zone, duration) &&   // a whole-show clip cannot shift
    (['pulse', 'outline'].includes(zone.mode) || zone.acts?.length))
    .map(item => item.index);

  // Step number of each zone in `group`. Zones at about the same position share a step, so a column of tiles, or two
  // surfaces at equal distance from the centre, light together.
  function rippleRanks(zones, group, order, aspect) {
    if (order === 'list') return new Map(group.map((index, rank) => [index, rank]));
    const middle = index => {
      const box = boundsOf(zones[index].points);
      return [(box.left + box.right) / 2, (box.top + box.bottom) / 2];
    };
    const all = boundsOf(group.flatMap(index => zones[index].points));
    const cx = (all.left + all.right) / 2, cy = (all.top + all.bottom) / 2;
    const measured = group.map(index => {
      const [x, y] = middle(index);
      return {index, key: order === 'left' ? x : Math.hypot((x - cx) * aspect, y - cy)};
    }).sort((a, b) => a.key - b.key);
    const ranks = new Map();
    let rank = 0, first = measured[0]?.key;
    for (const item of measured) {
      if (item.key - first > .02) { rank++; first = item.key; }
      ranks.set(item.index, rank);
    }
    return ranks;
  }

  // Make the animation chase across the zones, `delay` seconds per step: pulse zones get the first period and a
  // stepped phase, outline zones the first speed and a stepped phase, and each zone's acts move together so their
  // first starts are stepped. Returns {zones} or {error}.
  function ripple(zones, {order = 'list', delay, duration, aspect = 16 / 9}) {
    const group = rippleGroup(zones, duration);
    if (group.length < 2) return {error: 'Ripple needs two or more lit zones with a pulse, an outline or acts.'};
    if (!(delay >= 0 && delay <= 60)) return {error: 'The delay must be from 0 to 60 seconds.'};
    const ranks = rippleRanks(zones, group, order, aspect);
    const byRank = group.slice().sort((a, b) => ranks.get(a) - ranks.get(b));
    const lead = byRank.find(index => zones[index].mode === 'pulse');
    const speed = zones[byRank.find(index => zones[index].mode === 'outline')]?.outline?.speed ?? ZONE_NEON.speed;
    const timed = byRank.filter(index => zones[index].acts?.length);
    const base = Math.min(...timed.map(index => zones[index].acts[0].start));
    const next = zones.slice();
    for (const index of group) {
      const zone = {...zones[index]};
      if (zone.mode === 'pulse') {
        zone.period = zones[lead].period;
        const phase = round((1 - (ranks.get(index) * delay / zone.period) % 1) % 1, 6);
        zone.phase = phase >= 1 ? 0 : phase;
      }
      if (zone.mode === 'outline') {
        const outline = {...ZONE_NEON, ...zone.outline, speed};
        const loops = ranks.get(index) * delay * (['draw', 'trace'].includes(outline.style) ? Math.abs(speed) : speed);
        const phase = round(((-loops % 1) + 1) % 1, 6);
        zone.outline = {...outline, phase: phase >= 1 ? 0 : phase};
      }
      if (zone.acts?.length) {
        const shift = base + (ranks.get(index) - ranks.get(timed[0])) * delay - zone.acts[0].start;
        zone.acts = zone.acts.map(act => ({...act, start: round(act.start + shift, 10), end: round(act.end + shift, 10)}));
        if (zone.acts[zone.acts.length - 1].end > duration + 1e-6) {
          return {error: `The acts of "${zone.name}" would end after the show. Use a shorter delay or make the show longer.`};
        }
        // A timed frame belongs with the acts it was timed to: it moves with them.
        if (shift && zone.frame?.times?.length) {
          const times = zone.frame.times.map(time => ({...time, start: round(time.start + shift, 10), end: round(time.end + shift, 10)}));
          if (times[0].start < 0 || times[times.length - 1].end > duration + 1e-6) {
            return {error: `The frame of "${zone.name}" would fall outside the show. Use another delay or make the show longer.`};
          }
          zone.frame = {...zone.frame, times};
        }
      }
      next[index] = zone;
    }
    if (!videoFits(next)) return {error: `That delay would play more than ${MAX_VIDEO} MP4 acts at once. Use another delay.`};
    return {zones: next};
  }

  // ---- zone list ----
  function uniqueName(names, base, max = 32) {
    const taken = new Set(names);
    const stem = base.slice(0, max);
    if (!taken.has(stem)) return stem;
    for (let n = 2; n < 1000; n++) {
      const suffix = ' ' + n;
      const name = base.slice(0, max - suffix.length) + suffix;
      if (!taken.has(name)) return name;
    }
    return stem;
  }

  function duplicateZone(zones, index) {
    if (zones.length >= MAX_ZONES || !zones[index]) return null;
    const source = zones[index];
    const box = boundsOf(source.points);
    const dx = box.right + .04 <= 1 ? .04 : -.04, dy = box.bottom + .04 <= 1 ? .04 : -.04;
    const copy = JSON.parse(JSON.stringify(source));
    copy.name = uniqueName(zones.map(z => z.name), source.name.slice(0, 27) + ' copy');
    copy.points = source.points.map(([x, y]) => [round(clamp(x + dx, 0, 1)), round(clamp(y + dy, 0, 1))]);
    if (new Set(copy.points.map(p => p.join(','))).size !== copy.points.length) copy.points = source.points;
    return {zones: [...zones.slice(0, index + 1), copy, ...zones.slice(index + 1)], index: index + 1};
  }

  function moveZone(zones, index, step) {
    const target = index + step;
    if (!zones[index] || target < 0 || target >= zones.length) return null;
    const next = zones.slice();
    [next[index], next[target]] = [next[target], next[index]];
    return {zones: next, index: target};
  }

  // ---- the same content on other zones ----
  const KINDS = {Window: 'windows', Door: 'doors', 'Round window': 'round windows', Sign: 'signs', Pillar: 'pillars',
    Ledge: 'ledges'};

  // What a zone is by its name ("Window 3", a tile of a split, "Lamp 2"), or null for a name that says nothing.
  function kindOf(name) {
    const tile = /^(.*) \d+\.\d+( copy( \d+)?)*$/.exec(name);
    if (tile) return {key: 'tile ' + tile[1], label: 'tiles'};
    const base = name.replace(/( copy( \d+)?)+$/, '').replace(/ \d+$/, '');
    if (['Zone', 'Surface', 'Mask'].includes(base)) return null;
    return {key: base, label: KINDS[base] || `“${base}” zones`};
  }

  // The zones that could show what zone `index` shows: every lit surface, and those of its kind among them. A mask
  // stays dark and a full-picture background keeps its own.
  function alike(zones, index) {
    const background = zone => areaOf(zone.points) > .9;
    const source = zones[index];
    if (!source || source.mode === 'mask' || background(source)) return {kind: null, same: [], all: []};
    const all = zones.map((_, i) => i).filter(i => i !== index && zones[i].mode !== 'mask' && !background(zones[i]));
    const kind = kindOf(source.name);
    return {kind, all, same: kind ? all.filter(i => kindOf(zones[i].name)?.key === kind.key) : []};
  }

  // Give the `targets` what zone `from` shows: content, colours, brightness and a whole-show clip or picture, not the
  // shape, name, frame or timeline. Returns the new list, how many changed and how many kept theirs, and why.
  function useOn(zones, from, targets, duration) {
    const source = zones[from];
    const media = fullMedia(source, duration) || soleMedia(source);
    const copy = value => JSON.parse(JSON.stringify(value));
    const kept = {shader: 0, video: 0, timed: 0};
    let next = zones.slice(), done = 0;
    let shaders = zones.filter(zone => zone.mode === 'shader').length;
    for (const index of targets) {
      const zone = next[index];
      if (media && zone.acts?.length && !fullMedia(zone, duration) && !soleMedia(zone)) { kept.timed++; continue; }
      const changed = {...zone};
      for (const key of ['mode', 'color', 'color2', 'shader', 'level', 'period', 'outline', 'feather']) {
        if (source[key] === undefined) delete changed[key];
        else changed[key] = copy(source[key]);
      }
      if (media) changed.acts = copy(source.acts);                    // with their times, fit and fades
      else if (fullMedia(zone, duration)) changed.acts = [];          // a whole-show clip would hide the new content
      if (changed.mode === 'shader' && zone.mode !== 'shader' && shaders >= SHADER_LIMIT) { kept.shader++; continue; }
      const trial = next.slice();
      trial[index] = changed;
      if (!videoFits(trial)) { kept.video++; continue; }
      shaders += (changed.mode === 'shader') - (zone.mode === 'shader');
      next = trial;
      done++;
    }
    return {zones: next, done, kept};
  }

  // ---- zone budget (from the manual: "Zone budget on the Pi"; only data the UI already has) ----
  const HEAVY_OUTLINE = new Set(['lightning', 'echo']);

  function budget(zones) {
    const live = zones.filter(zone => zone.enabled !== false && zone.mode !== 'mask');
    const shaderZones = live.filter(zone => zone.mode === 'shader');
    const shaderActs = live.reduce((sum, zone) => sum + (zone.acts || []).filter(act => act.content === 'shader').length, 0);
    // Every line on screen: outline zones and the frames of any zone, masks included.
    const lines = [
      ...live.filter(zone => zone.mode === 'outline').map(zone => ({zone, style: zone.outline})),
      ...zones.filter(zone => zone.enabled !== false && zone.frame?.level > 0).map(zone => ({zone, style: zone.frame.outline})),
    ];
    const notes = [];
    const used = shaderZones.length;
    if (used >= SHADER_LIMIT) {
      notes.push(`${used} shader zones is the maximum, and each one costs frame time. On the Pi, keep to 3 with light shaders.`);
    } else if (used === 3) {
      notes.push('3 shader zones is about 31 ms per frame on the Pi: still smooth, but there is no room for more.');
    }
    const bigShaders = shaderZones.filter(zone => areaOf(zone.points) > .5);
    if (bigShaders.length && used >= 2) {
      notes.push('Several shader zones, one of them large: a large shader zone costs in proportion to its size. Make them smaller or use fewer.');
    }
    if (shaderActs && used + shaderActs > SHADER_LIMIT) {
      notes.push(`Shader acts count too: only ${SHADER_LIMIT} different shader renders run at once, the rest stay dark.`);
    }
    const heavy = lines.filter(({zone, style}) => {
      const line = {halo: 0, ...style};
      return HEAVY_OUTLINE.has(line.style) && line.halo > 20 && areaOf(zone.points) > .25;
    });
    if (heavy.length) {
      notes.push('A large lightning or echo line with a big halo takes about half of the Pi’s frame time on its own. Reduce the halo or use Chase or Solid.');
    }
    const crowded = used >= 2 && lines.length >= 6;
    if (crowded) {
      notes.push('2 or more shader zones plus 6 or more outlines and frames can be over budget on the Pi (40 ms). Expect a lower frame rate.');
    }
    return {level: notes.length ? 'warn' : 'ok', notes, shaderZones: used, shaderLimit: SHADER_LIMIT,
      over: heavy.length > 0 || crowded};        // over the 40 ms frame, not just a remark
  }

  // ---- acts ----
  const PRESETS = [
    {id: 'fade-in', label: 'Fade in', hint: 'Starts dark and fades up to the normal content (2 s).'},
    {id: 'fade-out', label: 'Fade out', hint: 'Fades to black and stays dark until the next act or the end of the show.'},
    {id: 'show', label: 'Show from A to B', hint: 'Shows a colour for a few seconds, fading in and out. Then pick its content.'},
    {id: 'outline', label: 'Animated outline', hint: 'Draws a glowing line around the zone for a few seconds.'},
    {id: 'dark', label: 'Go dark', hint: 'Blacks the zone out for 2 seconds.'},
    {id: 'crossfade', label: 'Cross-fade to next', hint: 'Adds an act right after the selected one and dissolves into it.'},
  ];
  const ACCENTS = ['#ff4fa3', '#4eeaff', '#ffb347', '#8fe388', '#be9fff'];

  const baseAct = (name, start, end, content, extra = {}) => ({
    name, start: snap(start), end: snap(end), content, media: '', color: '#ffffff', fit: 'contain',
    fadeIn: 0, fadeOut: 0, offset: 0, speed: 1, motion: [], ...extra,
  });

  // Free time at or after `from`: [start, end] with end limited by the next act, the show and `max` length.
  function freeSlot(acts, from, duration, max) {
    let start = snap(Math.max(0, from));
    for (const act of acts) if (act.end > start + EPS && act.start <= start + EPS) start = act.end;
    if (start >= duration - .09) return null;
    const next = acts.find(act => act.start > start + EPS);
    const end = Math.min(duration, next ? next.start : duration, start + max);
    return end - start >= .1 ? [start, snap(end)] : null;
  }

  const halfOf = length => Math.floor(length * 50 + 1e-6) / 100;     // rounded down: two fades must fit in the act

  function buildAct(id, {playhead = 0, duration, acts = [], selectedStart = null, color = '#ffffff'}) {
    if (acts.length >= MAX_ACTS) return {error: 'This zone already has the maximum number of acts.'};
    const stamp = () => acts.length + 1;
    const where = (max, from = playhead) => freeSlot(acts, from, duration, max) || freeSlot(acts, 0, duration, max);
    const none = {error: 'No free time at the playhead. Move the playhead to a gap or make the show longer.'};
    let act;
    const media = fullMedia({acts}, duration);
    if (media && (id === 'fade-in' || id === 'fade-out')) {          // it leaves no free time: it fades itself
      const [key, other] = id === 'fade-in' ? ['fadeIn', 'fadeOut'] : ['fadeOut', 'fadeIn'];
      act = {...media, [key]: Math.min(2, Math.floor((duration - media[other]) * 100 + 1e-6) / 100)};
      return {acts: [act], select: act.start, act};
    }
    if (id === 'fade-in') {
      const slot = where(2); if (!slot) return none;
      const length = slot[1] - slot[0];
      act = baseAct('Fade in', slot[0], slot[1], 'black', {fadeOut: snap(length)});
    } else if (id === 'fade-out') {
      const slot = where(1e9); if (!slot) return none;
      act = baseAct('Fade out', slot[0], slot[1], 'black', {fadeIn: snap(Math.min(2, slot[1] - slot[0]))});
    } else if (id === 'show' || id === 'outline') {
      const slot = where(4); if (!slot) return none;
      const fade = Math.min(.5, halfOf(slot[1] - slot[0]));
      act = baseAct(id === 'show' ? 'Show ' + stamp() : 'Outline ' + stamp(), slot[0], slot[1],
        id === 'show' ? 'solid' : 'outline', {color, fadeIn: fade, fadeOut: fade,
          ...(id === 'outline' ? {outline: {...ZONE_NEON}} : {})});
    } else if (id === 'dark') {
      const slot = where(2); if (!slot) return none;
      const fade = Math.min(.3, halfOf(slot[1] - slot[0]));
      act = baseAct('Dark', slot[0], slot[1], 'black', {fadeIn: fade, fadeOut: fade});
    } else if (id === 'crossfade') {
      if (!acts.length) return {error: 'Add an act first, then cross-fade into the next one.'};
      const before = acts.find(item => item.start === selectedStart) ||
        acts.filter(item => item.end <= playhead + EPS).pop() || acts[acts.length - 1];
      const slot = freeSlot(acts, before.end, duration, 4);
      if (!slot || Math.abs(slot[0] - before.end) > EPS) return {error: 'There is no free time right after that act.'};
      const length = slot[1] - slot[0];
      const tint = ACCENTS.find(accent => accent !== before.color) || ACCENTS[0];
      act = baseAct('Cross-fade ' + stamp(), slot[0], slot[1], 'solid',
        {color: tint, crossfade: snap(Math.min(1, length / 2))});
    } else return {error: 'Unknown preset.'};
    return {acts: [...acts, act].sort((a, b) => a.start - b.start), select: act.start, act};
  }

  const ZONE_NEON = {style: 'chase', width: 4, halo: 20, glow: .65, pulse: .9, speed: .45, length: .22, phase: 0, count: 8, hold: .1};

  // Re-fit an act after its times changed: shrink fades and drop motion keys that fall outside, keep crossfades only
  // while the act still touches the previous one.
  function fitAct(act, previous) {
    const length = act.end - act.start;
    let crossfade = act.crossfade || 0;
    if (crossfade && (!previous || Math.abs(act.start - previous.end) > 1e-6)) crossfade = 0;
    crossfade = Math.min(crossfade, length);
    let fadeIn = Math.min(act.fadeIn, length);
    let fadeOut = Math.min(act.fadeOut, length);
    if (Math.max(fadeIn, crossfade) + fadeOut > length + EPS) {
      fadeOut = Math.max(0, length - Math.max(fadeIn, crossfade));
      if (Math.max(fadeIn, crossfade) + fadeOut > length + EPS) { fadeIn = Math.min(fadeIn, length); crossfade = Math.min(crossfade, length); }
    }
    const next = {...act, fadeIn: snap(fadeIn), fadeOut: snap(fadeOut),
      motion: act.motion.filter(key => key.t <= length + EPS)};
    if (crossfade) next.crossfade = snap(crossfade); else delete next.crossfade;
    return next;
  }

  // Drag an act bar: mode 'move' keeps its length, 'start' / 'end' resize it. Times are clamped between the
  // neighbours and the show, and rounded to `step` seconds. Returns {acts, select} or null when nothing changes.
  function dragAct(acts, index, mode, time, duration, step = .05, minLength = .1) {
    const act = acts[index];
    if (!act) return null;
    const before = acts[index - 1], after = acts[index + 1];
    const lo = before ? before.end : 0, hi = after ? after.start : duration;
    const round1 = value => Math.round(value / step) * step;
    let start = act.start, end = act.end;
    if (mode === 'move') {
      const length = act.end - act.start;
      start = clamp(round1(time), lo, hi - length);
      end = start + length;
    } else if (mode === 'start') start = clamp(round1(time), lo, act.end - minLength);
    else end = clamp(round1(time), act.start + minLength, hi);
    start = snap(start); end = snap(end);
    if (start === act.start && end === act.end) return null;
    const next = acts.slice();
    next[index] = fitAct({...act, start, end}, before);
    if (after && after.crossfade) next[index + 1] = fitAct(after, next[index]);
    return {acts: next, select: start};
  }

  // ---- a clip or a picture for the whole show ----
  const MIN_SHOW = 10, MEDIA_SHOW = 60;

  // The act of a zone that shows one clip or picture from the start of the show to its end, or null.
  function fullMedia(zone, duration) {
    const acts = zone.acts || [], act = acts[0];
    return acts.length === 1 && (act.content === 'video' || act.content === 'image') &&
      act.start === 0 && Math.abs(act.end - duration) < 1e-6 ? act : null;
  }

  // The clip or picture a zone is made of, whatever its times: every act shows that one, over black. Or null.
  function soleMedia(zone) {
    const acts = zone.acts || [], act = acts[0];
    return act && zone.mode === 'color' && zone.color === '#000000' && ['video', 'image'].includes(act.content) &&
      acts.every(other => other.content === act.content && other.media === act.media) ? act : null;
  }

  // The same zone with another clip or picture at the same times.
  const swapMedia = (zone, item) => ({...zone, acts: zone.acts.map(act =>
    ({...act, name: item.label.slice(0, 48).trim() || 'Media', content: item.content, media: item.media}))});

  // The zone showing `item` for the whole show, over black so that nothing lights around or through the picture.
  function setMedia(zone, item, duration) {
    const act = baseAct(item.label.slice(0, 48).trim() || 'Media', 0, duration, item.content,
      {media: item.media, fit: fullMedia(zone, duration)?.fit || 'cover'});
    return {...zone, mode: 'color', color: '#000000', shader: '', outline: undefined, acts: [{...act, end: duration}]};
  }

  function withMedia(zone, item, playhead, duration) {
    if (zone.mode === 'mask') return {error: 'A mask stays dark. Choose a lit zone.'};
    const acts = zone.acts || [];
    if (item.content === 'shader') return {...zone, mode:'shader', shader:item.media, outline:undefined};
    if (!acts.length || fullMedia(zone, duration)) return setMedia(zone, item, duration);
    const slot = freeSlot(acts, playhead, duration, duration);
    if (!slot || acts.length >= MAX_ACTS) {
      return {error: `No free time left on this zone. Press the ${item.content === 'video' ? 'Video' : 'Image'} card ` +
        'to replace its acts, or edit them in Animate.'};
    }
    const act = baseAct(item.label.slice(0,48), slot[0], slot[1], item.content, {media:item.media, fit:'cover'});
    return {...zone, acts:[...acts, act].sort((a,b) => a.start-b.start)};
  }

  // Whole-show clips and pictures follow a new show length instead of ending early or forbidding a shorter show.
  const stretchMedia = (zones, from, to) => zones.map(zone =>
    fullMedia(zone, from) && from !== to ? {...zone, acts: [{...fitAct({...zone.acts[0], end: to}), end: to}]} : zone);
  const stretchOutputs = (outputs, from, to) => outputs.map(output =>
    output.zones ? {...output, zones: stretchMedia(output.zones, from, to)} : output);

  // The show length to set along with a clip or picture of `seconds`, or null to leave the show as it is: only a very
  // short show in which nothing is timed yet grows.
  function mediaShowLength(show, seconds = 0) {
    const timed = show.song || show.tracks?.length || show.projectionCues?.length ||
      (show.outputs || []).some(output => (output.zones || []).some(zone => zone.keys?.length ||
        zone.frame?.times?.length || (zone.acts?.length && !fullMedia(zone, show.duration))));
    return show.duration < MIN_SHOW && !timed ?
      Math.min(86400, Math.max(MEDIA_SHOW, Math.ceil(seconds || 0))) : null;
  }

  // 'upload_team_photo_1a2b3c4d' -> 'team photo'; 'waves.mp4' -> 'waves'.
  const mediaLabel = media => media.startsWith('upload_') ?
    media.slice(7).replace(/_[0-9a-f]{8}$/, '').replace(/_/g, ' ') : media.replace(/\.mp4$/i, '');

  // Light, good looking shaders for a zone that gets its first one.
  const SHADER_PICKS = ['plasma_clasico', 'aurora_de_tinta', 'arrecife_fotonico', 'marea_de_mercurio'];
  const defaultShader = items => SHADER_PICKS.find(id => items.some(item => item.id === id)) ||
    (items.find(item => item.cost === 'low') || items[0])?.id || 'neon';

  // Span the scene across the enabled "Main picture" zones. Keep unrelated surfaces untouched.
  function distribute(zones) {
    const group = zones.filter(z => z.enabled && z.mode === 'scene');
    if (group.length < 2) return null;
    const box = boundsOf(group.flatMap(z => z.points));
    const dx = box.right - box.left, dy = box.bottom - box.top;
    return zones.map(zone => {
      const index = group.indexOf(zone);
      if (index < 0) return zone;
      const b = boundsOf(zone.points);
      const x = (b.left-box.left)/dx, y = (b.top-box.top)/dy;
      return {...zone, source:{x, y, w:Math.min(1-x, (b.right-b.left)/dx), h:Math.min(1-y, (b.bottom-b.top)/dy)}};
    });
  }

  const api = {
    withMedia, distribute, fullMedia, soleMedia, swapMedia, setMedia, stretchMedia, stretchOutputs, mediaShowLength, mediaLabel, defaultShader,
    videoFits,
    SHAPES, PRESETS, SHADER_LIMIT, SHADER_FULL, MAX_ZONES, ZONE_NEON, shapePoints, boundsOf, areaOf, uniqueName, duplicateZone,
    moveZone, kindOf, alike, useOn, budget, buildAct, dragAct, fitAct, freeSlot, valid, convexQuad, homography, splitQuad, splitZone, GRIDS,
    weldPeers, moveCorner, resizeBox, ripple, rippleGroup, rippleRanks, RIPPLE_ORDERS,
  };
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.ZoneLogic = api;
})();
