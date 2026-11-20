(() => {
  const apply = action => App.post('/api/history', { action });
  App.historyControls = () => {
    const undo = App.el('button', { type: 'button', class: 'btn', 'aria-label': 'Deshacer',
      title: 'Deshacer (Ctrl+Z)', onclick: () => apply('undo') }, '↶');
    const redo = App.el('button', { type: 'button', class: 'btn', 'aria-label': 'Rehacer',
      title: 'Rehacer (Ctrl+Mayús+Z)', onclick: () => apply('redo') }, '↷');
    return {
      root: App.el('div', { class: 'row edit-only', role: 'group', 'aria-label': 'Historial' }, undo, redo),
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
