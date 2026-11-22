(() => {
  const waves = { '': 'Apagado', sine: 'Seno', triangle: 'Triángulo', ramp: 'Rampa', random: 'Aleatorio' };
  const options = entries => entries.map(([value, label]) => App.el('option', { value }, label));
  const field = (label, control) => App.el('label', {}, label, control);
  const tap = () => App.post('/api/tempo', { action: 'tap' });
  const bpmLabel = tempo => {
    if (!tempo.enabled) return '';
    if (tempo.mode === 'midi' && tempo.midiBpm == null) return 'Waiting for BPM';
    return `${Number(tempo.bpm.toFixed(1))} BPM`;
  };

  App.addCSS(`
    .tempo-panel { max-width: 680px; margin: 0 auto; }
    .tempo-form { display: grid; gap: .75rem; }
    .tempo-form label { display: grid; grid-template-columns: minmax(104px, 1fr) 1fr; align-items: center; gap: .5rem; }
    .tempo-form select, .tempo-form input[type=number] { min-height: var(--touch); }
    .tempo-form input[type=checkbox] { justify-self: start; width: 22px; height: 22px; accent-color: var(--accent); }
    .tempo-lfo { display: grid; grid-template-columns: minmax(150px, 2fr) minmax(100px, 1fr); gap: .5rem; }
    .tempo-lfo label:last-child { grid-template-columns: minmax(46px, 1fr) minmax(50px, 1fr); }
    .tempo-form .tempo-actions { display: flex; gap: .5rem; flex-wrap: wrap; }
    .tempo-toolbar { display: flex; align-items: center; gap: .5rem; margin-bottom: 1rem; }
    .tempo-reading { color: var(--accent); font: .83rem var(--mono); }
  `);

  App.tempoTap = () => {
    const value = App.el('span', { class: 'tempo-reading', role: 'status' });
    const root = App.el('div', { class: 'tempo-toolbar' },
      App.el('button', { class: 'btn', type: 'button', onclick: tap }, 'Tap tempo'), value);
    return {
      root,
      render(state) {
        const label = bpmLabel(state.tempo);
        if (value.textContent !== label) value.textContent = label;
      }
    };
  };

  let enabled, mode, bpm, lfos, readout, signature, timecodeEnabled, timecodeOffset;

  function init(root) {
    enabled = App.el('input', { type: 'checkbox' });
    mode = App.el('select', {}, options([['manual', 'Manual'], ['audio', 'Audio'], ['link', 'Link'], ['midi', 'MIDI Clock']]));
    bpm = App.el('input', { type: 'number', min: 40, max: 240, step: 'any', required: true });
    readout = App.el('p', { class: 'tempo-reading' });
    timecodeEnabled = App.el('input', { type: 'checkbox' });
    timecodeOffset = App.el('input', { type: 'number', step: 'any', value: 0 });
    lfos = [1, 2, 3, 4].map(id => ({
      id,
      wave: App.el('select', {}, options(Object.entries(waves))),
      beats: App.el('input', { type: 'number', min: .125, max: 64, step: 'any', value: 1, required: true })
    }));
    const form = App.el('form', { class: 'tempo-form', onsubmit: submit },
      field('Enable clock', enabled), field('Clock source', mode), field('Manual BPM', bpm),
      App.el('p', { class: 'dim tempo-midi-note' },
        'For MIDI Clock, enable the MIDI input in Devices. In Inputs, bind a clock phase to an effect for a cycle of 1, 2, 4, 8 or 16 bars.'),
      field('Timecode activo', timecodeEnabled), field('Offset timecode (s)', timecodeOffset),
      ...lfos.map(({ id, wave, beats }) => App.el('div', { class: 'tempo-lfo' },
        field(`LFO ${id} wave`, wave), field('Beats per cycle', beats))),
      App.el('div', { class: 'tempo-actions' },
        App.el('button', { class: 'btn pri', type: 'submit' }, 'Apply tempo'),
        App.el('button', { class: 'btn', type: 'button', onclick: tap }, 'Tap tempo')));
    root.append(App.el('section', { class: 'card tempo-panel' }, readout, form));
  }

  function submit(event) {
    event.preventDefault();
    const tempo = {
      enabled: enabled.checked, mode: mode.value, bpm: bpm.valueAsNumber,
      lfos: lfos.filter(row => row.wave.value).map(({ id, wave, beats }) =>
        ({ id, wave: wave.value, beats: beats.valueAsNumber })),
      timecode: { enabled: timecodeEnabled.checked, offset: timecodeOffset.valueAsNumber }
    };
    App.post('/api/tempo', { action: 'configure', tempo });
  }

  function render(state) {
    const settings = state.show.tempo;
    const key = JSON.stringify(settings);
    if (key !== signature) {
      signature = key;
      enabled.checked = settings.enabled;
      mode.value = settings.mode;
      bpm.value = settings.bpm;
      lfos.forEach(({ id, wave, beats }) => {
        const config = settings.lfos.find(lfo => lfo.id === id);
        wave.value = config?.wave || '';
        beats.value = config?.beats ?? 1;
      });
      timecodeEnabled.checked = settings.timecode?.enabled ?? false;
      timecodeOffset.value = settings.timecode?.offset ?? 0;
    }
    const { tempo } = state;
    const tc = state.timecode;
    const tcLabel = tc.enabled ? `Timecode ${tc.lock}${tc.seconds != null ? ` @ ${Number(tc.seconds.toFixed(2))}s` : ''}` : 'Timecode off';
    const phase = state.musical?.phase ?? tempo.beat;
    const parts = tempo.enabled
      ? [bpmLabel(tempo), App.music ? App.music.location(Math.max(0, phase), state) : `Bar ${tempo.bar + 1}`]
      : ['Clock off'];
    if (tempo.mode === 'link') parts.push(`Ableton Link ${tempo.lock}`);
    if (tempo.enabled && tempo.mode === 'midi') {
      const device = tempo.midiPort ? ` ${tempo.midiPort}` : '';
      parts.push(`MIDI${device} ${tempo.lock}`, tempo.running ? 'Running' : 'Stopped');
    }
    parts.push(tcLabel);
    const label = parts.join(' · ');
    if (readout.textContent !== label) readout.textContent = label;
  }

  App.panel({ id: 'tempo', title: 'Tempo', order: 25, init, render });
})();
