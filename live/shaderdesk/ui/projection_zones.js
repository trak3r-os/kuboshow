(() => {
  'use strict';
  // Content cards: what the zone shows, in plain words.
  const modes = {
    color: ['Solid colour', 'Fills the surface with one colour.'],
    gradient: ['Gradient', 'Blends from one colour to another.'],
    pulse: ['Pulse', 'Breathes between two colours.'],
    outline: ['Outline', 'Only the edge glows, with animated looks.'],
    shader: ['Shader', 'A moving generative pattern inside the surface.'],
    scene: ['Main picture', 'Shows part of the main show picture here.'],
    mask: ['Mask', 'Keeps the surface dark, like a hole in the light.'],
  };
  const shaderLimit = ZoneLogic.SHADER_LIMIT;
  const limit = ZoneLogic.MAX_ZONES;
  const palette = ['#ffad57', '#58a9ff', '#64dfb0', '#ea83ba', '#be9fff'];
  const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
  const valid = ZoneLogic.valid;
  const HOLD_MS = 500;                     // a long press on the line adds a dot on a touch screen
  const FLICK = .6;                        // px per ms: a finger starting up or down faster than this is scrolling
  const TAP_SLOP = 12;                     // px a finger may move and still be a tap
  const BOXED = 8;                         // from this many points a zone shows a box to resize, not its dots

  function inside(point, polygon) {
    let hit = false;
    for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
      const [xi, yi] = polygon[i], [xj, yj] = polygon[j];
      if ((yi > point[1]) !== (yj > point[1]) && point[0] < (xj - xi) * (point[1] - yi) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  }

  // Whether a point is in the middle third of a contour: the contour shrunk to a third around its average point.
  const centreOf = points => [0, 1].map(axis => points.reduce((sum, p) => sum + p[axis], 0) / points.length);
  function inMiddle(point, points) {
    const centre = centreOf(points);
    return inside(point, points.map(p => [0, 1].map(axis => centre[axis] + (p[axis] - centre[axis]) / 3)));
  }

  App.addCSS(`
    @media(min-width:1000px){.pz-contour{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(320px,1fr);gap:16px;align-items:start}
      .pz-main{position:sticky;top:8px}.pz-side>:first-child{margin-top:0}
      /* short screens: the bar under the canvas has to stay in view */
      .pz-main>.pz-frame{max-width:max(420px,calc((100dvh - 380px) * var(--pm-aspect,1.78)));margin:0 auto}}
    .pz-main,.pz-side{min-width:0}
    .pz-head{display:flex;align-items:center;gap:8px;margin-bottom:10px}
    .pm-media{margin-top:8px;min-width:0}
    .pm-media input{max-width:52%;margin:4px 8px 8px 0;padding:8px 10px;color:var(--text);background:var(--panel2);
      border:1px solid var(--line);border-radius:var(--r-sm);font:inherit}
    .pm-media summary{font-weight:600}
    .pm-media[open]{background:var(--field)}
    .pz-frame{overflow:hidden;box-shadow:inset 0 0 24px #0006}
    .pz-canvas{user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
    .pm-shelf{scrollbar-width:thin}
    .pm-empty{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
    .pm-shelf{display:flex;gap:8px;overflow-x:auto;padding:3px 2px 8px}
    .pm-tile{background:var(--panel2);border:1px solid var(--line);border-radius:var(--r-sm);flex:0 0 120px;width:120px;
      text-align:left;color:var(--text);padding:4px;cursor:grab;font:inherit;font-size:var(--t12)}
    .pm-tile:hover{border-color:var(--accent)}
    .pm-tile>*{pointer-events:none}
    .pm-tile div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .pm-tile img,.pm-tile span{display:grid;place-items:center;width:100%;height:62px;object-fit:cover;border-radius:4px;
      font-size:calc(26px*var(--fs));color:var(--accent);background:var(--on-bg);margin-bottom:4px}
    .pm-type{color:var(--dim);font-size:var(--t10);text-transform:uppercase;letter-spacing:1px}
    .pz-root.pm-focus{position:fixed;inset:var(--top-h) 0 0;z-index:60;overflow:auto;background:var(--panel);padding:14px}
    .pm-focus .pz-tabs,.pm-focus .pz-side{display:none}
    .pm-focus .pz-contour{display:block;max-width:1450px;margin:auto}
    .pm-focus .pz-main{position:static}
    .pm-focus .pz-frame{max-width:calc((100dvh - 260px) * var(--pm-aspect));min-width:min(100%,520px);margin:8px auto}
    .pm-bar{display:grid;gap:7px;margin-top:8px}
    .pm-bar small{color:var(--dim);line-height:1.45}
    .pm-view{margin-left:auto;gap:4px}
    .pm-view .btn{min-width:34px}
    .pm-view .btn:nth-child(2){min-width:58px;font-variant-numeric:tabular-nums}
    .pm-options{display:grid;gap:6px;padding:8px;border:1px solid var(--line);border-radius:var(--r-sm);background:var(--panel2)}
    .pm-options label{display:flex;align-items:center;gap:6px;color:var(--dim);font-size:var(--t12)}
    .pm-options input[type=range]{width:88px}
    .pm-options input[type=checkbox]{width:18px;height:18px;accent-color:var(--accent)}
    dialog.pm-align{max-width:min(94vw,920px)}
    .pm-align canvas{display:block;max-width:100%;max-height:58vh;margin:auto;cursor:crosshair;touch-action:manipulation}
    .pm-status{margin:10px 0;color:var(--accent);font-weight:600}
    .pz-bar{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:8px}
    .pz-bar>.btn{flex:1 1 auto}
    .pz-bar .hist-bar{gap:6px}
    .pz-head .sp{flex:1}
    .pz-picker{display:flex;gap:6px;overflow-x:auto;margin-top:8px;padding-bottom:4px;scrollbar-width:thin}
    .pz-picker.all{flex-wrap:wrap}
    .pz-pick{display:grid;flex:0 0 auto;align-content:center;justify-items:center;gap:2px;min-width:66px;min-height:var(--touch,44px);
      padding:5px 6px;border:1px solid var(--line);border-radius:var(--r-sm);background:var(--panel2);color:var(--text);font:inherit;
      font-size:var(--t11);font-weight:600;white-space:nowrap;cursor:pointer}
    .pz-pick:hover{border-color:var(--accent)}
    .pz-pick:disabled{opacity:.4;cursor:default}
    .pz-pick svg{width:33px;height:22px;color:var(--accent)}
    .pz-empty{margin:10px 0 0;padding:10px 12px;border:1px dashed var(--line);border-radius:var(--r-sm);color:var(--dim);font-size:var(--t13)}
    .pz-zones{display:grid;gap:6px;margin-top:10px}
    .pz-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto;align-items:center;gap:6px;padding:2px;border:1px solid var(--line);
      border-radius:var(--r-sm);background:var(--panel2)}
    .pz-row.on{border-color:var(--accent);background:var(--on-bg);box-shadow:0 0 0 1px var(--accent)}
    .pz-row.off .pz-pick-zone{opacity:.55}
    .pz-pick-zone{display:flex;align-items:center;gap:8px;min-height:var(--touch,44px);padding:0 10px;border:0;background:none;
      color:var(--text);font:inherit;font-size:var(--t13);text-align:left;cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .pz-badge{font-size:var(--t11);color:var(--dim);padding:2px 8px;border-radius:99px;border:1px solid var(--line)}
    .pz-tags{display:flex;align-items:center;gap:6px}
    .pz-framemark{width:16px;height:12px;border:2px solid;border-radius:3px;box-shadow:0 0 5px currentColor}
    .pz-eye{min-width:var(--touch,44px);min-height:var(--touch,44px);border:0;background:none;color:var(--dim);font-size:var(--t16);cursor:pointer}
    .pz-eye[aria-pressed="true"]{color:var(--accent)}
    .pz-cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px}
    .pz-card{display:grid;gap:2px;text-align:left;padding:8px 10px;border:1px solid var(--line);border-radius:var(--r-sm);
      background:var(--panel2);color:var(--text);font:inherit;font-size:var(--t13);font-weight:600;cursor:pointer;min-height:var(--touch,44px)}
    .pz-card small{color:var(--dim);font-size:var(--t11);font-weight:400;line-height:1.3}
    .pz-card[aria-pressed="true"]{border-color:var(--accent);background:var(--on-bg);color:var(--accent)}
    .pz-card:disabled{opacity:.4;cursor:default}
    .pz-sub{font-size:var(--t10);letter-spacing:1.4px;text-transform:uppercase;color:var(--accent);font-weight:700;margin:0 0 6px}
    .pz-actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
    .pz-actions .sp{flex:1}
    .pz-reuse{margin-bottom:6px}
    .pz-reuse .btn{flex:1 1 auto}
    .pz-facade{display:inline-block;padding:10px 0;color:var(--accent);font-weight:700}
    .pz-shader{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
    .pz-shader img{width:128px;aspect-ratio:16/9;object-fit:cover;border-radius:var(--r-xs);background:#05080d}
    .pz-weld{display:flex;align-items:center;gap:6px;min-height:var(--touch,44px);color:var(--dim);font-size:var(--t12)}
    .pz-weld input{width:18px;height:18px;accent-color:var(--accent)}
    .pz-grids{margin:8px 0}
    .pz-budget{margin:10px 0 0;padding:8px 10px;border:1px solid var(--amber);border-radius:var(--r-sm);color:var(--amber);font-size:var(--t12)}
    .pz-budget p{margin:0}
    .pz-budget p+p{margin-top:4px}
    .pz-quota{color:var(--dim);font-size:var(--t11)}
    .pz-range{display:grid;grid-template-columns:110px minmax(0,1fr) 44px;gap:8px;align-items:center}
    .pz-range label{color:var(--dim);font-size:var(--t12)}
    .pz-range output{font-size:var(--t11);text-align:right}
    .pz-tabs{display:flex;gap:0}
    .pz-tabs .btn{border-radius:0}.pz-tabs .btn:first-child{border-radius:var(--r-xs) 0 0 6px}.pz-tabs .btn:last-child{border-radius:0 6px 6px 0}
    @media(max-width:520px){.pz-range{grid-template-columns:84px minmax(0,1fr) 38px}.pz-cards{grid-template-columns:1fr 1fr}}
  `);

  const SHAPE_ICONS = {
    rectangle: '<rect x="8" y="6" width="32" height="20" rx="1"/>',
    rounded: '<rect x="7" y="5" width="34" height="22" rx="6"/>',
    hexagon: '<path d="M24 2L36 9V23L24 30L12 23V9Z"/>',
    triangle: '<path d="M24 5l16 21H8z"/>',
    circle: '<ellipse cx="24" cy="16" rx="14" ry="11"/>',
    arch: '<path d="M14 28V14a10 10 0 0 1 20 0v14z"/>',
    star: '<path d="M24 3l4 9h10l-8 6 3 10-9-6-9 6 3-10-8-6h10z"/>',
    wall: '<path d="M4 6h40M4 13h40M4 20h40M4 27h40M14 6v7M30 6v7M8 13v7M38 13v7M14 20v7M30 20v7" stroke-opacity=".6"/><rect x="18" y="10" width="12" height="13" fill="currentColor" stroke="none"/>',
    full: '<rect x="3" y="3" width="42" height="26" rx="1" stroke-dasharray="4 3"/>',
    draw: '<path d="M8 24l6-16 14 4 10 12z" stroke-dasharray="3 3"/><circle cx="8" cy="24" r="2" fill="currentColor"/><circle cx="14" cy="8" r="2" fill="currentColor"/>',
    mask: '<rect x="6" y="5" width="36" height="22" rx="1"/><rect x="18" y="11" width="12" height="10" fill="currentColor" stroke="none"/>',
  };
  const shapeIcon = id => {
    const holder = document.createElement('span');
    holder.innerHTML = `<svg viewBox="0 0 48 32" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">${SHAPE_ICONS[id]}</svg>`;
    return holder.firstChild;
  };

  window.ProjectionZones = {
    create({update, test, calibrate, playhead, timelineSettings, adjust}) {
      const el = App.el;
      const button = (text, fn, cls = '') => el('button', {type: 'button', class: 'btn sm ' + cls, onclick: fn}, text);
      const field = (text, control) => el('label', {class: 'pz-field'}, el('span', {}, text), control);
      const error = message => App.toast(message, 'bad');
      const coarse = () => window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
      let zones = [], selection = 0, handle = -1, draft = null, drag = null;
      let dots = -1;                     // the many-point zone whose dots are shown after "Edit points"
      let holdFrame = 0, notice = null;
      let active = false, pattern = false, aspect = 16 / 9;
      let timelineOpen = false;
      let chart = null, outputEnabled = true;
      let weld = true;
      try { weld = localStorage.getItem('desk.weldCorners') !== '0'; } catch (_) {}
      let savedSignature = '', listSignature = '', keySignature = '', budgetSignature = '', shaderSignature = '';
      let viewWidth = 0, viewHeight = 0;
      const selected = () => zones[selection];
      // Arches, circles and other many-point shapes show a box until their points are asked for.
      const boxed = index => !!zones[index] && zones[index].points.length >= BOXED &&
        !(index === selection && (dots === index || chart?.zone === index));

      const canvas = el('canvas', {class: 'pz-canvas', tabIndex: 0, 'aria-label': 'Projector contour editor'});
      const ctx = canvas.getContext('2d');
      let outputIndex = null, paintKey = '', tracing = null;
      let tap = null;                    // a finger that acts only when it lifts, so a swipe or a pinch does nothing
      const viewport = ZoneCanvas.createViewport(canvas, paint, () => !!drag, abandon);
      const photo = ZoneCanvas.createPhoto(canvas, viewport, paint, mode => {
        if (mode && (App.live.active || zones.length >= limit)) return error('No free zone available.');
        if (mode) {
          close();
          viewport.edit();
          canvas.focus({preventScroll: true});
        }
        tracing = mode;
        sync();
      }, () => aspect, addSurfaces);
      // Every surface found in the photo becomes a zone, in one undo step.
      function addSurfaces(contours) {
        if (App.live.active || draft || drag) return;
        const fresh = contours.filter(valid).filter(points => {
          const middle = centreOf(points);
          return !zones.some(zone => inside(middle, zone.points) && ZoneLogic.areaOf(zone.points) < .9);
        }).slice(0, limit - zones.length);
        if (!fresh.length) return error('No new surfaces found. Change the tolerance, or use Auto trace on each one.');
        tracing = null;
        const next = zones.slice();
        for (const points of fresh) next.push({...newZone(points, 'color'), name: ZoneLogic.uniqueName(next.map(z => z.name), 'Surface ' + (next.length + 1)),
          color: palette[next.length % palette.length]});
        selection = zones.length; handle = -1;
        commit(next);
        offerUndo(`Added ${fresh.length} surface${fresh.length > 1 ? 's' : ''} from the photo.`);
      }
      function tracePoint(point) {
        const points = photo.region(point);
        if (!points || !valid(points)) return error('No clear contour here. Adjust tolerance or draw the zone by hand.');
        draft = {mode: tracing, points, hover: null, traced: true};
        tracing = null;
        sync(); paint();
      }

      // ---- add a zone ----
      const finish = button('Close contour', endDraft, 'pri');
      const unpoint = button('↶ Remove last point', removeLastPoint);
      const cancel = button('Cancel', close);
      const pick = (id, label, hint, run) => el('button', {type: 'button', class: 'pz-pick', title: hint, onclick: run},
        shapeIcon(id), label);
      const shapePick = id => {
        const shape = ZoneLogic.SHAPES.find(item => item.id === id);
        return pick(id, shape.id === 'rounded' ? 'Rounded' : shape.label, shape.hint, () => addShape(id));
      };
      // One row, the commonest first; it scrolls sideways on a phone.
      const picker = el('div', {class: 'pz-picker', role: 'group', 'aria-label': 'Zone shape'},
        pick('draw', 'Draw zone', 'Tap points around any shape.', () => start('color')),
        shapePick('rectangle'), shapePick('arch'), shapePick('circle'), shapePick('triangle'),
        pick('mask', 'Draw mask', 'A hole that stays dark.', () => start('mask')),
        pick('wall', 'Living wall', 'Fire, rain or bricks that react to your windows.', livingWall),
        shapePick('rounded'), shapePick('hexagon'), shapePick('star'), shapePick('full'));
      // A full-screen shader under every other zone, which it reads as the windows and doors of the wall.
      function livingWall() {
        const follows = id => shaders.find(item => item.id === id)?.follows_contours;
        const wall = () => zones.findIndex(zone => zone.mode === 'shader' && follows(zone.shader) && ZoneLogic.areaOf(zone.points) > .9);
        const before = zones;                              // "Go back" must also take away a wall that was not there
        ZonePickers.shaderGallery({title: 'Choose a living wall', current: zones[wall()]?.shader, only: item => item.follows_contours,
          onRevert: () => { selection = 0; commit(before); },
          onPick: shader => {
            if (App.live.active || draft || drag) return;
            const at = wall();
            if (at < 0 && zones.length >= limit) return error('Zone limit reached.');
            if (at < 0 && zones.filter(zone => zone.mode === 'shader').length >= shaderLimit) return error(ZoneLogic.SHADER_FULL);
            // Over whatever already fills the wall (a facade look has such a zone) and under the windows and doors.
            const small = zones.findIndex(zone => ZoneLogic.areaOf(zone.points) <= .9);
            const place = at >= 0 ? at : small < 0 ? zones.length : small;
            handle = -1;
            selection = place;
            commit(at >= 0 ? zones.map((zone, index) => index === at ? {...zone, shader} : zone) :
              [...zones.slice(0, place), {...newZone(ZoneLogic.shapePoints('full'), 'shader'),
                name: ZoneLogic.uniqueName(zones.map(z => z.name), 'Living wall'), shader}, ...zones.slice(place)]);
          }});
      }
      const emptyNote = el('p', {class: 'pz-empty'},
        'No zones yet. A zone is an outline over a real surface (a wall, a door, a window) that gets its own content. ' +
        'Pick a shape to start, then drag its dots onto the surface.');
      const historyHome = el('div', {});                  // Undo and Redo sit here in the Animate tab
      const status = el('p', {class: 'pj-note', 'aria-live': 'polite'});
      const grid = button('Project grid', test);
      const border = button('Project border', () => calibrate(chart?.zone === 'frame' ? null : 'frame'));
      border.title = 'Project a numbered border for a reference photo. Output crop still applies.';
      photo.bar.firstChild.insertBefore(border, viewport.bar);
      const chartButton = button('Project zone chart', () => calibrate(selection));
      const previousChart = button('Previous zone', () => cycleChart(-1));
      const nextChart = button('Next zone', () => cycleChart(1));
      const list = el('div', {class: 'pz-zones', role: 'list', 'aria-label': 'Projection zones'});
      const budgetNote = el('div', {class: 'pz-budget', role: 'status', hidden: true});

      // ---- selected zone ----
      const name = el('input', {type: 'text', maxLength: 32, onchange: () => {
        const value = name.value.trim();
        if (value) setZone({name: value});
        else name.value = selected().name;
      }});
      const on = el('input', {type: 'checkbox', onchange: () => setZone({enabled: on.checked})});
      const cards = {};
      const cardRow = el('div', {class: 'pz-cards', role: 'group', 'aria-label': 'Content'},
        ...Object.entries(modes).map(([value, [label, hint]]) => cards[value] = el('button', {type: 'button', class: 'pz-card',
          'aria-pressed': 'false', onclick: () => chooseMode(value)}, label, el('small', {}, hint))));
      const quota = el('div', {class: 'pz-quota'});
      const mediaCard = ZoneMediaCard.create({pick: pickMedia, setFit(value) {
        if (shownMedia(selected())) setZone({acts: selected().acts.map(act => ({...act, fit: value}))});
      }});
      for (const card of Object.values(mediaCard.cards)) cardRow.insertBefore(card, cards.scene);
      // The clip or picture the zone shows, for the whole show or at its own times, if it shows nothing else.
      const wholeShow = zone => ZoneLogic.fullMedia(zone, App.state.show.duration);
      function shownMedia(zone) {
        return zone && zone.mode !== 'mask' ? wholeShow(zone) || ZoneLogic.soleMedia(zone) : null;
      }
      const tint = (zone, index) => shownMedia(zone) ? palette[index % palette.length] : zone.color;

      const shaders = [];
      const shaderThumb = el('img', {alt: '', hidden: true});
      const shaderTitle = el('strong', {});
      const shaderWarn = el('div', {class: 'pz-quota'});
      const shaderField = el('div', {class: 'pz-shader'}, shaderThumb,
        el('div', {}, shaderTitle, shaderWarn,
          button('Choose shader', () => ZonePickers.shaderGallery({current: selected()?.shader,
            onPick: id => { if (selected()?.mode === 'shader') setZone({shader: id}); }}))));
      ZonePickers.shaders().then(items => { shaders.push(...items); sync(); paint(); });

      function chooseMode(value) {
        const zone = selected();
        const media = shownMedia(zone);
        if (!zone || (value === zone.mode && !media)) return;
        // Another kind of content takes the place of a whole-show clip or picture (which sat on black), or goes
        // under one with its own times.
        const drop = !media ? {} : {...(wholeShow(zone) ? {acts: []} : {}), ...(zone.color === '#000000' ? {color: palette[selection % palette.length]} : {})};
        if (value === 'shader') {
          ZonePickers.shaders().then(items => {
            if (selected() !== zone && selected()?.name !== zone.name) return;
            setZone({...drop, mode: 'shader', outline: undefined, shader: zone.shader || ZoneLogic.defaultShader(items)});
          });
          return;
        }
        setZone({...drop, mode: value, shader: '', outline: value === 'outline' ? (zone.outline || ZoneOutline.neon) : undefined});
      }

      function pickMedia(kind) {
        const zone = selected();
        if (!zone || App.live.active) return;
        const act = shownMedia(zone);
        const current = act?.content === kind ? act.media : undefined;
        const onPick = (media, item) => applyMedia({content: kind, media, label: item?.title || ZoneLogic.mediaLabel(media)},
          null, {card: zone.name});
        if (kind === 'video') ZonePickers.clipGallery({current, onPick});
        else ZonePickers.imageGallery({current, onPick});
      }

      function numeric(min, max, step, change) {
        const input = el('input', {type: 'number', min, max, step, onchange: () => {
          if (Number.isFinite(input.valueAsNumber)) change(clamp(input.valueAsNumber, min, max));
          else sync();
        }});
        return input;
      }
      const level = el('input', {type: 'range', min: 0, max: 1, step: .01, 'aria-label': 'Brightness (0–100)',
        oninput: () => { levelRead.textContent = App.fmtValue(+level.value, 0, 1, .01); },
        onchange: () => setZone({level: +level.value})});
      const levelRead = el('output', {class: 'mono'});
      const period = numeric(.1, 60, 'any', value => setZone({period: value}));
      const phase = numeric(0, 1, 'any', value => setZone({phase: value}));
      const outline = ZoneOutline.create(settings => setZone({
        outline: {...ZoneOutline.defaults, ...selected().outline, ...settings},
      }));
      const color = el('input', {type: 'color', onchange: () => setZone({color: color.value})});
      const color2 = el('input', {type: 'color', onchange: () => setZone({color2: color2.value})});
      const primary = field('Color', color), secondary = field('Second color', color2);
      const timing = el('div', {class: 'pz-fields'}, field('Period (s)', period), field('Phase (0–100)', phase));
      const brightness = el('div', {class: 'pz-range'}, el('label', {}, 'Brightness'), level, levelRead);
      const maskNote = el('p', {class: 'pj-note'}, 'A mask keeps this surface dark. It covers lit zones drawn under it.');

      const sourceInputs = {};
      const source = el('details', {class: 'pz-details'}, el('summary', {}, 'Which part of the picture'),
        el('p', {class: 'pj-note'}, 'Choose the rectangle of the main show picture that appears inside this zone.'),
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

      const keyRows = el('div', {class: 'pz-keys'});
      const keysHome = el('div', {});                 // the playhead moves here in the Shape tab (keyframes follow it)
      const addKey = button('Add keyframe at playhead', () => {
        const zone = selected();
        const time = Math.round(playhead() * 100) / 100;
        if (zone.keys.some(key => key.t === time)) return error('A keyframe already exists at this time.');
        setZone({keys: [...zone.keys, {t: time, value: zone.level, curve: 'linear'}].sort((a, b) => a.t - b.t)});
      });
      const keys = el('details', {class: 'pz-details'}, el('summary', {}, 'Brightness keyframes'),
        el('p', {class: 'pj-note'}, 'Keyframes follow the show playhead. Use brightness 0 to turn a zone off.'),
        keysHome, addKey, keyRows);

      const feather = el('input', {type: 'range', min: 0, max: 64, step: .5, 'aria-label': 'Edge fade (px)',
        oninput: () => { fadeRead.textContent = feather.value; },
        onchange: () => setZone({feather: +feather.value})});
      const fadeRead = el('output', {class: 'mono'});
      const edgeFade = el('div', {class: 'pz-range', title: 'Fade to black inside the contour, in projector pixels'},
        el('label', {}, 'Edge fade (px)'), feather, fadeRead);
      const insert = button('Insert vertex', () => {
        const points = selected().points.slice();
        const index = Math.max(0, handle);
        const a = points[index], b = points[(index + 1) % points.length];
        points.splice(index + 1, 0, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]);
        handle = index + 1;
        dots = selection;
        setZone({points});
      });
      function removeDot() {
        const points = selected().points.filter((_, i) => i !== handle);
        if (!valid(points)) return error('Removing this vertex would make the contour cross itself.');
        handle = Math.min(handle, points.length - 1);
        setZone({points});
      }
      const removeVertex = button('Remove vertex', removeDot);
      const shape = el('details', {class: 'pz-details'}, el('summary', {}, 'Outline points'),
        el('p', {class: 'pj-note'}, 'Drag a dot to move it. To add one, click the line, or press and hold it on a touch ' +
          'screen. Arrow keys nudge the selected dot, or the whole zone when none is selected (Shift 10 px, Alt ¼ px). ' +
          '[ and ] select the previous or next dot; Escape goes back to the whole zone.'),
        el('div', {class: 'pz-actions'}, insert, removeVertex));

      const up = button('↑ Earlier', () => reorder(-1));
      const down = button('↓ Later', () => reorder(1));
      up.setAttribute('aria-label', 'Move zone earlier');
      down.setAttribute('aria-label', 'Move zone later');
      const duplicate = button('Duplicate', duplicateZone);
      const remove = button('Delete', removeZone, 'bad');
      const dotsButton = button('Edit points', () => {
        dots = dots === selection ? -1 : selection;
        handle = -1;
        sync(); paint();
      });
      const contentButton = button('What it shows', () => {
        setFocus(false);
        shows.scrollIntoView({block: 'start', behavior: 'smooth'});
        cards[selected()?.mode]?.focus({preventScroll: true});
      });
      const move = ZoneMove.create({send: adjust, output: () => outputIndex});
      const moveButton = button('Move all', () => showMove(!move.open));
      function showMove(open) {
        if (open && (draft || tracing)) close();
        move.show(open && ZoneMove.movable(zones) && !App.live.active);
        sync();
        if (move.open) canvas.scrollIntoView({block: 'start', behavior: 'smooth'});
      }
      // One press gives the other surfaces what this one shows.
      const onKind = button('', () => useOn('same'));
      const onAll = button('Use this on all zones', () => useOn('all'));
      const reuse = el('div', {class: 'pz-actions pz-reuse'}, onKind, onAll);
      function useOn(group) {
        if (busy() || !selected()) return;
        const targets = ZoneLogic.alike(zones, selection)[group];
        const {zones: next, done, kept} = ZoneLogic.useOn(zones, selection, targets, App.state.show.duration);
        const count = n => (n === 1 ? '1 zone' : n + ' zones');
        const stayed = (n, because) => n && `${count(n)} kept what ${n === 1 ? 'it' : 'they'} had: ${because}.`;
        const why = [
          stayed(kept.shader, `only ${shaderLimit} zones can run a shader at once`),
          stayed(kept.video, 'only 4 videos can play at once'),
          stayed(kept.timed, `${kept.timed === 1 ? 'it has' : 'they have'} a timeline of ${kept.timed === 1 ? 'its' : 'their'} own`),
        ].filter(Boolean).join(' ');
        if (!done) return error(why || 'No zone to change.');
        commit(next);
        offerUndo(`${count(done)} now ${done === 1 ? 'shows' : 'show'} the same as “${selected().name}”.` + (why ? ' ' + why : ''));
      }
      const shows = el('div', {}, el('h3', {class: 'pz-sub'}, 'What it shows'), reuse, cardRow, quota);
      const inspector = el('div', {class: 'pz-inspector'},
        el('div', {class: 'pz-fields'}, field('Name', name), field('Enabled', on)),
        el('div', {class: 'pz-actions'}, up, down),
        shows, mediaCard.row,
        el('div', {class: 'pz-fields'}, primary, secondary), maskNote, shaderField, outline.el,
        timing, brightness, edgeFade, source, keys, shape);

      // ---- layout ----
      const contourTab = button('Shape & content', () => view(false));
      const timelineTab = button('Animate', () => view(true));
      const play = button('Play', () => App.transport(App.state.playing ? 'pause' : 'play'));
      const seek = el('input', {type: 'range', min: 0, max: 60, step: '0.01',
        'aria-label': 'Zone animation playhead', onchange: () => App.transport('seek', {position: +seek.value})});
      const clock = el('output', {class: 'mono'});
      const shelf = ZoneCanvas.createMediaShelf(canvas, applyMedia);
      const focus = button('Expand', () => setFocus(!root.classList.contains('pm-focus')));
      function setFocus(expanded) {
        root.classList.toggle('pm-focus', expanded);
        focus.textContent = expanded ? 'Exit focus' : 'Expand';
        focus.setAttribute('aria-pressed', String(expanded));
      }
      const distribute = button('Span across all Main picture zones', () => {
        const next = ZoneLogic.distribute(zones);
        if (next) commit(next);
      });

      // ---- split into a grid ----
      const splitContent = el('select', {}, el('option', {value: 'repeat'}, 'Repeat'), el('option', {value: 'span'}, 'Span'));
      const gridSize = () => el('input', {type: 'number', min: 1, max: limit, step: 1, value: 2});
      const splitCols = gridSize(), splitRows = gridSize();
      const splitGap = el('input', {type: 'number', min: 0, max: 200, step: 1, value: 0});
      let hovered = null, preview = [], previewKey = '';          // the grid preset under the pointer or focus
      const splitButtons = [
        ...ZoneLogic.GRIDS.map(([cols, rows]) => {
          const preset = button(`${cols} × ${rows}`, () => split(cols, rows));
          const show = value => () => { hovered = value; planSplit(); paint(); };
          for (const [type, value] of [['pointerenter', [cols, rows]], ['focus', [cols, rows]],
            ['pointerleave', null], ['blur', null]]) preset.addEventListener(type, show(value));
          return preset;
        }),
        button('Split', () => split(splitCols.valueAsNumber, splitRows.valueAsNumber)),
      ];
      const splitNote = el('p', {class: 'pj-note'}), splitProblem = el('p', {class: 'pj-note', role: 'status'});
      const splitBox = el('details', {class: 'pz-details'}, el('summary', {}, 'Split into grid'), splitNote,
        el('div', {class: 'pz-fields'}, field('Content of the tiles', splitContent), field('Gap (px)', splitGap)),
        el('div', {class: 'pz-actions pz-grids', role: 'group', 'aria-label': 'Grid presets'}, ...splitButtons.slice(0, -1)),
        el('div', {class: 'pz-fields'}, field('Columns', splitCols), field('Rows', splitRows), splitButtons.at(-1)),
        splitProblem);
      for (const [control, type] of [[splitBox, 'toggle'], [splitCols, 'input'], [splitRows, 'input'],
        [splitGap, 'input'], [splitContent, 'change']]) control.addEventListener(type, () => { planSplit(); paint(); });
      function projectorSize() {
        const {projectionWidth, projectionHeight} = App.state.performance || {};
        return [projectionWidth || 640, projectionHeight || 360];
      }
      const splitResult = (cols, rows) => ZoneLogic.splitZone(zones, selection, cols, rows, splitContent.value,
        splitGap.value === '' ? 0 : splitGap.valueAsNumber, projectorSize());
      // The tiles a split would make, drawn on the canvas while the section is open.
      function planSplit() {
        const [cols, rows] = hovered || [splitCols.valueAsNumber, splitRows.valueAsNumber];
        const open = splitBox.open && !!selected() && !!ZoneLogic.convexQuad(selected().points);
        const key = open ? [savedSignature, selection, cols, rows, splitGap.value, splitContent.value,
          ...projectorSize()].join('|') : '';
        if (key === previewKey) return;
        previewKey = key;
        const result = open ? splitResult(cols, rows) : {};
        preview = result.zones ? result.zones.slice(selection, selection + cols * rows).map(zone => zone.points) : [];
        if (splitProblem.textContent !== (result.error || '')) splitProblem.textContent = result.error || '';
      }
      function split(cols, rows) {
        if (App.live.active || draft || drag || tracing) return;
        const result = splitResult(cols, rows);
        if (result.error) return error(result.error);
        selection = result.index; handle = -1;
        hovered = null; splitBox.open = false;                   // the preview would show the tile split again
        commit(result.zones);
        offerUndo(`Split into ${cols} × ${rows} tiles.`);
      }

      // ---- ripple ----
      const rippleOrder = el('select', {}, ...ZoneLogic.RIPPLE_ORDERS.map(order => el('option', {value: order.id}, order.label)));
      const rippleDelay = el('input', {type: 'number', min: 0, max: 60, step: .05, value: .25});
      const rippleBox = el('details', {class: 'pz-details'}, el('summary', {}, 'Ripple across zones'),
        el('p', {class: 'pj-note'}, 'Makes the animation chase from one surface to the next: steps the phase of the ' +
          'lit Pulse and Outline zones and the start of the acts. Apply it again after changing the layout.'),
        el('div', {class: 'pz-fields'}, field('Order', rippleOrder), field('Delay (s)', rippleDelay),
          button('Apply ripple', () => {
            if (App.live.active || draft || drag || tracing) return;
            const result = ZoneLogic.ripple(zones, {order: rippleOrder.value, delay: rippleDelay.valueAsNumber,
              duration: App.state.show.duration, aspect});
            if (result.error) return error(result.error);
            commit(result.zones);
          })));
      const frames = ZoneFrame.create({
        context: () => ({zones, selection, duration: App.state.show.duration, aspect}),
        offerUndo,
        commit(next) {
          if (App.live.active || draft || drag || tracing) return false;
          commit(next);
          return true;
        },
      });
      const morphs = ZoneMorph.create({
        context: () => ({zones, selection, aspect}),
        offerUndo,
        commit(next) {
          if (App.live.active || draft || drag || tracing) return false;
          commit(next);
          return true;
        },
      });
      inspector.insertBefore(distribute, keys);
      inspector.insertBefore(frames.el, keys);
      inspector.insertBefore(morphs.el, keys);
      inspector.insertBefore(rippleBox, keys);
      inspector.insertBefore(splitBox, keys);

      // ---- welded corners ----
      const weldBox = el('input', {type: 'checkbox', checked: weld, onchange: () => {
        weld = weldBox.checked;
        try { localStorage.setItem('desk.weldCorners', weld ? '1' : '0'); } catch (_) {}
      }});
      const weldToggle = el('label', {class: 'pz-weld',
        title: 'Corners of other zones that sit on the dragged corner move with it. Hold Alt to move only that one.'},
        weldBox, 'Weld corners');
      const history = App.historyControls();                  // under the canvas, or by the tabs in Animate
      const bar = el('div', {class: 'pz-bar', role: 'group', 'aria-label': 'Selected zone'},
        history.root, unpoint, finish, cancel, duplicate, remove, contentButton, dotsButton,
        moveButton);
      const contour = el('div', {class: 'pz-contour'},
        el('div', {class: 'pz-main'},
          el('div', {class: 'pz-frame'}, canvas), bar, move.panel, status, picker, emptyNote, photo.bar,
          el('p', {class: 'pj-note'}, el('a', {href: '/facade', target: '_blank', rel: 'noopener', class: 'pz-facade'},
            'Set up a facade from your phone'), ': marks on the wall, one photo, and the windows and doors are found.'),
          shelf,
          el('div', {class: 'pz-actions pj-views'}, grid, chartButton, previousChart, nextChart,
            el('span', {class: 'sp'}), weldToggle)),
        el('div', {class: 'pz-side'}, list, budgetNote, inspector));
      const timeline = ZoneActs.create({
        playhead,
        settings: timelineSettings,
        selectZone(index) { selection = index; handle = -1; sync(); },
        setActs(acts) { setZone({acts}); },
        patchZone(patch) { setZone(patch); },      // acts and frame times in one undo step
        setZones(next) { commit(next); },
      });
      const transport = el('div', {class: 'pz-transport'}, play, seek, clock);
      const transportHome = el('div', {class: 'pz-transport-home'});      // the playhead sits here in the Animate tab
      const root = el('div', {class: 'pz-root', hidden: true},
        el('div', {class: 'pz-head'}, el('div', {class: 'pz-tabs'}, contourTab, timelineTab), el('span', {class: 'sp'}),
          historyHome, focus),
        transportHome, contour, timeline.el);
      App.on('select', id => { if (id !== 'proj') dropNotice(); });

      root.addEventListener('keydown', e => {
        if (e.key === 'Escape' && !e.defaultPrevented) setFocus(false);
      });
      // A tap or drop in the Media shelf, or (with `card`, the zone's name) a choice made from its Video or Image card,
      // which replaces whatever the zone had.
      async function applyMedia(item, event, {card} = {}) {
        if (busy()) return error('Finish editing the contour first.');
        const point = event ? position(event) : [.5,.5];
        const named = name => zones[selection]?.name === name ? selection : zones.findIndex(z => z.name === name);
        let index = card ? named(card) : event ? topZoneAt(point) : selection;
        if (card && index < 0) return;
        const name = zones[index]?.name;
        const acts = card && !shownMedia(zones[index]) ? (zones[index].acts || []).length : 0;
        if (acts && !await App.confirm(`"${card}" has ${acts} timeline act${acts > 1 ? 's' : ''}. ` +
          `${item.label} replaces ${acts > 1 ? 'them' : 'it'} for the whole show.`, {title: 'Replace the acts?', ok: 'Replace'})) return;
        // Only asked when this pick may also set the show length.
        const seconds = item.content === 'video' && ZoneLogic.mediaShowLength({duration: App.state.show.duration}) ?
          await fetch('/api/clip-length?name=' + encodeURIComponent(item.media)).then(r => r.json())
            .then(reply => reply.seconds).catch(() => 0) : 0;
        if (busy()) return;
        if (name !== undefined) index = named(name);     // it may have moved meanwhile
        if (name !== undefined && index < 0) return;
        const next = zones.slice();
        if (!next[index]) {
          if (next.length >= limit) return error('Zone limit reached.');
          const x = clamp(point[0], .16, .84), y = clamp(point[1], .16, .84);
          index = next.length;
          next.push(newZone([[x-.16,y-.16],[x+.16,y-.16],[x+.16,y+.16],[x-.16,y+.16]], 'color'));
        }
        const duration = App.state.show.duration;
        const timed = card && !wholeShow(next[index]) && ZoneLogic.soleMedia(next[index]);     // keeps its times
        const zone = timed ? ZoneLogic.swapMedia(next[index], item) :
          card ? ZoneLogic.setMedia(next[index], item, duration) :
          ZoneLogic.withMedia(next[index], item, playhead(), duration);
        if (zone.error) return error(zone.error);
        next[index] = zone;
        if (next.filter(z => z.mode === 'shader').length > shaderLimit) return error(ZoneLogic.SHADER_FULL);
        if (item.content === 'video' && !ZoneLogic.videoFits(next)) return error('This output already plays 4 videos at once.');
        const whole = item.content !== 'shader' && !!ZoneLogic.fullMedia(zone, duration);
        const show = App.state.show, output = outputIndex;
        const longer = whole ? ZoneLogic.mediaShowLength({...show,
          outputs: show.outputs.map((o, at) => at === output ? {...o, zones: next} : o)}, seconds) : null;
        selection = index; handle = -1;
        if (longer) {
          zones = ZoneLogic.stretchMedia(next, duration, longer);
          savedSignature = JSON.stringify(zones);
          const mine = zones;
          sync(); paint();
          // One request, so one undo step brings back both the zone and the old length.
          const saved = await timelineSettings(doc => ({duration: longer, loop: true, outputs: doc.outputs.map((o, at) =>
            at === output ? {...o, zones: mine} : {...o, zones: ZoneLogic.stretchMedia(o.zones || [], duration, longer)})}));
          if (!saved) return;
        } else commit(next);
        if (item.content === 'shader') return;
        if (!App.state.playing && playhead() >= App.state.show.duration - .01) App.transport('seek', {position: 0});
        App.toast(timed ? `${zone.name} now shows ${item.label}, at the same times.` : !whole ? 'Added ' + item.label + ' to ' + zone.name + '. Edit timing in Animate.' :
          `${item.label} fills ${zone.name} for the whole show.` + (longer ? ` The show is now ${longer} s and loops.` : ''));
      }
      function view(open) {
        setFocus(false);
        close();
        timelineOpen = open;
        sync();
        paint();
      }

      function setZone(patch, index = selection) {
        if (!zones[index]) return;
        commit(zones.map((zone, at) => at === index ? {...zone, ...patch} : zone));
      }
      function reorder(step) {
        if (App.live.active) return;
        const result = ZoneLogic.moveZone(zones, selection, step);
        if (!result) return;
        selection = result.index; handle = -1;
        commit(result.zones);
      }
      const busy = () => App.live.active || draft || drag || tracing;
      function duplicateZone() {
        if (busy() || !selected()) return;
        if (selected().mode === 'shader' && zones.filter(z => z.mode === 'shader').length >= shaderLimit) return error(ZoneLogic.SHADER_FULL);
        const result = ZoneLogic.duplicateZone(zones, selection);
        if (!result) return error('The most zones are already used.');
        selection = result.index; handle = -1;
        commit(result.zones);
      }
      // At once: the notice has the way back.
      function removeZone() {
        const zone = selected();
        if (!zone || busy()) return;
        const next = zones.filter((_, index) => index !== selection);
        selection = Math.max(0, Math.min(selection, next.length - 1));
        handle = dots = -1;
        commit(next);
        offerUndo(`Deleted “${zone.name}”.`);
      }
      // Delete and Ctrl+D, wherever the focus is in this view.
      window.addEventListener('keydown', e => {
        if (e.defaultPrevented || App.live.active || !canvas.getClientRects().length) return;
        if (e.target.closest?.('input, textarea, select, dialog, [contenteditable="true"]')) return;
        const key = e.key.toLowerCase(), command = e.ctrlKey || e.metaKey;
        if (command && !e.altKey && !e.shiftKey && key === 'd') {
          e.preventDefault();
          if (!e.repeat) duplicateZone();
        } else if (!command && !e.altKey && (key === 'delete' || key === 'backspace')) {
          e.preventDefault();
          if (draft) removeLastPoint();
          else if (e.repeat) return;
          else if (handle >= 0 && selected()?.points.length > 3) removeDot();
          else removeZone();
        }
      });
      // A notice with an Undo button, good only while its change is still the last one here.
      const fingerprint = () => JSON.stringify(zones.map(zone => [zone.name, zone.points, !!zone.frame]));
      function dropNotice() {
        notice?.toast?.dismiss();
        notice = null;
      }
      function offerUndo(message) {
        dropNotice();
        const print = fingerprint();
        notice = {print, toast: App.toast(message, 'ok', {ms: 8000, action: {label: 'Undo', run() {
          if (!App.live.active && fingerprint() === print) App.stepHistory('undo');
        }}})};
      }
      function selectContour(index, vertex = -1) {
        const changed = selection !== index;
        selection = index;
        handle = vertex;
        if (chart && chart.zone !== 'frame' && changed) calibrate(index);
      }
      function cycleChart(step) {
        selectContour((selection + step + zones.length) % zones.length);
        sync(); paint();
      }
      function commit(next, gesture) {
        if (App.live.active) return;
        dropNotice();
        zones = next;
        savedSignature = JSON.stringify(zones);
        update(zones, gesture);
        sync();
        paint();
      }
      function newZone(points, mode) {
        const label = mode === 'mask' ? 'Mask' : 'Zone';
        const base = {name: ZoneLogic.uniqueName(zones.map(z => z.name), label + ' ' + (zones.length + 1)), mode, enabled: true,
          points, color: palette[zones.length % palette.length], color2: '#000000',
          source: {x: 0, y: 0, w: 1, h: 1}, level: 1, period: 2, phase: 0, keys: []};
        return base;
      }
      function addShape(kind) {
        tracing = null;
        if (zones.length >= limit || App.live.active) return;
        draft = null;
        timelineOpen = false;
        selection = zones.length;
        handle = -1;
        commit([...zones, newZone(ZoneLogic.shapePoints(kind, {aspect, count: zones.length}), 'color')]);
        canvas.focus({preventScroll: true});
      }
      function start(mode) {
        tracing = null;
        if (zones.length >= limit || App.live.active) return;
        viewport.edit();
        draft = {mode, points: [], hover: null};
        canvas.focus({preventScroll: true});
        dropNotice();                      // its Undo would reach an earlier change
        sync();
        paint();
      }
      // While a contour is open, undo takes back its last point, and nothing else.
      function removeLastPoint() {
        if (!draft) return;
        if (draft.traced) return close();
        draft.points.pop();
        draft.hover = null;
        sync();
        paint();
      }
      // Ahead of the desk's own Ctrl+Z (ui/history.js), which would undo an earlier, finished change.
      window.addEventListener('keydown', e => {
        if (!draft || !canvas.getClientRects().length || !(e.ctrlKey || e.metaKey) || e.altKey || e.key.toLowerCase() !== 'z') return;
        if (e.target.closest?.('input:not([type=range]), textarea, [contenteditable="true"]')) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        if (!e.shiftKey) removeLastPoint();
      }, true);
      // A second finger: whatever the first one began is taken back.
      function abandon() {
        cancelAnimationFrame(holdFrame);
        tap = null;
        if (drag?.moved) update(zones, drag.gesture);
        drag = null;
        if (draft) draft.hover = null;
        sync();
        paint();
      }
      // The second finger may land outside the canvas.
      document.addEventListener('pointerdown', e => {
        if (e.pointerType === 'touch' && !e.isPrimary && (drag?.touch || tap)) abandon();
      }, true);
      function close() {
        tracing = null;
        tap = null;
        draft = null;
        cancelAnimationFrame(holdFrame);
        if (drag?.moved) update(zones, drag.gesture);
        drag = null;
        sync();
        paint();
      }
      function endDraft() {
        if (zones.length >= limit) return error('Zone limit reached.');
        if (!draft || !valid(draft.points)) return error('Use at least three points and a contour without crossings.');
        const mode = draft.mode;
        const next = [...zones, newZone(draft.points, mode)];
        draft = null;
        selection = dots = zones.length;                          // what was just drawn keeps its dots
        handle = -1;
        commit(next);
      }

      // ---- canvas ----
      function pointsOnScreen(points) {
        ctx.beginPath();
        for (const [x, y] of points) ctx.lineTo(x * viewWidth, y * viewHeight);
      }
      function hatch(points, colorValue) {
        const box = ZoneLogic.boundsOf(points);
        ctx.save();
        pointsOnScreen(points); ctx.closePath(); ctx.clip();
        ctx.strokeStyle = colorValue; ctx.lineWidth = 1; ctx.beginPath();
        const x0 = box.left * viewWidth, x1 = box.right * viewWidth, y0 = box.top * viewHeight, y1 = box.bottom * viewHeight;
        for (let x = x0 - (y1 - y0); x < x1; x += 9) { ctx.moveTo(x, y1); ctx.lineTo(x + (y1 - y0), y0); }
        ctx.stroke();
        ctx.restore();
      }
      function centroid(points) {
        const box = ZoneLogic.boundsOf(points);
        return [(box.left + box.right) / 2 * viewWidth, (box.top + box.bottom) / 2 * viewHeight];
      }
      // Static local thumbnails keep the canvas legible even with the GPU monitor off.
      const previews = new Map();
      function paintShader(zone, points) {
        const id = zone.shader, src = shaders.find(s => s.id === id)?.thumbnail;
        if (!src) return false;
        let img = previews.get(id);
        if (!img) {
          if (previews.size >= 12) previews.delete(previews.keys().next().value);
          img = new Image();
          previews.set(id, img);
          img.onload = paint;
          img.src = src;
        }
        if (!img.complete || !img.naturalWidth) return false;
        const b = ZoneLogic.boundsOf(points), r = zone.source;
        ctx.save();
        ctx.clip();
        ctx.globalAlpha *= photo.loaded ? .62 : .9;
        ctx.drawImage(img, r.x * img.width, r.y * img.height, r.w * img.width, r.h * img.height,
          b.left * viewWidth, b.top * viewHeight, (b.right-b.left) * viewWidth, (b.bottom-b.top) * viewHeight);
        ctx.restore();
        return true;
      }
      function paintZone(zone, index, points) {
        const picked = index === selection;
        const cutout = zone.mode === 'mask';
        const color = tint(zone, index);
        ctx.save();
        ctx.globalAlpha = (chart && chart.zone !== 'frame' && index !== chart.zone ? .23 : 1) * (zone.enabled ? 1 : .45);
        pointsOnScreen(points); ctx.closePath();
        if (zone.mode === 'gradient') {
          const box = ZoneLogic.boundsOf(points);
          const g = ctx.createLinearGradient(0, box.top * viewHeight, 0, box.bottom * viewHeight);
          g.addColorStop(0, zone.color + '88'); g.addColorStop(1, zone.color2 + '88');
          ctx.fillStyle = g; ctx.fill();
        } else if (cutout) { ctx.fillStyle = '#05080d'; ctx.fill(); }
        else if (zone.mode !== 'outline') { ctx.fillStyle = color + (picked ? '5c' : '3d'); ctx.fill(); }
        if (zone.mode === 'shader') {
          if (!paintShader(zone, points)) hatch(points, '#9b7bff77');
        }
        else if (zone.mode === 'scene') hatch(points, '#ffffff33');
        else if (cutout) hatch(points, '#657083aa');
        pointsOnScreen(points); ctx.closePath();
        ctx.strokeStyle = cutout ? '#b2bfce' : zone.mode === 'shader' ? '#9b7bff' : color;
        ctx.setLineDash(!zone.enabled || cutout ? [5, 4] : []);
        ctx.lineWidth = picked ? 3 : zone.mode === 'outline' ? 2.5 : 1.5;
        if (picked) { ctx.shadowColor = ctx.strokeStyle; ctx.shadowBlur = 10; }
        ctx.stroke();
        ctx.restore();
        // label
        const [cx, cy] = centroid(points);
        ctx.save();
        ctx.globalAlpha = chart && chart.zone !== 'frame' && index !== chart.zone ? .3 : (zone.enabled ? 1 : .55);
        ctx.font = (picked ? '700 ' : '600 ') + '12px system-ui,sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.lineWidth = 3; ctx.strokeStyle = 'rgba(5,8,13,.85)'; ctx.strokeText(zone.name, cx, cy);
        ctx.fillStyle = picked ? '#ffffff' : '#c8d3e0'; ctx.fillText(zone.name, cx, cy);
        ctx.restore();
      }
      // The line at its distance from the contour, with a wider faint stroke for the glow.
      function paintFrame(zone, index, points) {
        const {color, level, offset, outline} = zone.frame;
        const scale = viewWidth / (App.state.performance?.projectionWidth || 640);
        const path = FrameLogic.offsetPoints(points.map(([x, y]) => [x * viewWidth, y * viewHeight]), offset * scale);
        const alpha = (chart && chart.zone !== 'frame' && index !== chart.zone ? .23 : 1) * (.3 + .7 * level);
        const width = clamp(2 * outline.width * scale, 2, 6);
        let ink = color;
        if (outline.style === 'rainbow') {
          const box = ZoneLogic.boundsOf(points);
          ink = ctx.createLinearGradient(box.left * viewWidth, 0, box.right * viewWidth, 0);
          ['#ff4f6d', '#ffd24f', '#4fe39b', '#4f9dff'].forEach((stop, i) => ink.addColorStop(i / 3, stop));
        }
        ctx.save();
        ctx.beginPath();
        for (const [x, y] of path) ctx.lineTo(x, y);
        ctx.closePath();
        ctx.strokeStyle = ink;
        ctx.lineJoin = 'round';
        ctx.globalAlpha = alpha * .25;
        ctx.lineWidth = width + clamp(outline.halo * scale, 4, 18);
        ctx.stroke();
        ctx.globalAlpha = alpha;
        ctx.lineWidth = width;
        if (outline.style === 'dashes') ctx.setLineDash([9, 6]);
        ctx.stroke();
        ctx.restore();
      }
      function paint() {
        if (!active || timelineOpen || !canvas.clientWidth || !canvas.clientHeight) return;
        viewWidth = canvas.clientWidth * viewport.scale;
        viewHeight = canvas.clientHeight * viewport.scale;
        ctx.setTransform(canvas.width / canvas.clientWidth, 0, 0, canvas.height / canvas.clientHeight, 0, 0);
        ctx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
        ctx.setLineDash([]);
        ctx.translate(viewport.left, viewport.top);
        photo.paint(ctx, viewWidth, viewHeight);
        paintGrid();
        paintContent();
      }
      function paintGrid() {
        if (photo.loaded && !pattern) return;

        ctx.beginPath();
        for (let i = 1; i < 8; i++) {
          ctx.moveTo(viewWidth * i / 8, 0); ctx.lineTo(viewWidth * i / 8, viewHeight);
          ctx.moveTo(0, viewHeight * i / 8); ctx.lineTo(viewWidth, viewHeight * i / 8);
        }
        ctx.strokeStyle = pattern ? '#3f4d64' : '#242d40';
        ctx.lineWidth = 1;
        ctx.stroke();
      }
      function paintContent() {
        const ordered = zones.map((zone, index) => ({zone, index}));
        ordered.sort((a, b) => Number(a.zone.mode === 'mask') - Number(b.zone.mode === 'mask') ||
          Number(a.index === selection) - Number(b.index === selection));
        for (const {zone, index} of ordered) paintZone(zone, index, (drag?.zones || zones)[index].points);
        // Frames go over every zone and mask, as on the projector.
        zones.forEach((zone, index) => { if (zone.frame && zone.enabled) paintFrame(zone, index, (drag?.zones || zones)[index].points); });
        ctx.globalAlpha = 1;
        ctx.setLineDash([]);
        if (!zones.length && !draft && !photo.loaded) {
          ctx.fillStyle = '#6d7b8c'; ctx.font = '13px system-ui,sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          ctx.fillText('Add a zone to start', viewWidth / 2, viewHeight / 2);
        }
        paintPreview();
        const zone = selected();
        if (zone?.morph && !drag) paintMorph(zone);
        const big = coarse();
        const box = boxed(selection) && ZoneLogic.boundsOf(drag?.points || zone.points);
        if (box) paintBox(box, big);
        (box ? [] : drag?.points || zone?.points || []).forEach(([x, y], i) => {
          ctx.beginPath();
          const numbered = chart?.zone === selection;
          const radius = numbered ? (i === handle ? 11 : 9) : (big ? (i === handle ? 11 : 9) : (i === handle ? 6 : 4.5));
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
        paintHold();
        if (draft?.points.length) {
          pointsOnScreen(draft.hover ? [...draft.points, draft.hover] : draft.points);
          if (draft.traced) { ctx.closePath(); ctx.fillStyle = '#42ffd044'; ctx.fill(); }
          ctx.setLineDash([4, 3]);
          ctx.strokeStyle = '#8fc5ff'; ctx.lineWidth = 2;
          ctx.stroke(); ctx.setLineDash([]);
          draft.points.forEach(([x, y], i) => {
            ctx.beginPath(); ctx.arc(x * viewWidth, y * viewHeight, i === 0 && draft.points.length >= 3 ? (big ? 11 : 7) : (big ? 7 : 4), 0, Math.PI * 2);
            ctx.fillStyle = i === 0 ? '#ffffff' : '#8fc5ff'; ctx.fill();
          });
        }
      }
      // Where the handle of a box sits, in pixels: its lower right corner, kept whole inside the picture.
      const boxHandle = (box, big = coarse()) => {
        const radius = big ? 12 : 8;
        return {radius, x: Math.min(box.right * viewWidth, viewWidth - radius), y: Math.min(box.bottom * viewHeight, viewHeight - radius)};
      };
      function paintBox(box, big) {                           // a dashed box and the handle that resizes it
        const {x, y, radius} = boxHandle(box, big), arrow = radius * .5;
        ctx.save();
        ctx.setLineDash([5, 4]); ctx.lineWidth = 1.5; ctx.strokeStyle = '#8fc5ff';
        ctx.strokeRect(box.left * viewWidth, box.top * viewHeight, (box.right - box.left) * viewWidth,
          (box.bottom - box.top) * viewHeight);
        ctx.setLineDash([]);
        ctx.beginPath(); ctx.arc(x, y, radius, 0, Math.PI * 2);
        ctx.fillStyle = '#f3f7fd'; ctx.fill();
        ctx.lineWidth = 1.5; ctx.strokeStyle = '#111827'; ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x - arrow, y - arrow); ctx.lineTo(x + arrow, y + arrow);
        for (const side of [-1, 1]) {
          ctx.moveTo(x + side * arrow, y); ctx.lineTo(x + side * arrow, y + side * arrow); ctx.lineTo(x, y + side * arrow);
        }
        ctx.stroke();
        ctx.restore();
      }
      function paintMorph(zone) {                             // the shapes the outline will turn into
        ctx.save();
        ctx.setLineDash([3, 5]); ctx.lineWidth = 1.5; ctx.strokeStyle = '#ffffffb0';
        for (const points of MorphLogic.shapesOnScreen(zone)) { pointsOnScreen(points); ctx.closePath(); ctx.stroke(); }
        ctx.restore();
      }
      function paintPreview() {                               // thin dashed outlines of the tiles of a split
        if (draft || drag?.moved) return;
        ctx.save();
        for (const points of preview) {
          pointsOnScreen(points); ctx.closePath();
          ctx.setLineDash([]); ctx.lineWidth = 3; ctx.strokeStyle = 'rgba(5,8,13,.8)'; ctx.stroke();
          ctx.setLineDash([4, 3]); ctx.lineWidth = 1; ctx.strokeStyle = '#ffffff'; ctx.stroke();
        }
        ctx.restore();
      }
      function paintHold() {                                  // a ring that fills around the finger during a long press
        if (!drag?.edge || !(drag.held > .15)) return;
        const [x, y] = drag.edge.point;
        ctx.save();
        ctx.beginPath();
        ctx.arc(x * viewWidth, y * viewHeight, 30, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * drag.held);
        ctx.lineWidth = 7; ctx.strokeStyle = 'rgba(5,8,13,.8)'; ctx.stroke();
        ctx.lineWidth = 4; ctx.strokeStyle = '#ffffff'; ctx.stroke();
        ctx.restore();
      }
      new ResizeObserver(() => {
        viewWidth = canvas.clientWidth;
        viewHeight = canvas.clientHeight;
        if (!viewWidth || !viewHeight) return;
        const ratio = window.devicePixelRatio || 1;
        canvas.width = Math.round(viewWidth * ratio);
        canvas.height = Math.round(viewHeight * ratio);
        viewport.resize();
      }).observe(canvas);

      // ---- pointer ----
      const position = viewport.point;
      const distance = (a, b) => Math.hypot((a[0] - b[0]) * viewWidth, (a[1] - b[1]) * viewHeight);
      function snap(point, alt, own, peers = []) {
        if (alt) return point;
        let closest = point, radius = 10;
        for (let index = 0; index < zones.length; index++) {
          // Welded peers move with the grabbed corner, so they cannot hold it at their old position.
          if (index === own || peers.some(peer => peer.index === index)) continue;
          for (const candidate of zones[index].points) {
            const gap = distance(point, candidate);
            if (gap < radius) { radius = gap; closest = candidate; }
          }
        }
        return closest === point ? photo.snap(point, viewWidth) : closest.slice();
      }
      // The nearest corner within `radius` pixels, the selected zone first. The middle third of a zone always moves it:
      // no corner is taken there, and from inside a small zone its corners reach less far.
      function hitPoint(point, radius) {
        const order = [selection, ...zones.map((_, i) => i).filter(i => i !== selection).reverse()];
        const top = topZoneAt(point), own = selected();
        const held = own && inside(point, own.points), middle = top >= 0 && inMiddle(point, zones[top].points);
        for (const index of order) {
          // From inside the selected zone, only a zone lying over it there offers its corners.
          if (!zones[index] || boxed(index) || (index !== selection && (middle || (held && index !== top)))) continue;
          const points = zones[index].points, within = inside(point, points);
          if (within && inMiddle(point, points)) continue;
          let vertex = -1, nearest = radius;
          points.forEach((corner, i) => {
            const gap = distance(corner, point);
            const reach = within ? Math.min(radius, .6 * distance(corner, centreOf(points))) : radius;
            if (gap < reach && gap < nearest) { vertex = i; nearest = gap; }
          });
          if (vertex >= 0) return {index, vertex};
        }
        return null;
      }
      // Nearest edge of the selected zone: {edge, point} within `radius` pixels.
      function hitEdge(point, radius) {
        const zone = selected();
        if (!zone) return null;
        let best = null;
        zone.points.forEach((a, i) => {
          const b = zone.points[(i + 1) % zone.points.length];
          const ax = a[0] * viewWidth, ay = a[1] * viewHeight, bx = b[0] * viewWidth, by = b[1] * viewHeight;
          const px = point[0] * viewWidth, py = point[1] * viewHeight;
          const lengthSq = (bx - ax) ** 2 + (by - ay) ** 2;
          const t = lengthSq ? clamp(((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / lengthSq) : 0;
          const gap = Math.hypot(px - (ax + t * (bx - ax)), py - (ay + t * (by - ay)));
          if (gap < radius && (!best || gap < best.gap)) best = {edge: i, gap, point: [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]};
        });
        return best;
      }
      function topZoneAt(point) {
        const order = zones.map((_, i) => i).sort((a, b) => Number(zones[a].mode === 'mask') - Number(zones[b].mode === 'mask'));
        for (const index of order.reverse()) if (inside(point, zones[index].points)) return index;
        return -1;
      }
      // A tap on the canvas while a contour is traced or drawn.
      function place(point, alt, touch) {
        if (tracing) return tracePoint(point);
        if (!draft || draft.traced) return;
        if (draft.points.length >= 3 && distance(draft.points[0], point) < (touch ? 14 : 10)) return endDraft();
        if (draft.points.length < limit) draft.points.push(snap(point, alt, -1));
        sync(); paint();
      }
      // A finger acts when it lifts without having moved; a mouse at once.
      function onRelease(e, run) {
        if (e.pointerType !== 'touch') return run();
        tap = {id: e.pointerId, x: e.clientX, y: e.clientY, run};
      }
      canvas.addEventListener('pointerdown', e => {
        if (App.live.active || !e.isPrimary || e.button !== 0) return;
        e.preventDefault();
        canvas.focus({preventScroll: true});
        const point = position(e), touch = e.pointerType === 'touch';
        tap = null;
        if (tracing || draft) return onRelease(e, () => place(point, e.altKey, touch));
        const box = boxed(selection) && ZoneLogic.boundsOf(selected().points);
        const corner = box && boxHandle(box, touch);
        const sizing = box && distance(point, [corner.x / viewWidth, corner.y / viewHeight]) < (touch ? 22 : 12);
        const hit = !sizing && hitPoint(point, touch ? 22 : 12);
        const slop = touch ? 8 : 4;                                // movement below this is a press, not a drag
        if (sizing) {
          drag = {kind: 'size', index: selection, id: e.pointerId, origin: point, base: selected().points,
            points: selected().points};
        } else if (hit) {
          // A first tap on another zone only selects it.
          if (hit.index !== selection && touch) return onRelease(e, () => { selectContour(hit.index, -1); sync(); paint(); });
          selectContour(hit.index, hit.vertex);
          drag = {kind: 'vertex', index: selection, vertex: handle, id: e.pointerId, points: selected().points,
            peers: ZoneLogic.weldPeers(zones, selection, handle)};
        } else {
          let index = topZoneAt(point);
          const near = selected() && !boxed(selection) && hitEdge(point, touch ? 16 : 8);
          // Just off the line of the selected zone is still on it, unless that is clearly on another zone.
          const edge = near && (index < 0 || near.gap < slop || inside(point, selected().points)) ? near : null;
          if (edge) index = selection;
          if (index < 0) return onRelease(e, () => { handle = -1; sync(); paint(); });
          if (index !== selection && touch) return onRelease(e, () => { selectContour(index, -1); sync(); paint(); });
          selectContour(index, -1);
          drag = {kind: 'move', index: selection, id: e.pointerId, origin: point, base: selected().points,
            points: selected().points, edge: selected().points.length < limit ? edge : null};
        }
        // The desk makes one undo step of everything sent under the same gesture.
        Object.assign(drag, {start: [e.clientX, e.clientY], began: e.timeStamp, slop, touch, gesture: `zones ${Date.now()} ${Math.random()}`});
        drag.zones = zones.map((zone, index) => index === drag.index ? {...zone, points: drag.points} : zone);
        canvas.setPointerCapture(e.pointerId);
        if (touch && drag.edge) startHold();
        sync(); paint();
      });
      // The selected contour with a dot added on `edge`, or null if that would cross itself.
      function withDot(edge) {
        const points = selected().points.slice();
        points.splice(edge.edge + 1, 0, edge.point);
        return valid(points) ? points : null;
      }
      function startHold() {
        const began = performance.now(), press = drag;
        cancelAnimationFrame(holdFrame);
        const tick = () => {
          if (drag !== press || !press.edge) return;
          press.held = (performance.now() - began) / HOLD_MS;
          if (press.held < 1) { holdFrame = requestAnimationFrame(tick); return paint(); }
          const points = withDot(press.edge);
          if (points) {                                              // the finger now holds the new dot
            handle = press.edge.edge + 1;
            dots = selection;
            Object.assign(press, {kind: 'vertex', vertex: handle, points, added: true, peers: [],
              zones: zones.map((zone, index) => index === press.index ? {...zone, points} : zone)});
          }
          press.edge = null;
          sync(); paint();
        };
        holdFrame = requestAnimationFrame(tick);
      }
      canvas.addEventListener('contextmenu', e => { if (drag) e.preventDefault(); });
      canvas.addEventListener('pointermove', e => {
        if (draft && !draft.traced) {
          draft.hover = snap(position(e), e.altKey, -1);
          paint();
        } else if (drag?.id === e.pointerId) {
          if (!drag.active) {
            const across = Math.abs(e.clientX - drag.start[0]), down = Math.abs(e.clientY - drag.start[1]);
            if (Math.hypot(across, down) < drag.slop) return;
            // A quick swipe up or down over the zone is meant for the page, which the browser then scrolls.
            if (drag.touch && drag.kind === 'move' && down > 1.5 * across && down / (e.timeStamp - drag.began) > FLICK) {
              return close();
            }
            drag.active = true;
            drag.edge = null;                                        // a drag, not a press on the line
            cancelAnimationFrame(holdFrame);
          }
          let points, peers = [];
          if (drag.kind === 'size') {
            const point = position(e);
            points = ZoneLogic.resizeBox(drag.base, point[0] - drag.origin[0], point[1] - drag.origin[1],
              [24 / viewWidth, 24 / viewHeight]);
          } else if (drag.kind === 'move') {
            const point = position(e);
            const box = ZoneLogic.boundsOf(drag.base);
            const dx = clamp(point[0] - drag.origin[0], -box.left, 1 - box.right);
            const dy = clamp(point[1] - drag.origin[1], -box.top, 1 - box.bottom);
            points = drag.base.map(([x, y]) => [x + dx, y + dy]);
          } else {
            if (weld && !e.altKey) peers = drag.peers || [];
            const point = snap(position(e), e.altKey, drag.index, peers);
            points = drag.points.map((old, i) => i === drag.vertex ? point : old);
          }
          // Built from the zones as they were, so releasing the weld (Alt) puts the peers back.
          const next = ZoneLogic.moveCorner(zones, drag.index, points, drag.vertex, peers);
          if (next) {
            drag.points = points;
            drag.zones = next;
            drag.moved = true;
            update(next, drag.gesture);
            paint();
          }
        }
      });
      // Keep the page still while a finger holds a dot or a box handle, or drags a zone.
      canvas.addEventListener('touchstart', e => { if (drag && drag.kind !== 'move') e.preventDefault(); }, {passive: false});
      canvas.addEventListener('touchmove', e => { if (drag && (drag.active || drag.kind !== 'move')) e.preventDefault(); }, {passive: false});
      canvas.addEventListener('pointercancel', () => { tap = null; });
      canvas.addEventListener('pointerup', e => {
        if (tap?.id === e.pointerId) {
          const {x, y, run} = tap;
          tap = null;
          if (Math.hypot(e.clientX - x, e.clientY - y) < TAP_SLOP) run();
          return;
        }
        if (drag?.id !== e.pointerId) return;
        const {points, zones: next, edge, touch, added, gesture} = drag, moved = drag.moved || added;
        drag = null;
        cancelAnimationFrame(holdFrame);
        const dotted = !moved && edge && !touch ? withDot(edge) : null;      // a mouse click on the line
        if (dotted) { handle = edge.edge + 1; dots = selection; setZone({points: dotted}); }
        else if (moved && points !== selected()?.points) commit(next, gesture);
        else { sync(); paint(); }
      });
      canvas.addEventListener('lostpointercapture', () => { if (drag) close(); });
      canvas.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
          if (handle >= 0 && !draft && !drag && !tracing) {           // from a dot back to the whole zone
            e.preventDefault();
            handle = -1;
            sync(); return paint();
          }
          if (draft || drag || tracing) e.preventDefault();
          return close();
        }
        if (draft && e.key === 'Enter') { e.preventDefault(); endDraft(); return; }
        const zone = selected();
        if (!zone || draft) return;
        if (e.key === '[' || e.key === ']') {
          const n = zone.points.length;
          dots = selection;
          handle = handle < 0 ? 0 : (handle + (e.key === ']' ? 1 : n - 1)) % n;
          sync(); paint();
          return;
        }
        const directions = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]};
        const direction = directions[e.key];
        if (!direction || !viewWidth || !viewHeight || drag) return;
        e.preventDefault();
        const step = e.altKey ? .25 : e.shiftKey ? 10 : 1;
        const [width, height] = projectorSize();
        if (handle < 0) {                          // the whole zone, stopping at the edges of the picture
          const box = ZoneLogic.boundsOf(zone.points);
          const dx = clamp(direction[0] * step / width, -box.left, 1 - box.right);
          const dy = clamp(direction[1] * step / height, -box.top, 1 - box.bottom);
          if (dx || dy) setZone({points: zone.points.map(([x, y]) => [clamp(x + dx), clamp(y + dy)])});
          return;
        }
        const points = zone.points.map(([x, y], index) => index === handle ?
          [clamp(x + direction[0] * step / width), clamp(y + direction[1] * step / height)] : [x, y]);
        // Alt is the quarter-pixel step here, so welded corners still follow a nudge.
        const next = ZoneLogic.moveCorner(zones, selection, points, handle,
          weld ? ZoneLogic.weldPeers(zones, selection, handle) : []);
        if (next) commit(next);
      });

      // ---- sync ----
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
            el('option', {value: 'linear'}, 'Fade'), el('option', {value: 'hold'}, 'Hold'));
          curve.value = key.curve;
          const del = button('Remove', () => setZone({keys: selected().keys.filter((_, i) => i !== index)}));
          del.setAttribute('aria-label', 'Remove keyframe ' + (index + 1));
          return el('div', {class: 'pz-key'}, field('Time (s)', t), field('Level', value), field('Curve', curve), del);
        }));
      }

      function syncList() {
        const sig = JSON.stringify(zones.map(z => [z.name, z.enabled, z.mode, z.color, z.frame?.color, shownMedia(z)?.content]));
        if (sig !== listSignature) {
          listSignature = sig;
          list.replaceChildren(...zones.map((z, index) => {
            const media = shownMedia(z)?.content;
            const swatch = el('span', {class: 'pz-swatch', style: {backgroundColor: z.mode === 'mask' ? '#657083' : z.mode === 'shader' ? '#9b7bff' : tint(z, index)}});
            const pick = el('button', {type: 'button', class: 'pz-pick-zone', onclick: () => { selectContour(index); sync(); paint(); }}, swatch, z.name);
            const eye = el('button', {type: 'button', class: 'pz-eye', 'aria-pressed': String(z.enabled),
              'aria-label': (z.enabled ? 'Hide zone ' : 'Show zone ') + z.name, title: z.enabled ? 'Visible: tap to hide' : 'Hidden: tap to show',
              onclick: () => setZone({enabled: !z.enabled}, index)}, z.enabled ? '◉' : '○');
            const mark = z.frame && el('span', {class: 'pz-framemark', role: 'img', 'aria-label': 'Has a frame',
              title: 'Has a frame', style: {borderColor: z.frame.color}});
            const badge = el('span', {class: 'pz-badge'}, media === 'video' ? 'Video' : media ? 'Image' : modes[z.mode]?.[0] || z.mode);
            return el('div', {class: 'pz-row' + (z.enabled ? '' : ' off'), role: 'listitem'}, pick,
              el('span', {class: 'pz-tags'}, mark || '', badge), eye);
          }));
        }
        [...list.children].forEach((row, index) => {
          row.classList.toggle('on', index === selection);
          row.querySelector('.pz-pick-zone').setAttribute('aria-pressed', String(index === selection));
        });
      }

      function sync() {
        if (dots !== selection) dots = -1;
        if (!active) return;
        const zone = selected();
        contour.hidden = timelineOpen;
        contourTab.classList.toggle('on', !timelineOpen);
        contourTab.setAttribute('aria-pressed', String(!timelineOpen));
        timelineTab.classList.toggle('on', timelineOpen);
        timelineTab.setAttribute('aria-pressed', String(timelineOpen));
        history.render(App.state);
        history.root.hidden = !!draft || !!tracing;
        if (history.root.parentNode !== (timelineOpen ? historyHome : bar)) {
          if (timelineOpen) historyHome.append(history.root);
          else bar.prepend(history.root);
        }
        focus.hidden = timelineOpen;
        unpoint.hidden = !draft || !!draft.traced;
        unpoint.disabled = !draft?.points.length;
        planSplit();
        timeline.render(zones, selection, timelineOpen);
        picker.hidden = !!draft || !!tracing;
        picker.classList.toggle('all', !zones.length);      // the first time, everything on offer is in view
        emptyNote.hidden = !!zones.length || !!draft || photo.loaded;
        for (const choice of picker.children) choice.disabled = zones.length >= limit;
        const movable = ZoneMove.movable(zones);
        if (draft || tracing || timelineOpen || !movable || App.live.active) move.show(false);
        duplicate.hidden = remove.hidden = contentButton.hidden = !zone || !!draft || !!tracing || move.open;
        dotsButton.hidden = duplicate.hidden || zone.points.length < BOXED || chart?.zone === selection;
        dotsButton.textContent = dots === selection ? 'Done with points' : 'Edit points';
        duplicate.disabled = zones.length >= limit;
        moveButton.hidden = !movable || !!draft || !!tracing;
        moveButton.textContent = move.open ? 'Done moving' : 'Move all';
        moveButton.classList.toggle('on', move.open);
        moveButton.setAttribute('aria-expanded', String(move.open));
        status.hidden = move.open;
        finish.hidden = !draft;
        cancel.hidden = !draft && !tracing;
        finish.textContent = draft?.traced ? 'Accept contour' : 'Close contour';
        finish.disabled = !draft || !valid(draft.points);
        grid.classList.toggle('on', pattern);
        grid.setAttribute('aria-pressed', String(pattern));
        const framing = chart?.zone === 'frame';
        border.disabled = !outputEnabled;
        border.classList.toggle('on', framing);
        border.setAttribute('aria-pressed', String(framing));
        border.textContent = framing ? 'End border' : 'Project border';
        chartButton.disabled = !zone || !!draft || !outputEnabled;
        chartButton.classList.toggle('on', chart?.zone === selection);
        chartButton.setAttribute('aria-pressed', String(chart?.zone === selection));
        previousChart.hidden = nextChart.hidden = !chart || framing || zones.length < 2;
        previousChart.disabled = nextChart.disabled = !!draft;
        const full = zones.length >= limit && !draft ? `That is the most zones one projector takes (${limit}). ` : '';
        const help = tracing ? 'Tap inside a distinct area of the photo. Adjust tolerance if needed.' :
          draft?.traced ? 'Check the traced contour. Accept to create the zone or cancel to try again.' :
          photo.loaded && !zone && !draft ? 'Use Auto trace or add a zone to follow the photo.' :
          draft ? 'Tap along the surface to place points. Tap the first (white) point or press Close contour to finish.' :
          framing ? 'Photograph the entire outer border. End the border to restore the output.' :
          chart ? 'Vertex 1 is the contour origin. The arrow on the projector marks the first edge.' :
          boxed(selection) ? 'Drag the shape to move it, and the round handle at its corner to resize it. ' +
            'Edit points shows its dots.' :
          (zone ? 'Drag the white dots onto the surface corners. Drag the zone to move it (or use the arrow keys). ' +
            (coarse() ? 'Press and hold the line to add a dot.' : 'Click the line to add a dot.') :
            'Pick a shape below, or draw your own.');
        if (status.textContent !== full + help) status.textContent = full + help;
        syncList();

        const home = timelineOpen ? transportHome : keysHome;
        if (transport.parentNode !== home) home.append(transport);
        const state = App.state;
        play.textContent = state.playing ? 'Pause' : 'Play';
        seek.max = state.show.duration;
        if (document.activeElement !== seek) seek.value = playhead();
        clock.textContent = App.fmtTime(playhead());

        const budgetKey = JSON.stringify(zones.map(z => [z.mode, z.enabled, z.outline, z.frame?.level, z.frame?.outline, z.acts && z.acts.filter(a => a.content === 'shader').length, ZoneLogic.areaOf(z.points).toFixed(2)]));
        if (budgetKey !== budgetSignature) {
          budgetSignature = budgetKey;
          const result = ZoneLogic.budget(zones);
          budgetNote.hidden = !result.notes.length;
          budgetNote.replaceChildren(...result.notes.map(note => el('p', {}, '⚠ ' + note)));
        }
        inspector.hidden = !zone;
        if (!zone) return;
        const values = [[name, zone.name], [period, zone.period],
          [phase, zone.phase], [color, zone.color], [color2, zone.color2],
          ...Object.entries(sourceInputs).map(([key, input]) => [input, zone.source[key]])];
        for (const [input, value] of values) if (document.activeElement !== input) input.value = value;
        if (document.activeElement !== level) { level.value = zone.level; levelRead.textContent = App.fmtValue(+level.value, 0, 1, .01); }
        on.checked = zone.enabled;
        const isMask = zone.mode === 'mask';
        const media = shownMedia(zone);
        const isShader = zone.mode === 'shader' && !media;
        const shaderZones = zones.filter(z => z.mode === 'shader').length;
        for (const [value, card] of Object.entries(cards)) {
          card.setAttribute('aria-pressed', String(!media && zone.mode === value));
          card.disabled = value === 'shader' && zone.mode !== 'shader' && shaderZones >= shaderLimit;
        }
        mediaCard.render(media);
        quota.textContent = shaderZones >= shaderLimit && zone.mode !== 'shader' ? ZoneLogic.SHADER_FULL :
          shaderZones ? `Shader zones in use: ${shaderZones} of ${shaderLimit}.` : '';
        maskNote.hidden = !isMask;
        const group = ZoneLogic.alike(zones, selection);
        onKind.hidden = !group.same.length;
        if (group.same.length) onKind.textContent = 'Use this on all ' + group.kind.label;
        onAll.hidden = group.all.length === group.same.length;
        reuse.hidden = !group.all.length;
        shaderField.hidden = !isShader;
        if (isShader) {
          const info = shaders.find(item => item.id === zone.shader);
          const nextSignature = zone.shader + '|' + !!info;
          if (nextSignature !== shaderSignature) {
            shaderSignature = nextSignature;
            shaderTitle.textContent = info ? (info.title || info.id) : zone.shader;
            shaderThumb.hidden = !(info && info.thumbnail);
            if (info && info.thumbnail) shaderThumb.src = info.thumbnail;
            shaderWarn.textContent = info && info.cost && info.cost !== 'low' ? 'Heavy shader: it can slow the Pi down.' : '';
            if (info?.follows_contours) shaderWarn.textContent = 'Reacts to the outlines of the zones over it. Make real windows a Mask, or give them their own content.';
          }
        }
        outline.el.hidden = zone.mode !== 'outline' || !!media;
        if (!outline.el.hidden) outline.render(zone.outline);
        source.hidden = (zone.mode !== 'scene' && !isShader) || !!media;
        distribute.hidden = zone.mode !== 'scene' || !!media || !zone.enabled ||
          zones.filter(z => z.enabled && z.mode === 'scene').length < 2;
        const chase = ZoneLogic.rippleGroup(zones, App.state.show.duration);
        rippleBox.hidden = chase.length < 2 || !chase.includes(selection);
        const splittable = !!ZoneLogic.convexQuad(zone.points);
        for (const control of splitButtons) control.disabled = !splittable;
        splitNote.textContent = splittable ?
          'Replaces this zone with tiles that follow its perspective, touching or a gap apart. Repeat shows the whole ' +
          'picture in every tile; Span continues one picture across them (Main picture and Shader).' :
          'Needs a convex zone with four points.';
        primary.hidden = isMask || zone.mode === 'scene' || isShader || !!media;
        secondary.hidden = !['gradient', 'pulse'].includes(zone.mode) || !!media;
        timing.hidden = zone.mode !== 'pulse' || !!media;
        edgeFade.hidden = isMask || zone.mode === 'outline';
        if (document.activeElement !== feather) { feather.value = zone.feather || 0; fadeRead.textContent = feather.value; }
        brightness.hidden = keys.hidden = isMask;
        addKey.disabled = zone.keys.length >= 64;
        insert.disabled = zone.points.length >= limit;
        removeVertex.disabled = handle < 0 || zone.points.length <= 3;
        up.disabled = selection === 0;
        down.disabled = selection >= zones.length - 1;
        frames.render();
        morphs.render();
        syncKeys(zone);
      }

      return {
        el: root,
        render(next, visible, nextAspect, testPattern, calibration, enabled, output) {
          active = visible;
          root.hidden = !active;
          if (!active) return dropNotice();
          if (outputIndex !== output) {
            outputIndex = output;
            draft = drag = null;
            move.show(false);
            photo.reset();
            paintKey = '';
          }
          pattern = testPattern;
          chart = calibration;
          outputEnabled = enabled;
          if (aspect !== nextAspect || !canvas.style.aspectRatio) {
            aspect = nextAspect;
            canvas.style.aspectRatio = String(aspect);
            root.style.setProperty('--pm-aspect', String(aspect));
          }
          const signature = JSON.stringify(next);
          if (!drag && signature !== savedSignature) {
            zones = next;
            savedSignature = signature;
            selection = Math.min(selection, Math.max(0, zones.length - 1));
            if (handle >= (selected()?.points.length || 0)) handle = -1;
          }
          if (notice && notice.print !== fingerprint()) dropNotice();
          sync();
          // Polling also carries the playhead. Repaint only when the picture changes.
          const key = [savedSignature, selection, handle, pattern, chart?.zone, aspect, timelineOpen, App.state.show.duration].join('|');
          if (key !== paintKey) { paintKey = key; paint(); }
        },
        close() { setFocus(false); handle = -1; move.show(false); close(); },
        openMove() { timelineOpen = false; showMove(true); paint(); },
        showAnimate(open = true) { timelineOpen = open; sync(); paint(); },
        addShape,
        startDraw: start,
      };
    },
  };
})();
