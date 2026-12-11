/* anim_presets.js — pure logic: keyframes for animation presets (no DOM, no App).
   Browser: global `AnimPresets`. Node: module.exports (see ui/test/anim_presets.test.js).
   The output follows what model.py validates for a track: keys sorted by strictly increasing `t` (>= 0, <= the
   show duration), `value` inside the control's spec, curve "linear" or "hold", at most 256 keys per track. */
(function (root) {
  'use strict';
  const MAX_KEYS = 256, MIN_CYCLE = 0.1, MIN_SLOT = 0.05;
  const r3 = t => Math.round(t * 1000) / 1000;
  const r4 = v => Math.round(v * 1e4) / 1e4;

  /* number: applies to numeric controls; discrete: to option lists and on/off switches. */
  const PRESETS = [
    { id: 'fadeIn', label: 'Fade in', hint: 'Rises from the low value to the high value.', number: true, discrete: false, cyclic: false, defaults: { repeats: 1 } },
    { id: 'fadeOut', label: 'Fade out', hint: 'Falls from the high value to the low value.', number: true, discrete: false, cyclic: false, defaults: { repeats: 1 } },
    { id: 'ramp', label: 'Ramp', hint: 'Goes from one value to another. Put the larger value first to go downwards.', number: true, discrete: false, cyclic: false, defaults: { repeats: 1 } },
    { id: 'pulse', label: 'Pulse', hint: 'A quick rise and a slower fall, again and again.', number: true, discrete: false, cyclic: true, defaults: { repeats: 8 } },
    { id: 'wave', label: 'Wave', hint: 'A smooth up-and-down swing (sine).', number: true, discrete: false, cyclic: true, defaults: { repeats: 4 } },
    { id: 'sawtooth', label: 'Sawtooth', hint: 'Rises slowly, then snaps back to the start.', number: true, discrete: false, cyclic: true, defaults: { repeats: 4 } },
    { id: 'bounce', label: 'Bounce', hint: 'Goes up and comes back down at the same speed (ping-pong).', number: true, discrete: true, cyclic: true, defaults: { repeats: 4 } },
    { id: 'steps', label: 'Steps', hint: 'Climbs in a few equal levels, like a staircase.', number: true, discrete: false, cyclic: true, extra: 'levels', defaults: { repeats: 1, levels: 5 } },
    { id: 'random', label: 'Random', hint: 'Wanders to random values. The same seed always gives the same result.', number: true, discrete: true, cyclic: false, extra: 'points', defaults: { repeats: 1, points: 8 } },
    { id: 'blink', label: 'Blink', hint: 'Switches between the two values on a steady beat.', number: true, discrete: true, cyclic: true, defaults: { repeats: 8 } },
    { id: 'cycle', label: 'Step through', hint: 'Goes through the options one by one, each for the same time.', number: false, discrete: true, cyclic: true, defaults: { repeats: 1 } },
    { id: 'hold', label: 'Hold', hint: 'Keeps one value for the whole stretch.', number: true, discrete: true, cyclic: false, defaults: { repeats: 1 } },
  ];
  const byId = Object.fromEntries(PRESETS.map(p => [p.id, p]));

  /* 'number' | 'discrete' | null (text controls cannot be animated). */
  const kindOf = spec => !spec ? null
    : spec.type === 'number' ? 'number'
      : spec.type === 'bool' || (spec.type === 'enum' && Array.isArray(spec.options) && spec.options.length) ? 'discrete' : null;
  const presetsFor = spec => { const k = kindOf(spec); return k ? PRESETS.filter(p => p[k]) : []; };
  const optionsOf = spec => spec.type === 'bool' ? [false, true] : spec.options;

  /* Same random sequence everywhere for the same seed (mulberry32). */
  function rng(seed) {
    let a = (Math.floor(+seed) >>> 0) || 1;
    return () => {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* Knots of one cycle as {p: 0..1 position inside the cycle, f: 0..1 between low and high, c: curve},
     plus the closing value `end` used after the last cycle. */
  function cycleShape(id, o) {
    switch (id) {
      case 'fadeIn': case 'ramp': return { knots: [{ p: 0, f: 0, c: 'linear' }], end: { f: 1, c: 'linear' } };
      case 'fadeOut': return { knots: [{ p: 0, f: 1, c: 'linear' }], end: { f: 0, c: 'linear' } };
      case 'pulse': return { knots: [{ p: 0, f: 0, c: 'linear' }, { p: 0.15, f: 1, c: 'linear' }], end: { f: 0, c: 'linear' } };
      case 'bounce': return { knots: [{ p: 0, f: 0, c: 'linear' }, { p: 0.5, f: 1, c: 'linear' }], end: { f: 0, c: 'linear' } };
      case 'sawtooth': return { knots: [{ p: 0, f: 0, c: 'linear' }, { p: 0.98, f: 1, c: 'hold' }], end: { f: 0, c: 'linear' } };
      case 'blink': return { knots: [{ p: 0, f: 0, c: 'hold' }, { p: 0.5, f: 1, c: 'hold' }], end: { f: 0, c: 'hold' } };
      case 'wave': {
        const n = o.pointsPerCycle, knots = [];
        for (let i = 0; i < n; i++) knots.push({ p: i / n, f: (1 - Math.cos(2 * Math.PI * i / n)) / 2, c: 'linear' });
        return { knots, end: { f: 0, c: 'linear' } };
      }
      case 'steps': {
        const L = o.levels, knots = [];
        for (let i = 0; i < L; i++) knots.push({ p: i / L, f: i / (L - 1), c: 'hold' });
        return { knots, end: { f: 1, c: 'hold' } };
      }
      default: throw new Error('No cycle shape for ' + id);
    }
  }

  /* Orders the keys, rounds the times, drops repeated times and keeps everything inside [start, end]. */
  function finish(keys, start, end) {
    const out = [];
    for (const k of keys) {
      const t = r3(Math.min(Math.max(k.t, start), end));
      if (out.length && t <= out[out.length - 1].t) continue;
      out.push({ t, value: k.value, curve: k.curve });
    }
    return out;
  }

  function numberKeys(preset, o, start, length, end, warnings) {
    const { spec } = o, lo = spec.min, hi = spec.max;
    const clampV = v => Math.min(hi, Math.max(lo, r4(v)));
    let low = clampV(Number.isFinite(+o.low) ? +o.low : lo), high = clampV(Number.isFinite(+o.high) ? +o.high : hi);
    const at = f => low + (high - low) * f;
    if (preset.id === 'hold') {
      return { keys: finish([{ t: start, value: clampV(low), curve: 'linear' }, { t: end, value: clampV(low), curve: 'linear' }], start, end), repeats: 1 };
    }
    if (preset.id === 'random') {
      const points = Math.min(MAX_KEYS - 1, Math.max(2, Math.round(o.points || preset.defaults.points)));
      const rnd = rng(o.seed == null ? 1 : o.seed), smooth = o.smooth !== false;
      const fs = []; let f = rnd();
      for (let i = 0; i < points; i++) {
        fs.push(f);
        f += (rnd() - 0.5) * 0.8;                       // reflect at the edges instead of sticking to them
        if (f < 0) f = -f; if (f > 1) f = 2 - f; f = Math.min(1, Math.max(0, f));
      }
      const keys = fs.map((v, i) => ({ t: start + (smooth ? i * length / (points - 1) : i * length / points), value: clampV(at(v)), curve: smooth ? 'linear' : 'hold' }));
      if (!smooth) keys.push({ t: end, value: keys[keys.length - 1].value, curve: 'hold' });
      return { keys: finish(keys, start, end), repeats: 1 };
    }
    let R = preset.cyclic ? Math.max(1, Math.round(o.repeats || preset.defaults.repeats)) : 1;
    const maxByTime = Math.max(1, Math.floor(length / MIN_CYCLE + 1e-9));
    if (R > maxByTime) { R = maxByTime; warnings.push('Too many repeats for this length; reduced to ' + R); }
    const shapeOpts = {
      pointsPerCycle: 12, levels: Math.min(64, Math.max(2, Math.round(o.levels || preset.defaults.levels || 5))),
    };
    if (preset.id === 'wave') shapeOpts.pointsPerCycle = Math.max(4, Math.min(12, Math.floor((MAX_KEYS - 1) / R)));
    const shape = cycleShape(preset.id, shapeOpts);
    const maxR = Math.floor((MAX_KEYS - 1) / shape.knots.length);
    if (R > maxR) { R = maxR; warnings.push('Too many repeats for the key limit; reduced to ' + R); }
    const cycle = length / R, keys = [];
    for (let c = 0; c < R; c++) for (const k of shape.knots) keys.push({ t: start + (c + k.p) * cycle, value: clampV(at(k.f)), curve: k.c });
    keys.push({ t: end, value: clampV(at(shape.end.f)), curve: shape.end.c });
    return { keys: finish(keys, start, end), repeats: R };
  }

  function discreteKeys(preset, o, start, length, end, warnings) {
    const opts = optionsOf(o.spec), n = opts.length;
    const find = (v, d) => { const i = opts.indexOf(v); return i < 0 ? d : i; };
    const a = find(o.low, 0), b = find(o.high, n - 1);
    const dir = b >= a ? 1 : -1, span = Math.abs(b - a);
    const run = []; for (let i = 0; i <= span; i++) run.push(a + dir * i);
    let seq, closeIdx;
    switch (preset.id) {
      case 'hold': seq = [a]; closeIdx = a; break;
      case 'blink': seq = a === b ? [a] : [a, b]; closeIdx = a; break;
      case 'cycle': seq = run; closeIdx = run[run.length - 1]; break;
      case 'bounce': seq = run.concat(run.slice(1, -1).reverse()); closeIdx = a; break;
      case 'random': {
        const rnd = rng(o.seed == null ? 1 : o.seed), lo = Math.min(a, b), cnt = span + 1;
        const points = Math.min(MAX_KEYS - 1, Math.max(1, Math.round(o.points || preset.defaults.points)));
        seq = []; let last = -1;
        for (let i = 0; i < points; i++) {
          let v = lo + Math.floor(rnd() * cnt);
          if (cnt > 1 && v === last) v = lo + (v - lo + 1 + Math.floor(rnd() * (cnt - 1))) % cnt;   // never the same twice in a row
          seq.push(v); last = v;
        }
        closeIdx = seq[seq.length - 1]; break;
      }
      default: throw new Error(preset.label + ' does not apply to option controls');
    }
    if (seq.length > MAX_KEYS - 1) { seq = seq.slice(0, MAX_KEYS - 1); warnings.push('Only the first ' + seq.length + ' values fit'); }
    let R = preset.cyclic ? Math.max(1, Math.round(o.repeats || preset.defaults.repeats)) : 1;
    const maxR = Math.max(1, Math.min(Math.floor((MAX_KEYS - 1) / seq.length), Math.floor(length / (MIN_SLOT * seq.length) + 1e-9)));
    if (R > maxR) { R = maxR; warnings.push('Too many repeats for this length; reduced to ' + R); }
    const slot = length / (seq.length * R), keys = [];
    for (let c = 0; c < R; c++) seq.forEach((idx, i) => keys.push({ t: start + (c * seq.length + i) * slot, value: opts[idx], curve: 'hold' }));
    keys.push({ t: end, value: opts[closeIdx], curve: 'hold' });
    return { keys: finish(keys, start, end), repeats: R };
  }

  /* generate({preset, spec, low, high, start, length, repeats, levels, points, smooth, seed, duration})
     -> {keys, repeats, start, end, warnings}. `low`/`high` are values of the control (for options: option values).
     When `duration` is given and the stretch does not fit, it is shortened (with a warning) instead of overflowing. */
  function generate(o) {
    const preset = byId[o.preset];
    if (!preset) throw new Error('Unknown preset: ' + o.preset);
    const kind = kindOf(o.spec);
    if (!kind) throw new Error('This control cannot be animated');
    if (!preset[kind]) throw new Error(preset.label + ' does not apply to this control');
    const warnings = [];
    const start = r3(Math.max(0, Number.isFinite(+o.start) ? +o.start : 0));
    let length = +o.length;
    if (!(length > 0) || !Number.isFinite(length)) throw new Error('The length must be greater than zero');
    let end = start + length;
    if (o.duration != null) {
      if (start >= o.duration - 0.002) throw new Error('The start is at or after the end of the show');
      if (end > o.duration) { end = o.duration; length = end - start; warnings.push('Shortened to fit the show'); }
    }
    end = r3(end); length = end - start;
    if (length < 0.002) throw new Error('The length is too short');
    const built = kind === 'number' ? numberKeys(preset, o, start, length, end, warnings) : discreteKeys(preset, o, start, length, end, warnings);
    return { keys: built.keys, repeats: built.repeats, start, end, warnings };
  }

  /* Merge new keys into a track. mode 'replace': the new keys are the whole track.
     mode 'range': old keys between start and end (inclusive) are replaced, the rest stays.
     -> {keys} or {error}. */
  function merge(existing, fresh, opts) {
    const mode = (opts && opts.mode) || 'replace';
    let keys;
    if (mode === 'range' && existing && existing.length) {
      const s = opts.start - 1e-6, e = opts.end + 1e-6;
      const times = new Set(fresh.map(k => k.t));
      keys = existing.filter(k => (k.t < s || k.t > e) && !times.has(k.t)).map(k => ({ t: k.t, value: k.value, curve: k.curve || 'linear' })).concat(fresh);
      keys.sort((x, y) => x.t - y.t);
    } else keys = fresh.slice();
    if (keys.length > MAX_KEYS) return { error: 'A track holds at most ' + MAX_KEYS + ' keys; this would make ' + keys.length + '. Replace the whole track or use a shorter stretch.' };
    return { keys };
  }

  /* Interpolation exactly like show._interpolate: null before the first key. */
  function valueAt(keys, t) {
    if (!keys.length || t < keys[0].t) return null;
    for (let i = 0; i < keys.length - 1; i++) {
      const k0 = keys[i], k1 = keys[i + 1];
      if (t < k1.t) {
        if (typeof k0.value === 'number' && (k0.curve || 'linear') === 'linear' && k1.t > k0.t) return k0.value + (k1.value - k0.value) * (t - k0.t) / (k1.t - k0.t);
        return k0.value;
      }
    }
    return keys[keys.length - 1].value;
  }

  /* Where a value sits between the bottom (0) and the top (1) of a lane. */
  function fraction(spec, v) {
    if (spec.type === 'number') return Math.min(1, Math.max(0, (v - spec.min) / ((spec.max - spec.min) || 1)));
    const opts = optionsOf(spec), i = Math.max(0, opts.indexOf(v));
    return opts.length > 1 ? i / (opts.length - 1) : 0.5;
  }

  /* Points [x, y] (both 0..1, y up) of a polyline drawing the keys over [t0, t1], with stairs for "hold". */
  function curvePoints(keys, spec, t0, t1) {
    const pts = [], span = (t1 - t0) || 1, X = t => (t - t0) / span;
    keys.forEach((k, i) => {
      const y = fraction(spec, k.value), x = X(k.t);
      if (i && (keys[i - 1].curve === 'hold' || typeof k.value !== 'number')) pts.push([x, fraction(spec, keys[i - 1].value)]);
      pts.push([x, y]);
    });
    if (keys.length && keys[keys.length - 1].t < t1) pts.push([1, fraction(spec, keys[keys.length - 1].value)]);
    return pts;
  }

  /* Picture of a preset for its chip: {keys, spec} over 0..1 (a lane 0..1 with the default shape). */
  function iconShape(id) {
    const p = byId[id];
    const spec = p.number ? { type: 'number', min: 0, max: 1 } : { type: 'enum', options: ['a', 'b', 'c', 'd'] };
    const r = generate({ preset: id, spec, low: p.number ? 0 : 'a', high: p.number ? 1 : 'd', start: 0, length: 1, repeats: Math.min(p.defaults.repeats, id === 'blink' ? 3 : 2), seed: 7 });
    return { keys: r.keys, spec };
  }

  /* A sensible first range for a control: the whole range for 0..1 controls, otherwise a quarter of the span
     around the current value. */
  function defaultRange(spec, current, presetId) {
    if (kindOf(spec) === 'discrete') {
      const opts = optionsOf(spec), i = Math.max(0, opts.indexOf(current));
      if (spec.type === 'bool') return { low: false, high: true };
      const j = i + 3 <= opts.length - 1 ? i + 3 : Math.max(0, i - 3);
      return { low: opts[i], high: opts[j === i ? Math.min(opts.length - 1, i + 1) : j] };
    }
    const lo = spec.min, hi = spec.max, span = hi - lo;
    const cur = Number.isFinite(+current) ? Math.min(hi, Math.max(lo, +current)) : (lo + hi) / 2;
    if (presetId === 'fadeIn' || presetId === 'fadeOut') return { low: lo, high: cur > lo + span * 0.05 ? cur : hi };
    if (lo >= 0 && hi <= 1) return { low: lo, high: hi };
    let a = cur - span * 0.25, b = cur + span * 0.25;
    if (a < lo) { b += lo - a; a = lo; }
    if (b > hi) { a -= b - hi; b = hi; }
    return { low: r4(Math.max(lo, a)), high: r4(Math.min(hi, b)) };
  }

  /* Length in seconds from a number and a unit: 's', 'beats' or 'bars'. */
  function toSeconds(value, unit, tempo) {
    const beat = tempo && tempo.bpm > 0 ? 60 / tempo.bpm : 0.5, bar = beat * ((tempo && tempo.beatsPerBar) || 4);
    return unit === 'beats' ? value * beat : unit === 'bars' ? value * bar : value;
  }

  const fmtLength = s => {
    s = Math.max(0, +s || 0);
    if (s < 10) return +s.toFixed(1) + ' s';
    if (s < 60) return Math.round(s) + ' s';
    const m = Math.floor(s / 60), r = Math.round(s % 60);
    return r ? m + ' min ' + r + ' s' : m + ' min';
  };
  /* "Hue: wave, 8 s x 4" */
  const summary = (label, presetId, length, repeats) => label + ': ' + byId[presetId].label.toLowerCase() + ', ' + fmtLength(length) + (repeats > 1 ? ' × ' + repeats : '');

  const api = { MAX_KEYS, PRESETS, byId, kindOf, presetsFor, optionsOf, rng, generate, merge, valueAt, fraction, curvePoints, iconShape, defaultRange, toSeconds, fmtLength, summary };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.AnimPresets = api;
})(typeof window !== 'undefined' ? window : globalThis);
