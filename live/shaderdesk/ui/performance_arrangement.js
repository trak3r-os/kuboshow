(() => {
  const el = App.el;
  const { barPosition, button, config, effects, field, id, location, options, save } = App.music;

  let view;
  App.panel({
    id: 'arrangement', title: 'Arrangement', order: 27,
    init(root) { view = arrangement(); root.append(view.root); },
    render(state) { view.render(state); }
  });

  function arrangement() {
    const numerator = el('input', { type: 'number', min: 1, max: 16, required: true });
    const denominator = el('select', {});
    options(denominator, [2, 4, 8, 16].map(n => [n, n]));
    const follow = el('input', { type: 'checkbox' });
    const meterForm = el('form', { class: 'music-row', onsubmit: event => {
      event.preventDefault();
      save(cfg => {
        cfg.meter = { beats: numerator.valueAsNumber, unit: Number(denominator.value) };
        cfg.followMidi = follow.checked;
      });
    } }, field('Beats per bar', numerator), field('Beat unit', denominator), field('Follow MIDI transport', follow),
    el('button', { type: 'submit', class: 'btn' }, 'Apply musical settings'));
    const locationEl = el('output', { class: 'mono dim' });
    const markers = el('div', { class: 'arrangement-markers' });
    const playhead = el('div', { class: 'arrangement-playhead' });
    const timeline = el('div', { class: 'arrangement-ruler' }, markers, playhead);
    const timelineScroll = el('div', { class: 'arrangement-scroll' }, timeline);
    const events = el('ol', { class: 'music-stack arrangement-events' });
    const selection = el('select', { onchange: () => fill(selection.value) });
    const name = el('input', { maxLength: 64 });
    const bar = el('input', { type: 'number', min: 1, step: 1, value: 1, required: true });
    const beat = el('input', { type: 'number', min: 1, step: 'any', value: 1, required: true });
    const scene = el('select', {});
    const pad = el('select', {});
    const lyric = el('input', { maxLength: 64 });
    const effect = el('select', { onchange: setEffect });
    const value = el('input', { type: 'number', step: 'any' });
    options(effect, [['', 'No effect'], ...effects.map(key => [key, App.state.schema[key].label])]);
    let meterSignature, eventSignature, width = 0, extent = 32, originalEffects = {};

    function setEffect() {
      const spec = App.state.schema[effect.value];
      value.disabled = !spec;
      if (spec) Object.assign(value, { min: spec.min, max: spec.max, value: originalEffects[effect.value] ?? spec.default });
    }

    function place(quarterNotes) {
      const [measure, inBar] = barPosition(quarterNotes, App.state);
      bar.value = measure;
      beat.value = Number(inBar.toFixed(5));
    }

    function fill(key) {
      const event = (config(App.state).events || []).find(item => item.id === key);
      selection.value = event?.id || '';
      name.value = event?.name || '';
      place(event?.beat ?? App.state.musical.arrangementBeat);
      scene.value = event?.scene || '';
      pad.value = event?.pad || '';
      lyric.value = event?.lyric || '';
      originalEffects = { ...(event?.effects || {}) };
      effect.value = Object.keys(originalEffects).find(key => effects.includes(key)) || '';
      setEffect();
      remove.disabled = !event;
    }

    const remove = button('Remove event', async () => {
      const selected = selection.value;
      if (selected && await save(cfg => { cfg.events = cfg.events.filter(event => event.id !== selected); })) fill('');
    });

    const form = el('form', { class: 'music-stack', onsubmit: async event => {
      event.preventDefault();
      const meter = config(App.state).meter || { beats: 4, unit: 4 };
      if (beat.valueAsNumber >= meter.beats + 1) {
        App.toast('Choose a beat inside the bar', 'bad');
        return;
      }
      const previous = (config(App.state).events || []).find(item => item.id === selection.value);
      const values = { ...originalEffects };
      if (!effect.value && previous) {
        const key = Object.keys(previous.effects).find(key => effects.includes(key));
        if (key) delete values[key];
      }
      if (effect.value) values[effect.value] = value.valueAsNumber;
      const marker = { id: selection.value || id('event'), name: name.value.trim(),
        beat: ((bar.valueAsNumber - 1) * meter.beats + beat.valueAsNumber - 1) * 4 / meter.unit,
        scene: scene.value || null, pad: pad.value || null, lyric: lyric.value, effects: values };
      if (await save((cfg, doc) => {
        const list = cfg.events ||= [];
        const index = list.findIndex(item => item.id === marker.id);
        if (index < 0) list.push(marker); else list[index] = marker;
        if (marker.beat * 60 / doc.tempo.bpm > doc.duration) {
          const endOfBar = bar.valueAsNumber * App.state.musical.barLength;
          doc.duration = endOfBar * 60 / doc.tempo.bpm;
        }
      })) { render(App.state); fill(marker.id); }
    } }, el('div', { class: 'music-grid' }, field('Arrangement event', selection), field('Section or event name', name),
      field('Bar', bar), field('Beat in bar', beat), field('Scene', scene), field('Clip pad', pad),
      field('Lyrics', lyric), field('Effect', effect), field('Effect value', value)),
    el('div', { class: 'music-actions' }, button('Use playhead', () => place(App.state.musical.arrangementBeat)),
      el('button', { type: 'submit', class: 'btn pri' }, 'Save event'), remove));

    const root = el('section', { class: 'card music-panel' },
      meterForm, locationEl, timelineScroll, form, events);

    function seek(marker, state) {
      if (config(state).followMidi && state.tempo.mode === 'midi' && state.tempo.enabled) {
        App.toast('Move the playhead on the MIDI sequencer', 'bad');
        return;
      }
      App.transport('seek', { position: marker.beat * 60 / state.show.tempo.bpm });
    }

    function render(state) {
      const cfg = config(state);
      const meter = cfg.meter || { beats: 4, unit: 4 };
      const meterNext = JSON.stringify([meter, cfg.followMidi]);
      if (meterSignature !== meterNext) {
        meterSignature = meterNext;
        numerator.value = meter.beats;
        denominator.value = meter.unit;
        follow.checked = Boolean(cfg.followMidi);
      }
      const list = cfg.events || [];
      const scenes = state.show.scenes || [];
      const pads = cfg.pads || [];
      const next = JSON.stringify([list, scenes.map(item => item.name), pads.map(item => [item.id, item.name]),
        state.musical.barLength, state.show.duration, state.show.tempo.bpm]);
      if (eventSignature !== next) {
        eventSignature = next;
        options(selection, [['', 'New event'], ...list.map(item => [item.id, item.name || location(item.beat, state)])]);
        options(scene, [['', 'No scene'], ...scenes.map(item => [item.name, item.name])]);
        options(pad, [['', 'No clip'], ...pads.map(item => [item.id, item.name])]);
        fill(selection.value);
        const bars = Math.max(4, Math.ceil(Math.max(state.show.duration * state.show.tempo.bpm / 60,
          ...list.map(item => item.beat + state.musical.barLength)) / state.musical.barLength));
        extent = bars * state.musical.barLength;
        width = Math.min(20000, bars * 85);
        timeline.style.minWidth = width + 'px';
        timeline.style.setProperty('--bar-width', 100 / bars + '%');
        markers.replaceChildren(...list.map(item => el('button', { type: 'button', class: 'arrangement-marker',
          style: { left: (100 * item.beat / extent) + '%' }, title: location(item.beat, state),
          onclick: () => fill(item.id) }, item.name || 'Event')));
        events.replaceChildren(...list.map(item => el('li', { class: 'music-queue-row' },
          el('span', {}, item.name || 'Event'), el('span', { class: 'dim' }, location(item.beat, state)),
          button('Edit', () => fill(item.id)), button('Seek', () => seek(item, App.state)))));
      }
      locationEl.value = location(state.musical.arrangementBeat, state);
      playhead.style.left = Math.max(0, Math.min(100, 100 * state.musical.arrangementBeat / extent)) + '%';
    }

    return { root, render };
  }

  App.addCSS(`
    .arrangement-scroll{overflow:auto;border:1px solid var(--line);border-radius:var(--r-sm)}
    .arrangement-ruler{height:74px;position:relative;overflow:hidden;background:repeating-linear-gradient(90deg,var(--line) 0 1px,var(--bg2) 1px var(--bar-width))}
    .arrangement-marker{position:absolute;top:21px;padding:7px;border:1px solid var(--accent-d);border-radius:var(--r-xs);color:var(--text);background:var(--panel2);cursor:pointer;max-width:140px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
    .arrangement-playhead{position:absolute;top:0;bottom:0;width:2px;background:var(--magenta);pointer-events:none}
    .arrangement-events{padding:0;list-style:none}
  `);
})();
