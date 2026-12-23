/* palette.js — quick search / command palette. Ctrl+K (or Cmd+K), "/" outside fields, or the Search button in the header.
   Jumps to any panel, to any Desk control by its name, and runs the common actions.
   Other files can add entries:
     App.palette.register(() => [{ title: 'Do something', group: 'Actions', hint: 'right-hand text',
                                   keywords: 'extra search words', disabled: false, run() {} }])
   The function runs each time the palette opens, so titles can follow the current state. */
(() => {
  const A = App, S = ShellLogic, E = A.el;
  const providers = [];
  let dlg, input, list, items = [], shown = [], sel = 0, built = false;

  const icon = id => {
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '/ui/icons.svg#' + id); svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('viewBox', '0 0 24 24'); svg.append(use);
    return svg;
  };

  /* ---- jump to a control of the Desk by its name ---- */
  function goToControl(key) {
    A.select('mesa');
    try { if (A.desk && A.desk.reveal) A.desk.reveal(key); } catch (x) { console.error('Palette reveal: ' + x.stack); }   // opens a collapsed Desk section
    const find = () => document.querySelector('#p-mesa [data-key="' + key + '"]') || document.getElementById('ctrl-' + key)
      || document.getElementById('label-' + key);
    let el = find();
    if (el && !A.view.all && el.closest('.advanced')) { A.view.toggle(); el = find(); }
    if (!el || !el.offsetParent) { A.toast('That control is not visible right now. Try the advanced view or leave Perform mode.', 'bad'); return; }
    const target = el.closest('.control') || el;
    target.scrollIntoView({ block: 'center', behavior: 'auto' });
    target.classList.remove('pal-flash'); void target.offsetWidth; target.classList.add('pal-flash');
    setTimeout(() => target.classList.remove('pal-flash'), 1800);
    const focusable = target.querySelector('input, select, textarea, button');
    if (focusable) focusable.focus({ preventScroll: true });
  }

  /* ---- built-in entries ---- */
  function builtIn() {
    const out = [], s = A.state, perform = A.live.active, groupOf = id => (A.panels.find(p => p.id === id) || {}).group;
    const label = Object.fromEntries(S.RAIL_GROUPS.map(g => [g.id, g.label]));
    const act = (title, run, extra = {}) => out.push({ group: 'Actions', title, run, ...extra });
    if (s) {
      act(s.playing ? 'Pause the show' : 'Play the show', () => A.transport(s.playing ? 'pause' : 'play'), { keywords: 'transport start stop timeline', hint: 'Space' });
      act('Stop and rewind', () => A.transport('stop'), { keywords: 'transport reset' });
      act(s.values.blackout ? 'Blackout off: go live' : 'Blackout: turn the projection black', () => A.set({ blackout: !s.values.blackout }),
        { keywords: 'black dark panic master', hint: 'B' });
      act(s.values.freeze ? 'Unfreeze the output' : 'Freeze the output', () => A.set({ freeze: !s.values.freeze }),
        { keywords: 'hold still pause picture' });
      act('Save project', () => A.saveProject(false), { keywords: 'store write' });
      act('Save project as…', () => A.saveProject(true), { keywords: 'rename name copy' });
      if (!perform) {
        act('Undo', () => A.post('/api/history', { action: 'undo' }), { disabled: !s.history.undo, hint: 'Ctrl+Z' });
        act('Redo', () => A.post('/api/history', { action: 'redo' }), { disabled: !s.history.redo, hint: 'Ctrl+Shift+Z' });
      }
    }
    act(perform ? 'Leave Perform mode' : 'Enter Perform mode', () => document.getElementById('direct').click(), { keywords: 'lock live event show' });
    act(A.view.all ? 'Back to the basic view' : 'Show all panels (advanced view)', () => A.view.toggle(), { keywords: 'advanced more basic' });
    act('Help', () => A.help && A.help.open(), { hint: '?', keywords: 'manual docs how' });
    act('Keyboard shortcuts', () => A.help && A.help.open('keys'), { keywords: 'keys hotkeys keyboard' });
    for (const p of A.panels) {
      if (!A.live.allowed(p.id)) continue;
      const g = groupOf(p.id);
      out.push({ group: 'Panels', title: p.title, hint: label[g] || '', keywords: 'go open panel ' + p.id, run: () => A.select(p.id) });
    }
    if (s) {
      for (const [key, spec] of Object.entries(A.schema || {})) {
        if (key === 'blackout' || !spec || !spec.label || (perform && !spec.live)) continue;
        out.push({ group: 'Controls', title: spec.label, hint: 'Desk · ' + (spec.group || ''), keywords: key, run: () => goToControl(key), query: true });
      }
      for (const scene of (s.show.scenes || [])) {
        out.push({ group: 'Scenes', title: 'Launch scene: ' + scene.name, hint: 'Scene', keywords: 'play cue look', query: true,
          run: () => A.post('/api/scene', { action: 'launch', name: scene.name }) });
      }
      if (!perform) for (const name of (s.projects || [])) {
        out.push({ group: 'Projects', title: 'Open project: ' + name, hint: 'Replaces the show on screen', keywords: 'load', query: true,
          run: async () => {
            const unsaved = ['dirty', 'unsaved'].includes(A.projectStatus());
            if (await A.confirm(unsaved ? 'The show on screen has unsaved changes. Open “' + name + '” anyway?' : 'Open “' + name + '”?',
              { title: 'Open project', ok: 'Open', danger: unsaved })) A.project('load', name);
          } });
      }
    }
    return out;
  }

  function collect() {
    const all = [];
    for (const provider of providers) {
      try { for (const item of provider() || []) if (item && item.title && typeof item.run === 'function') all.push(item); }
      catch (error) { console.error('Palette provider: ' + error.stack); }
    }
    return all;
  }

  /* ---- UI ---- */
  function build() {
    built = true;
    input = E('input', { type: 'text', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'pal-list', 'aria-autocomplete': 'list',
      'aria-label': 'Search panels, controls and actions', placeholder: 'Search panels, controls, actions…', autocomplete: 'off', spellcheck: false,
      oninput: () => refresh(true) });
    list = E('div', { id: 'pal-list', class: 'pal-list', role: 'listbox', 'aria-label': 'Results' });
    dlg = E('dialog', { class: 'dlg palette', 'aria-label': 'Search' },
      E('div', { class: 'pal-head' }, icon('search'), input,
        E('button', { class: 'btn sm pal-close', type: 'button', 'aria-label': 'Close search', onclick: () => close() }, 'Esc')),
      list,
      E('div', { class: 'pal-foot', 'aria-hidden': 'true' }, E('span', {}, '↑↓ choose'), E('span', {}, 'Enter run'), E('span', {}, 'Esc close')));
    dlg.addEventListener('keydown', onKey);
    dlg.addEventListener('click', e => { if (e.target === dlg) close(); });     // a tap on the backdrop
    document.body.append(dlg);
  }

  function refresh(typing) {
    const q = input.value.trim();
    if (q) shown = S.search(items.filter(i => !i.disabled), q, 40);
    else shown = items.filter(i => !i.query && !i.disabled);
    if (typing || sel >= shown.length) sel = 0;
    const rows = []; let lastGroup = null;
    shown.forEach((item, i) => {
      if (!q && item.group !== lastGroup) { lastGroup = item.group; rows.push(E('div', { class: 'pal-sec', role: 'presentation' }, item.group)); }
      rows.push(E('div', { class: 'pal-row', role: 'option', id: 'pal-o' + i, 'aria-selected': String(i === sel),
        onclick: () => run(item), onmousemove: () => { if (sel !== i) { sel = i; mark(); } } },
        E('span', { class: 'pal-title' }, item.title),
        E('span', { class: 'pal-hint' }, q ? [item.group === 'Panels' ? 'Panel' : item.group, item.hint ? ' · ' + item.hint : ''] : (item.hint || ''))));
    });
    if (!shown.length) rows.push(E('div', { class: 'pal-none', role: 'presentation' }, q ? 'Nothing matches “' + q + '”.' : 'Nothing to show.'));
    list.replaceChildren(...rows);
    mark();
  }
  function mark() {
    const rows = list.querySelectorAll('[role=option]');
    rows.forEach((row, i) => row.setAttribute('aria-selected', String(i === sel)));
    const row = rows[sel];
    if (row) { input.setAttribute('aria-activedescendant', row.id); row.scrollIntoView({ block: 'nearest' }); } else input.removeAttribute('aria-activedescendant');
  }
  function onKey(e) {
    const n = shown.length;
    if (e.key === 'ArrowDown') { sel = n ? (sel + 1) % n : 0; mark(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { sel = n ? (sel + n - 1) % n : 0; mark(); e.preventDefault(); }
    else if (e.key === 'Home' && e.target === input && !input.value) { sel = 0; mark(); e.preventDefault(); }
    else if (e.key === 'End' && e.target === input && !input.value) { sel = Math.max(0, n - 1); mark(); e.preventDefault(); }
    else if (e.key === 'Enter' && e.target === input) { e.preventDefault(); if (shown[sel]) run(shown[sel]); }
  }
  function run(item) {
    close();
    setTimeout(() => { try { const r = item.run(); if (r && r.catch) r.catch(x => console.error('Palette action: ' + x)); } catch (x) { console.error('Palette action: ' + x.stack); } }, 0);
  }
  function open(query) {
    if (!A.state) return;
    if (!built) build();
    if (dlg.open) { input.focus(); return; }
    items = collect(); sel = 0; input.value = query || '';
    refresh(true);
    dlg.showModal(); input.focus(); input.select();
  }
  function close() { if (dlg && dlg.open) dlg.close(); }

  A.palette = {
    register(provider) { if (typeof provider === 'function') providers.push(provider); },
    open, close, get isOpen() { return !!(dlg && dlg.open); },
  };
  A.palette.register(builtIn);

  document.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.repeat) return;
    const typing = e.target.closest && e.target.closest('input:not([type=range],[type=checkbox],[type=radio],[type=button]), textarea, select, [contenteditable="true"]');
    const modal = document.querySelector('dialog[open]');
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (A.palette.isOpen) close(); else if (!modal) open();
    } else if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !typing && !modal) {
      e.preventDefault(); open();
    }
  });
  document.getElementById('search-btn').addEventListener('click', () => open());
})();
