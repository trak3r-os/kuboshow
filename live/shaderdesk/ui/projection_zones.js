(() => {
  'use strict';
  const modes = {scene: 'Scene', color: 'Solid color', gradient: 'Gradient', pulse: 'Pulse',
    outline: 'Outline', mask: 'Mask', shader: 'Shader'};
  const shaderLimit = 4;
  const limit = 16;
  const palette = ['#ffad57', '#58a9ff', '#64dfb0', '#ea83ba', '#be9fff'];
  const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
  const cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const side = (a, b, c) => {
    const turn = cross(a, b, c);
    return Number(turn > 1e-12) - Number(turn < -1e-12);
  };

  function intersects(a, b, c, d) {
    return [0, 1].every(n => Math.max(Math.min(a[n], b[n]), Math.min(c[n], d[n])) <=
      Math.min(Math.max(a[n], b[n]), Math.max(c[n], d[n]))) &&
      side(a, b, c) * side(a, b, d) <= 0 && side(c, d, a) * side(c, d, b) <= 0;
  }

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

  window.ProjectionZones = {
    create({update, test, calibrate, playhead, timelineSettings}) {
      const el = App.el;
      const button = (text, fn) => el('button', {type: 'button', class: 'btn sm', onclick: fn}, text);
      const field = (text, control) => el('label', {class: 'pz-field'}, el('span', {}, text), control);
      const option = (value, text) => el('option', {value}, text);
      const error = message => App.toast(message, 'bad');
      let zones = [], selection = 0, handle = -1, draft = null, drag = null;
      let active = false, pattern = false, aspect = 16 / 9;
      let timelineOpen = false;
      let chart = null, outputEnabled = true;
      let savedSignature = '', listSignature = '', keySignature = '';
      let viewWidth = 0, viewHeight = 0;
      const selected = () => zones[selection];

      const canvas = el('canvas', {class: 'pz-canvas', tabIndex: 0, 'aria-label': 'Projector contour editor'});
      const ctx = canvas.getContext('2d');
      const add = button('Draw zone', () => start('color'));
      const mask = button('Draw mask', () => start('mask'));
      const finish = button('Close contour', endDraft);
      const cancel = button('Cancel', close);
      const grid = button('Project grid', test);
      const chartButton = button('Project zone chart', () => calibrate(selection));
      const previousChart = button('Previous zone', () => cycleChart(-1));
      const nextChart = button('Next zone', () => cycleChart(1));
      const status = el('p', {class: 'pj-note', 'aria-live': 'polite'});
      const list = el('div', {class: 'pz-list', 'aria-label': 'Projection zones'});
      const keyRows = el('div', {class: 'pz-keys'});
      const addKey = button('Add keyframe at playhead', () => {
        const zone = selected();
        const time = Math.round(playhead() * 100) / 100;
        if (zone.keys.some(key => key.t === time)) return error('A keyframe already exists at this time.');
        setZone({keys: [...zone.keys, {t: time, value: zone.level, curve: 'linear'}].sort((a, b) => a.t - b.t)});
      });
      const play = button('Play', () => App.transport(App.state.playing ? 'pause' : 'play'));
      const seek = el('input', {type: 'range', min: 0, max: 60, step: '0.01',
        'aria-label': 'Zone animation playhead', onchange: () => App.transport('seek', {position: +seek.value})});
      const clock = el('output', {class: 'mono'});
      const keys = el('details', {class: 'pz-details'}, el('summary', {}, 'Brightness keyframes'),
        el('p', {class: 'pj-note'}, 'Keyframes follow the show playhead. Use brightness 0 to turn a zone off.'),
        addKey, keyRows);
      const name = el('input', {type: 'text', maxLength: 32, onchange: () => {
        const value = name.value.trim();
        if (value) setZone({name: value});
        else name.value = selected().name;
      }});
      const on = el('input', {type: 'checkbox', onchange: () => setZone({enabled: on.checked})});
      const shaders = [];
      const shaderSelect = el('select', {onchange: () => setZone({shader: shaderSelect.value})});
      const shaderField = field('Shader', shaderSelect);
      fetch('/api/shaders').then(res => res.json()).then(data => {
        shaders.push(...(data.shaders || []).filter(item => /^[\w-]{1,64}$/.test(item.id)));
        shaderSelect.replaceChildren(...shaders.map(item => option(item.id, item.title || item.id)));
        sync();
      }).catch(() => {});
      const mode = el('select', {onchange: () => {
        const zone = selected();
        if (!zone) return;
        const shader = mode.value === 'shader' ? (zone.shader || (shaders[0] && shaders[0].id) || 'neon') : '';
        setZone({mode: mode.value, shader, outline: mode.value === 'outline' ? (zone.outline || ZoneOutline.neon) : undefined});
      }},
        Object.entries(modes).map(([value, label]) => option(value, label)));
      function numeric(min, max, step, change) {
        const input = el('input', {type: 'number', min, max, step, onchange: () => {
          if (Number.isFinite(input.valueAsNumber)) change(clamp(input.valueAsNumber, min, max));
          else sync();
        }});
        return input;
      }
      const level = numeric(0, 1, 'any', value => setZone({level: value}));
      const period = numeric(.1, 60, 'any', value => setZone({period: value}));
      const phase = numeric(0, 1, 'any', value => setZone({phase: value}));
      const outline = ZoneOutline.create((settings, tint) => setZone({
        outline: {...ZoneOutline.defaults, ...selected().outline, ...settings},
        ...(tint ? {color: tint} : {}),
      }));
      const color = el('input', {type: 'color', onchange: () => setZone({color: color.value})});
      const color2 = el('input', {type: 'color', onchange: () => setZone({color2: color2.value})});
      const primary = field('Color', color), secondary = field('Second color', color2);
      const timing = el('div', {class: 'pz-fields'}, field('Period (s)', period), field('Phase (0–100)', phase));
      const brightness = field('Brightness (0–100)', level);
      const insert = button('Insert vertex', () => {
        const points = selected().points.slice();
        const index = Math.max(0, handle);
        const a = points[index], b = points[(index + 1) % points.length];
        points.splice(index + 1, 0, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]);
        handle = index + 1;
        setZone({points});
      });
      const removeVertex = button('Remove vertex', () => {
        const points = selected().points.filter((_, i) => i !== handle);
        if (!valid(points)) return error('Removing this vertex would make the contour cross itself.');
        handle = Math.min(handle, points.length - 1);
        setZone({points});
      });
      const sourceInputs = {};
      const source = el('details', {class: 'pz-details'}, el('summary', {}, 'Source region'),
        el('div', {class: 'pz-fields'}, Object.entries({x: 'Left', y: 'Top', w: 'Width', h: 'Height'}).map(([key, label]) => {
          const input = numeric(0, 1, 'any', value => {
            const box = {...selected().source, [key]: value};
            if (!box.w || !box.h || box.x + box.w > 1 || box.y + box.h > 1) {
              error('The scene region must fit inside the canvas.');
              sync();
            } else setZone({source: box});
          });
          sourceInputs[key] = input;
          return field(label, input);
        })));
      const remove = button('Remove zone', () => {
        const next = zones.filter((_, index) => index !== selection);
        selection = Math.max(0, Math.min(selection, next.length - 1));
        handle = -1;
        commit(next);
      });
      remove.classList.add('bad');
      const inspector = el('div', {class: 'pz-inspector'},
        el('div', {class: 'pz-fields'}, field('Name', name), field('Content', mode), field('Enabled', on)),
        shaderField, outline.el,
        el('div', {class: 'pz-fields'}, primary, secondary, brightness), timing, source, keys,
        el('div', {class: 'pz-toolbar'}, insert, removeVertex, el('span', {class: 'sp'}), remove));
      const contourTab = button('Contours', () => view(false));
      const timelineTab = button('Zone timelines', () => view(true));
      const contour = el('div', {},
        el('div', {class: 'pz-toolbar'}, add, mask, finish, cancel, grid),
        el('div', {class: 'pz-toolbar pj-views'}, chartButton, previousChart, nextChart),
        el('div', {class: 'pz-frame'}, canvas), status, list, inspector);
      const timeline = ZoneActs.create({
        playhead, settings: timelineSettings,
        selectZone(index) { selection = index; handle = -1; sync(); },
        setActs(acts) { setZone({acts}); },
      });
      const root = el('div', {class: 'pz-root', hidden: true},
        el('div', {class: 'pz-toolbar'}, contourTab, timelineTab),
        el('div', {class: 'pz-transport'}, play, seek, clock), contour, timeline.el);

      function view(open) {
        close();
        timelineOpen = open;
        sync();
        paint();
      }

      function setZone(patch) {
        if (!selected()) return;
        commit(zones.map((zone, index) => index === selection ? {...zone, ...patch} : zone));
      }
      function selectContour(index, vertex = -1) {
        const changed = selection !== index;
        selection = index;
        handle = vertex;
        if (chart && changed) calibrate(index);
      }
      function cycleChart(step) {
        selectContour((selection + step + zones.length) % zones.length);
        sync(); paint();
      }
      function commit(next) {
        if (App.live.active) return;
        zones = next;
        savedSignature = JSON.stringify(zones);
        update(zones);
        sync();
        paint();
      }
      function start(mode) {
        if (zones.length >= limit) return;
        draft = {mode, points: [], hover: null};
        canvas.focus({preventScroll: true});
        sync();
        paint();
      }
      function close() {
        draft = null;
        if (drag && drag.points !== selected()?.points) update(zones);
        drag = null;
        sync();
        paint();
      }
      function endDraft() {
        if (!draft || !valid(draft.points)) return error('Use at least three points and a contour without crossings.');
        const color = palette[zones.length % palette.length], mode = draft.mode;
        const next = [...zones, {name: mode === 'mask' ? 'Mask ' + (zones.length + 1) : 'Zone ' + (zones.length + 1),
          mode, enabled: true, points: draft.points, color, color2: '#000000',
          source: {x: 0, y: 0, w: 1, h: 1}, level: 1, period: 2, phase: 0, keys: []}];
        draft = null;
        selection = zones.length;
        handle = -1;
        commit(next);
      }

      function pointsOnScreen(points) {
        ctx.beginPath();
        for (const [x, y] of points) ctx.lineTo(x * viewWidth, y * viewHeight);
      }
      function paint() {
        if (!active || !viewWidth || !viewHeight) return;
        ctx.clearRect(0, 0, viewWidth, viewHeight);
        ctx.beginPath();
        for (let i = 1; i < 8; i++) {
          ctx.moveTo(viewWidth * i / 8, 0); ctx.lineTo(viewWidth * i / 8, viewHeight);
          ctx.moveTo(0, viewHeight * i / 8); ctx.lineTo(viewWidth, viewHeight * i / 8);
        }
        ctx.strokeStyle = pattern ? '#3f4d64' : '#242d40';
        ctx.lineWidth = 1;
        ctx.stroke();

        const ordered = zones.map((zone, index) => ({zone, index}));
        ordered.sort((a, b) => Number(a.zone.mode === 'mask') - Number(b.zone.mode === 'mask'));
        for (const {zone, index} of ordered) {
          const points = drag?.index === index ? drag.points : zone.points;
          pointsOnScreen(points);
          ctx.closePath();
          const cutout = zone.mode === 'mask';
          ctx.globalAlpha = chart && index !== chart.zone ? .23 : 1;
          ctx.fillStyle = cutout ? '#090d16' : zone.color + '42';
          if (zone.enabled && zone.mode !== 'outline') ctx.fill();
          ctx.strokeStyle = cutout ? '#b2bfce' : zone.color;
          ctx.setLineDash(!zone.enabled || cutout ? [5, 4] : []);
          ctx.lineWidth = index === selection ? 2.5 : 1.25;
          ctx.stroke();
        }
        ctx.globalAlpha = 1;
        ctx.setLineDash([]);
        const zone = selected();
        (drag?.points || zone?.points || []).forEach(([x, y], i) => {
          ctx.beginPath();
          const numbered = chart?.zone === selection;
          const radius = numbered ? (i === handle ? 11 : 9) : (i === handle ? 6 : 4);
          ctx.arc(x * viewWidth, y * viewHeight, radius, 0, Math.PI * 2);
          ctx.fillStyle = numbered ? (i ? '#52e2ff' : '#ffae51') : (i === handle ? '#8fc5ff' : '#f3f7fd');
          ctx.fill();
          ctx.strokeStyle = '#111827'; ctx.lineWidth = 1.5; ctx.stroke();
          if (numbered) {
            ctx.fillStyle = '#080d13';
            ctx.font = 'bold 10px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(String(i + 1), x * viewWidth, y * viewHeight);
          }
        });
        if (draft?.points.length) {
          pointsOnScreen(draft.hover ? [...draft.points, draft.hover] : draft.points);
          ctx.setLineDash([4, 3]);
          ctx.strokeStyle = '#8fc5ff'; ctx.lineWidth = 2;
          ctx.stroke(); ctx.setLineDash([]);
          for (const [x, y] of draft.points) {
            ctx.beginPath(); ctx.arc(x * viewWidth, y * viewHeight, 4, 0, Math.PI * 2); ctx.fillStyle = '#8fc5ff'; ctx.fill();
          }
        }
      }
      new ResizeObserver(() => {
        viewWidth = canvas.clientWidth;
        viewHeight = canvas.clientHeight;
        if (!viewWidth || !viewHeight) return;
        const ratio = window.devicePixelRatio || 1;
        canvas.width = Math.round(viewWidth * ratio);
        canvas.height = Math.round(viewHeight * ratio);
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        paint();
      }).observe(canvas);

      function position(e) {
        const rect = canvas.getBoundingClientRect();
        return [clamp((e.clientX - rect.left) / rect.width), clamp((e.clientY - rect.top) / rect.height)];
      }
      const distance = (a, b) => Math.hypot((a[0] - b[0]) * viewWidth, (a[1] - b[1]) * viewHeight);
      function snap(point, alt, own) {
        if (alt) return point;
        let closest = point, radius = 10;
        for (let index = 0; index < zones.length; index++) {
          if (index === own) continue;
          for (const candidate of zones[index].points) {
            const gap = distance(point, candidate);
            if (gap < radius) { radius = gap; closest = candidate; }
          }
        }
        return closest.slice();
      }
      function hitPoint(point, radius) {
        const order = [selection, ...zones.map((_, i) => i).filter(i => i !== selection).reverse()];
        for (const index of order) {
          const vertex = zones[index]?.points.findIndex(p => distance(p, point) < radius);
          if (vertex >= 0) return {index, vertex};
        }
        return null;
      }
      canvas.addEventListener('pointerdown', e => {
        if (App.live.active || !e.isPrimary || e.button !== 0) return;
        e.preventDefault();
        canvas.focus({preventScroll: true});
        const point = position(e);
        if (draft) {
          if (draft.points.length >= 3 && distance(draft.points[0], point) < 10) return endDraft();
          if (draft.points.length < limit) draft.points.push(snap(point, e.altKey, -1));
          sync(); paint(); return;
        }
        const hit = hitPoint(point, e.pointerType === 'touch' ? 20 : 12);
        if (!hit) return;
        selectContour(hit.index, hit.vertex);
        drag = {index: selection, vertex: handle, id: e.pointerId, points: selected().points};
        canvas.setPointerCapture(e.pointerId);
        sync(); paint();
      });
      canvas.addEventListener('pointermove', e => {
        if (draft) {
          draft.hover = snap(position(e), e.altKey, -1);
          paint();
        } else if (drag?.id === e.pointerId) {
          const point = snap(position(e), e.altKey, drag.index);
          const points = drag.points.map((old, i) => i === drag.vertex ? point : old);
          if (valid(points)) {
            drag.points = points;
            update(zones.map((zone, index) => index === drag.index ? {...zone, points} : zone));
            paint();
          }
        }
      });
      canvas.addEventListener('pointerup', e => {
        if (drag?.id !== e.pointerId) return;
        const points = drag.points;
        drag = null;
        if (points !== selected()?.points) setZone({points});
      });
      canvas.addEventListener('lostpointercapture', () => { if (drag) close(); });
      canvas.addEventListener('keydown', e => {
        if (e.key === 'Escape') return close();
        if (draft && e.key === 'Enter') { e.preventDefault(); endDraft(); return; }
        const zone = selected();
        if (!zone || draft) return;
        if (e.key === '[' || e.key === ']') {
          const n = zone.points.length;
          handle = handle < 0 ? 0 : (handle + (e.key === ']' ? 1 : n - 1)) % n;
          sync(); paint();
          return;
        }
        const directions = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]};
        const direction = directions[e.key];
        if (!direction || !viewWidth || !viewHeight) return;
        e.preventDefault();
        if (handle < 0) handle = 0;
        const step = e.shiftKey ? 10 : 1;
        const points = zone.points.map(([x, y], index) => index === handle ?
          [clamp(x + direction[0] * step / viewWidth), clamp(y + direction[1] * step / viewHeight)] : [x, y]);
        if (valid(points)) setZone({points});
      });

      function syncKeys(zone) {
        const signature = selection + ':' + JSON.stringify(zone.keys);
        if (signature === keySignature) return;
        keySignature = signature;
        keyRows.replaceChildren(...zone.keys.map((key, index) => {
          function patch(change) {
            const next = selected().keys.map((old, i) => i === index ? {...old, ...change} : old);
            if (new Set(next.map(item => item.t)).size !== next.length) {
              error('Keyframe times must be distinct.');
              keySignature = '';
              sync();
            } else setZone({keys: next.sort((a, b) => a.t - b.t)});
          }
          const t = numeric(0, 86400, 'any', value => patch({t: value}));
          t.value = key.t;
          const value = numeric(0, 1, 'any', value => patch({value}));
          value.value = key.value;
          const curve = el('select', {onchange: () => patch({curve: curve.value})},
            option('linear', 'Fade'), option('hold', 'Hold'));
          curve.value = key.curve;
          const del = button('Remove', () => setZone({keys: selected().keys.filter((_, i) => i !== index)}));
          del.setAttribute('aria-label', 'Remove keyframe ' + (index + 1));
          return el('div', {class: 'pz-key'}, field('Time (s)', t), field('Level', value), field('Curve', curve), del);
        }));
      }

      function sync() {
        if (!active) return;
        const zone = selected();
        contour.hidden = timelineOpen;
        contourTab.classList.toggle('on', !timelineOpen);
        contourTab.setAttribute('aria-pressed', String(!timelineOpen));
        timelineTab.classList.toggle('on', timelineOpen);
        timelineTab.setAttribute('aria-pressed', String(timelineOpen));
        timeline.render(zones, selection, timelineOpen);
        add.disabled = mask.disabled = !!draft || zones.length >= limit;
        finish.hidden = cancel.hidden = !draft;
        finish.disabled = !draft || !valid(draft.points);
        grid.classList.toggle('on', pattern);
        grid.setAttribute('aria-pressed', String(pattern));
        chartButton.disabled = !zone || !!draft || !outputEnabled;
        chartButton.classList.toggle('on', chart?.zone === selection);
        chartButton.setAttribute('aria-pressed', String(chart?.zone === selection));
        previousChart.hidden = nextChart.hidden = !chart || zones.length < 2;
        previousChart.disabled = nextChart.disabled = !!draft;
        const help = draft ? 'Tap along the contour, then select Close contour or tap the first point.' :
          chart ? 'Vertex 1 is the contour origin. The arrow on the projector marks the first edge.' :
          (zone ? 'Drag vertices to align the contour. Arrow keys nudge the selected vertex. Use [ or ] to select a vertex.' :
            'Trace a surface or a cutout in the projector image.');
        if (status.textContent !== help) status.textContent = help;
        const sig = JSON.stringify(zones.map(z => [z.name, z.enabled, z.mode, z.color]));
        if (sig !== listSignature) {
          listSignature = sig;
          list.replaceChildren(...zones.map((z, index) => {
            const swatch = el('span', {class: 'pz-swatch', style: {backgroundColor: z.mode === 'mask' ? '#657083' : z.mode === 'shader' ? '#9b7bff' : z.color}});
            const select = button('', () => { selectContour(index); sync(); paint(); });
            select.append(swatch, z.name);
            return select;
          }));
        }
        [...list.children].forEach((child, index) => {
          child.classList.toggle('on', index === selection);
          child.setAttribute('aria-pressed', String(index === selection));
        });

        const state = App.state;
        play.textContent = state.playing ? 'Pause' : 'Play';
        seek.max = state.show.duration;
        if (document.activeElement !== seek) seek.value = playhead();
        clock.textContent = App.fmtTime(playhead());
        inspector.hidden = !zone;
        if (!zone) return;
        const values = [[name, zone.name], [mode, zone.mode], [shaderSelect, zone.shader], [level, zone.level], [period, zone.period],
          [phase, zone.phase], [color, zone.color], [color2, zone.color2],
          ...Object.entries(sourceInputs).map(([key, input]) => [input, zone.source[key]])];
        for (const [input, value] of values) if (document.activeElement !== input) input.value = value;
        on.checked = zone.enabled;
        const isMask = zone.mode === 'mask';
        const isShader = zone.mode === 'shader';
        shaderField.hidden = !isShader;
        outline.el.hidden = zone.mode !== 'outline';
        if (!outline.el.hidden) outline.render(zone.outline);
        const shaderZones = zones.filter(z => z.mode === 'shader').length;
        mode.querySelector('option[value=shader]').disabled = !isShader && shaderZones >= shaderLimit;
        source.hidden = !['scene', 'shader'].includes(zone.mode);
        primary.hidden = isMask || zone.mode === 'scene' || isShader;
        secondary.hidden = !['gradient', 'pulse'].includes(zone.mode);
        timing.hidden = zone.mode !== 'pulse';
        brightness.hidden = keys.hidden = isMask;
        addKey.disabled = zone.keys.length >= 64;
        insert.disabled = zone.points.length >= limit;
        removeVertex.disabled = handle < 0 || zone.points.length <= 3;
        syncKeys(zone);
      }

      return {
        el: root,
        render(next, visible, nextAspect, testPattern, calibration, enabled) {
          active = visible;
          root.hidden = !active;
          if (!active) return;
          pattern = testPattern;
          chart = calibration;
          outputEnabled = enabled;
          if (aspect !== nextAspect || !canvas.style.aspectRatio) {
            aspect = nextAspect;
            canvas.style.aspectRatio = String(aspect);
          }
          const signature = JSON.stringify(next);
          if (!drag && signature !== savedSignature) {
            zones = next;
            savedSignature = signature;
            selection = Math.min(selection, Math.max(0, zones.length - 1));
          }
          sync();
          paint();
        },
        close() { handle = -1; close(); },
      };
    },
  };
})();
