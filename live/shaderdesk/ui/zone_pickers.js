// Dialogs shared by the zone editors: searchable shader and clip galleries (confirmations use App.confirm).
(() => {
  'use strict';

  App.addCSS(`
    dialog.pz-dlg{max-width:min(94vw,560px);width:100%;color:var(--text);background:var(--panel);border:1px solid var(--line);
      border-radius:var(--r);padding:16px}
    dialog.pz-dlg::backdrop{background:rgba(0,0,0,.6)}
    .pz-dlg h3{margin:0 0 8px;font-size:var(--t15)}
    .pz-dlg p{margin:0 0 12px;color:var(--dim);font-size:var(--t13)}
    .pz-dlg-actions{display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap;margin-top:12px}
    .pz-dlg input[type=search]{width:100%;padding:8px 10px;margin-bottom:10px;color:var(--text);background:var(--panel2);
      border:1px solid var(--line);border-radius:var(--r-sm);font:inherit}
    .pz-dlg .clip-gallery input[type=search]{width:auto;margin:0}
    .pz-dlg .btn:disabled{opacity:.4}
    .pz-gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px;max-height:min(56vh,420px);overflow:auto;
      padding:2px;-webkit-overflow-scrolling:touch}
    .pz-gal button{display:grid;gap:4px;text-align:left;padding:4px;border:1px solid var(--line);border-radius:var(--r-sm);
      background:var(--panel2);color:var(--text);cursor:pointer;font:inherit;font-size:var(--t11)}
    .pz-gal button.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
    .pz-gal img,.pz-gal .pz-nothumb{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:var(--r-xs);background:#05080d}
    .pz-gal .pz-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .pz-gal .pz-heavy{color:var(--amber)}
    .pz-gal .pz-item{display:grid;gap:4px;align-content:start;min-width:0}
    .pz-gal .pz-item>.btn{min-height:var(--touch,44px)}
    .pz-gal.pz-pictures img{object-fit:contain}
    .pz-dlg-actions>.mu{margin-right:auto}
  `);

  let shaderList = null;
  App.on('shaders', () => { shaderList = null; });
  function shaders() {
    if (!shaderList) {
      shaderList = fetch('/api/shaders').then(res => res.json()).then(data =>
        [...(data.shaders || []), ...(data.unmeasured || []).filter(item => item.follows_contours)].filter(item => /^[\w-]{1,64}$/.test(item.id))).catch(() => { shaderList = null; return []; });
    }
    return shaderList;
  }

  function dialog(...children) {
    const el = App.el('dialog', {class: 'dlg pz-dlg'}, ...children);
    document.body.append(el);
    el.addEventListener('close', () => el.remove());
    el.addEventListener('click', event => { if (event.target === el) el.close(); });
    return el;
  }

  // Opens the gallery; onPick(id) runs when a shader is chosen.
  // `only(item)` limits what it offers.
  function shaderGallery({current, onPick, title = 'Choose a shader', only = () => true}) {
    const PAGE = 36;
    let items = [], shown = PAGE, query = '';
    const search = App.el('input', {type: 'search', placeholder: 'Search shaders', 'aria-label': 'Search shaders',
      oninput: () => { query = search.value.trim().toLowerCase(); shown = PAGE; paint(); }});
    const grid = App.el('div', {class: 'pz-gal', role: 'listbox', 'aria-label': 'Shaders'});
    const more = App.el('button', {type: 'button', class: 'btn sm', onclick: () => { shown += PAGE; paint(); }}, 'Show more');
    const box = dialog(App.el('h3', {}, title), search, grid,
      App.el('div', {class: 'pz-dlg-actions'}, more, App.el('button', {type: 'button', class: 'btn sm', onclick: () => box.close()}, 'Close')));
    box.setAttribute('aria-label', title);
    function paint() {
      const found = items.filter(item => !query || (item.title + ' ' + item.id + ' ' + (item.author || '')).toLowerCase().includes(query));
      grid.replaceChildren(...found.slice(0, shown).map(item => {
        const heavy = item.cost && item.cost !== 'low';
        const card = App.el('button', {type: 'button', role: 'option', class: item.id === current ? 'on' : '',
          'aria-selected': String(item.id === current), title: item.title || item.id,
          onclick: () => { onPick(item.id); box.close(); }},
        item.thumbnail ? App.el('img', {src: item.thumbnail, alt: '', loading: 'lazy'}) : App.el('span', {class: 'pz-nothumb'}),
        App.el('span', {class: 'pz-name'}, item.title || item.id),
        heavy ? App.el('span', {class: 'pz-heavy'}, 'Heavy: slows the Pi') : '');
        return card;
      }));
      if (!found.length) grid.replaceChildren(App.el('p', {}, 'No shaders match.'));
      more.hidden = found.length <= shown;
    }
    box.showModal();
    shaders().then(list => { items = list.filter(only); paint(); });
    search.focus();
    return box;
  }

  // The clip gallery in a dialog; onPick(name, item) runs when the choice is confirmed.
  function clipGallery({current, onPick, title = 'Choose a clip'}) {
    let data = null;
    const gallery = App.clipGallery({onSelect: () => { use.disabled = false; }});
    const use = App.el('button', {type: 'button', class: 'btn sm pri', disabled: true, onclick: () => {
      const name = gallery.value;
      box.close();
      onPick(name, ClipGallery.items(data).find(item => item.name === name));
    }}, 'Use clip');
    // A clip uploaded from here is the choice.
    const upload = App.uploadButton('video', item => {
      if (!box.open) return;
      box.close();
      onPick(item.media);
    });
    const box = dialog(App.el('h3', {}, title), gallery.root, App.el('div', {class: 'pz-dlg-actions'},
      upload, App.el('button', {type: 'button', class: 'btn sm', onclick: () => box.close()}, 'Close'), use));
    box.setAttribute('aria-label', title);
    box.showModal();
    gallery.load().then(loaded => {
      data = loaded;
      gallery.select(current);
      use.disabled = !gallery.value;
    }).catch(() => App.toast('Could not load the clips', 'bad'));
    return box;
  }

  // Library pictures as a grid; onPick(name) on a tap or after an upload. Uploaded ones can be deleted here.
  function imageGallery({current, onPick, title = 'Choose a picture'}) {
    let names = [], query = '';
    const search = App.el('input', {type: 'search', placeholder: 'Search pictures', 'aria-label': 'Search pictures',
      oninput: () => { query = search.value.trim().toLowerCase(); paint(); }});
    const grid = App.el('div', {class: 'pz-gal pz-pictures'});
    const pick = name => { box.close(); onPick(name); };
    const upload = App.uploadButton('image', item => { if (box.open) pick(item.media); });
    const box = dialog(App.el('h3', {}, title), search, grid, App.el('div', {class: 'pz-dlg-actions'},
      upload, App.el('button', {type: 'button', class: 'btn sm', onclick: () => box.close()}, 'Close')));
    box.setAttribute('aria-label', title);
    async function remove(name) {
      const sure = await App.confirm(`"${ZoneLogic.mediaLabel(name)}" will be deleted from the desk. ` +
        'Zones that show it go dark.', {title: 'Delete picture?', ok: 'Delete picture', danger: true});
      if (sure && await App.post('/api/images/delete', {id: name})) {
        App.emit('media');
        load();
      }
    }
    function tile(name) {
      const label = ZoneLogic.mediaLabel(name);
      const card = App.el('button', {type: 'button', class: name === current ? 'on' : '', title: label,
        'aria-pressed': String(name === current), onclick: () => pick(name)},
      App.el('img', {src: `/media/thumbs/${encodeURIComponent(name)}.jpg`, alt: '', loading: 'lazy'}),
      App.el('span', {class: 'pz-name'}, label));
      return App.el('div', {class: 'pz-item'}, card, name.startsWith('upload_') ? App.el('button', {type: 'button',
        class: 'btn sm bad', 'aria-label': 'Delete ' + label, onclick: () => remove(name)}, 'Delete') : '');
    }
    function paint() {
      const found = names.filter(name => !query || ZoneLogic.mediaLabel(name).toLowerCase().includes(query));
      grid.replaceChildren(...found.map(tile));
      if (!found.length) grid.replaceChildren(App.el('p', {}, 'No pictures match.'));
    }
    function load() {
      fetch('/api/zone-media').then(response => response.json()).then(data => {
        // The operator's own pictures first.
        names = [...data.images].sort((a, b) => Number(b.startsWith('upload_')) - Number(a.startsWith('upload_')));
        paint();
      }).catch(() => App.toast('Could not load the pictures', 'bad'));
    }
    box.showModal();
    load();
    return box;
  }

  window.ZonePickers = {shaderGallery, shaders, clipGallery, imageGallery};
})();
