(() => {
  'use strict';

  App.addCSS(`
    .av-output { margin: 0 0 1rem; border: 1px solid var(--line); border-radius: var(--r-sm); padding: .7rem; }
    .av-output summary { cursor: pointer; font-weight: 600; min-height: var(--touch-m); display: flex; align-items: center; }
    .av-output label { min-height: var(--touch-m); }
    .av-output input[type=checkbox] { width: 20px; height: 20px; accent-color: var(--accent); }
    .av-output form { display: grid; gap: .65rem; margin-top: .65rem; }
    .av-output fieldset { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: .65rem 1rem; }
    .av-output label { display: inline-flex; align-items: center; gap: .4rem; }
    .av-output input[type=text], .av-output input[type=number], .av-output select {
      background: var(--panel2); color: var(--text); border: 1px solid var(--line); border-radius: var(--r-xs); padding: .3rem; min-height: var(--touch-m);
    }
    .av-output input[type=number] { width: 5.5rem; }
    .av-output input[type=text] { width: min(11rem, 42vw); }
    .av-output .av-meta { color: var(--dim); font-size: .85rem; margin: .4rem 0 0; overflow-wrap: anywhere; }
    .av-output .av-actions { display: flex; flex-wrap: wrap; gap: .6rem; }
  `);

  App.avOutput = () => {
    const checkbox = (name, checked = false) => App.el('input', { type: 'checkbox', name, checked });
    const label = (text, input) => App.el('label', {}, input, text);
    const record = checkbox('record', true);
    const stream = checkbox('stream');
    const audio = checkbox('audio');
    const host = App.el('input', { type: 'text', placeholder: '192.168.1.50', autocomplete: 'off', spellcheck: false });
    const port = App.el('input', { type: 'number', min: 1, max: 65535, value: 5000 });
    const resolution = App.el('select', {}, App.el('option', {}, '360p'), App.el('option', {}, '720p'));
    const encoder = App.el('select', {}, App.el('option', { value: 'auto' }, 'Auto'),
      App.el('option', { value: 'pi' }, 'Raspberry Pi hardware'), App.el('option', { value: 'software' }, 'Software'));
    const start = App.el('button', { class: 'btn pri', type: 'submit' }, 'Start output');
    const stop = App.el('button', { class: 'btn', type: 'button', disabled: true }, 'Stop output');
    const info = App.el('p', { class: 'av-meta' });
    const status = App.el('p', { class: 'av-meta', role: 'status' });
    const summary = App.el('summary', {}, 'Record / stream');
    const root = App.el('details', { class: 'av-output' }, summary);
    const fields = App.el('fieldset', {}, label('Record to file', record), label('Stream over UDP', stream),
      label('Include input audio', audio), App.el('label', {}, 'Receiver address', host),
      App.el('label', {}, 'Port', port), App.el('label', {}, 'Resolution', resolution), App.el('label', {}, 'Encoder', encoder));
    const form = App.el('form', {}, fields, App.el('div', { class: 'av-actions' }, start, stop));
    root.append(App.el('p', { class: 'av-meta' },
      'Save what the projector shows to a video file, and/or send it live to another computer on the network.'), form, info, status);

    let state = { phase: 'idle' }, wantsAudio = true, pending = false, lastFetch = 0, fetching = false;
    const captions = { starting: 'Waiting for inputs…', running: 'Output is live', stopping: 'Finishing…', error: 'Output failed' };

    function update() {
      const active = ['starting', 'running', 'stopping'].includes(state.phase);
      fields.disabled = active || pending || !state.available;
      host.disabled = port.disabled = !stream.checked;
      host.required = port.required = stream.checked;
      audio.disabled = !state.audioAvailable;
      audio.checked = wantsAudio && !!state.audioAvailable;
      start.disabled = fields.disabled || !(record.checked || stream.checked);
      stop.disabled = pending || !active || state.phase === 'stopping';
      summary.textContent = active ? 'Record / stream · ' + captions[state.phase] : 'Record / stream';
      const output = state.available ? `Output ${state.output} · 25 fps` : 'An active renderer and FFmpeg are required.';
      const path = record.checked && state.directory ? ` · Folder ${state.directory}` : '';
      const audioNote = state.available && !state.audioAvailable ? ' · Enable an audio input in Devices to include sound.' : '';
      info.textContent = output + path + audioNote;
      const details = [];
      if (captions[state.phase]) details.push(captions[state.phase]);
      if (active && state.size) details.push(`${state.size.join(' × ')} · ${state.encoder}`);
      if (state.file) details.push(state.file);
      if (state.stream && active) details.push(state.stream.split('?')[0]);
      if (state.silentFrames) details.push(`Audio gaps filled with silence on ${state.silentFrames} frames`);
      if (state.error) details.push(state.error);
      const message = details.join(' · ');
      if (status.textContent !== message) status.textContent = message;
    }

    async function submit(payload) {
      pending = true;
      update();
      const result = await App.post('/api/av-output', payload);
      if (result) state = { ...state, ...result };
      pending = false;
      update();
    }

    audio.onchange = () => { wantsAudio = audio.checked; };
    record.onchange = stream.onchange = update;
    form.onsubmit = event => {
      event.preventDefault();
      submit({ action: 'start', record: record.checked, stream: stream.checked, audio: audio.checked,
        host: host.value.trim(), port: Number(port.value), resolution: resolution.value, encoder: encoder.value });
    };
    stop.onclick = () => submit({ action: 'stop' });

    async function render() {
      if (fetching || pending || Date.now() - lastFetch < 650) return;
      fetching = true;
      lastFetch = Date.now();
      try {
        const response = await fetch('/api/av-output');
        if (response.ok) {
          const next = await response.json();
          if (!pending) {
            state = next;
            update();
          }
        }
      } catch (_) {
        // The desk's connection indicator reports network failures.
      } finally {
        fetching = false;
      }
    }

    update();
    return { root, render };
  };
})();
