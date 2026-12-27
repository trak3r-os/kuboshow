// The bodies a creature can have, and how a drawing is put together: base, paint inside the outline, details,
// faces, and a thick outline round it all. Used by the phone page (/draw) and by tools/make_creatures.py, which
// draws the desk's own creatures with it, so guests' and ours look alike. Everything is in a 512 x 512 space;
// bodies keep 40 px clear of the edges (10 px of the 128 px picture the desk receives).
const CreatureShapes = (() => {
  'use strict';
  const SIZE = 512, INK = '#1b1c33', PAPER = '#fdf6e8', LINE = 13;

  const mirror = d => ({ d, mirror: true });
  // A wavy ribbon hanging from (x, y): the tentacles of the jellyfish.
  function ribbon(x, y, length, wave, width, side) {
    const left = [], right = [];
    for (let i = 0; i <= 14; i++) {
      const t = i / 14, cx = x + Math.sin(t * Math.PI * 2.3) * wave * side * (0.3 + t), w = width * (1 - 0.6 * t);
      left.push((cx - w).toFixed(1) + ' ' + (y + t * length).toFixed(1));
      right.unshift((cx + w).toFixed(1) + ' ' + (y + t * length).toFixed(1));
    }
    return 'M ' + left.join(' L ') + ' L ' + right.join(' L ') + ' Z';
  }

  const KINDS = {
    fish: {
      name: { en: 'Fish', es: 'Pez' },
      outline: [
        'M 176 156 C 196 96 270 66 330 92 C 322 118 316 136 314 152 Z',
        'M 222 362 C 214 420 262 450 320 436 C 304 410 300 388 304 364 Z',
        'M 468 254 C 448 172 370 132 286 136 C 208 140 156 188 128 226 C 104 194 82 164 48 146 C 58 188 66 224 86 256 '
        + 'C 66 288 58 324 48 366 C 82 348 104 318 128 286 C 156 326 208 372 286 376 C 370 380 448 336 468 254 Z'],
      details: [
        { d: 'M 344 162 C 306 214 306 298 344 350', width: 9, alpha: .45 },
        { d: 'M 66 184 L 116 240 M 62 256 L 112 256 M 66 328 L 116 272', width: 7, alpha: .35 },
        { d: 'M 282 272 C 246 270 208 300 208 340 C 250 342 286 320 298 290 Z', width: 9, alpha: .5, fill: '#ffffff55' }],
      eyes: [[390, 218, 38]], mouth: [430, 296, 46],
    },
    butterfly: {
      name: { en: 'Butterfly', es: 'Mariposa' },
      outline: [
        mirror('M 246 236 C 210 110 112 48 66 92 C 22 142 66 270 246 282 Z'),
        mirror('M 246 280 C 160 268 76 298 82 376 C 96 456 208 456 250 340 Z'),
        'M 256 176 C 286 176 290 232 286 300 C 282 370 272 404 256 404 C 240 404 230 370 226 300 C 222 232 226 176 256 176 Z',
        'M 256 116 C 286 116 304 138 304 164 C 304 192 282 208 256 208 C 230 208 208 192 208 164 C 208 138 226 116 256 116 Z'],
      details: [
        { d: 'M 236 124 C 222 86 196 66 168 68 M 276 124 C 290 86 316 66 344 68', width: 10, alpha: 1 },
        { d: 'M 168 68 m -13 0 a 13 13 0 1 0 26 0 a 13 13 0 1 0 -26 0 M 344 68 m -13 0 a 13 13 0 1 0 26 0 a 13 13 0 1 0 -26 0',
          width: 8, alpha: 1, fill: INK },
        { d: 'M 232 262 C 248 270 264 270 280 262 M 232 304 C 248 312 264 312 280 304 M 236 346 C 248 352 264 352 276 346', width: 7, alpha: .5 }],
      eyes: [[238, 156, 17], [274, 156, 17]], mouth: [256, 186, 30],
    },
    bird: {
      name: { en: 'Bird', es: 'Pájaro' },
      outline: [
        mirror('M 200 232 C 152 158 88 128 44 148 C 64 164 74 180 70 196 C 94 194 112 210 110 232 C 136 230 156 248 154 270 '
          + 'C 172 270 190 290 210 310 Z'),
        'M 226 386 L 186 452 L 236 438 L 256 468 L 276 438 L 326 452 L 286 386 Z',
        'M 238 178 C 226 128 250 112 258 150 C 268 108 300 118 280 154 C 306 130 322 156 296 186 Z',
        'M 256 160 C 324 160 356 224 352 296 C 348 376 308 410 256 410 C 204 410 164 376 160 296 C 156 224 188 160 256 160 Z'],
      details: [
        { d: 'M 228 282 C 244 272 268 272 284 282 L 256 318 Z', width: 8, alpha: 1, fill: '#ffa51f' },
        { d: 'M 208 344 C 236 362 276 362 304 344 M 224 372 C 244 384 268 384 288 372', width: 7, alpha: .35 }],
      eyes: [[220, 232, 34], [292, 232, 34]], mouth: [256, 338, 44],
    },
    jellyfish: {
      name: { en: 'Jellyfish', es: 'Medusa' },
      outline: [
        ribbon(146, 240, 196, 18, 15, 1), ribbon(202, 248, 224, 14, 17, -1), ribbon(256, 250, 210, 20, 17, 1),
        ribbon(312, 248, 224, 14, 17, -1), ribbon(366, 240, 196, 18, 15, 1),
        'M 92 244 C 80 130 160 52 256 52 C 352 52 432 130 420 244 C 420 272 390 278 374 258 C 356 286 322 286 312 262 '
        + 'C 296 290 268 290 256 268 C 244 290 216 290 200 262 C 190 286 156 286 138 258 C 122 278 92 272 92 244 Z'],
      details: [
        { d: 'M 138 164 C 148 112 190 88 222 84', width: 16, alpha: .55, color: '#ffffff' },
        { d: 'M 108 228 C 170 250 342 250 404 228', width: 7, alpha: .3 }],
      eyes: [[212, 164, 30], [300, 164, 30]], mouth: [256, 212, 46],
    },
    monster: {
      name: { en: 'Monster', es: 'Monstruo' },
      outline: [
        mirror('M 152 174 C 124 136 108 92 122 52 C 148 86 190 106 210 128 Z'),
        mirror('M 130 256 C 80 244 44 280 46 332 C 62 322 76 320 86 326 C 80 338 84 352 96 358 C 102 338 116 322 142 322 Z'),
        mirror('M 176 380 C 176 420 170 434 136 444 C 126 470 160 470 188 468 C 214 468 232 462 228 442 C 222 430 224 412 228 396 Z'),
        'M 256 112 C 366 112 416 206 408 306 C 402 386 356 410 256 410 C 156 410 110 386 104 306 C 96 206 146 112 256 112 Z'],
      details: [
        { d: 'M 256 268 C 326 268 352 312 346 350 C 338 390 300 398 256 398 C 212 398 174 390 166 350 C 160 312 186 268 256 268 Z',
          width: 0, alpha: 0, fill: '#ffffff38' },
        { d: 'M 150 446 L 150 466 M 182 448 L 182 468 M 330 448 L 330 468 M 362 446 L 362 466', width: 6, alpha: .6 }],
      eyes: [[210, 208, 40], [302, 208, 40]], mouth: [256, 318, 96],
    },
    rocket: {
      name: { en: 'Rocket', es: 'Cohete' },
      outline: [
        mirror('M 184 268 C 116 296 88 360 90 456 C 126 420 158 402 194 392 Z'),
        'M 204 386 L 188 446 C 222 432 290 432 324 446 L 308 386 Z',
        'M 256 42 C 326 94 352 180 348 280 C 346 330 338 368 330 398 C 290 408 222 408 182 398 C 174 368 166 330 164 280 '
        + 'C 160 180 186 94 256 42 Z'],
      details: [
        { d: 'M 256 196 m -66 0 a 66 66 0 1 0 132 0 a 66 66 0 1 0 -132 0', width: 12, alpha: 1, fill: '#9fe7ff66' },
        { d: 'M 188 116 C 230 130 282 130 324 116', width: 10, alpha: .8 },
        { d: 'M 170 334 C 220 350 292 350 342 334', width: 10, alpha: .5 },
        { d: 'M 256 330 L 256 392', width: 12, alpha: .8 }],
      eyes: [[232, 190, 24], [280, 190, 24]], mouth: [256, 232, 44],
    },
    blank: { name: { en: 'Blank', es: 'En blanco' }, outline: [], details: [], eyes: [], mouth: [256, 320, 90] },
  };
  const ORDER = ['fish', 'butterfly', 'bird', 'jellyfish', 'monster', 'rocket', 'blank'];

  // ---- paths ----
  const paths = new Map();
  function pieces(kind) {
    if (!paths.has(kind)) {
      paths.set(kind, KINDS[kind].outline.flatMap(part => {
        if (typeof part === 'string') return [new Path2D(part)];
        const flipped = new Path2D();
        flipped.addPath(new Path2D(part.d), new DOMMatrix([-1, 0, 0, 1, SIZE, 0]));
        return [new Path2D(part.d), flipped];
      }));
    }
    return paths.get(kind);
  }
  function fillAll(g, kind) { for (const p of pieces(kind)) g.fill(p); }
  function inside(g, kind, x, y) { return kind === 'blank' || pieces(kind).some(p => g.isPointInPath(p, x, y)); }

  // ---- faces ----
  const STICKERS = {
    eye: ['round', 'sleepy', 'lashes', 'cross'],
    mouth: ['smile', 'teeth', 'oh', 'fangs'],
  };
  function circle(g, x, y, r, fill, stroke, width) {
    g.beginPath(); g.arc(x, y, r, 0, 7);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = width; g.stroke(); }
  }
  // One sticker: {type: 'round', x, y, r}; for a mouth, r is its width.
  function sticker(g, s) {
    const { type, x, y } = s, r = s.r;
    g.save(); g.lineCap = 'round'; g.lineJoin = 'round';
    if (type === 'round' || type === 'lashes') {
      circle(g, x, y, r, '#ffffff', INK, Math.max(6, r * .2));
      circle(g, x + r * .16, y + r * .1, r * .58, INK);
      circle(g, x + r * .36, y - r * .18, r * .22, '#ffffff');
      circle(g, x - r * .08, y + r * .34, r * .1, '#ffffff');
      if (type === 'lashes') {
        g.strokeStyle = INK; g.lineWidth = Math.max(5, r * .18); g.beginPath();
        for (const a of [-2.3, -1.57, -.84]) { g.moveTo(x + Math.cos(a) * r, y + Math.sin(a) * r); g.lineTo(x + Math.cos(a) * r * 1.5, y + Math.sin(a) * r * 1.5); }
        g.stroke();
      }
    } else if (type === 'sleepy') {
      circle(g, x, y, r, '#ffffff', INK, Math.max(6, r * .2));
      circle(g, x + r * .1, y + r * .3, r * .46, INK);
      g.fillStyle = '#c9b8e8'; g.beginPath(); g.arc(x, y, r, Math.PI, 0); g.closePath(); g.fill();
      g.strokeStyle = INK; g.lineWidth = Math.max(6, r * .2); g.beginPath(); g.moveTo(x - r, y); g.lineTo(x + r, y); g.stroke();
    } else if (type === 'cross') {                 // a happy, closed eye
      g.strokeStyle = INK; g.lineWidth = Math.max(9, r * .34); g.beginPath();
      g.moveTo(x - r * .8, y + r * .3); g.quadraticCurveTo(x, y - r * .9, x + r * .8, y + r * .3); g.stroke();
    } else if (type === 'smile') {
      g.strokeStyle = INK; g.lineWidth = Math.max(8, r * .16); g.beginPath();
      g.moveTo(x - r / 2, y - r * .12); g.quadraticCurveTo(x, y + r * .42, x + r / 2, y - r * .12); g.stroke();
    } else if (type === 'teeth' || type === 'fangs') {
      const lips = new Path2D();       // a path of its own: the tongue and teeth replace the canvas's current one
      lips.moveTo(x - r / 2, y - r * .16); lips.lineTo(x + r / 2, y - r * .16);
      lips.bezierCurveTo(x + r * .46, y + r * .52, x - r * .46, y + r * .52, x - r / 2, y - r * .16); lips.closePath();
      g.fillStyle = '#7a1f3d'; g.fill(lips);
      g.save(); g.clip(lips);
      circle(g, x, y + r * .42, r * .26, '#ff6f91');
      g.fillStyle = '#fff';
      if (type === 'teeth') g.fillRect(x - r * .4, y - r * .2, r * .8, r * .2);
      else for (const side of [-1, 1]) {
        g.beginPath(); g.moveTo(x + side * r * .34, y - r * .2); g.lineTo(x + side * r * .14, y - r * .2);
        g.lineTo(x + side * r * .24, y + r * .16); g.fill();
      }
      g.restore();
      g.strokeStyle = INK; g.lineWidth = Math.max(7, r * .11); g.stroke(lips);
    } else if (type === 'oh') {
      g.beginPath(); g.ellipse(x, y + r * .08, r * .2, r * .27, 0, 0, 7); g.fillStyle = '#7a1f3d'; g.fill();
      g.strokeStyle = INK; g.lineWidth = Math.max(7, r * .11); g.stroke();
    }
    g.restore();
  }
  const defaultFaces = kind => [
    ...KINDS[kind].eyes.map(([x, y, r]) => ({ type: 'round', x, y, r })),
    ...(kind === 'blank' || kind === 'bird' ? [] : [{ type: 'smile', x: KINDS[kind].mouth[0], y: KINDS[kind].mouth[1], r: KINDS[kind].mouth[2] }]),
  ];

  function makeCanvas(w = SIZE, h = w) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
  let scratch = null, edge = null;

  // The finished creature, drawn into `out` (512 x 512) from the paint layer and the faces.
  function compose(out, kind, paint, faces) {
    const g = out.getContext('2d');
    scratch ||= makeCanvas(); edge ||= makeCanvas();
    const s = scratch.getContext('2d');
    g.clearRect(0, 0, SIZE, SIZE);
    s.globalCompositeOperation = 'source-over';
    s.clearRect(0, 0, SIZE, SIZE);
    const shape = KINDS[kind];
    if (kind === 'blank') {
      // A free drawing gets a sticker's edge: a white rim and a thin dark line round whatever was painted.
      const e = edge.getContext('2d');
      for (const [radius, colour] of [[17, INK], [11, '#ffffff']]) {
        e.globalCompositeOperation = 'source-over';
        e.clearRect(0, 0, SIZE, SIZE);
        for (let i = 0; i < 16; i++) e.drawImage(paint, Math.cos(i * Math.PI / 8) * radius, Math.sin(i * Math.PI / 8) * radius);
        e.globalCompositeOperation = 'source-in';
        e.fillStyle = colour; e.fillRect(0, 0, SIZE, SIZE);
        g.drawImage(edge, 0, 0);
      }
      g.drawImage(paint, 0, 0);
    } else {
      g.save(); g.lineJoin = 'round'; g.lineCap = 'round'; g.strokeStyle = INK; g.lineWidth = LINE * 2;
      for (const p of pieces(kind)) g.stroke(p);
      g.restore();
      // Every piece: base and paint clipped to it, then its own seam, so that fins and wings read apart.
      for (const p of pieces(kind)) {
        g.save(); g.clip(p);
        g.fillStyle = PAPER; g.fillRect(0, 0, SIZE, SIZE);
        g.drawImage(paint, 0, 0);
        g.restore();
        g.save(); g.strokeStyle = INK; g.globalAlpha = .5; g.lineWidth = 7; g.lineJoin = 'round'; g.stroke(p); g.restore();
      }
      for (const d of shape.details) {
        const p = new Path2D(d.d);
        if (d.fill) { g.fillStyle = d.fill; g.fill(p); }
        if (d.width) {
          g.save(); g.globalAlpha = d.alpha; g.strokeStyle = d.color || INK; g.lineWidth = d.width; g.lineCap = 'round';
          g.stroke(p); g.restore();
        }
      }
      // A little volume: light from above, shade below, only on the body.
      s.clearRect(0, 0, SIZE, SIZE);
      s.fillStyle = '#000'; fillAll(s, kind);
      s.globalCompositeOperation = 'source-in';
      const shade = s.createLinearGradient(0, 40, 0, 470);
      shade.addColorStop(0, 'rgba(255,255,255,.26)'); shade.addColorStop(.45, 'rgba(255,255,255,0)');
      shade.addColorStop(1, 'rgba(30,10,70,.30)');
      s.fillStyle = shade; s.fillRect(0, 0, SIZE, SIZE);
      s.globalCompositeOperation = 'source-over';
      g.drawImage(scratch, 0, 0);
    }
    for (const f of faces) sticker(g, f);
    return out;
  }

  // The 128 x 128 picture the desk receives.
  function shrink(full) {
    let from = full;
    for (const size of [256, 128]) {
      const c = makeCanvas(size), g = c.getContext('2d');
      g.imageSmoothingQuality = 'high';
      g.drawImage(from, 0, 0, size, size);
      from = c;
    }
    return from;
  }

  // ---- how it moves, on the phone's little preview ----
  // Draws `art` (a composed canvas) moving like its kind into a w x h context at time t (seconds).
  function animate(g, kind, art, w, h, t, boost = 0) {
    g.clearRect(0, 0, w, h);
    const size = Math.min(w, h) * .94, k = size / SIZE;
    g.save();
    g.translate(w / 2, h / 2);
    if (boost > 0) g.rotate((1 - boost) * Math.PI * 2);
    const slices = 28, step = SIZE / slices;
    if (kind === 'fish') {
      g.translate(Math.sin(t * .9) * w * .03, Math.sin(t * 1.7) * h * .03);
      for (let i = 0; i < slices; i++) {
        const u = (i + .5) / slices, bend = Math.sin(t * 7 - u * 5) * .05 * size * Math.pow(1 - u, 1.3);
        g.drawImage(art, i * step, 0, step + 1, SIZE, -size / 2 + i * step * k, -size / 2 + bend, step * k + 1, size);
      }
    } else if (kind === 'butterfly' || kind === 'bird') {
      const flap = Math.sin(t * (kind === 'bird' ? 6 : 9));
      g.translate(0, -flap * h * .03);
      for (let i = 0; i < slices; i++) {
        const u = (i + .5) / slices - .5, out = Math.max(0, Math.abs(u) - .07);
        const fold = kind === 'butterfly' ? .62 + .38 * Math.abs(Math.cos(t * 4.5)) : 1;
        const x = Math.sign(u) * (Math.min(Math.abs(u), .07) + out * fold) * size;
        const lift = kind === 'bird' ? -out * flap * .55 * size : -out * (1 - fold) * .5 * size;
        g.drawImage(art, i * step, 0, step + 1, SIZE, x - step * k / 2, -size / 2 + lift, step * k * (out ? fold : 1) + 1, size);
      }
    } else if (kind === 'jellyfish') {
      const c = Math.sin(t * 3.2);
      g.translate(0, -c * h * .035);
      for (let i = 0; i < slices; i++) {
        const v = (i + .5) / slices, low = Math.max(0, v - .5) * 2;
        const sway = Math.sin(t * 4 - v * 9) * .045 * size * low, wide = 1 - .13 * c * (1 - low);
        g.drawImage(art, 0, i * step, SIZE, step + 1, -size * wide / 2 + sway, -size / 2 + i * step * k, size * wide, step * k + 1);
      }
    } else if (kind === 'monster') {
      const hop = Math.abs(Math.sin(t * 3)), squash = Math.max(0, .25 - hop) * .7;
      g.translate(0, size / 2 - hop * h * .1);
      g.scale(1 + squash, 1 - squash);
      g.drawImage(art, -size / 2, -size, size, size);
    } else {
      g.translate(Math.sin(t * 1.3) * w * .03, Math.sin(t * 2.1) * h * .04);
      g.rotate(Math.sin(t * 1.6) * (kind === 'rocket' ? .25 : .1));
      g.drawImage(art, -size / 2, -size / 2, size, size);
    }
    g.restore();
  }

  return { SIZE, INK, PAPER, KINDS, ORDER, STICKERS, pieces, fillAll, inside, sticker, defaultFaces, compose, shrink, animate, makeCanvas };
})();
