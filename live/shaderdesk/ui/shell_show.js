/* shell_show.js — the one place to open a show: tap its name. The list of saved shows (the one on screen marked),
   "Save as" and, after opening one, its scenes on Play in cue order. */
(() => {
  const A = App, E = A.el;

  A.addCSS(`
.dlg.show-menu{width:min(420px,calc(100vw - 24px));max-height:calc(100dvh - 32px)}
.show-menu h3{margin:14px 0 6px;font-size:var(--t12);letter-spacing:2px;text-transform:uppercase;color:var(--dim)}
.show-menu ul{list-style:none;margin:0;padding:0;display:grid;gap:6px;max-height:min(46dvh,420px);overflow:auto}
.show-menu li .btn{width:100%;min-height:48px;justify-content:space-between;gap:10px;text-align:left}
.show-menu li .btn span{min-width:0;overflow-wrap:anywhere}
.show-menu li .btn small{flex:none;color:var(--dim)}
.show-menu li .btn[aria-current=true]{border-color:var(--accent);box-shadow:inset 3px 0 0 var(--accent)}
.show-menu .sm-now{margin:0;color:var(--dim);overflow-wrap:anywhere}
`);

  const unsaved = () => ['dirty', 'unsaved'].includes(A.projectStatus());

  async function open(name) {
    const from = A.state.show.name;
    if (unsaved() && !await A.confirm(`“${from}” has changes that are not saved. Opening “${name}” drops them.`,
      { title: 'Open without saving?', ok: 'Open anyway', danger: true })) return;
    if (!await A.project('load', name)) return;
    A.select('play');
    A.toast(`Opened “${name}”.`, 'ok', { ms: 8000, action: { label: 'Undo', run: () => A.post('/api/history', { action: 'undo' }) } });
  }

  let dialog = null;
  A.showMenu = () => {
    if (dialog || !A.state) return;
    const { show, projects } = A.state;
    const close = () => dialog.close();
    const rows = [...projects].sort((a, b) => a.localeCompare(b)).map(name => E('li', {},
      E('button', { type: 'button', class: 'btn', 'aria-current': name === show.name ? 'true' : null,
        onclick: () => { close(); open(name); } }, E('span', {}, name), name === show.name && E('small', {}, 'On screen'))));
    dialog = E('dialog', { class: 'dlg show-menu', 'aria-labelledby': 'sm-title' },
      E('h2', { id: 'sm-title' }, 'Show'),
      E('p', { class: 'sm-now' }, show.name + (unsaved() ? ' · not saved' : '')),
      E('h3', {}, 'Open another show'),
      rows.length ? E('ul', {}, rows) : E('p', { class: 'sm-now' }, 'No saved shows yet.'),
      E('div', { class: 'dlg-actions' },
        E('button', { type: 'button', class: 'btn', onclick: close }, 'Close'),
        E('button', { type: 'button', class: 'btn pri', onclick: () => { close(); A.saveProject(true); } }, 'Save as…')));
    dialog.addEventListener('close', () => { dialog.remove(); dialog = null; });
    document.body.append(dialog);
    dialog.showModal();
  };
})();
