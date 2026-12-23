/* ui/brand_assets.js — "Logos and fonts" card of the Library: the operator's own SVG logos and TTF/OTF fonts. */
(() => {
  'use strict';

  const P = 'br';
  const L = BrandLogic;

  App.addCSS(`
    .${P} { display: grid; gap: .75rem; }
    .${P} h2 { margin: 0; }
    .${P} p { margin: 0; color: var(--dim); font-size: var(--t13); line-height: 1.4; }
    .${P} .row { flex-wrap: wrap; align-items: flex-end; }
    .${P} label { display: grid; gap: .25rem; color: var(--dim); font-size: var(--t12); min-width: 0; flex: 1 1 180px; }
    .${P} input, .${P} select { min-height: var(--touch); max-width: 100%; min-width: 0; width: 100%; }
    .${P} [role=status], .${P} [role=alert] { font-size: var(--t13); overflow-wrap: anywhere; }
    .${P} [role=status]:empty, .${P} [role=alert]:empty { display: none; }
    .${P}-err { color: var(--bad); }
    .${P}-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
    .${P}-item { background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
    .${P}-item svg { width: 100%; height: 84px; background: var(--bg); border-radius: var(--r-sm); padding: 8px; fill: var(--text); }
    .${P}-item h3 { margin: 0; font-size: var(--t14); overflow-wrap: anywhere; }
    .${P}-acts { display: flex; gap: 6px; flex-wrap: wrap; margin-top: auto; padding-top: 4px; }
    .${P}-acts .btn { flex: 1 1 auto; }
  `);

  const preview = (item) => {
    const NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
    svg.setAttribute('viewBox', `0 0 ${item.width || 1} ${item.height || 1}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Preview of ' + item.name);
    path.setAttribute('d', L.previewPath(item.contours));
    path.setAttribute('fill-rule', 'evenodd');
    svg.append(path);
    return svg;
  };

  App.brandLibrary = () => {
    const file = App.el('input', { type: 'file', accept: '.svg,.ttf,.otf,image/svg+xml' });
    const name = App.el('input', { type: 'text', maxLength: 48, placeholder: 'Taken from the file name' });
    const send = App.el('button', { type: 'button', class: 'btn pri', disabled: true, onclick: () => upload(false) }, 'Upload');
    const status = App.el('div', { class: 'dim', role: 'status' });
    const problem = App.el('div', { class: `${P}-err`, role: 'alert' });
    const missing = App.el('p', { hidden: true }, 'Font upload needs fontTools on the desk: pip install fonttools');
    const output = App.el('select', { 'aria-label': 'Output for zone outlines' });
    const outputField = App.el('label', { hidden: true }, 'Zone outlines go to', output);
    const grid = App.el('div', { class: `${P}-grid` });
    const retry = App.el('button', { type: 'button', class: 'btn', hidden: true, onclick: () => load() }, 'Retry');
    const root = App.el('section', { class: `card ${P}`, 'aria-label': 'Logos and fonts' },
      App.el('h2', {}, 'Logos and fonts'),
      App.el('p', {}, 'An SVG logo becomes a 3D model, a mask or zone outlines. A TTF or OTF font is used by the 3D text.'),
      App.el('p', {}, 'Upload only logos and fonts you have the right to use.'),
      App.el('div', { class: 'row edit-only' }, App.el('label', {}, 'SVG, TTF or OTF file', file), App.el('label', {}, 'Logo or font name', name), send),
      status, problem, missing, outputField, grid, retry);

    const say = (text, error) => { status.textContent = error ? '' : text; problem.textContent = error ? text : ''; };
    file.addEventListener('change', () => {
      const chosen = file.files[0];
      const check = chosen && L.checkFile(chosen.name, chosen.size);
      send.disabled = !check || !!check.error;
      say(check?.error || (chosen ? 'Press Upload to send it to the desk.' : ''), !!check?.error);
    });

    async function upload(overwrite) {
      const chosen = file.files[0];
      const check = chosen && L.checkFile(chosen.name, chosen.size);
      if (!check || check.error || !OperatorAccess.guard()) return;
      const target = L.uploadName(name.value, chosen.name, check.ext);
      send.disabled = true;
      say(check.kind === 'fonts' ? 'Converting the font. This can take a while on the Pi…' : 'Converting the logo…');
      let response, data = {};
      try {
        response = await fetch(`/api/brand/${check.kind}/${encodeURIComponent(target)}${overwrite ? '?overwrite=1' : ''}`,
          { method: 'PUT', body: chosen });
        data = await response.json();
      } catch (_) {
        send.disabled = false;
        say('The upload was interrupted: check the connection and try again.', true);
        return;
      }
      send.disabled = false;
      if (response.status === 409) {
        say('');
        if (await App.confirm(`${data.error} Replace it?`, { ok: 'Replace', title: 'Replace?', danger: true })) await upload(true);
        return;
      }
      if (!response.ok) { say(data.error || 'Could not upload the file.', true); return; }
      file.value = name.value = '';
      send.disabled = true;
      say([`${data.name} is ready.`, ...(data.notes || [])].join(' '));
      await load();
    }

    async function use(patch, done) {
      if (!await App.post('/api/update', patch)) return;
      const hidden = App.state.render?.modo === 'layers' ? ' Layers are active and cover the decks: remove them to see it.'
        : App.state.values.blackout ? ' Blackout is still on.' : '';
      say(done + hidden);
      App.toast(done + hidden, hidden ? 'bad' : 'ok');
    }

    async function zones(item) {
      const result = await App.post('/api/brand/zones',
        { id: item.id, output: Number(output.value) || 0, aspect: L.aspectOf(App.state.performance) });
      if (!result) return;
      say(result.message + (result.had ? '' : ' The picture now shows only inside zones on that output (Ctrl+Z undoes this).'));
      App.toast(result.message, 'ok');
    }

    async function remove(item) {
      const used = L.usesAsset(App.state.show, item.id);
      if (!await App.confirm(`Delete "${item.name}"?` + (used ? ' The open show uses it and will show the default instead.' : ''),
        { danger: true, ok: 'Delete', title: used ? 'Delete an item in use?' : 'Delete?' })) return;
      if (await App.post('/api/brand/delete', { id: item.id })) { say(`${item.name} deleted.`); await load(); }
    }

    function card(item, logo) {
      const action = (label, click, extra) => App.el('button',
        { type: 'button', class: 'btn sm' + (extra || ''), 'aria-label': `${label}: ${item.name}`, onclick: click }, label);
      return App.el('article', { class: `${P}-item`, 'data-id': item.id }, preview(item), App.el('h3', {}, item.name),
        App.el('p', {}, logo ? 'Logo' : `Font · ${item.glyphs} characters`),
        item.notes?.length ? App.el('p', {}, item.notes.join(' ')) : null,
        App.el('div', { class: `${P}-acts` },
          logo ? [
            action('Use as mask', () => use(L.maskPatch(item.id, App.state.values), `${item.name} is the mask on deck B.`)),
            action('Use as 3D object', () => use(L.objectPatch(item.id, App.state.values), `${item.name} is on deck B.`)),
            action('Add as zone outlines', () => zones(item)),
          ] : action('Use for 3D text', () => use(L.textPatch(item.id, App.state.values), `3D text in ${item.name} is on deck B.`)),
          action('Delete', () => remove(item), ' bad edit-only')));
    }

    let latest = 0;
    async function load() {
      const turn = ++latest;
      let response, data = {};
      try {
        response = await fetch('/api/brand');
        data = await response.json();
      } catch (_) { response = null; }
      if (turn !== latest) return;
      retry.hidden = !!response?.ok;
      if (!response?.ok) {
        grid.replaceChildren();
        say(response?.status === 401 ? 'Sign in as operator to see your logos and fonts, then press Retry.'
          : 'Could not load the logos and fonts.', true);
        return;
      }
      if (/Sign in as operator|Could not load the logos/.test(problem.textContent)) say('');
      missing.hidden = data.fontTools;
      grid.replaceChildren(...data.logos.map(i => card(i, true)), ...data.fonts.map(i => card(i, false)));
      if (!data.logos.length && !data.fonts.length) grid.append(App.el('p', {}, 'Nothing uploaded yet.'));
    }

    let signature = null, outputs = '';
    const follow = state => {
      const options = JSON.stringify([state.schema.model?.options, state.schema.font?.options]);
      if (options !== signature) { signature = options; load(); }     // also when another browser uploads
      const names = (state.show.outputs || []).map(o => o.name);
      if (names.join('|') !== outputs) {
        outputs = names.join('|');
        output.replaceChildren(...names.map((n, i) => App.el('option', { value: i }, `${i + 1} · ${n}`)));
        outputField.hidden = names.length < 2;
      }
    };
    App.on('state', follow);
    if (App.state) follow(App.state);
    return root;
  };
})();
