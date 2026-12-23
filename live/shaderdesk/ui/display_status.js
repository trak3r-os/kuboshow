/* display_status.js — tells the operator when the desk runs without a projector.
   The rig starts the desk in "preparation mode" (no screen) when no projector is detected and passes the reason
   (state.display === 'none' with state.displayReason). The page shows a slim notice at the top of the main area
   and, once the rig reports a projector that can be used, a "Switch to the projector" button (it asks the rig,
   port 8079, to restart the desk on the projector). Without a rig (desk started by hand) only the notice shows. */
'use strict';
(() => {
  const RIG_PORT = 8079, POLL_MS = 4000, DISMISS_KEY = 'desk.noScreen.dismissed';
  const NO_SCREEN = 'No projector detected.';

  /* What the notice says, from the desk state and the rig status (null when the rig is absent). Pure. */
  function model(state, rig, dismissed) {
    if (!state || state.display !== 'none' || !state.displayReason || dismissed) return { visible: false };
    const canSwitch = !!(rig && rig.needsRestart);
    const unsaved = canSwitch && rig.switchBlocked === 'unsaved';
    let hint = '';
    if (unsaved) hint = 'A projector was detected. Save your show first, then switch: anything not saved is lost.';
    else if (canSwitch && rig.switchBlocked) hint = 'A projector was detected.';
    else if (canSwitch) hint = 'A projector was detected: the desk is moving to it by itself.';
    return {
      visible: true,
      detail: state.displayReason === NO_SCREEN ? '' : state.displayReason,
      hint, canSwitch, unsaved,
    };
  }
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

  if (typeof module !== 'undefined') module.exports = { model, same };
  if (typeof App === 'undefined') return;

  const rigBase = () => location.protocol + '//' + location.hostname + ':' + RIG_PORT;
  const stored = () => { try { return sessionStorage.getItem(DISMISS_KEY) === '1'; } catch (_) { return false; } };
  let dismissed = stored(), rig = null, shown = null, timer = null, busy = false, confirming = false, box = null, last = {};

  App.addCSS(`
    .ds-banner{position:sticky;top:-18px;z-index:6;display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;
      margin:-4px 0 14px;padding:9px 12px;border:1px solid var(--amber-d);border-left:4px solid var(--amber);
      border-radius:var(--r-sm);background:var(--panel2);color:var(--text);font-size:var(--t13)}
    .ds-text{flex:1 1 260px;min-width:0}
    .ds-text b{color:var(--amber)}
    .ds-detail,.ds-hint{display:block;color:var(--dim);font-size:var(--t12);margin-top:2px}
    .ds-hint{color:var(--amber)}
    .ds-banner button{min-height:var(--touch-m)}
    @media(max-width:760px){.ds-banner{top:-12px;margin-top:-2px}}
  `);

  function build() {
    const text = App.el('div', { class: 'ds-text' },
      App.el('b', {}, 'No projector detected'),
      ' — the desk is in preparation mode: you can build the show, nothing is being projected.',
      App.el('span', { class: 'ds-detail', hidden: true }), App.el('span', { class: 'ds-hint', hidden: true }));
    const go = App.el('button', { class: 'btn pri', type: 'button', hidden: true, onclick: switchNow }, 'Switch to the projector');
    const close = App.el('button', { class: 'btn', type: 'button', 'aria-label': 'Dismiss this notice', title: 'Hide this notice for this session', onclick: dismiss }, '✕');
    box = App.el('div', { class: 'ds-banner', role: 'status', id: 'ds-banner' }, text, go, close);
    box._detail = text.querySelector('.ds-detail'); box._hint = text.querySelector('.ds-hint'); box._go = go;
    const main = document.getElementById('main');
    if (main) main.prepend(box);
  }

  function paint(m) {
    if (!m.visible) { if (box) box.hidden = true; return; }
    if (!box) build();
    box.hidden = false;
    const set = (el, text) => { el.hidden = !text; if (el.textContent !== text) el.textContent = text; };
    set(box._detail, m.detail); set(box._hint, m.hint);
    box._go.hidden = !m.canSwitch;
    const label = busy ? 'Switching…' : (confirming ? 'Switch anyway (unsaved changes are lost)' : 'Switch to the projector');
    if (box._go.textContent !== label) box._go.textContent = label;
    box._go.disabled = busy;
  }

  function refresh() {
    const m = model(App.state, rig, dismissed);
    const key = { m, busy, confirming };
    if (same(key, last)) return;     // runs on every poll: touch the DOM only when something changed
    last = key; paint(m);
    if (m.visible && !timer) { timer = setInterval(pollRig, POLL_MS); pollRig(); }
    if (!m.visible && timer) { clearInterval(timer); timer = null; }
  }

  async function pollRig() {
    try {
      const r = await fetch(rigBase() + '/status', { cache: 'no-store', signal: AbortSignal.timeout(2500) });
      rig = r.ok ? await r.json() : null;
    } catch (_) { rig = null; }        // no rig (desk started by hand) or it is restarting: the notice still works
    refresh();
  }

  function dismiss() {
    dismissed = true;
    try { sessionStorage.setItem(DISMISS_KEY, '1'); } catch (_) { /* private mode: dismissed until reload */ }
    refresh();
  }

  async function switchNow() {
    if (busy) return;
    if (rig && rig.switchBlocked === 'unsaved' && !confirming) { confirming = true; refresh(); return; }
    busy = true; confirming = false; refresh();
    try {
      // Same host, other port: a simple POST with the operator cookie; the rig accepts the desk's origin for it.
      await fetch(rigBase() + '/shader', { method: 'POST', mode: 'no-cors', credentials: 'include' });
    } catch (_) { App.toast('The rig did not answer. Open the rig page on port ' + RIG_PORT + ' to switch.', 'bad'); }
    setTimeout(() => { busy = false; refresh(); }, 20000);   // the desk restarts: this page reconnects by itself
  }

  App.on('state', refresh);
})();
