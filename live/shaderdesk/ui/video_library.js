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
    const project = App.el('select', { 'aria-label': 'Escaleta de vídeo', onchange: update });
    const clip = App.el('select', { 'aria-label': 'Clip MP4', onchange: update });
    const file = App.el('input', { type: 'file', accept: '.mp4,video/mp4' });
    const status = App.el('div', { class: 'dim', role: 'status' });
    const connect = button('Importar escaleta', async () => {
      connect.disabled = true;
      const result = await App.post('/api/escaletas', { id: project.value });
      if (result) {
        const omitted = result.skippedCapture;
        status.textContent = omitted ? 'Escaleta importada. Capturas HDMI omitidas: ' + omitted : 'Escaleta importada';
      }
      update();
    });
    const mix = button('Mezclar clip con shader', () => {
      App.set({ clip: clip.value, deckA: 'neon', deckB: 'live', mix: .5 });
      if (!OperatorAccess.guest) App.select('mesa');
    });
    const upload = button('Subir MP4', async () => {
      if (!OperatorAccess.guard()) return;
      const source = file.files[0];
      if (!source) {
        status.textContent = 'Elige un archivo MP4';
        return;
      }
      if (!/\.mp4$/i.test(source.name)) {
        status.textContent = 'Elige un archivo con extensión MP4';
        return;
      }
      const stem = source.name.slice(0, -4).replace(/[^A-Za-z0-9._-]+/g, '-')
        .replace(/^[^A-Za-z0-9]+/, '').slice(0, 124);
      const name = (stem || 'clip') + '.mp4';
      upload.disabled = true;
      status.textContent = 'Subiendo clip…';
      try {
        const response = await fetch('/api/clips/' + encodeURIComponent(name), {
          method: 'PUT', headers: { 'Content-Type': 'video/mp4' }, body: source
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'No se pudo subir el clip');
        populate(data);
        clip.value = name;
        update();
        file.value = '';
        status.textContent = 'Clip subido';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        upload.disabled = false;
      }
    });
    const retry = button('Reintentar', load);
    retry.hidden = true;
    const root = App.el('section', { class: 'card video-library' },
      App.el('h2', {}, 'Biblioteca de vídeo'),
      App.el('div', { class: 'row' }, field('Escaleta de vídeo', project), connect),
      App.el('div', { class: 'row' }, field('Clip MP4', clip), mix),
      App.el('div', { class: 'row' }, field('Archivo local', file), upload),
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
        data.projects.length ? 'Elige una escaleta' : 'Sin escaletas importables');
      options(clip, data.clips.map(name => [name, name]),
        data.clips.length ? 'Elige un clip' : 'Sin clips');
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
        status.textContent = 'No se pudo cargar la biblioteca de vídeo';
        retry.hidden = false;
      }
    }

    populate({ projects: [], clips: [] });
    load();
    return root;
  };
})();
