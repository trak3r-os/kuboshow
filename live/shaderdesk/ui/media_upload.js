/* Sending clips and pictures to the desk: shared by Library > Clips, the zone pickers and the Media shelf. */
(() => {
  'use strict';
  const KINDS = {
    video: {button: 'Upload video', input: 'Video file to upload', accept: '.mp4,video/mp4', name: /\.mp4$/i,
      wrong: 'Choose a file ending in .mp4', limit: 512, what: 'clip'},
    image: {button: 'Upload picture', input: 'Picture file to upload', accept: 'image/png,image/jpeg,image/webp',
      name: /\.(png|jpe?g|webp)$/i, wrong: 'Choose a PNG, JPEG or WebP picture', limit: 25, what: 'picture'},
  };

  App.addCSS(`
    .mu{display:inline-flex;align-items:center;flex-wrap:wrap;gap:6px;min-width:0}
    .mu .btn{min-height:var(--touch,44px)}
    .mu [role=status]{color:var(--dim);font-size:var(--t12);overflow-wrap:anywhere}
    .mu [role=status].bad{color:var(--bad)}
  `);

  /* Server answers come in plain words already; only the transport failures need translating. */
  const failure = (status, text, {limit, what}) => status === 0 ? 'The upload was interrupted: check the Wi-Fi and try again.'
    : status === 413 ? `That file is too big: the limit is ${limit} MB per ${what}.`
    : status === 429 ? 'The desk is busy with other uploads. Wait a moment and try again.'
    : status === 401 || status === 403 ? 'You need operator access to upload ' + what + 's.'
    : (text || `Could not upload the ${what}.`);

  /* PUTs the file as it is. Resolves with the desk's answer; rejects with an Error in plain words. */
  App.sendFile = (kind, url, file, progress = () => {}) => new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open('PUT', url);
    request.setRequestHeader('Content-Type', file.type || (kind === 'video' ? 'video/mp4' : 'application/octet-stream'));
    request.upload.onprogress = event => {
      if (event.lengthComputable) progress(Math.round(event.loaded / event.total * 100));
    };
    request.onerror = request.ontimeout = request.onabort = () => reject(new Error(failure(0, '', KINDS[kind])));
    request.onload = () => {
      let data = {};
      try { data = JSON.parse(request.responseText); } catch (_) { /* not JSON */ }
      if (request.status < 200 || request.status >= 300) reject(new Error(failure(request.status, data.error, KINDS[kind])));
      else resolve(data);
    };
    request.send(file);
  });

  async function send(kind, file, progress) {
    const spec = KINDS[kind];
    if (!spec.name.test(file.name)) throw new Error(spec.wrong);
    if (file.size > spec.limit * 1024 * 1024) throw new Error(failure(413, '', spec));
    if (kind === 'image') {
      const data = await App.sendFile(kind, '/api/images/' + encodeURIComponent(file.name), file, progress);
      return {content: 'image', media: data.id, label: data.name};
    }
    const listed = await fetch('/api/zone-media').then(response => response.json()).catch(() => ({clips: []}));
    const name = ClipGallery.uploadName(file.name, listed.clips);
    await App.sendFile(kind, '/api/clips/' + encodeURIComponent(name), file, progress);
    return {content: 'video', media: name, label: name.replace(/\.mp4$/i, '')};
  }

  /* A button that asks for a file and sends it. done({content, media, label}) runs once it is on the desk. */
  App.uploadButton = (kind, done) => {
    const spec = KINDS[kind];
    const status = App.el('span', {role: 'status'});
    const say = (text, bad) => { status.textContent = text; status.className = bad ? 'bad' : ''; };
    const input = App.el('input', {type: 'file', accept: spec.accept, hidden: true, 'aria-label': spec.input,
      onchange: async () => {
        const file = input.files[0];
        if (!file || !OperatorAccess.guard()) return;
        button.disabled = true;
        say('Uploading…');
        try {
          const item = await send(kind, file, percent =>
            say(percent < 100 ? `Uploading… ${percent}%` : 'Preparing on the desk…'));
          say('');
          App.emit('media');
          done(item);
        } catch (error) {
          say(error.message, true);
          App.toast(error.message, 'bad');
        } finally {
          button.disabled = false;
          input.value = '';
        }
      }});
    const button = App.el('button', {type: 'button', class: 'btn sm', onclick: () => {
      if (OperatorAccess.guard()) input.click();
    }}, spec.button);
    return App.el('span', {class: 'mu'}, button, input, status);
  };
})();
