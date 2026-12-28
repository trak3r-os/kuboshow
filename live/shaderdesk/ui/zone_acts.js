(() => {
  'use strict';
  const content = {
    base: 'Normal zone content', black: 'Black', solid: 'Solid color', sky: 'Winter sky',
    sleigh: 'Santa’s sleigh', bedroom: 'Sleeping children', city: 'Winter city',
    image: 'Library image', video: 'MP4 clip', shader: 'Shader', outline: 'Outline',
  };
  const motion = {
    x: ['Center X', .5, -2, 3], y: ['Center Y', .5, -2, 3], scale: ['Scale', 1, .02, 8],
    rotation: ['Rotation °', 0, -3600, 3600], opacity: ['Opacity', 1, 0, 1],
  };
  const snapTime = value => Math.round(value * 100) / 100;
  const seconds = value => String(snapTime(value));
  const percent = (value, total) => (value / total * 100) + '%';

  App.addCSS(`
    .za{--za-label:100px}
    .za[hidden],.za [hidden]{display:none}
    .za-toolbar,.za-fields{display:flex;align-items:flex-end;flex-wrap:wrap;gap:8px}
    .za-toolbar{margin:10px 0}
    .za-ruler,.za-lane{display:grid;grid-template-columns:var(--za-label) minmax(0,1fr);gap:8px;align-items:center}
    .za-ruler{color:var(--dim);font-size:var(--t11);margin-top:12px}
    .za-ticks{display:flex;justify-content:space-between;gap:4px}
    .za-lane{margin:5px 0}
    .za-zone,.za-clip,.za-time{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .za-zone{width:100%;text-align:left}
    .za-line{position:relative;height:34px;background:var(--field);border:1px solid var(--line);border-radius:var(--r-xs);overflow:hidden}
    .za-head{position:absolute;top:0;bottom:0;width:1px;z-index:2;background:var(--text);pointer-events:none}
    .za-clip,.za-time{position:absolute;top:3px;bottom:3px;font-family:inherit;font-size:var(--t11);text-align:left;cursor:grab;
      touch-action:none;user-select:none;border:1px solid #496489;border-radius:4px;padding:0 5px;color:#eff6ff;background:#233d61}
    .za-clip[data-kind="city"]{background:#164e51}.za-clip[data-kind="bedroom"]{background:#65452b}
    .za-clip[data-kind="sleigh"]{background:#78334a}.za-clip.is-current{border-color:#e7f4ff}
    .za-clip[aria-pressed="true"]{background:#12665e;border-color:#53dece}
    .za-clip[data-crossfade]::before{content:'';position:absolute;inset:0 auto 0 0;width:var(--za-crossfade);
      background:repeating-linear-gradient(125deg,#d8e7fa45 0 1px,transparent 1px 5px);pointer-events:none}
    .za-clip.is-dragging,.za-time.is-dragging{cursor:grabbing;opacity:.85;z-index:3}
    .za-edge{position:absolute;top:0;bottom:0;width:10px;cursor:ew-resize}
    .za-edge.l{left:0}.za-edge.r{right:0}
    .za-clip[aria-pressed="true"] .za-edge{background:#53dece55}
    .za-framelane{margin-top:-2px}
    .za-framelane .za-zone{min-height:var(--touch-s);font-size:var(--t11);color:var(--dim)}
    .za-framelane .za-zone::before{content:'';display:inline-block;flex:none;width:8px;height:8px;border-radius:2px;margin-right:5px;
      background:var(--za-frame)}
    /* a frame bar: faint while lit, with a wedge rising over the draw-in and one falling over the erase */
    .za-time{min-width:6px;border-color:var(--za-frame);background:var(--za-fill);text-shadow:0 0 3px #000,0 0 3px #000}
    .za-time>span:not(.za-edge){position:relative}
    .za-time::before,.za-time::after{content:'';position:absolute;top:0;bottom:0;background:var(--za-wedge);pointer-events:none}
    .za-time::before{left:0;width:var(--za-in,0);clip-path:polygon(0 100%,100% 0,100% 100%)}
    .za-time::after{right:0;width:var(--za-out,0);clip-path:polygon(0 0,100% 100%,0 100%)}
    .za-time[aria-pressed="true"]{outline:2px solid #fff;outline-offset:-3px}
    .za-time[aria-pressed="true"] .za-edge{background:#ffffff55}
    .za-time.always{left:0;right:0;cursor:pointer;touch-action:auto;border-style:dashed;opacity:.75}
    .za-sequence{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin-top:8px}
    .za .za-sequence .btn{background:var(--amber);color:var(--amber-ink);border-color:var(--amber-d);font-weight:700;font-size:var(--t13)}
    .za .za-sequence .btn:hover{background:var(--amber-hi)}
    .za-sequence label{display:flex;align-items:center;gap:6px;min-height:var(--touch);font-size:var(--t12)}
    .za-sequence input[type=checkbox]{width:20px;height:20px;margin:0}
    .za-sequence input[type=number]{width:64px}
    .za-sequence p{flex-basis:100%;margin:0}
    .za-presets{margin:10px 0 0}
    .za-presets h3,.za-console h3{margin:0 0 6px;font-size:var(--t10);letter-spacing:1.4px;text-transform:uppercase;color:var(--accent)}
    .za-presets .za-row{display:flex;flex-wrap:wrap;gap:6px}
    .za-empty{margin:8px 0 0;padding:10px 12px;border:1px dashed var(--line);border-radius:var(--r-sm);color:var(--dim);font-size:var(--t13)}
    .za-short{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0 0;padding:8px 10px;border:1px solid var(--amber);
      border-radius:var(--r-sm);color:var(--amber);font-size:var(--t12)}
    .za-more{margin-top:12px}
    .za-console{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
    .za-fields label>input[type=number]{width:75px}
    .za-fields label>input[type=text]{width:155px}
    .za-motion{margin-top:10px}
    .za-motion .za-fields{padding:8px 0;border-top:1px solid var(--line)}
    .za-preview img{display:block;width:100%;max-height:280px;object-fit:contain;background:#03050a;border-radius:var(--r-xs)}
    @media(max-width:520px){.za{--za-label:77px}.za-lane{gap:4px}.za-zone{padding-inline:5px}}
  `);

  window.ZoneActs = {
    create({selectZone, setActs, patchZone, setZones, settings, playhead}) {
      const el = App.el;
      const button = (name, handler) => el('button', {type: 'button', class: 'btn sm', onclick: handler}, name);
      const label = (name, control) => el('label', {class: 'pz-field'}, el('span', {}, name), control);
      const option = (value, name) => el('option', {value}, name);
      const fail = message => App.toast(message, 'bad');
      let zones = [], selection = 0, selectedStart = null, duration = 1, laneSignature = '', detailsSignature = '';
      let selectedTime = null;                  // start of the selected frame time; acts and frame times exclude each other
      let media = {images: [], clips: [], shaders: []}, mediaVersion = 0, requested = false, previewVersion = 0;
      App.on('shaders', () => { requested = false; });
      let laneParts = [];
      const selectedZone = () => zones[selection];
      const acts = () => selectedZone()?.acts || [];
      const current = () => acts().find(act => act.start === selectedStart);
      const lanes = el('div', {});
      const details = el('div', {class: 'za-console'});
      const tips = el('p', {class: 'pj-note'});
      const frameTimes = ZoneFrameTimes.create({playhead, change(times, select, message) {
        const zone = selectedZone();
        if (!zone?.frame) return;
        selectedStart = null;
        selectedTime = select;
        patchZone({frame: {...zone.frame, times}});
        if (message) App.toast(message);
      }});
      const add = button('Add act', addAct);
      add.title = 'Adds a 4 second act at the playhead';
      const time = el('input', {type: 'number', min: .01, max: 86400, step: 'any', onchange: () => {
        const value = time.valueAsNumber;
        if (!Number.isFinite(value) || value <= 0 || value > 86400) { time.value = duration; return; }
        if (value < FrameTimes.lastEnd(ZoneLogic.stretchOutputs(App.state.show.outputs, duration, value))) {
          time.value = duration;
          return fail('The show ends before an existing act or frame time.');
        }
        setDuration(value);
      }});
      // Clips and pictures that fill the show follow its new length.
      const setDuration = value => settings(doc => ({duration: value,
        outputs: ZoneLogic.stretchOutputs(doc.outputs, doc.duration, value)}));
      const loop = el('input', {type: 'checkbox', onchange: () => settings({loop: loop.checked})});
      const refresh = button('Refresh media', loadMedia);
      App.on('media', () => { if (requested) loadMedia(); });
      refresh.classList.add('advanced');
      const previewToggle = button('Enable output monitor', () =>
        App.post('/api/preview', {enabled: !App.state.preview.enabled}));
      const previewImage = el('img', {alt: 'Projector output 1', hidden: true});
      const preview = el('details', {class: 'pz-details za-preview'}, el('summary', {}, 'Output monitor'),
        previewToggle, previewImage);
      const projectionCues = ZoneCues.create({editable: true});
      const presetRow = el('div', {class: 'za-row', role: 'group', 'aria-label': 'Quick animations'},
        ...ZoneLogic.PRESETS.map(preset => el('button', {type: 'button', class: 'btn sm', title: preset.hint,
          onclick: () => applyPreset(preset.id)}, preset.label)));
      // The one-click sequence: the frame draws itself, then the content appears.
      const sequenceHint = 'The frame draws itself, stays lit, the content fades in, and at the end the frame is erased';
      const sequence = el('button', {type: 'button', class: 'btn sm', title: sequenceHint, onclick: applySequence},
        'Frame, then content');
      const everyZone = el('input', {type: 'checkbox', onchange: () => { delayField.hidden = !everyZone.checked; }});
      const delay = el('input', {type: 'number', min: 0, max: 60, step: .1, value: .5});
      const delayField = el('label', {hidden: true}, el('span', {}, 'Delay (s)'), delay);
      const everyField = el('label', {hidden: !setZones}, everyZone, 'Every zone, one after another');
      const presets = el('div', {class: 'za-presets'}, el('h3', {}, 'Quick animations'), presetRow,
        el('div', {class: 'za-sequence'}, sequence, everyField, delayField, el('p', {class: 'pj-note'}, sequenceHint + '.')));
      // Offered when the sequence does not fit in the show.
      let wanted = 0, wantedZone = null;
      const longerButton = button('', () => { if (!App.live.active) setDuration(wanted); longer.hidden = true; });
      const longerText = el('span', {});
      const longer = el('div', {class: 'za-short', role: 'alert', hidden: true}, longerText, longerButton);
      const empty = el('p', {class: 'za-empty'}, 'No animation on this zone yet. It shows its content the whole time. ' +
        'Pick a quick animation above, or press Add act to build your own.');
      const short = el('div', {class: 'za-short'}, el('span', {}, 'The show is only a few seconds long, so acts will be tiny.'),
        button('Make the show 60 s', () => setDuration(60)));
      const more = el('details', {class: 'pz-details za-more advanced'}, el('summary', {}, 'Cues and output monitor'),
        projectionCues.root, preview);
      const root = el('div', {class: 'za', hidden: true},
        short,
        el('div', {class: 'za-toolbar'}, label('Show duration (s)', time), label('Loop show', loop), add, refresh),
        presets, longer, lanes, empty, tips, details, frameTimes.el, more);

      function applyPreset(id) {
        const zone = selectedZone();
        if (!zone || App.live.active) return;
        const result = ZoneLogic.buildAct(id, {playhead: playhead(), duration, acts: acts(), selectedStart,
          color: zone.color || '#ffffff'});
        if (result.error) return fail(result.error);
        save(result.acts, result.select);
      }

      function applySequence() {
        const zone = selectedZone();
        if (!zone || App.live.active) return;
        const all = !!setZones && everyZone.checked;
        const where = {playhead: playhead(), duration, delay: delay.valueAsNumber};
        const result = all ? FrameTimes.sequenceAll(zones, where) : FrameTimes.sequence(zone, where);
        longer.hidden = !result.need;
        if (result.error) {
          if (!result.need) return fail(result.error);
          wanted = result.need;
          wantedZone = zone.name;
          longerText.textContent = result.error;
          longerButton.textContent = `Make the show ${wanted} s`;
          return;
        }
        selectedStart = null;
        selectedTime = all ? result.starts.get(selection) ?? null : result.select;
        if (all) setZones(result.zones);
        else patchZone(result.patch);
        App.toast(`Frame, then content: ${seconds(result.start)}–${seconds(result.end)} s. Press Play to see it.`);
      }

      async function loadMedia() {
        requested = true;
        try {
          const [files, shaders] = await Promise.all(['/api/zone-media', '/api/shaders'].map(async url => {
            const response = await fetch(url);
            if (!response.ok) throw new Error('media request failed');
            return response.json();
          }));
          media = {...files, shaders: (shaders.shaders || []).filter(item => /^[\w-]{1,64}$/.test(item.id))};
          mediaVersion++;
          renderDetails();
        } catch {
          fail('Could not load the zone media library.');
        }
      }

      function slot(after, length) {
        let start = Math.max(0, snapTime(after));
        for (const act of acts()) {
          if (act.end <= start) continue;
          if (act.start >= start + length - 1e-9) break;
          start = act.end;
        }
        return start;
      }

      function save(next, selected) {
        next.sort((a, b) => a.start - b.start);
        let previousEnd = 0;
        let removedCrossfade = false;
        next = next.slice();
        for (let i = 0; i < next.length; i++) {
          let act = next[i];
          const length = act.end - act.start;
          if (act.start < previousEnd || length < .01 - 1e-9 || act.end > duration + 1e-9) {
            renderDetails(true);
            return fail('Acts need distinct, non-overlapping times within the show.');
          }
          if (act.crossfade && (!i || act.start - previousEnd > 1e-9)) {
            next[i] = act = {...act, crossfade: 0};
            removedCrossfade = true;
          }
          if (Math.max(act.fadeIn, act.crossfade || 0) + act.fadeOut > length + 1e-9 ||
              act.motion.some(key => key.t > length + 1e-9)) {
            renderDetails(true);
            return fail('Adjust the fades or move the motion keys inside the act.');
          }
          previousEnd = act.end;
        }
        selectedStart = selected;
        if (selected !== null) selectedTime = null;
        setActs(next);
        if (removedCrossfade) App.toast('Crossfade cleared because the acts no longer touch.');
      }

      function addAct() {
        let start = slot(playhead(), .01);
        if (start + .01 > duration + 1e-9) start = slot(0, .01);
        const next = acts().find(act => act.start > start);
        const end = Math.min(duration, next?.start ?? duration, start + 4);
        save([...acts(), {name: 'Act ' + (acts().length + 1), start, end, content: 'solid', media: '',
          color: selectedZone().color || '#ffffff', fit: 'contain', fadeIn: 0, fadeOut: 0, offset: 0, speed: 1,
          motion: []}], start);
      }

      function patch(change) {
        const act = current();
        if (!act) return;
        const next = {...act, ...change};
        save(acts().map(item => item === act ? next : item), next.start);
      }

      let dragged = false, movesOpen = false;
      // Drag a bar sideways to move it, or its ends to change its length. Times snap to 0.05 s (0.1 s on long shows).
      // `drag` computes {list, select} from the list at the start of the gesture, `show` redraws the bar, `done` saves.
      function enableDrag(bar, track, {list, item, drag, show, done}) {
        let gesture = null;
        bar.addEventListener('pointerdown', event => {
          if (!event.isPrimary || event.button !== 0 || App.live.active) return;
          const rect = bar.getBoundingClientRect();
          const grab = Math.min(12, rect.width / 3);
          const mode = event.clientX - rect.left <= grab ? 'start' : rect.right - event.clientX <= grab ? 'end' : 'move';
          gesture = {mode, id: event.pointerId, x: event.clientX, from: list.slice(), index: list.indexOf(item), result: null};
          bar.setPointerCapture(event.pointerId);
        });
        bar.addEventListener('pointermove', event => {
          if (!gesture || gesture.id !== event.pointerId) return;
          if (!gesture.moved && Math.abs(event.clientX - gesture.x) < 4) return;
          const rect = track.getBoundingClientRect();
          const shift = (event.clientX - gesture.x) / rect.width * duration;
          const base = gesture.from[gesture.index];
          const target = (gesture.mode === 'end' ? base.end : base.start) + shift;
          const step = duration > 30 ? .1 : .05;
          const result = drag(gesture.from, gesture.index, gesture.mode, target, duration, step);
          gesture.moved = true;
          dragged = true;
          bar.classList.add('is-dragging');
          if (!result) return;
          gesture.result = result;
          const moved = result.list.find(next => next.start === result.select) || result.list[gesture.index];
          bar.style.left = percent(moved.start, duration);
          bar.style.width = percent(moved.end - moved.start, duration);
          show(moved);
        });
        const finishDrag = event => {
          if (!gesture || gesture.id !== event.pointerId) return;
          const last = gesture;
          gesture = null;
          bar.classList.remove('is-dragging');
          if (last.result && event.type === 'pointerup') {
            done(last.result);
            laneSignature = '';
          } else if (last.moved) {
            laneSignature = '';        // cancelled: redraw the bar where it was
          }
          if (!last.moved) dragged = false;
          setTimeout(() => { dragged = false; }, 0);
        };
        bar.addEventListener('pointerup', finishDrag);
        bar.addEventListener('pointercancel', finishDrag);
      }

      const edges = () => ['l', 'r'].map(side => el('span', {class: 'za-edge ' + side, 'aria-hidden': 'true'}));
      // Put a bar on the timeline; bars past the end of the show are cut there.
      function position(bar, item) {
        const start = Math.min(item.start, duration);
        const width = Math.max(0, Math.min(item.end, duration) - start);
        bar.style.left = percent(start, duration);
        bar.style.width = percent(width, duration);
        return width;
      }
      function selectBar(index, act, time) {
        selectedStart = act;
        selectedTime = time;
        selection = index;
        selectZone(index);
      }

      function track(zone, ...children) {
        const head = el('div', {class: 'za-head', 'aria-hidden': 'true'});
        const line = el('div', {class: 'za-line', onclick: event => {
          if (event.target !== event.currentTarget) return;
          const rect = event.currentTarget.getBoundingClientRect();
          App.transport('seek', {position: (event.clientX - rect.left) / rect.width * duration});
        }}, head, ...children);
        line.style.opacity = zone.enabled ? 1 : .5;
        return {head, line};
      }

      // The lane of a zone's frame, under its acts (masks only have this one).
      function frameLane(zone, index) {
        const frame = zone.frame, mask = zone.mode === 'mask';
        const label = button(mask ? zone.name : 'Frame', () => { selectedStart = selectedTime = null; selectZone(index); });
        label.classList.add('za-zone');
        label.classList.toggle('on', mask && index === selection);
        label.title = `Frame of ${zone.name}`;
        label.setAttribute('aria-label', `Frame of ${zone.name}`);
        const {head, line} = track(zone);
        const spans = [];
        const tint = node => {
          node.style.setProperty('--za-frame', frame.color);
          node.style.setProperty('--za-fill', frame.color + '40');
          node.style.setProperty('--za-wedge', frame.color + 'b0');
        };
        tint(label);
        if (!frame.times.length) {
          const bar = button('', () => selectBar(index, null, null));
          bar.className = 'za-time always';
          bar.append(el('span', {}, 'Always lit'));
          bar.title = `Frame of ${zone.name} · always lit`;
          tint(bar);
          line.append(bar);
        }
        frame.times.forEach(time => {
          const bar = button('', event => {
            event.stopPropagation();
            if (dragged) { dragged = false; return; }
            selectBar(index, null, time.start);
          });
          bar.className = 'za-time';
          bar.append(el('span', {}, 'Frame'));
          bar.dataset.key = `${index} frame ${time.start}`;
          tint(bar);
          const show = item => {
            const length = item.end - item.start;
            bar.style.setProperty('--za-in', percent(item.drawIn || 0, length));
            bar.style.setProperty('--za-out', percent(item.drawOut || 0, length));
            bar.title = `Frame of ${zone.name} · ${seconds(item.start)}–${seconds(item.end)} s · draw in ` +
              `${seconds(item.drawIn || 0)} s, erase ${seconds(item.drawOut || 0)} s`;
            bar.setAttribute('aria-label', bar.title);
          };
          position(bar, time);
          show(time);
          bar.setAttribute('aria-pressed', String(index === selection && time.start === selectedTime));
          if (index === selection) {
            bar.append(...edges());
            enableDrag(bar, line, {list: frame.times, item: time, show, drag(...args) {
              const result = FrameTimes.dragTime(...args);
              return result && {list: result.times, select: result.select};
            }, done(result) {
              selectedStart = null;
              selectedTime = result.select;
              patchZone({frame: {...frame, times: result.list}});
            }});
          }
          line.append(bar);
          spans.push({act: time, clip: bar});
        });
        laneParts.push({head, spans});
        return el('div', {class: 'za-lane za-framelane'}, label, line);
      }

      function renderLanes() {
        const signature = JSON.stringify([duration, selection, selectedStart, selectedTime, zones.map(zone =>
          [zone.name, zone.mode, zone.enabled, zone.frame?.color, zone.frame?.times,
            zone.acts?.map(({name, start, end, content, crossfade}) => [name, start, end, content, crossfade])])]);
        if (signature === laneSignature) return;
        laneSignature = signature;
        laneParts = [];
        const focused = lanes.contains(document.activeElement) ? document.activeElement.dataset.key : null;
        const ruler = el('div', {class: 'za-ruler'}, el('span', {}, 'Zone'),
          el('div', {class: 'za-ticks'}, [0, .25, .5, .75, 1].map(x => el('span', {}, seconds(x * duration) + 's'))));
        lanes.replaceChildren(ruler, ...zones.flatMap((zone, index) => {
          if (zone.mode === 'mask') return zone.frame ? [frameLane(zone, index)] : [];
          const row = button(zone.name, () => { selectedStart = selectedTime = null; selectZone(index); });
          row.classList.add('za-zone');
          row.classList.toggle('on', index === selection);
          row.title = zone.name;
          const {head, line} = track(zone);
          const spans = [];
          for (const act of zone.acts || []) {
            const clip = button(act.name, event => {
              event.stopPropagation();
              if (dragged) { dragged = false; return; }
              selectBar(index, act.start, null);
            });
            clip.className = 'za-clip';
            clip.dataset.kind = act.content;
            clip.dataset.key = `${index} act ${act.start}`;
            const width = position(clip, act);
            clip.title = `${act.name} · ${seconds(act.start)}–${seconds(act.end)} s · drag to move, drag the ends to resize`;
            if (act.crossfade && width) {
              clip.dataset.crossfade = 'true';
              clip.style.setProperty('--za-crossfade', percent(Math.min(act.crossfade, width), width));
              clip.title += ` · Crossfade ${seconds(act.crossfade)} s`;
            }
            clip.setAttribute('aria-pressed', String(index === selection && act.start === selectedStart));
            if (index === selection) {
              clip.append(...edges());
              enableDrag(clip, line, {list: acts(), item: act, drag(...args) {
                const result = ZoneLogic.dragAct(...args);
                return result && {list: result.acts, select: result.select};
              }, show: moved => {
                clip.title = `${moved.name} · ${seconds(moved.start)}–${seconds(moved.end)} s`;
              }, done: result => save(result.list, result.select)});
            }
            line.append(clip);
            spans.push({act, clip});
          }
          laneParts.push({head, spans});
          const lane = el('div', {class: 'za-lane'}, row, line);
          return zone.frame ? [lane, frameLane(zone, index)] : [lane];
        }));
        if (focused) lanes.querySelector(`[data-key="${focused}"]`)?.focus({preventScroll: true});
      }

      function number(name, value, min, max, fn) {
        return label(name, el('input', {type: 'number', value, min, max, step: 'any', onchange: event => {
          const control = event.currentTarget;
          if (!Number.isFinite(control.valueAsNumber) || control.valueAsNumber < min || control.valueAsNumber > max) {
            control.value = value;
            return fail(name + ' is outside the available range.');
          }
          fn(control.valueAsNumber);
        }}));
      }

      function choose(name, values, selected, fn) {
        const select = el('select', {onchange: event => fn(event.currentTarget.value)},
          Object.entries(values).map(([value, text]) => option(value, text)));
        select.value = selected;
        return label(name, select);
      }

      function keyEditor(act) {
        const length = act.end - act.start;
        function replaceKeys(next) {
          next.sort((a, b) => a.t - b.t);
          if (new Set(next.map(key => key.t)).size !== next.length) {
            renderDetails(true);
            return fail('Motion key times must be distinct.');
          }
          patch({motion: next});
        }
        const rows = act.motion.map((key, index) => {
          const update = change => replaceKeys(act.motion.map((item, j) => j === index ? {...item, ...change} : item));
          const remove = button('Remove key', () => replaceKeys(act.motion.filter((_, j) => j !== index)));
          remove.setAttribute('aria-label', 'Remove motion key ' + (index + 1));
          return el('div', {class: 'za-fields'}, number('Local time (s)', key.t, 0, length, t => update({t})),
            Object.entries(motion).map(([field, [name, , min, max]]) =>
              number(name, key[field], min, max, value => update({[field]: value}))),
            choose('Motion curve', {linear: 'Linear', ease: 'Ease in/out', hold: 'Hold'}, key.curve,
              curve => update({curve})), remove);
        });
        const addKey = button('Add motion key at playhead', () => {
          const t = Math.min(length, Math.max(0, snapTime(playhead() - act.start)));
          if (act.motion.some(key => key.t === t)) return fail('A motion key already exists at this time.');
          const previous = act.motion.findLast(key => key.t < t) || act.motion[0];
          const initial = Object.fromEntries(Object.entries(motion).map(([k, spec]) => [k, previous?.[k] ?? spec[1]]));
          replaceKeys([...act.motion, {...initial, t, curve: 'linear'}]);
        });
        addKey.disabled = act.motion.length >= 64;
        return el('div', {class: 'za-motion'}, el('h3', {}, 'Motion keyframes'),
          el('p', {class: 'pj-note'}, 'Local time starts with this act. X and Y are fractions of the zone width and height.'),
          addKey, rows);
      }

      function renderDetails(force = false) {
        const act = current();
        const actIndex = acts().indexOf(act);
        const previousAct = act && acts()[actIndex - 1];
        const previous = previousAct && Math.abs(previousAct.end - act.start) <= 1e-9 ? previousAct : null;
        const following = act && acts()[actIndex + 1];
        const fadesToNext = following?.crossfade ? following.name : null;
        const signature = JSON.stringify([selection, act, previous?.name, fadesToNext, duration, mediaVersion]);
        if (!force && signature === detailsSignature) return;
        detailsSignature = signature;
        details.hidden = !act;
        if (!act) return;
        const length = act.end - act.start;
        const maxCrossfade = Math.max(0, length - act.fadeOut);
        const transition = previous && (maxCrossfade > 1e-9 || act.crossfade) ? choose('Start transition',
          {fade: 'Fade from zone base', crossfade: `Crossfade from ${previous.name}`}, act.crossfade ? 'crossfade' : 'fade',
          kind => patch({crossfade: kind === 'crossfade' ? Math.min(.5, maxCrossfade) : 0})) : null;
        const libraries = {
          video: Object.fromEntries(ClipGallery.items(media).map(item => [item.name, item.title || item.name])),
          image: Object.fromEntries(media.images.map(value => [value, value])),
          shader: Object.fromEntries(media.shaders.map(item => [item.id, item.title || item.id])),
        };
        const library = libraries[act.content];
        const actModes = Object.fromEntries(Object.entries(content).filter(([kind]) =>
          kind === act.content || !libraries[kind] || Object.keys(libraries[kind]).length));
        const movable = ['sleigh', 'bedroom', 'city', 'image', 'video', 'shader'].includes(act.content);
        const outline = act.content === 'outline' ? ZoneOutline.create(settings => patch({
          outline: {...ZoneOutline.defaults, ...act.outline, ...settings},
        })) : null;
        if (outline) outline.render(act.outline);
        const name = el('input', {type: 'text', value: act.name, maxLength: 48, onchange: event => {
          const value = event.currentTarget.value.trim();
          if (value) patch({name: value});
          else event.currentTarget.value = act.name;
        }});
        const duplicate = button('Duplicate act', () => {
          const start = slot(act.end, length);
          save([...acts(), {...act, start, end: start + length,
            name: (act.name.slice(0, 43) + ' copy')}], start);
        });
        const remove = button('Remove act', () => save(acts().filter(item => item !== act), null));
        remove.classList.add('bad');
        const moves = el('details', {class: 'pz-details za-moves', open: movesOpen, ontoggle: () => { movesOpen = moves.open; }},
          el('summary', {}, 'Movement over the act'), keyEditor(act));
        details.replaceChildren(
          el('h3', {}, 'Selected act'),
          el('div', {class: 'za-fields'}, label('Act name', name),
            choose('Act content', actModes, act.content, kind => patch({
              content: kind, media: kind === 'shader' ? (libraries.shader.neon ? 'neon' : Object.keys(libraries.shader)[0] || '') :
                Object.keys(libraries[kind] || {})[0] || '',
              fit: ['city', 'bedroom'].includes(kind) ? 'cover' : 'contain',
              outline: kind === 'outline' ? ZoneOutline.neon : undefined,
            })),
            act.content === 'shader' ? el('div', {class: 'pz-field'}, el('span', {}, 'Shader'),
              button((libraries.shader[act.media] || act.media || 'Choose') + ' · change…', () => ZonePickers.shaderGallery({
                current: act.media, context: 'act', title: 'Shader for this act', onPick: id => patch({media: id})}))) :
              act.content === 'video' ? el('div', {class: 'pz-field'}, el('span', {}, 'Clip'),
                button((libraries.video[act.media] || act.media || 'Choose') + ' · change…', () => ZonePickers.clipGallery({
                  current: act.media, title: 'Choose a clip for this act', onPick: name => patch({media: name})}))) :
              library && choose('Media', {[act.media]: act.media, ...library},
                act.media, value => patch({media: value})),
            (act.content === 'solid' || outline) && label('Act color', el('input', {type: 'color', value: act.color,
              onchange: event => patch({color: event.currentTarget.value})})),
            movable && choose('Fit', {contain: 'Contain', cover: 'Cover'}, act.fit, fit => patch({fit}))),
          el('div', {class: 'za-toolbar'},
            number('Start (s)', act.start, 0, duration, start => patch({start})),
            number('End (s)', act.end, 0, duration, end => patch({end})),
            transition,
            act.crossfade
              ? number('Crossfade duration (s)', act.crossfade, 0, maxCrossfade, crossfade => patch({crossfade}))
              : number('Fade in (s)', act.fadeIn, 0, length, fadeIn => patch({fadeIn})),
            number('Fade out (s)', act.fadeOut, 0, length, fadeOut => patch({fadeOut})),
            fadesToNext && el('span', {class: 'pj-note'}, `Crossfades into ${fadesToNext}`)),
          outline ? outline.el : '',
          ['video', 'shader'].includes(act.content) ? el('div', {class: 'za-fields'},
            number('Media offset (s)', act.offset, 0, 86400, offset => patch({offset})),
            number('Media speed', act.speed, .1, 4, speed => patch({speed}))) : '',
          el('div', {class: 'za-toolbar'}, button('Go to act start', () => App.transport('seek', {position: act.start})),
            button('Move to playhead', () => {
              const start = snapTime(playhead());
              patch({start, end: start + length});
            }),
            duplicate, remove),
          movable ? moves : el('span', {}));
      }

      return {
        el: root,
        render(next, index, visible) {
          root.hidden = !visible;
          if (!visible) return;
          projectionCues.render(App.state);
          if (!requested) loadMedia();
          if (index !== selection || next[index]?.name !== zones[selection]?.name) selectedStart = selectedTime = null;
          zones = next;
          selection = index;
          duration = App.state.show.duration;
          if (document.activeElement !== time) time.value = duration;
          loop.checked = App.state.show.loop;
          const zone = selectedZone();
          add.disabled = !zone || zone.mode === 'mask' || acts().length >= 48;
          const hint = !zone ? 'Add a zone first (Shape & content tab).' : zone.mode === 'mask' ?
            'A mask has no acts. Only its frame can be timed.' : !current() && (acts().length || zone.frame?.times.length) ?
              'Tap a bar to edit it. Drag a bar to move it, or drag its ends to change its length.' : '';
          if (tips.textContent !== hint) tips.textContent = hint;
          const lit = !!zone && zone.mode !== 'mask';
          presets.hidden = !zone;
          presetRow.hidden = !lit;
          if (zone?.name !== wantedZone || duration >= wanted) longer.hidden = true;
          empty.hidden = !lit || acts().length > 0;
          short.hidden = duration >= 10;
          for (const item of presetRow.children) item.disabled = acts().length >= 48;
          renderLanes();
          renderDetails();
          frameTimes.render(zone, selectedTime, duration);
          const now = playhead();
          for (const {head, spans} of laneParts) {
            head.style.left = percent(now, duration);
            for (const {act, clip} of spans) clip.classList.toggle('is-current', act.start <= now && now < act.end);
          }
          const state = App.state.preview;
          if (preview.open && state) {
            previewToggle.textContent = state.enabled ? 'Disable output monitor' : 'Enable output monitor';
            previewImage.hidden = !state.enabled || !state.version;
            if (state.enabled && state.version && state.version !== previewVersion && (!previewImage.src || previewImage.complete)) {
              previewVersion = state.version;
              previewImage.src = '/preview.jpg?v=' + state.version;
            }
          }
        },
      };
    },
  };
})();
