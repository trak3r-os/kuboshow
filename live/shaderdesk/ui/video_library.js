(() => {
  App.addCSS(
    '.video-library { display: grid; gap: .65rem; }' +
    '.video-library .row { flex-wrap: wrap; align-items: end; }' +
    '.video-library label { display: grid; gap: .25rem; color: var(--dim); flex: 1; min-width: 130px; }' +
    '.video-library input, .video-library select { min-height: var(--touch); max-width: 100%; }'
  );

  App.videoLibrary = () => {
    const field = (title, control) => App.el('label', {}, title, control);
    const button = (text, click) => App.el('button', { type: 'button', class: 'btn', onclick: click }, text);
    const project = App.el('select', { 'aria-label': 'Video rundown', onchange: update });
    const clip = App.el('select', { 'aria-label': 'Clip MP4', onchange: update });
    const file = App.el('input', { type: 'file', accept: '.mp4,video/mp4' });
    const status = App.el('div', { class: 'dim', role: 'status' });
    const connect = button('Import rundown', async () => {
      connect.disabled = true;
      const result = await App.post('/api/escaletas', { id: project.value });
      if (result) {
        const omitted = result.skippedCapture;
        status.textContent = omitted ? 'Rundown imported. HDMI captures omitted: ' + omitted : 'Rundown imported';
      }
      update();
    });
    const mix = button('Mix clip with shader', () => {
      App.set({ clip: clip.value, deckA: 'neon', deckB: 'live', mix: .5 });
      if (!OperatorAccess.guest) App.select('mesa');
    });
    const upload = button('Upload MP4', async () => {
      if (!OperatorAccess.guard()) return;
      const source = file.files[0];
      if (!source) {
        status.textContent = 'Choose an MP4 file';
        return;
      }
      if (!/\.mp4$/i.test(source.name)) {
        status.textContent = 'Choose a file with MP4 extension';
        return;
      }
      const stem = source.name.slice(0, -4).replace(/[^A-Za-z0-9._-]+/g, '-')
        .replace(/^[^A-Za-z0-9]+/, '').slice(0, 124);
      const name = (stem || 'clip') + '.mp4';
      upload.disabled = true;
      status.textContent = 'Uploading clip…';
      try {
        const response = await fetch('/api/clips/' + encodeURIComponent(name), {
          method: 'PUT', headers: { 'Content-Type': 'video/mp4' }, body: source
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not upload the clip');
        populate(data);
        clip.value = name;
        update();
        file.value = '';
        status.textContent = 'Clip uploaded';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        upload.disabled = false;
      }
    });
    const retry = button('Reintentar', load);
    retry.hidden = true;
    const root = App.el('section', { class: 'card video-library' },
      App.el('h2', {}, 'Video Library'),
      App.el('div', { class: 'row' }, field('Video rundown', project), connect),
      App.el('div', { class: 'row' }, field('Clip MP4', clip), mix),
      App.el('div', { class: 'row' }, field('Local file', file), upload),
      status, retry);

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
        data.clips.length ? 'Choose a clip' : 'No clips');
      update();
    }

    async function load() {
      try {
        const response = await fetch('/api/escaletas');
        if (!response.ok) throw new Error();
        populate(await response.json());
        status.textContent = '';
        retry.hidden = true;
      } catch {
        status.textContent = 'Could not load the video library';
        retry.hidden = false;
      }
    }

    populate({ projects: [], clips: [] });
    load();
    return root;
  };
})();
