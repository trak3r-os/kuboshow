/* shell.js — header project bar (name, Save, unsaved-changes indicator) and the "lost connection" banner.
   Pure rules live in shell_logic.js. Nothing here touches the DOM on a poll unless the text really changed. */
(() => {
  const A = App, S = ShellLogic, E = A.el;
  const $ = id => document.getElementById(id);

  /* ---------- connection banner ---------- */
  const banner = E('div', { id: 'conn-banner', role: 'alert', hidden: true },
    E('span', { class: 'cb-dot', 'aria-hidden': 'true' }),
    E('span', { class: 'cb-text' }, 'Lost connection to the desk — retrying…'),
    E('button', { class: 'btn sm', type: 'button', onclick: () => A.refresh() }, 'Retry now'));
  document.body.append(banner);
  A.on('connection', ok => {
    banner.hidden = ok;
    $('conn').setAttribute('aria-label', ok ? 'Connected to the desk' : 'No connection to the desk');
    if (ok) A.toast('Reconnected to the desk.', 'ok');
  });

  /* ---------- project bar ---------- */
  const bar = $('proj-bar'), nameBtn = $('proj-name'), saveBtn = $('proj-save');
  const nameEl = nameBtn.querySelector('.pn-name'), statusEl = nameBtn.querySelector('.pn-status');
  const STORE = 'desk.savedshow2';
  let baseline = null, shownStatus = '', shownKept = false, shownName = null, lastCheck = 0, busy = false;

  const digestOf = state => S.digest(S.fingerprint(state.show, state.moved, state.movedOverlay));
  const remember = (name, digest) => { try { localStorage.setItem(STORE, JSON.stringify({ name, digest })); } catch (_) {} };
  const recall = name => {
    try { const v = JSON.parse(localStorage.getItem(STORE) || 'null'); return v && v.name === name ? v.digest : null; } catch (_) { return null; }
  };
  /* After a save or a load the document on screen is the one on disk: that is the new "no unsaved changes" point. */
  const mark = state => {
    if (!state || !state.show) return;
    baseline = digestOf(state);
    if (state.show.name && state.show.name !== 'Untitled') remember(state.show.name, baseline);
    lastCheck = 0; paint(state);
  };

  function paint(state) {
    const show = state.show, current = digestOf(state);
    const status = S.saveStatus({ name: show.name, projects: state.projects, baseline, current });
    const name = show.name && show.name !== 'Untitled' ? show.name : 'Untitled';
    if (name !== shownName) { shownName = name; nameEl.textContent = name; nameBtn.title = name + ' — open another show or save under a new name'; }
    const kept = !!(state.recovery && state.recovery.savedAt && !state.recovery.error);
    if (status === shownStatus && kept === shownKept) return;
    shownStatus = status; shownKept = kept;
    statusEl.textContent = S.STATUS_TEXT[status];
    bar.dataset.state = status;
    saveBtn.title = status === 'saved' ? 'All changes are saved. Click to save again.' : 'Save the project (' + S.STATUS_TEXT[status].toLowerCase()
      + (kept ? '; the desk keeps a copy that survives a power cut' : '') + ')';
  }

  A.on('state', state => {
    if (baseline === null) {                       // first state of this page
      const stored = recall(state.show.name);
      // Not saved from this browser: the desk knows if the session it keeps has edits; otherwise it is what was loaded.
      baseline = stored !== null ? stored : state.recovery && state.recovery.unsaved ? '' : digestOf(state);
    }
    const now = performance.now();
    if (now - lastCheck < 500 && shownStatus) return;   // a show document is stringified at most twice a second
    lastCheck = now;
    paint(state);
  });

  // Every save/load goes through App.project (Library, wizard, header): wrap it once to move the baseline.
  const project = A.project;
  A.project = async (action, name) => {
    const result = await project(action, name);
    if (result && (action === 'save' || action === 'load')) mark(result);
    if (result && action === 'load') A.emit('opened', result);
    return result;
  };

  const validate = text => S.validName(text) === 'Untitled' ? 'Choose a name other than “Untitled”.' : S.nameProblem(text);
  /* Save the show. `rename` (or a show still called Untitled) asks for the name first. */
  async function save(rename) {
    if (busy || !A.state) return;
    busy = true;
    try {
      const current = A.state.show.name;
      let name = current;
      if (rename || !S.validName(current) || current === 'Untitled') {
        name = await A.prompt('Project name', {
          title: rename ? 'Save project as' : 'Name your project', value: current === 'Untitled' ? '' : current,
          placeholder: 'e.g. Gala 2026', ok: 'Save', maxLength: 96, validate,
        });
        if (name === null) return;
        if (name !== current && (A.state.projects || []).includes(name)
            && !await A.confirm('A project called “' + name + '” already exists. Replace it with the show on screen?',
              { title: 'Replace project?', ok: 'Replace', danger: true })) return;
      }
      if (await A.project('save', name)) A.toast('Saved as “' + name + '”.', 'ok');
    } finally { busy = false; }
  }
  saveBtn.addEventListener('click', () => save(false));
  nameBtn.addEventListener('click', () => A.showMenu());
  A.saveProject = save;

  /* Every panel opens at its top: the scroll position of one says nothing about the next. */
  const select = A.select;
  A.select = id => {
    const from = A.current;
    select(id);
    if (A.current !== from) $('main').scrollTop = 0;
  };
  A.markSaved = state => { if (state) mark(state); };
  A.projectStatus = () => shownStatus;
})();
