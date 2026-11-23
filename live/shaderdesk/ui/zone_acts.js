(() => {
  'use strict';
  const content = {
    base: 'Zone base', black: 'Black', solid: 'Solid color', sky: 'Winter sky',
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
    .za-ruler{color:var(--dim);font-size:11px;margin-top:12px}
    .za-ticks{display:flex;justify-content:space-between;gap:4px}
    .za-lane{margin:5px 0}
    .za-zone,.za-clip{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .za-zone{width:100%;text-align:left}
    .za-line{position:relative;height:34px;background:#0c131f;border:1px solid var(--line);border-radius:6px;overflow:hidden}
    .za-head{position:absolute;top:0;bottom:0;width:1px;z-index:2;background:#f5f7fa;pointer-events:none}
    .za-clip{position:absolute;top:3px;bottom:3px;font-family:inherit;font-size:11px;text-align:left;cursor:pointer;
      border:1px solid #496489;border-radius:4px;padding:0 5px;color:#eff6ff;background:#233d61}
    .za-clip[data-kind="city"]{background:#164e51}.za-clip[data-kind="bedroom"]{background:#65452b}
    .za-clip[data-kind="sleigh"]{background:#78334a}.za-clip.is-current{border-color:#e7f4ff}
    .za-clip[aria-pressed="true"]{background:#12665e;border-color:#53dece}
    .za-clip[data-crossfade]::before{content:'';position:absolute;inset:0 auto 0 0;width:var(--za-crossfade);
      background:repeating-linear-gradient(125deg,#d8e7fa45 0 1px,transparent 1px 5px);pointer-events:none}
    .za-console{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
    .za-fields label>input[type=number]{width:75px}
    .za-fields label>input[type=text]{width:155px}
    .za-motion{margin-top:10px}
    .za-motion .za-fields{padding:8px 0;border-top:1px solid var(--line)}
    .za-preview img{display:block;width:100%;max-height:280px;object-fit:contain;background:#03050a;border-radius:6px}
    @media(max-width:520px){.za{--za-label:77px}.za-lane{gap:4px}.za-zone{padding-inline:5px}}
  `);

  window.ZoneActs = {
    create({selectZone, setActs, settings, playhead}) {
      const el = App.el;
      const button = (name, handler) => el('button', {type: 'button', class: 'btn sm', onclick: handler}, name);
      const label = (name, control) => el('label', {class: 'pz-field'}, el('span', {}, name), control);
      const option = (value, name) => el('option', {value}, name);
      const fail = message => App.toast(message, 'bad');
      let zones = [], selection = 0, selectedStart = null, duration = 1, laneSignature = '', detailsSignature = '';
      let media = {images: [], clips: [], shaders: []}, mediaVersion = 0, requested = false, previewVersion = 0;
      let laneParts = [];
      const selectedZone = () => zones[selection];
      const acts = () => selectedZone()?.acts || [];
      const current = () => acts().find(act => act.start === selectedStart);
      const lanes = el('div', {});
      const details = el('div', {class: 'za-console'});
      const tips = el('p', {class: 'pj-note'});
      const add = button('Add act', addAct);
      const time = el('input', {type: 'number', min: .01, max: 86400, step: 'any', onchange: () => {
        const value = time.valueAsNumber;
        if (!Number.isFinite(value) || value <= 0 || value > 86400) { time.value = duration; return; }
        const lastAct = Math.max(0, ...App.state.show.outputs.flatMap(output =>
          (output.zones || []).flatMap(zone => (zone.acts || []).map(act => act.end))));
        if (value < lastAct) { time.value = duration; return fail('The show ends before an existing act.'); }
        settings({duration: value});
      }});
      const loop = el('input', {type: 'checkbox', onchange: () => settings({loop: loop.checked})});
      const refresh = button('Refresh media', loadMedia);
      const previewToggle = button('Enable output monitor', () =>
        App.post('/api/preview', {enabled: !App.state.preview.enabled}));
      const previewImage = el('img', {alt: 'Projector output 1', hidden: true});
      const preview = el('details', {class: 'pz-details za-preview'}, el('summary', {}, 'Output monitor'),
        previewToggle, previewImage);
      const projectionCues = ZoneCues.create({editable: true});
      const root = el('div', {class: 'za', hidden: true}, preview,
        el('div', {class: 'za-toolbar'}, label('Show duration (s)', time), label('Loop show', loop), add, refresh),
        projectionCues.root, lanes, tips, details);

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

      function renderLanes() {
        const signature = JSON.stringify([duration, selection, selectedStart, zones.map(zone =>
          [zone.name, zone.mode, zone.enabled, zone.acts?.map(({name, start, end, content, crossfade}) =>
            [name, start, end, content, crossfade])])]);
        if (signature === laneSignature) return;
        laneSignature = signature;
        laneParts = [];
        const ruler = el('div', {class: 'za-ruler'}, el('span', {}, 'Zone'),
          el('div', {class: 'za-ticks'}, [0, .25, .5, .75, 1].map(x => el('span', {}, seconds(x * duration) + 's'))));
        lanes.replaceChildren(ruler, ...zones.map((zone, index) => {
          if (zone.mode === 'mask') return null;
          const row = button(zone.name, () => { selectedStart = null; selectZone(index); });
          row.classList.add('za-zone');
          row.classList.toggle('on', index === selection);
          row.title = zone.name;
          const head = el('div', {class: 'za-head', 'aria-hidden': 'true'});
          const track = el('div', {class: 'za-line', onclick: event => {
            const rect = event.currentTarget.getBoundingClientRect();
            App.transport('seek', {position: (event.clientX - rect.left) / rect.width * duration});
          }}, head);
          track.style.opacity = zone.enabled ? 1 : .5;
          const spans = [];
          for (const act of zone.acts || []) {
            const clip = button(act.name, event => {
              event.stopPropagation();
              selectedStart = act.start;
              selection = index;
              selectZone(index);
            });
            clip.className = 'za-clip';
            clip.dataset.kind = act.content;
            const start = Math.min(act.start, duration);
            const width = Math.max(0, Math.min(act.end, duration) - start);
            clip.style.left = percent(start, duration);
            clip.style.width = percent(width, duration);
            clip.title = `${act.name} · ${seconds(act.start)}–${seconds(act.end)} s`;
            if (act.crossfade && width) {
              clip.dataset.crossfade = 'true';
              clip.style.setProperty('--za-crossfade', percent(Math.min(act.crossfade, width), width));
              clip.title += ` · Crossfade ${seconds(act.crossfade)} s`;
            }
            clip.setAttribute('aria-pressed', String(index === selection && act.start === selectedStart));
            track.append(clip);
            spans.push({act, clip});
          }
          laneParts.push({head, spans});
          return el('div', {class: 'za-lane'}, row, track);
        }).filter(Boolean));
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
          video: Object.fromEntries(media.clips.map(value => [value, value])),
          image: Object.fromEntries(media.images.map(value => [value, value])),
          shader: Object.fromEntries(media.shaders.map(item => [item.id, item.title || item.id])),
        };
        const library = libraries[act.content];
        const actModes = Object.fromEntries(Object.entries(content).filter(([kind]) =>
          kind === act.content || !libraries[kind] || Object.keys(libraries[kind]).length));
        const movable = ['sleigh', 'bedroom', 'city', 'image', 'video', 'shader'].includes(act.content);
        const outline = act.content === 'outline' ? ZoneOutline.create((settings, tint) => patch({
          outline: {...ZoneOutline.defaults, ...act.outline, ...settings},
          ...(tint ? {color: tint} : {}),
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
        details.replaceChildren(
          el('div', {class: 'za-fields'}, label('Act name', name),
            choose('Act content', actModes, act.content, kind => patch({
              content: kind, media: Object.keys(libraries[kind] || {})[0] || '',
              fit: ['city', 'bedroom'].includes(kind) ? 'cover' : 'contain',
              outline: kind === 'outline' ? ZoneOutline.neon : undefined,
            })),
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
          outline?.el,
          ['video', 'shader'].includes(act.content) ? el('div', {class: 'za-fields'},
            number('Media offset (s)', act.offset, 0, 86400, offset => patch({offset})),
            number('Media speed', act.speed, .1, 4, speed => patch({speed}))) : '',
          el('div', {class: 'za-toolbar'}, button('Go to act start', () => App.transport('seek', {position: act.start})),
            button('Move to playhead', () => {
              const start = snapTime(playhead());
              patch({start, end: start + length});
            }),
            duplicate, remove),
          movable && keyEditor(act) || el('span', {}));
      }

      return {
        el: root,
        render(next, index, visible) {
          root.hidden = !visible;
          if (!visible) return;
          projectionCues.render(App.state);
          if (!requested) loadMedia();
          if (index !== selection || next[index]?.name !== zones[selection]?.name) selectedStart = null;
          zones = next;
          selection = index;
          duration = App.state.show.duration;
          if (document.activeElement !== time) time.value = duration;
          loop.checked = App.state.show.loop;
          const zone = selectedZone();
          add.disabled = !zone || zone.mode === 'mask' || acts().length >= 48;
          const hint = !zone ? 'Draw a contour first.' : zone.mode === 'mask' ?
            'Select a lit zone to schedule its acts.' : !current() ? 'Select an act bar or add an act on this zone.' : '';
          if (tips.textContent !== hint) tips.textContent = hint;
          renderLanes();
          renderDetails();
          const position = playhead();
          for (const {head, spans} of laneParts) {
            head.style.left = percent(position, duration);
            for (const {act, clip} of spans) clip.classList.toggle('is-current', act.start <= position && position < act.end);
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
