/* recovery.js — what the operator has to know about the autosave (state.recovery): the desk put the last session
   back, kept one aside, or cannot write. One slim notice at the top of the main area; quiet when all is well. */
'use strict';
(() => {
  /* When the session was stored: the time, with the date if it was not today. */
  const when = (seconds, now = new Date()) => {
    if (!Number.isFinite(seconds)) return '';
    const date = new Date(seconds * 1000);
    const time = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    return date.toDateString() === now.toDateString() ? time : date.toLocaleDateString() + ' ' + time;
  };

  /* The notice for a state, or null. The most urgent one wins. */
  function model(state, now) {
    const r = state && state.recovery;
    if (!r) return null;
    if (r.error) return {
      kind: 'error', title: 'Autosave is not working', text: r.error + '. Save your project and check the storage of the desk.',
    };
    const about = s => '“' + s.name + '”' + (s.scene ? ', scene “' + s.scene + '”' : '') + (when(s.savedAt, now) ? ', from ' + when(s.savedAt, now) : '');
    if (r.offer) return {
      kind: 'offer', title: 'There is a session that is not on screen',
      text: about(r.offer) + '. ' + (r.offer.reason === 'crash'
        ? 'It was not restored because the desk stopped several times right after opening it.'
        : 'The desk started with another project.'),
      yes: 'Open it', no: 'Delete it',
    };
    if (r.restored) {
      const saved = (state.projects || []).includes(r.restored.name);
      return {
        kind: 'restored', title: 'Your last session is back',
        text: about(r.restored) + '.' + (r.restored.unsaved ? ' It has changes that are not saved in a project.' : ''),
        yes: 'Keep it', no: !r.restored.unsaved ? '' : saved ? 'Open the saved version' : 'Start an empty show', saved,
      };
    }
    return null;
  }

  if (typeof module !== 'undefined') module.exports = { model, when };
  if (typeof App === 'undefined') return;

  App.addCSS(`
    .rc-notice{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin:-4px 0 14px;padding:9px 12px;
      border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:var(--r-sm);background:var(--panel2);font-size:var(--t13)}
    .rc-notice[data-kind=error]{border-left-color:var(--bad)}
    .rc-notice[data-kind=offer]{border-left-color:var(--amber)}
    .rc-text{flex:1 1 260px;min-width:0;overflow-wrap:anywhere}
    .rc-text span{display:block;color:var(--dim);font-size:var(--t12);margin-top:2px}
    .rc-notice button{min-height:var(--touch-m)}
  `);

  const title = App.el('b'), text = App.el('span');
  const yes = App.el('button', { class: 'btn pri', type: 'button', onclick: () => answer(true) });
  const no = App.el('button', { class: 'btn edit-only', type: 'button', onclick: () => answer(false) });
  const box = App.el('div', { class: 'rc-notice', id: 'rc-notice', role: 'status', hidden: true }, App.el('div', { class: 'rc-text' }, title, text), yes, no);
  let shown = 'null', current = null, busy = false;

  const post = action => App.post('/api/recovery', { action });
  async function answer(accept) {
    if (busy || !current) return;
    busy = true;
    try {
      const { kind, saved } = current;
      if (kind === 'offer') {
        if (!accept && !await App.confirm('Delete the stored session for good?', { title: 'Delete session?', ok: 'Delete', danger: true })) return;
        if (accept && !await App.confirm('It replaces the show on screen.', { title: 'Open the stored session?', ok: 'Open' })) return;
        await post(accept ? 'restore-offer' : 'drop-offer');
      } else if (accept) await post('keep');
      else if (await App.confirm('The changes that are not saved go away. You can still get them back with Undo.',
        { title: saved ? 'Open the saved version?' : 'Start an empty show?', ok: 'Discard changes', danger: true })) {
        App.markSaved(await post('discard'));
      }
    } finally { busy = false; }
  }

  App.on('state', state => {
    const next = model(state), key = JSON.stringify(next);
    if (key === shown) return;
    shown = key; current = next;
    box.hidden = !next;
    if (!next) return;
    if (!box.isConnected) document.getElementById('main').prepend(box);
    box.dataset.kind = next.kind;
    title.textContent = next.title; text.textContent = next.text;
    yes.hidden = !next.yes; yes.textContent = next.yes || '';
    no.hidden = !next.no; no.textContent = next.no || '';
  });
})();
