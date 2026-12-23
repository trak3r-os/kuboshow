(() => {
  const waves = { '': 'Off', sine: 'Sine', triangle: 'Triangle', ramp: 'Ramp', random: 'Random' };
  const options = entries => entries.map(([value, label]) => App.el('option', { value }, label));
  const MODES = [
    { id: 'manual', title: 'Tap or type', desc: 'Tap the button in time with the music, or type the BPM. Works with no equipment.' },
    { id: 'audio', title: 'Listen', desc: 'Follows the tempo heard in the sound. Needs Sound switched on in Devices.' },
    { id: 'midi', title: 'MIDI clock', desc: 'Follows a sequencer or drum machine. Needs MIDI switched on in Devices.' },
    { id: 'link', title: 'Ableton Link', desc: 'Stays in sync with other apps and devices on the same network.' },
  ];
  const tap = () => App.post('/api/tempo', { action: 'tap' });
  const bpmLabel = tempo => {
    if (!tempo.enabled) return '';
    if (tempo.mode === 'midi' && tempo.midiBpm == null) return 'Waiting for BPM';
    return `${Number(tempo.bpm.toFixed(1))} BPM`;
  };
  /* One sentence about where the tempo comes from right now. */
  const sourceLine = tempo => {
    if (!tempo.enabled) return 'The clock is off. Tap the button to start it with your tempo.';
    if (tempo.mode === 'audio') return tempo.source === 'audio' ? 'Following the tempo heard in the sound.' : 'Listening for a beat in the sound; using the manual BPM until it finds one.';
    if (tempo.mode === 'midi') {
      const port = tempo.midiPort ? ' from ' + tempo.midiPort : '';
      if (tempo.lock === 'locked') return 'Following MIDI clock' + port + (tempo.running ? ' (running).' : ' (stopped).');
      return 'Waiting for MIDI clock' + port + '. Start the sequencer, and switch MIDI on in Devices.';
    }
    if (tempo.mode === 'link') {
      if (tempo.lock === 'locked') return 'In sync with Ableton Link' + (tempo.peers ? ' (' + tempo.peers + (tempo.peers === 1 ? ' other device).' : ' other devices).') : '.');
      return tempo.lock === 'lost' ? 'Ableton Link was lost; keeping the last tempo.' : 'Waiting for Ableton Link devices on the network.';
    }
    return 'Manual tempo. Tap the button to change it.';
  };

  App.addCSS(`
    .tempo-panel { max-width: 720px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
    .tempo-form { display: grid; gap: .75rem; }
    .tempo-form label { display: grid; grid-template-columns: minmax(104px, 1fr) 1fr; align-items: center; gap: .5rem; }
    .tempo-form select, .tempo-form input[type=number] { min-height: var(--touch); }
    .tempo-form input[type=checkbox] { justify-self: start; width: 26px; height: 26px; accent-color: var(--accent); }
    .tempo-lfo { display: grid; grid-template-columns: minmax(150px, 2fr) minmax(100px, 1fr); gap: .5rem; }
    .tempo-lfo label:last-child { grid-template-columns: minmax(46px, 1fr) minmax(50px, 1fr); }
    .tempo-form .tempo-actions { display: flex; gap: .75rem; flex-wrap: wrap; align-items: center; }
    .tempo-toolbar { display: flex; align-items: center; gap: .75rem; margin-bottom: 1rem; }
    .tempo-toolbar .btn { min-height: calc(52px*(.4 + .6*var(--sp))); font-size: var(--t16); padding: 0 24px; }
    .tempo-reading { color: var(--accent); font: .83rem var(--mono); }
    .tempo-hero { display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center; padding: 18px 14px 16px; }
    .tempo-bpm { display: flex; align-items: baseline; justify-content: center; gap: 10px; min-height: calc(64px*(.4 + .6*var(--sp))); }
    .tempo-bpm strong { font: 700 calc(56px*var(--fs))/1 var(--mono); color: var(--text); letter-spacing: -.02em; }
    .tempo-bpm strong.off { color: var(--dim); }
    .tempo-bpm span { font-size: var(--t15); color: var(--dim); letter-spacing: .08em; }
    .tempo-dot { width: 16px; height: 16px; border-radius: 50%; background: var(--line); align-self: center; transition: background .1s; }
    .tempo-dot.tick { background: var(--accent); box-shadow: 0 0 16px var(--accent); }
    .tempo-tap { width: 100%; max-width: 460px; min-height: 104px; font-size: calc(26px*var(--fs)); font-weight: 700; letter-spacing: .02em; border-radius: var(--r); touch-action: manipulation; user-select: none; color: var(--amber-ink); }
    .tempo-tap:active { transform: scale(.985); filter: brightness(1.12); }
    .tempo-line { font-size: var(--t13); color: var(--dim); max-width: 460px; line-height: 1.45; }
    .tempo-line small { display: block; margin-top: 4px; font: var(--t12) var(--mono); }
    .tempo-sec { font-weight: 700; margin: 0 0 4px; }
    .tempo-note { font-size: calc(12.5px*var(--fs)); color: var(--dim); margin: 0 0 10px; line-height: 1.45; }
    .tempo-modes { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin-bottom: 12px; }
    .tempo-mode { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; text-align: left; padding: 10px 12px; min-height: var(--touch); border-radius: var(--r-sm); background: var(--panel); border: 1px solid var(--line); color: var(--text); cursor: pointer; font: inherit; }
    .tempo-mode b { font-size: var(--t14); }
    .tempo-mode span { font-size: calc(11.5px*var(--fs)); color: var(--dim); line-height: 1.35; }
    .tempo-mode.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 10%, var(--panel)); }
    .tempo-dirty { font-size: calc(12.5px*var(--fs)); color: var(--warn); }
    .tempo-lfos { display: grid; gap: .75rem; }
    .tempo-lfos .tempo-lfo { padding-top: .5rem; border-top: 1px solid var(--line-soft); }
    .tempo-details > summary { cursor: pointer; font-weight: 600; min-height: var(--touch); display: flex; align-items: center; }
    @media (max-width: 520px) {
      .tempo-bpm strong { font-size: calc(46px*var(--fs)); }
      .tempo-form label { grid-template-columns: 1fr; }
      .tempo-lfo { grid-template-columns: 1fr; }
      .tempo-lfo label:last-child { grid-template-columns: 1fr; }
    }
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

  let enabled, modeValue, modeBtns, bpm, lfos, readout, signature, timecodeEnabled, timecodeOffset;
  let bigBpm, bigUnit, beatDot, srcLine, locLine, dirtyEl, lastBeat = null;

  const field = (label, control) => App.el('label', {}, label, control);
  const formValue = () => ({
    enabled: enabled.checked, mode: modeValue, bpm: bpm.valueAsNumber,
    lfos: lfos.filter(row => row.wave.value).map(({ id, wave, beats }) =>
      ({ id, wave: wave.value, beats: beats.valueAsNumber })),
    timecode: { enabled: timecodeEnabled.checked, offset: timecodeOffset.valueAsNumber }
  });
  const setMode = value => {
    modeValue = value;
    modeBtns.forEach(({ id, btn }) => { btn.classList.toggle('on', id === value); btn.setAttribute('aria-pressed', String(id === value)); });
    markDirty();
  };
  /* "Unapplied changes" when the form differs from what is saved in the show. */
  function markDirty() {
    if (!dirtyEl || !signature) return;
    const saved = JSON.parse(signature), now = formValue();
    const same = saved.enabled === now.enabled && saved.mode === now.mode && Math.abs(saved.bpm - now.bpm) < 0.01
      && (saved.timecode?.enabled ?? false) === now.timecode.enabled && (saved.timecode?.offset ?? 0) === now.timecode.offset
      && JSON.stringify((saved.lfos || []).map(l => [l.id, l.wave, l.beats])) === JSON.stringify(now.lfos.map(l => [l.id, l.wave, l.beats]));
    dirtyEl.textContent = same ? '' : 'Unapplied changes: press Apply tempo.';
  }

  function init(root) {
    enabled = App.el('input', { type: 'checkbox', onchange: markDirty });
    bpm = App.el('input', { type: 'number', min: 40, max: 240, step: 'any', required: true, oninput: markDirty });
    readout = App.el('p', { class: 'tempo-reading' });
    timecodeEnabled = App.el('input', { type: 'checkbox', onchange: markDirty });
    timecodeOffset = App.el('input', { type: 'number', step: 'any', value: 0, oninput: markDirty });
    lfos = [1, 2, 3, 4].map(id => ({
      id,
      wave: App.el('select', { 'aria-label': `LFO ${id} wave`, onchange: markDirty }, options(Object.entries(waves))),
      beats: App.el('input', { type: 'number', min: .125, max: 64, step: 'any', value: 1, required: true, 'aria-label': `LFO ${id} beats per cycle`, oninput: markDirty })
    }));
    modeBtns = MODES.map(m => ({
      id: m.id,
      btn: App.el('button', { class: 'tempo-mode', type: 'button', 'aria-pressed': 'false', onclick: () => setMode(m.id) },
        App.el('b', {}, m.title), App.el('span', {}, m.desc))
    }));
    modeValue = 'manual';

    // hero: big BPM, big thumb-friendly tap button, where the tempo comes from
    bigBpm = App.el('strong', { class: 'off' }, '–');
    bigUnit = App.el('span', {}, 'BPM');
    beatDot = App.el('i', { class: 'tempo-dot', 'aria-hidden': 'true' });
    srcLine = App.el('div', { class: 'tempo-line', role: 'status' });
    locLine = App.el('small', {});
    srcLine.append(App.el('span', {}), locLine);
    const hero = App.el('section', { class: 'card tempo-hero' },
      App.el('div', { class: 'tempo-bpm' }, beatDot, bigBpm, bigUnit),
      App.el('button', { class: 'btn pri tempo-tap', type: 'button', onclick: tap }, 'Tap tempo'),
      App.el('div', { class: 'tempo-line' }, 'Tap along with the music. Four or five taps are enough; the clock starts by itself.'),
      srcLine);

    dirtyEl = App.el('span', { class: 'tempo-dirty', role: 'status' });
    const sourceCard = App.el('section', { class: 'card' },
      App.el('h3', { class: 'tempo-sec' }, 'Where the tempo comes from'),
      App.el('p', { class: 'tempo-note' }, 'Pick one, then press Apply tempo.'),
      App.el('div', { class: 'tempo-modes', role: 'group', 'aria-label': 'Clock source' }, ...modeBtns.map(m => m.btn)),
      App.el('form', { class: 'tempo-form', onsubmit: submit },
        field('Enable clock', enabled), field('Manual BPM', bpm),
        App.el('div', { class: 'tempo-actions' },
          App.el('button', { class: 'btn pri', type: 'submit' }, 'Apply tempo'), dirtyEl)));

    const lfoCard = App.el('section', { class: 'card' },
      App.el('h3', { class: 'tempo-sec' }, 'Slow waves (LFO)'),
      App.el('p', { class: 'tempo-note' }, 'Up to four waves that move by themselves in time with the tempo. Each one appears in Inputs as “Slow wave N”, ready to move any control. Leave a wave Off if you do not need it.'),
      App.el('form', { class: 'tempo-form tempo-lfos', onsubmit: submit },
        ...lfos.map(({ id, wave, beats }) => App.el('div', { class: 'tempo-lfo' },
          field(`Slow wave ${id}`, wave), field('Beats per cycle', beats))),
        App.el('div', { class: 'tempo-actions' }, App.el('button', { class: 'btn pri', type: 'submit' }, 'Apply slow waves'))));

    const tcCard = App.el('details', { class: 'card tempo-details advanced' },
      App.el('summary', {}, 'Timecode'),
      App.el('form', { class: 'tempo-form', onsubmit: submit },
        field('Timecode active', timecodeEnabled), field('Offset timecode (s)', timecodeOffset),
        App.el('div', { class: 'tempo-actions' }, App.el('button', { class: 'btn pri', type: 'submit' }, 'Apply timecode'))));

    locLine.textContent = '';
    root.append(App.el('div', { class: 'tempo-panel' }, hero, sourceCard, lfoCard, tcCard, App.el('div', { class: 'card advanced' }, readout)));
  }

  function submit(event) {
    event.preventDefault();
    App.post('/api/tempo', { action: 'configure', tempo: formValue() });
  }

  function render(state) {
    const settings = state.show.tempo;
    const key = JSON.stringify(settings);
    if (key !== signature) {
      const editing = document.activeElement && document.activeElement.closest && document.activeElement.closest('.tempo-panel') && document.activeElement.matches('input,select');
      signature = key;
      if (!editing) {
        enabled.checked = settings.enabled;
        modeValue = settings.mode;
        modeBtns.forEach(({ id, btn }) => { btn.classList.toggle('on', id === modeValue); btn.setAttribute('aria-pressed', String(id === modeValue)); });
        bpm.value = Number(settings.bpm.toFixed(2));
        lfos.forEach(({ id, wave, beats }) => {
          const config = settings.lfos.find(lfo => lfo.id === id);
          wave.value = config?.wave || '';
          beats.value = config?.beats ?? 1;
        });
        timecodeEnabled.checked = settings.timecode?.enabled ?? false;
        timecodeOffset.value = settings.timecode?.offset ?? 0;
      }
      markDirty();
    }
    const { tempo } = state;
    const tc = state.timecode;
    const tcLabel = tc.enabled ? `Timecode ${tc.lock}${tc.seconds != null ? ` @ ${Number(tc.seconds.toFixed(2))}s` : ''}` : 'Timecode off';
    const phase = state.musical?.phase ?? tempo.beat;
    const where = tempo.enabled && App.music ? App.music.location(Math.max(0, phase), state) : `Bar ${tempo.bar + 1}`;
    const parts = tempo.enabled ? [bpmLabel(tempo), where] : ['Clock off'];
    if (tempo.mode === 'link') parts.push(`Ableton Link ${tempo.lock}`);
    if (tempo.enabled && tempo.mode === 'midi') {
      const device = tempo.midiPort ? ` ${tempo.midiPort}` : '';
      parts.push(`MIDI${device} ${tempo.lock}`, tempo.running ? 'Running' : 'Stopped');
    }
    parts.push(tcLabel);
    const label = parts.join(' · ');
    if (readout.textContent !== label) readout.textContent = label;

    // hero
    const waiting = tempo.enabled && tempo.mode === 'midi' && tempo.midiBpm == null;
    const big = !tempo.enabled ? '–' : waiting ? '…' : String(Number(tempo.bpm.toFixed(1)));
    if (bigBpm.textContent !== big) bigBpm.textContent = big;
    bigBpm.classList.toggle('off', !tempo.enabled || waiting);
    const line = sourceLine(tempo);
    if (srcLine.firstChild.textContent !== line) srcLine.firstChild.textContent = line;
    const loc = tempo.enabled ? where : '';
    if (locLine.textContent !== loc) locLine.textContent = loc;
    if (tempo.enabled && tempo.beat !== lastBeat) {
      if (lastBeat !== null) { beatDot.classList.add('tick'); setTimeout(() => beatDot.classList.remove('tick'), 110); }
      lastBeat = tempo.beat;
    }
  }

  App.panel({ id: 'tempo', title: 'Tempo', order: 25, init, render });
})();
