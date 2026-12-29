(() => {
  // 'history' tells editors that hold edits of their own to send them now and to show what comes back. They add to
  // `sending` what is on its way: an undo that reached the desk before the last edit would take back the one before it.
  let last = Promise.resolve();
  const apply = action => {
    const sending = [last];
    App.emit('history', sending);
    last = Promise.all(sending).then(() => App.post('/api/history', { action }));
    return last;
  };
  App.stepHistory = apply;
  App.addCSS(`
    .hist-bar { gap: .4rem; }
    .hist-bar .btn { gap: .35rem; min-width: var(--touch); }
    @media (max-width: 480px) { .hist-bar .hist-text { display: none; } }
  `);
  App.historyControls = () => {
    const button = (action, icon, text, hint) => App.el('button', {
      type: 'button', class: 'btn', 'aria-label': text, title: hint, onclick: () => apply(action),
    }, App.el('span', { 'aria-hidden': 'true' }, icon), App.el('span', { class: 'hist-text', 'aria-hidden': 'true' }, text));
    const undo = button('undo', '↶', 'Undo', 'Undo the last change (Ctrl+Z)');
    const redo = button('redo', '↷', 'Redo', 'Redo the change you undid (Ctrl+Shift+Z)');
    return {
      root: App.el('div', { class: 'row hist-bar edit-only', role: 'group', 'aria-label': 'History' }, undo, redo),
      render(state) {
        undo.disabled = !state.history.undo;
        redo.disabled = !state.history.redo;
      }
    };
  };
  document.addEventListener('keydown', event => {
    if (App.live.active || event.altKey || event.repeat || !(event.ctrlKey || event.metaKey)
        || event.key.toLowerCase() !== 'z') return;
    if (event.target.closest('input:not([type=range]), textarea, [contenteditable="true"]')) return;
    const action = event.shiftKey ? 'redo' : 'undo';
    if (!App.state?.history[action]) return;
    event.preventDefault();
    apply(action);
  });
})();
