/* cost_logic.js: rough frame time of a look on the Raspberry Pi 4. Pure: no DOM, tested in ui/test/cost_logic.test.js.
   It adds up what renderer.py would draw: output pass, decks A/B or layers, post effects, zones. Every constant names
   its source; "fitted" means it was chosen to agree with that measurement, so it is not an independent check. */
'use strict';
(() => {
  const zoneLogic = () => (typeof module !== 'undefined' ? require('./zone_logic.js') : window.ZoneLogic);

  const BUDGET_MS = 40;            // MANUAL "Zone budget on the Pi": 40 ms per frame holds 25 fps
  const VSYNC_MS = 1000 / 60;      // desk.py output at 60 Hz: the screen rate steps 30, 20, 15, 12, 10
  const SMOOTH_MS = 2 * VSYNC_MS;  // up to here the output holds 30 fps
  const REF_PX = 800 * 600;        // size of the constants below
  const BASE_MS = 7;               // project notes: about 7 ms per frame before content (15 ms "deck alone" in MANUAL)
  const DUAL_BASE_MS = 22.06;      // shaders/drm_*.json: lowest dual_ms_p95, the two-projector test with a free shader
  const DUAL_BASE_PX = 1280 * 720; // that test drove two 720p displays (tools/medir_dual_gpu.py)
  const SHADER_PX = 1216 * 360;    // shaders/drm_*.json dual_gpu.canvas: size at which dual_ms_p95 was measured
  // A Library shader with a frame rate but no GPU time. drm_800x600.json: median and p10 of dual_ms_p95 - 22.06;
  // high: it held 30 fps alone at 720p, so (33.3 - 13.4 ms of output pass) scaled to SHADER_PX.
  const TYPICAL = {ms: 6.8, low: 1.8, high: 9.4};
  const NEON_MS = 4;               // README: neon about 26 ms in the two-output test, minus 22.06
  const SPREAD = {measured: .25, estimated: .4, untested: .6};   // relative error of one part; see the demo comparison

  // Deck sources other than the shader, ms per REF_PX.
  const DECKS = {
    object: [7.5, 'measured'],     // project notes: object and text decks about 7 to 8 ms
    text: [7.5, 'measured'],
    texture: [7, 'estimated'],     // fitted: PI_1GB "Dos proyectores" (image + grid) 20 fps at 720p
    grid: [7, 'estimated'],        // same fit
    live: [8.5, 'measured'],       // MANUAL: V4L2 capture 7 to 10 ms per frame
    sprite: [7, 'untested'],       // never measured: assumed like the other decks
    particles: [7, 'untested'],    // never measured
  };
  const SOURCE_NAMES = {neon: 'Shader', object: '3D object', text: '3D text', texture: 'Image', grid: 'Grid',
    live: 'Video input', sprite: 'Sprite', particles: 'Particles'};

  // Post effects, ms per REF_PX of picture. The first sixteen are fitted to the PI_1GB fps tables (720p, 800x600),
  // which ran them over neon + object. The last sixteen come from a GPU test (MANUAL "Post-processing": each adds
  // 0.1 to 3 ms at 640x360, Neon Edges the most), so about twice that per REF_PX.
  const LIGHT = [2, 'estimated'];  // PI_1GB: "most effects hold the 25 fps target"
  const EFFECTS = {
    bloom: [27, 'measured'], ink_edges: [31, 'measured'],                 // 12 and 10 fps at 720p, 18.8 at 800x600
    aberration: [11, 'measured'], pixel_sort: [14, 'measured'],           // 20 fps at 720p, 34 and 25 at 800x600
    feedback_warp: [8, 'measured'], slit_scan: [8, 'measured'],           // 20 fps at 720p
    pixelate: [1.5, 'measured'], vignette: [1.5, 'measured'],             // 30 fps at 720p
    kaleidoscope: LIGHT, feedback: LIGHT, grain: LIGHT, screen_print: LIGHT, stipple: LIGHT, crosshatch: LIGHT,
    duotone: LIGHT, thermal: LIGHT,
    neon_edges: [6, 'estimated'], blueprint: [4, 'estimated'], vhs: [3, 'estimated'], led_wall: [3, 'estimated'],
    mirror: LIGHT, swirl: LIGHT, ripple: LIGHT, fluted: LIGHT, glitch: LIGHT, crt: LIGHT, posterize: LIGHT,
    one_bit: LIGHT, night_vision: LIGHT, solarize: LIGHT, hologram: LIGHT, strobe: LIGHT,
  };

  // Zones, at REF_PX. Fitted to MANUAL "Zone budget on the Pi" (geometry in tools/medir_zonas_drm.py).
  const ZONE_BASE_MS = 12;         // an output with zones before drawing them: "1 shader, small zone" 13 ms
  const FILL = {scene: 15,         // per full picture. notes: one full "scene" zone alone drops 60 to about 29 fps
    shader: 13,                    // MANUAL: full-size shader zone 26 (cheap shader) to 39 ms (heavy)
    color: 5, gradient: 5, pulse: 5, mask: 5};   // notes: small ones almost free, large fills 1.5 to 2 fps each
  const SHADER_ZONE_MS = 3;        // each separate zone shader pass. MANUAL: 2 shaders 24 ms, 3 shaders 31 ms
  // Lines (outline zones, outline acts and frames). A stroke shades a band along the contour, so it costs by length x
  // reach; echo rings still fill the bounding box. tools/bench_strokes.py on the Pi, offscreen: a stroke pixel takes .67
  // of what it took when MANUAL measured the outlines on DRM (27 ms per full picture). Not measured again on DRM.
  const OUTLINE_MS = 1;            // each line
  const OUTLINE_AREA_MS = 18;      // shading a full REF_PX picture once
  const HALO_FACTOR = 1.4;         // lightning and echo with a halo over 20 px
  const FIELD_MS = 8;              // offscreen Pi test: a facade shader takes 5 to 9 ms more while a contour moves
  const VIDEO_MS = 2.5;            // notes: an MP4 zone costs about 2 fps
  const WARP_MS = .7;              // README: warp mesh LUT +0.5 to 0.9 ms, measured at 640x360
  const LAYER_BLEND_MS = 3;        // never measured: one full-picture pass, less work than the output pass
  const ZONE_SPREAD = 'estimated';
  const MAX_SHADER_RENDERS = 4;    // zone_shaders.py / projection_zones.py MAX_SHADER_ZONES
  const DUAL_OVERLAP = .1, DUAL_SCALE = .67;           // dual_drm.py
  const BLENDS_KEEP_A = ['over', 'mask', 'maskluma'];  // decks.py ALPHA_BLENDS
  const EPS = .001;

  // Frames per second on a 60 Hz screen: a frame that misses a refresh waits for the next one.
  const vsyncFps = ms => Math.round(60 / Math.max(1, Math.ceil(ms / VSYNC_MS - 1e-6)));

  function parseMode(mode) {
    const found = /(\d{3,4})x(\d{3,4})/.exec(mode || '');
    return found ? [Number(found[1]), Number(found[2])] : [1280, 720];   // desk.py default
  }

  // GPU ms of a catalogue shader at SHADER_PX, or unknown: never guessed for a shader nobody measured.
  function shaderCost(id, shaders) {
    if (id === 'neon') return {ms: NEON_MS, kind: 'estimated', name: 'Neon'};
    const row = shaders && shaders.get(id);
    const name = (row && row.title) || String(id);
    if (row && row.measured !== false && !row.user) {
      if (Number.isFinite(row.test_ms)) return {ms: Math.max(.5, row.test_ms - DUAL_BASE_MS), kind: 'measured', name};
      if (row.drm_fps >= 25) return {ms: TYPICAL.ms, low: TYPICAL.low, high: TYPICAL.high, kind: 'estimated', name, alone: row.drm_fps};
    }
    return {ms: null, kind: 'unknown', name, gpuMs: row && row.gpu_ms};
  }

  // A part of the frame. `ms` is null for something with no measurement at all.
  function part(label, ms, kind, fix, range) {
    if (ms === null) return {label, ms: null, low: 0, high: 0, kind: 'unknown', fix};
    const spread = SPREAD[kind];
    return {label, ms, kind, fix, low: range ? range[0] : ms * (1 - spread), high: range ? range[1] : ms * (1 + spread)};
  }

  // `pass` is a fixed cost on top of the shader's own, which scales with the pixels it covers.
  function shaderPart(label, id, pixels, env, fix, pass = 0) {
    const cost = shaderCost(id, env.shaders);
    const scale = pixels / SHADER_PX;
    const text = `${label} “${cost.name}”`;
    if (cost.ms === null) return part(text, null, 'unknown', fix);
    const spread = SPREAD[cost.kind];
    const range = cost.low ? [cost.low, cost.high] : [cost.ms * (1 - spread), cost.ms * (1 + spread)];
    const item = part(text, cost.ms * scale + pass, cost.kind, fix, range.map(value => value * scale + pass));
    return Number.isFinite(cost.alone) ? {...item, library: true} : item;
  }

  // The deck sources drawn by decks.py for this mix and blend: [[slot, source]].
  function drawnDecks(values) {
    const a = values.deckA || 'neon', b = values.deckB || 'object', blend = values.blend || 'normal';
    const mix = Math.min(1, Math.max(0, Number(values.mix) || 0));
    const useB = mix > EPS;
    const useA = mix < 1 - EPS || (BLENDS_KEEP_A.includes(blend) && mix > EPS);
    const list = useA ? [['A', a]] : [];
    if (useB && !(useA && a === b)) list.push(['B', b]);
    return list;
  }

  function effectKeys(values) {
    return Object.keys(EFFECTS).filter(key => Number(values && values[key]) > 0);
  }

  const effectName = (key, env) => (env.labels && env.labels[key]) || key.replace(/_/g, ' ');

  function sourcePart(source, label, shader, pixels, env, fix) {
    if (source === 'neon') return shaderPart(label, shader || 'neon', pixels, env, fix);
    const [ms, kind] = DECKS[source] || DECKS.sprite;
    return part(`${label} ${SOURCE_NAMES[source] || source}`, ms * pixels / REF_PX, kind, fix);
  }

  function contentParts(look, env, internalPx) {
    const values = look.values || {};
    const layers = (look.layers || []);
    const parts = [];
    if (layers.length) {
      for (const layer of layers) {
        if (!layer.enabled) continue;
        const params = layer.params || {};
        const hide = `hide the layer “${layer.name}”`;
        const source = layer.source === 'particles' ? 'particles' : layer.source;
        parts.push(sourcePart(source, `Layer “${layer.name}”:`, layer.shader || params.shader || look.shader,
          internalPx, env, hide));
        if (layer.opacity > 0) parts.push(part(`Layer “${layer.name}” blend`, LAYER_BLEND_MS * internalPx / REF_PX, 'untested', hide));
        for (const key of effectKeys(params)) {
          const [ms, kind] = EFFECTS[key];
          parts.push(part(`Layer “${layer.name}” effect ${effectName(key, env)}`, ms * internalPx / REF_PX, kind,
            `turn off ${effectName(key, env)} on the layer “${layer.name}”`));
        }
      }
      return parts;
    }
    const decks = drawnDecks(values);
    for (const [slot, source] of decks) {
      let fix = source === 'neon' ? 'pick a lighter shader' : '';
      if (slot === 'B' && decks.length === 2) fix = `move Mix to A so deck B (${SOURCE_NAMES[source] || source}) is not drawn`;
      parts.push(sourcePart(source, `Deck ${slot}:`, look.shader, internalPx, env, fix));
    }
    return parts;
  }

  // ---- zones ----
  function box(zone) {
    const b = zoneLogic().boundsOf(zone.points);
    return {w: b.right - b.left, h: b.bottom - b.top};
  }

  function outlineMs(style, zone, outSize) {
    const line = {style: 'solid', width: 3, halo: 0, ...style};
    const [width, height] = outSize, {w, h} = box(zone);
    const points = zone.points.map(([x, y]) => [x * width, y * height]);
    const length = points.reduce((sum, [x, y], i) => {
      const [nx, ny] = points[(i + 1) % points.length];
      return sum + Math.hypot(nx - x, ny - y);
    }, 0);
    const stray = line.style === 'lightning' ? 2.5 * line.width + .3 * line.halo : 0;    // the bolt leaves the contour
    const reach = line.width + line.halo + stray;
    const shaded = line.style === 'echo' ? w * width * h * height :
      Math.min((w * width + 2 * reach) * (h * height + 2 * reach), length * 2 * reach);
    const heavy = ['lightning', 'echo'].includes(line.style) && line.halo > 20;
    return (OUTLINE_MS * width * height + OUTLINE_AREA_MS * shaded * (heavy ? HALO_FACTOR : 1)) / REF_PX;
  }

  const rounded = (span, full) => Math.min(full, Math.max(16, Math.ceil(span * full / 8 - 1e-4) * 8));

  function activeAct(zone, time) {
    return (zone.acts || []).findIndex(act => act.start <= time && time < act.end);
  }

  // A long timeline is slow to walk and every scene of a show shares it: worked out once per `outputs` array.
  const zoneMemo = new WeakMap();
  function zonePartsFor(owner, zoned, env, internalPx, outSize, outPx) {
    const key = `${env.mode} ${!!env.dual} ${internalPx} ${outPx}`;
    const hit = zoneMemo.get(owner);
    if (hit && hit.key === key && hit.shaders === env.shaders) return hit.parts;
    const parts = zoneParts(zoned, env, internalPx, outSize, outPx);
    zoneMemo.set(owner, {key, shaders: env.shaders, parts});
    return parts;
  }

  // Zones of the drawn outputs, at the most expensive moment of their acts. An act only ever adds cost here.
  function zoneParts(outputs, env, internalPx, outSize, outPx) {
    const zones = outputs.flatMap(output => (output.enabled === false ? [] : (output.zones || [])))
      .filter(zone => zone.enabled !== false);
    const base = [], renders = new Map();
    for (const zone of zones) {
      const {w, h} = box(zone), area = w * h, name = `Zone “${zone.name}” (${zone.mode})`;
      if (zone.mode === 'outline') {
        base.push(part(name, outlineMs(zone.outline, zone, outSize), ZONE_SPREAD, `shrink “${zone.name}” or give it a Solid outline with a small halo`));
      } else {
        base.push(part(name, (FILL[zone.mode] || FILL.color) * area * outPx / REF_PX, ZONE_SPREAD,
          zone.mode === 'scene' ? '' : `make “${zone.name}” smaller`));
      }
      if (zone.frame?.level > 0) {
        base.push(part(`Zone “${zone.name}” frame`, outlineMs(zone.frame.outline, zone, outSize), ZONE_SPREAD,
          `remove the frame of “${zone.name}” or give it a thinner line with a smaller halo`));
      }
      if (zone.mode === 'shader' && zone.shader) {
        const pw = rounded(w, outSize[0]), ph = rounded(h, outSize[1]);
        renders.set(`${zone.shader} ${pw}x${ph}`, shaderPart(`Zone “${zone.name}” shader`, zone.shader, pw * ph, env,
          `make “${zone.name}” smaller or give it a lighter shader`, SHADER_ZONE_MS * outPx / REF_PX));
      }
    }
    const instants = new Set();
    zones.forEach(zone => (zone.acts || []).forEach(act => instants.add(act.start)));
    const shaderActs = new Map();                        // shader id -> part, drawn at the internal size
    const actShader = (zone, act) => {
      if (!shaderActs.has(act.media)) shaderActs.set(act.media, shaderPart('Shader act', act.media, internalPx, env, ''));
      return {...shaderActs.get(act.media), fix: `replace the shader act in “${zone.name}” with a clip or an image`};
    };
    const moment = time => {
      const extra = [], acts = new Map();
      for (const zone of zones) {
        const index = time === null || zone.mode === 'mask' ? -1 : activeAct(zone, time);
        if (index < 0) continue;
        const act = zone.acts[index];
        const frames = act.crossfade && time < act.start + act.crossfade && index ? [zone.acts[index - 1], act] : [act];
        for (const frame of frames) {
          if (frame.content === 'shader') {
            acts.set(`${frame.media} ${frame.start} ${frame.offset} ${frame.speed}`, actShader(zone, frame));
          } else if (frame.content === 'video') {
            extra.push(part(`Zone “${zone.name}” video`, VIDEO_MS * outPx / REF_PX, ZONE_SPREAD, `use an image instead of the clip in “${zone.name}”`));
          } else if (frame.content === 'outline') {
            // An act replaces what the zone shows: over an outline zone only a dearer line adds anything.
            const own = zone.mode === 'outline' ? outlineMs(zone.outline, zone, outSize) : 0;
            const added = outlineMs(frame.outline, zone, outSize) - own;
            if (added > 0) extra.push(part(`Zone “${zone.name}” outline act`, added, ZONE_SPREAD, `remove the outline act of “${zone.name}”`));
          }
        }
      }
      // Only so many shader renders run at once; counting the dearest keeps the estimate monotonic.
      const shaders = [...renders.values(), ...acts.values()]
        .sort((x, y) => (y.ms || 0) - (x.ms || 0)).slice(0, MAX_SHADER_RENDERS);
      return [...shaders, ...extra];
    };
    let worst = moment(null);
    const total = list => list.reduce((sum, item) => sum + (item.ms || 0) + (item.ms === null ? 1000 : 0), 0);
    for (const time of instants) {
      const list = moment(time);
      if (total(list) > total(worst)) worst = list;
    }
    return [...base, ...worst];
  }

  /* look: {values, shader, layers, outputs, quality, blackout}; env: {shaders: Map id->row, mode, dual, labels}.
     Returns {ms, low, high, fps, level: ok|warn|bad|unknown, confidence: measured|estimated|unknown, parts, notes,
     suggestion, width, height}. With an unmeasured shader, ms and low count only the known parts. */
  function estimate(look, env = {}) {
    const [width, height] = parseMode(env.mode);
    const dual = !!env.dual;
    const quality = look.quality || {};
    const auto = quality.mode === 'auto';
    const scale = auto ? 1 : (quality.scale || 1);
    const canvas = dual ? [Math.round(width * (2 - DUAL_OVERLAP)), height] : [width, height];
    const internalPx = canvas[0] * canvas[1] * scale * scale;
    const outSize = dual ? [Math.round(width * DUAL_SCALE), Math.round(height * DUAL_SCALE)] : [width, height];
    const outPx = outSize[0] * outSize[1];
    const all = look.outputs || [];
    const outputs = all.slice(0, dual ? 2 : 1);
    const values = look.values || {};
    const blackout = !!look.blackout;

    const parts = [];
    const zoned = outputs.filter(output => (output.zones || []).length);
    const base = dual ? DUAL_BASE_MS * width * height / DUAL_BASE_PX : (zoned.length ? ZONE_BASE_MS : BASE_MS) * outPx / REF_PX;
    parts.push(part(dual ? 'Two projector passes' : `Output pass at ${width}×${height}`, base, 'measured', ''));

    // renderer._draw_plan: the decks are drawn only for an output without zones or with a lit "scene" zone.
    const lit = zone => zone.enabled !== false && (zone.mode || 'scene') === 'scene';
    const needsScene = !blackout && (!outputs.length || outputs.some(output => {
      if (!(output.zones || []).length) return output.enabled !== false || !dual;
      return output.enabled !== false && output.zones.some(lit);
    }));
    if (needsScene) parts.push(...contentParts(look, env, internalPx));

    if (needsScene) {
      // Effects run in the output pass, on the picture only (zoned outputs: the area of their scene zones).
      let area = 0;
      for (const output of outputs.length ? outputs : [{}]) {
        const zones = output.zones || [];
        area += !zones.length ? 1 : Math.min(1, zones.filter(lit).reduce((sum, zone) => sum + box(zone).w * box(zone).h, 0));
      }
      if (dual && !outputs.length) area = 2;
      for (const key of effectKeys(values)) {
        const [ms, kind] = EFFECTS[key];
        parts.push(part(`Effect ${effectName(key, env)}`, ms * area * outPx / REF_PX, kind, `turn off the ${effectName(key, env)} effect`));
      }
    }
    if (!blackout && zoned.length) parts.push(...zonePartsFor(look.outputs, zoned, env, internalPx, outSize, outPx));
    // A shader that follows the outlines needs their map drawn again in every frame in which one of them moves.
    const alive = outputs.filter(output => output.enabled !== false)
      .flatMap(output => (output.zones || []).filter(zone => zone.enabled !== false));
    const morphed = alive.find(zone => zone.morph);
    const follows = id => !!(env.shaders && env.shaders.get(id)?.follows_contours);
    if (!blackout && morphed && (alive.some(zone => zone.mode === 'shader' && follows(zone.shader)) ||
        (needsScene && drawnDecks(values).some(([, source]) => source === 'neon') && follows(look.shader)))) {
      parts.push(part('Outline map for the shader', FIELD_MS, 'estimated', `remove the morph of “${morphed.name}”`));
    }
    for (const output of outputs) {
      const points = output.enabled !== false && !(output.zones || []).length && output.warp && output.warp.points;
      if (points && points.some(([x, y]) => x || y)) parts.push(part('Warp mesh', WARP_MS * outPx / (640 * 360), 'measured', ''));
    }

    const sum = key => parts.reduce((total, item) => total + (item[key] || 0), 0);
    const ms = sum('ms'), low = sum('low');
    // One Library shader alone, at full quality: that is the very thing the Library measured at 30 fps.
    const measuredAlone = parts.length === 2 && parts[1].library && !dual && !zoned.length && width * height <= 1280 * 720;
    const high = measuredAlone ? Math.max(ms, Math.min(sum('high'), SMOOTH_MS)) : sum('high');
    const unknown = parts.some(item => item.ms === null);
    const notes = [];
    let level = low > BUDGET_MS ? 'bad' : high <= SMOOTH_MS + 1e-6 ? 'ok' : 'warn';
    if (unknown) {
      if (level !== 'bad') level = 'unknown';
      notes.push('A shader here was never measured on the Pi, so it is not counted. Try it on the Pi before the event.');
      for (const [id, row] of env.shaders || []) {
        if (row.gpu_ms && parts.some(item => item.ms === null && item.label.includes(`“${row.title || id}”`))) {
          notes.push(`A GPU test of “${row.title || id}” took ${row.gpu_ms} ms per frame at 640×360.`);
        }
      }
    }
    if (!blackout) {
      // Same knowledge as the zone editor's warning, so the two never disagree.
      for (const output of zoned) {
        const budget = zoneLogic().budget(output.zones);
        if (budget.over && (level === 'ok' || level === 'unknown')) level = 'warn';
        notes.push(...budget.notes);
      }
    }
    if (auto) notes.push('Automatic quality: the desk lowers the internal resolution when the Pi falls behind, so it may run faster.');

    const removable = parts.filter(item => item.fix && (item.ms === null || item.ms >= 1))
      .sort((a, b) => (b.ms === null ? Infinity : b.ms) - (a.ms === null ? Infinity : a.ms));
    let suggestion = level === 'ok' || !removable.length ? '' : removable[0].fix;
    if (level !== 'ok' && level !== 'unknown' && !suggestion && scale === 1 && !auto) suggestion = 'lower the internal resolution in Performance';

    return {
      ms, low, high, fps: unknown ? null : vsyncFps(ms), level,
      confidence: unknown ? 'unknown' : parts.every(item => item.kind === 'measured') ? 'measured' : 'estimated',
      parts, notes: [...new Set(notes)], suggestion, width, height,
    };
  }

  /* Only what changes the estimate, so that the caller can compare looks and recompute when one differs. */
  function lookOf({values = {}, shader, layers, outputs, quality}) {
    const picked = {};
    for (const key of ['deckA', 'deckB', 'blend']) if (values[key] !== undefined) picked[key] = values[key];
    const mix = Number(values.mix) || 0;
    picked.mix = mix <= EPS ? 0 : mix >= 1 - EPS ? 1 : .5;     // only which decks are drawn matters
    for (const key of effectKeys(values)) picked[key] = 1;     // the cost does not depend on the amount
    const line = style => style && {style: style.style, halo: style.halo, width: style.width};
    return {
      values: picked, shader,
      layers: (layers || []).map(layer => ({name: layer.name, source: layer.source, shader: layer.shader,
        enabled: layer.enabled, opacity: layer.opacity > 0 ? 1 : 0,
        params: {shader: (layer.params || {}).shader, ...Object.fromEntries(effectKeys(layer.params).map(key => [key, 1]))}})),
      outputs: (outputs || []).map(output => ({
        enabled: output.enabled,
        warp: output.warp && {points: output.warp.points},
        zones: (output.zones || []).map(zone => ({name: zone.name, mode: zone.mode, enabled: zone.enabled,
          shader: zone.shader, points: zone.points, outline: line(zone.outline),
          frame: zone.frame?.level > 0 ? {level: 1, outline: line(zone.frame.outline)} : undefined,
          acts: (zone.acts || []).map(act => ({start: act.start, end: act.end, content: act.content, media: act.media,
            offset: act.offset, speed: act.speed, crossfade: act.crossfade, outline: line(act.outline)}))})),
      })),
      quality: quality && {mode: quality.mode, scale: quality.scale},
    };
  }

  const WORDS = {ok: 'Smooth', warn: 'Borderline', bad: 'Too heavy', unknown: 'Speed unknown'};

  // Ranges, not one number: the model is only good to about a quarter. The desk aims at 25 fps, so 30 is "plenty".
  function fpsText(result) {
    if (result.confidence === 'unknown') {
      return result.level === 'bad' ? `${vsyncFps(result.low)} fps at most` : '';
    }
    const slow = vsyncFps(result.high), fast = vsyncFps(result.low);
    if (slow >= 30) return '30+ fps';
    if (fast > 30) return `${slow}–30+ fps`;
    return slow === fast ? `about ${slow} fps` : `${slow}–${fast} fps`;
  }

  const summary = result => [WORDS[result.level], fpsText(result)].filter(Boolean).join(' · ');

  const api = {BUDGET_MS, SMOOTH_MS, EFFECTS, estimate, shaderCost, drawnDecks, parseMode, vsyncFps, lookOf, fpsText, summary};
  if (typeof module !== 'undefined') module.exports = api;
  if (typeof window !== 'undefined') window.CostLogic = api;
})();
