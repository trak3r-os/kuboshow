(() => {
  'use strict';

  App.addCSS(`
    .av-export { margin: 0 0 1rem; border: 1px solid var(--line); border-radius: var(--r-sm); padding: .7rem; }
    .av-export summary { cursor: pointer; font-weight: 600; min-height: var(--touch-m); display: flex; align-items: center; }
    .av-export label { min-height: var(--touch-m); }
    .av-export input[type=checkbox] { width: 20px; height: 20px; accent-color: var(--accent); }
    .av-export form { display: grid; gap: .65rem; margin-top: .65rem; }
    .av-export fieldset { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: .65rem 1rem; }
    .av-export label { display: inline-flex; align-items: center; gap: .4rem; }
    .av-export input[type=text], .av-export input[type=number], .av-export select {
      background: var(--panel2); color: var(--text); border: 1px solid var(--line); border-radius: var(--r-xs); padding: .3rem; min-height: var(--touch-m);
    }
    .av-export input[type=number] { width: 5.5rem; }
    .av-export input[type=text] { width: min(11rem, 42vw); }
    .av-export .av-meta { color: var(--dim); font-size: .85rem; margin: .4rem 0 0; overflow-wrap: anywhere; }
    .av-export .av-actions { display: flex; flex-wrap: wrap; gap: .6rem; }
  `);

  App.avExport = () => {
    const label = (text, input) => App.el('label', {}, input, text);
    const name = App.el('select', {});
    const mode = App.el('select', {},
      App.el('option', { value: 'recording' }, 'Recording'),
      App.el('option', { value: 'show' }, 'Render show'),
      App.el('option', { value: 'loop' }, 'Seamless loop'));
    const clean = App.el('input', { type: 'checkbox', checked: true });
    const aspect = App.el('select', {},
      App.el('option', { value: 'landscape' }, 'Landscape'),
      App.el('option', { value: 'vertical' }, 'Vertical'));
    const start = App.el('input', { type: 'number', min: 0, step: 0.01, value: 0 });
    const duration = App.el('input', { type: 'number', min: 0, step: 0.01, value: 30 });
    const fps = App.el('select', {}, App.el('option', { value: '25' }, '25'), App.el('option', { value: '30' }, '30'));
    const song = App.el('select', {}, App.el('option', { value: '' }, 'None'));
    const keepRecordingAudio = App.el('input', { type: 'checkbox' });
    const submit = App.el('button', { class: 'btn pri', type: 'submit' }, 'Export');
    const info = App.el('p', { class: 'av-meta' });
    const status = App.el('p', { class: 'av-meta', role: 'status' });
    const summary = App.el('summary', {}, 'Export video');
    const root = App.el('details', { class: 'av-export' }, summary);
    const fields = App.el('fieldset', {},
      label('Export type', mode),
      label('Clean canvas', clean),
      label('Recording', name),
      label('Aspect', aspect),
      label('Start (s)', start),
      label('Duration (s)', duration),
      label('FPS', fps),
      label('Song', song),
      label('Keep live audio as a second track', keepRecordingAudio));
    const form = App.el('form', {}, fields, App.el('div', { class: 'av-actions' }, submit));
    root.append(App.el('p', { class: 'av-meta' },
      'Turn a recorded take, the whole show or a seamless loop into a video file you can download.'), form, info, status);

    let state = { recordings: [], jobs: [] };
    let fetching = false;
    let lastSnapshot = '';
    let pollTimer = null;

    function snapshot() {
      return JSON.stringify(state);
    }

    function render() {
      const activeJob = state.jobs.find(j => j.status === 'running' || j.status === 'pending');
      const doneJob = state.jobs.find(j => j.status === 'done');
      const errJob = state.jobs.find(j => j.status === 'error');

      // Update name options from recordings
      const prevName = name.value;
      name.textContent = '';
      if (state.recordings.length) {
        for (const rec of state.recordings) {
          name.append(App.el('option', { value: rec }, rec));
        }
        if ([...name.options].some(o => o.value === prevName)) name.value = prevName;
        else name.value = state.recordings[0];
      }
      name.disabled = !state.recordings.length;

      // Update song options
      const currentSongId = App.state?.show?.song?.id;
      const currentSongName = App.state?.show?.song?.name || '';
      const prevSelected = song.value;
      song.textContent = '';
      song.append(App.el('option', { value: '' }, 'None'));
      if (currentSongId) {
        song.append(App.el('option', { value: currentSongId }, currentSongName || 'Current track'));
      }
      // Preserve selection if still valid
      if ([...song.options].some(o => o.value === prevSelected)) {
        song.value = prevSelected;
      } else if (currentSongId) {
        song.value = currentSongId;
      }

      // Update info line with recordings count and job status
      const parts = [];
      if (state.recordings.length) parts.push(state.recordings.length + ' recording(s)');
      if (activeJob) parts.push('Exporting: ' + activeJob.name);
      if (doneJob) parts.push('Done: ' + doneJob.name);
      if (errJob) parts.push('Error: ' + errJob.name + (errJob.error ? ' – ' + errJob.error : ''));
      info.textContent = parts.length ? parts.join(' · ') : 'No exports yet.';

      // Status line for accessibility
      if (activeJob) {
        status.textContent = 'Export in progress: ' + activeJob.name;
      } else if (errJob) {
        status.textContent = 'Export failed: ' + errJob.name + (errJob.error ? ' – ' + errJob.error : '');
      } else if (doneJob) {
        status.textContent = 'Export complete: ' + doneJob.name;
      } else {
        status.textContent = '';
      }

      // Done link
      if (doneJob) {
        const a = App.el('a', { href: '/exports/' + doneJob.id, target: '_blank', rel: 'noopener' }, 'Download');
        info.append(' ', a);
      }

      // Disable submit while a job is active
      submit.disabled = !!activeJob || (mode.value === 'recording' && !state.recordings.length);
    }

    async function fetchState() {
      if (fetching) return;
      fetching = true;
      try {
        const r = await fetch('/api/exports');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const data = await r.json();
        const newSnap = JSON.stringify(data);
        if (newSnap !== lastSnapshot) {
          state = data;
          lastSnapshot = newSnap;
          render();
        }
      } catch (e) {
        // silent on network error; keep last state
      } finally {
        fetching = false;
      }
    }

    function startPolling() {
      if (pollTimer) return;
      fetchState();
      pollTimer = setInterval(fetchState, 2000);
    }

    function stopPolling() {
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    }

    mode.addEventListener('change', render);
    root.addEventListener('toggle', () => {
      if (root.open) startPolling(); else stopPolling();
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (submit.disabled) return;
      submit.disabled = true;
      const body = {
        name: name.value,
        mode: mode.value,
        clean: clean.checked,
        aspect: aspect.value,
        start: parseFloat(start.value) || 0,
        duration: duration.value === '' ? undefined : parseFloat(duration.value),
        fps: parseInt(fps.value, 10) || 30,
        song: song.value || undefined,
        keep_recording_audio: song.value ? keepRecordingAudio.checked : undefined
      };
      const res = await App.post('/api/exports', body);
      if (res) {
        // Force a refresh to pick up the new job
        lastSnapshot = '';
        fetchState();
      } else {
        submit.disabled = false;
      }
    });

    // Initial render with empty state
    render();

    return { root, render };
  };
})();
