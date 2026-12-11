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
    const clip = App.el('select', { 'aria-label': 'Clip MP4', onchange: update });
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
    const mix = button('Mix clip with shader', () => {
      App.set({ clip: clip.value, deckA: 'neon', deckB: 'live', mix: .5 });
      if (!OperatorAccess.guest) App.select('mesa');
    });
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
      const taken = new Set([...clip.options].map(o => o.value));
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
      upload.disabled = true;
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
      const done = () => { upload.disabled = !file.files[0]; bar.hidden = true; };
      request.onerror = request.ontimeout = request.onabort = () => { done(); say(failure(0), true); };
      request.onload = () => {
        done();
        let data = {};
        try { data = JSON.parse(request.responseText); } catch (_) { /* not JSON */ }
        if (request.status < 200 || request.status >= 300) { say(failure(request.status, data.error), true); return; }
        populate(data);
        clip.value = name;
        update();
        file.value = '';
        upload.disabled = true;
        say(`Clip ${name} uploaded. Use “Mix clip with shader” to put it on the output.`);
      };
      request.send(source);
    }

    const retry = button('Retry', load);
    retry.hidden = true;
    const root = App.el('section', { class: 'card video-library' },
      App.el('h2', {}, 'Clips and video rundowns'),
      App.el('p', { class: `${P}-lead` }, 'Upload an MP4 from this device, then mix it with a shader. Video rundowns bring a whole planned show.'),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, '1. Upload a clip'),
        App.el('div', { class: 'row' }, field('Local file', file), upload), bar),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, '2. Use a clip'),
        App.el('div', { class: 'row' }, field('Clip MP4', clip), mix)),
      App.el('div', { class: `${P}-box` }, App.el('h3', {}, 'Import a video rundown'),
        App.el('div', { class: 'row' }, field('Video rundown', project), connect)),
      status, problem, retry);

    function update() {
      connect.disabled = !project.value;
      mix.disabled = !clip.value;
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
      options(clip, data.clips.map(name => [name, name]),
        data.clips.length ? 'Choose a clip' : 'No clips yet: upload one above');
      update();
    }

    async function load() {
      try {
        const response = await fetch('/api/escaletas');
        if (!response.ok) throw new Error();
        populate(await response.json());
        say('');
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
