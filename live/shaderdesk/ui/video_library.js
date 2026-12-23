(() => {
  const MAX_BYTES = 512 * 1024 * 1024;       // the server's limit per clip
  const P = 'vl';

  App.addCSS(`
    .video-library { display: grid; gap: .85rem; }
    .video-library .${P}-lead { margin: 0; color: var(--dim); }
    .video-library .${P}-box { display: grid; gap: .5rem; padding: .75rem; border: 1px solid var(--line); border-radius: 10px; background: var(--panel2); }
    .video-library .${P}-box h3 { margin: 0; font-size: 14px; }
    .video-library .row { flex-wrap: wrap; align-items: flex-end; }
    .video-library label { display: grid; gap: .25rem; color: var(--dim); flex: 1; min-width: 130px; }
    .video-library input, .video-library select { min-height: var(--touch); max-width: 100%; }
    .video-library .vl-loop { display: flex; flex: none; align-items: center; gap: .5rem; min-height: var(--touch); color: inherit; }
    .video-library .vl-loop input { width: 20px; min-height: 20px; accent-color: var(--accent); }
    .video-library input:not([type=checkbox]), .video-library select { width: 100%; min-width: 0; }
    .video-library summary { cursor: pointer; color: var(--dim); padding: .5rem 0; }
    .video-library .vl-box, .video-library [role=status] { min-width: 0; overflow-wrap: anywhere; }
    .video-library .clip-gallery input, .video-library .clip-gallery select { width: auto; }
    .video-library label[hidden] { display: none; }
    .video-library progress { width: 100%; height: 10px; accent-color: var(--accent); }
    .video-library .${P}-err { color: var(--bad); }
  `);

  const size = bytes => bytes >= 1048576 ? (bytes / 1048576).toFixed(bytes >= 10485760 ? 0 : 1) + ' MB' : Math.max(1, Math.round(bytes / 1024)) + ' KB';
  /* Server answers in plain words already; only the transport failures need translating. */
  const failure = (status, text) => status === 0 ? 'The upload was interrupted: check the Wi-Fi and try again.'
    : status === 413 ? 'That file is too big: the limit is 512 MB per clip.'
    : status === 429 ? 'The desk is busy with other uploads. Wait a moment and try again.'
    : status === 401 || status === 403 ? 'You need operator access to upload clips.'
    : (text || 'Could not upload the clip.');

  App.videoLibrary = () => {
    const field = (title, control) => App.el('label', {}, title, control);
    const button = (text, click) => App.el('button', { type: 'button', class: 'btn', onclick: click }, text);
    const project = App.el('select', { 'aria-label': 'Video rundown', onchange: update });
    const gallery = App.clipGallery({ onSelect: () => selectClip() });
    let loaded = false;
    const file = App.el('input', { type: 'file', accept: '.mp4,video/mp4', onchange: chosen });
    const status = App.el('div', { class: 'dim', role: 'status' });
    const problem = App.el('div', { class: `${P}-err`, role: 'alert' });
    const bar = App.el('progress', { max: 100, value: 0, hidden: true, 'aria-label': 'Upload progress' });
    const say = (text, error) => { status.textContent = error ? '' : text; problem.textContent = error ? text : ''; };
    const connect = button('Import rundown', async () => {
      connect.disabled = true;
      const result = await App.post('/api/escaletas', { id: project.value });
      if (result) {
        const omitted = result.skippedCapture;
        say(omitted ? 'Rundown imported. HDMI captures omitted: ' + omitted : 'Rundown imported');
      }
      update();
    });
    const url = App.el('input', { type: 'url', placeholder: 'https://…/video.mp4',
      autocomplete: 'off', spellcheck: false, maxLength: 4096 });
    const importButton = button('Import URL', importUrl);
    url.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); importUrl(); } });
    const loop = App.el('input', { type: 'checkbox', checked: true, onchange: update });
    const percent = value => App.el('input', { type: 'number', min: 0, max: 100, step: 0.1, value });
    const start = percent(0), end = percent(100);
    const reset = () => { start.value = 0; end.value = 100; };
    const trim = App.el('details', {}, App.el('summary', {}, 'Trim clip'),
      App.el('div', { class: 'row' }, field('Start (%)', start), field('End (%)', end), button('Reset trim', reset)));
    const mode = App.el('select', { onchange: update },
      ...[['loop', 'Loop'], ['pingpong', 'Ping-pong'], ['crossfade', 'Crossfade loop']]
        .map(([value, text]) => App.el('option', { value }, text)));
    const fade = App.el('input', { type: 'number', min: 0.1, max: 1.5, step: 0.1, value: 0.5 });
    const fadeField = field('Dissolve (s)', fade);
    const pingNote = App.el('p', { class: `${P}-lead` },
      'Ping-pong keeps the frames in memory: it holds about 6 seconds. Longer regions play as a normal loop.');
    const play = button('Play clip', () => launch(1));
    play.classList.add('pri');
    const mix = button('Mix clip with shader', () => launch(.5));

    function selectClip() {
      const current = App.state?.values;
      reset();
      loop.checked = true;
      mode.value = 'loop';
      fade.value = 0.5;
      if (current && current.clip === gallery.value) {
        start.value = Math.round(current.vin * 1000) / 10;
        end.value = Math.round(current.vout * 1000) / 10;
        loop.checked = current.vloop !== false;
        mode.value = current.vmode || 'loop';
        fade.value = current.vfade ?? 0.5;
      }
      update();
    }

    async function importUrl() {
      if (importButton.disabled) return;
      const link = url.value.trim();
      try {
        const parsed = new URL(link);
        if (parsed.protocol !== 'https:' || parsed.username || parsed.password || parsed.port) throw new Error();
      } catch {
        say('Paste a direct HTTPS link to an MP4 file.', true);
        url.focus();
        return;
      }
      if (!OperatorAccess.guard()) return;
      importButton.disabled = url.disabled = file.disabled = upload.disabled = true;
      bar.removeAttribute('value');
      bar.hidden = false;
      say('Saving the clip on the desk…');
      try {
        const result = await App.post('/api/clips/import', { url: link });
        if (!result?.name) { say('Import failed. Check the link or upload a local MP4.', true); return; }
        populate(result);
        gallery.select(result.name);
        selectClip();
        url.value = '';
        say(result.name + ' is ready to play.');
      } finally {
        importButton.disabled = url.disabled = file.disabled = false;
        upload.disabled = !file.files[0];
        bar.hidden = true;
      }
    }

    async function launch(amount) {
      const vin = start.valueAsNumber / 100, vout = end.valueAsNumber / 100;
      if (!(vin >= 0 && vin < vout && vout <= 1)) {
        trim.open = true;
        say('Choose a start before the end, between 0 and 100%.', true);
        start.focus();
        return;
      }
      play.disabled = mix.disabled = true;
      const vfade = App.clamp(Number.isFinite(fade.valueAsNumber) ? fade.valueAsNumber : 0.5, 0.1, 1.5);
      const result = await App.post('/api/update', { clip: gallery.value, deckA: 'neon', deckB: 'live',
        mix: amount, blend: 'normal', vhold: false, vloop: loop.checked, vmode: mode.value, vfade, vin, vout, speed: 1 });
      update();
      if (result && root.isConnected) {
        App.select('mesa');
        if (result.values?.blackout) App.toast('Clip ready. Blackout is still on.');
      }
    }
    const upload = button('Upload MP4', () => send());
    upload.disabled = true;

    function chosen() {
      const source = file.files[0];
      upload.disabled = !source;
      bar.hidden = true;
      if (!source) { say(''); return; }
      if (!/\.mp4$/i.test(source.name)) say('Choose a file ending in .mp4', true);
      else if (source.size > MAX_BYTES) say(`That file is ${size(source.size)}: the limit is 512 MB per clip.`, true);
      else say(`${source.name} · ${size(source.size)}. Press Upload MP4 to send it to the desk.`);
    }

    /* The clip name on the desk: the file name made safe, and never one that already exists (the server refuses a duplicate). */
    function clipName(source) {
      const stem = source.name.slice(0, -4).replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^[^A-Za-z0-9]+/, '').slice(0, 118) || 'clip';
      const taken = new Set(gallery.names);
      let name = stem + '.mp4';
      for (let n = 2; taken.has(name); n++) name = `${stem}-${n}.mp4`;
      return name;
    }

    function send() {
      if (!OperatorAccess.guard()) return;
      const source = file.files[0];
      if (!source) { say('Choose an MP4 file', true); return; }
      if (!/\.mp4$/i.test(source.name)) { say('Choose a file ending in .mp4', true); return; }
      if (source.size > MAX_BYTES) { say(`That file is ${size(source.size)}: the limit is 512 MB per clip.`, true); return; }
      const name = clipName(source);
      upload.disabled = importButton.disabled = file.disabled = true;
      bar.value = 0; bar.hidden = false;
      say(`Uploading ${name}…`);
      const request = new XMLHttpRequest();
      request.open('PUT', '/api/clips/' + encodeURIComponent(name));
      request.setRequestHeader('Content-Type', 'video/mp4');
      request.upload.onprogress = event => {
        if (!event.lengthComputable) return;
        bar.value = Math.round(event.loaded / event.total * 100);
        say(`Uploading ${name}… ${bar.value}%`);
      };
      const done = () => { importButton.disabled = file.disabled = false; upload.disabled = !file.files[0]; bar.hidden = true; };
      request.onerror = request.ontimeout = request.onabort = () => { done(); say(failure(0), true); };
      request.onload = () => {
        done();
        let data = {};
        try { data = JSON.parse(request.responseText); } catch (_) { /* not JSON */ }
        if (request.status < 200 || request.status >= 300) { say(failure(request.status, data.error), true); return; }
        populate(data);
        gallery.select(name);
        selectClip();
        file.value = '';
        upload.disabled = true;
        say(`Clip ${name} uploaded. Ready to play.`);
      };
      request.send(source);
    }

    const retry = button('Retry', load);
    retry.hidden = true;
    const root = App.el('section', { class: 'card video-library' },
      App.el('h2', {}, 'Clips and video rundowns'),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, 'Add an MP4'),
        App.el('div', { class: 'row' }, field('MP4 URL', url), importButton),
        App.el('p', { class: 'vl-lead' }, 'Direct HTTPS links only. Saved on the desk for offline playback. Up to 512 MiB.'),
        App.el('div', { class: 'row' }, field('Local file', file), upload), bar, status, problem, retry),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, 'Playback'),
        gallery.root,
        App.el('div', { class: 'row' }, App.el('label', { class: 'vl-loop' }, loop, 'Loop clip'),
          field('Loop mode', mode), fadeField), pingNote, trim,
        App.el('div', { class: 'row' }, play, mix)),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, 'Import a video rundown'),
        App.el('div', { class: 'row' }, field('Video rundown', project), connect)));

    function update() {
      connect.disabled = !project.value;
      play.disabled = mix.disabled = !gallery.value;
      mode.disabled = !loop.checked;
      fadeField.hidden = !loop.checked || mode.value !== 'crossfade';
      pingNote.hidden = !loop.checked || mode.value !== 'pingpong';
    }

    function options(select, items, empty) {
      const current = select.value;
      select.replaceChildren(App.el('option', { value: '' }, empty),
        ...items.map(([value, label]) => App.el('option', { value }, label)));
      if (items.some(([value]) => value === current)) select.value = current;
    }

    function populate(data) {
      options(project, data.projects.map(p => [p.id, p.name]),
        data.projects.length ? 'Choose a rundown' : 'No importable rundowns');
      gallery.set(data);
      loaded = data.clips.length > 0;
      update();
    }

    async function load() {
      try {
        const response = await fetch('/api/escaletas');
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (loaded || importButton.disabled) return;     // an upload already brought a newer list
        populate(data);
        const active = App.state?.values?.clip;
        if (data.clips.includes(active)) { gallery.select(active); selectClip(); }
        retry.hidden = true;
      } catch {
        say('Could not load the video library', true);
        retry.hidden = false;
      }
    }

    populate({ projects: [], clips: [] });
    load();
    return root;
  };
})();
