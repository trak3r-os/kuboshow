/* appearance.js — the "Appearance" drawer: style, density, font and text size of the desk. Every change applies at
   once behind the drawer and is kept in this browser. The options live in appearance_logic.js, their tokens in themes.css.
   App.appearance.set({style: 'neon'}) changes it from code; 'appearance' is emitted after every change. */
(() => {
  const A = App, L = AppearanceLogic, E = A.el, root = document.documentElement;
  const storage = (() => { try { return window.localStorage; } catch (_) { return null; } })();
  const GROUPS = [['style', 'Style', L.STYLES], ['density', 'Density', L.DENSITIES], ['font', 'Font', L.FONTS], ['size', 'Text size', L.SIZES]];
  let value = L.read(storage), dlg = null;

  function show(next) {
    value = L.apply(root, next);
    const meta = document.querySelector('meta[name=theme-color]');       // the browser's own bar on a phone
    if (meta) meta.content = getComputedStyle(root).getPropertyValue('--bg2').trim();
    if (dlg) check();
    A.emit('appearance', value);
  }
  function set(patch) { show({ ...value, ...patch }); L.write(storage, value); }
  window.addEventListener('storage', e => { if (e.key === L.KEY) show(L.read(storage)); });   // changed in another tab

  A.addCSS(`
    dialog.ap-dlg{margin:0 0 0 auto;width:min(420px,100vw);max-width:none;height:100dvh;max-height:none;border-width:0 0 0 1px;border-radius:0;
      padding:0;flex-direction:column;box-shadow:-10px 0 40px var(--shade)}
    dialog.ap-dlg[open]{display:flex}
    dialog.ap-dlg::backdrop{background:transparent}
    .ap-head{display:flex;align-items:center;gap:10px;padding:10px 14px;border-bottom:1px solid var(--line);background:var(--bg2)}
    .ap-head h2{flex:1;margin:0}
    .ap-body{flex:1;overflow-y:auto;padding:12px 14px 20px;display:grid;gap:16px;align-content:start}
    .ap-body>p{margin:0;color:var(--dim);font-size:var(--t13)}
    .ap-group{margin:0;padding:0;border:0;min-width:0}
    .ap-group legend{padding:0;margin:0 0 8px;color:var(--amber);font-size:var(--t12);font-weight:700;letter-spacing:1px;text-transform:uppercase}
    .ap-opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:8px}
    .ap-group[data-group=style] .ap-opts{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}
    .ap-opt{position:relative;display:grid;align-content:start;gap:2px;min-height:var(--touch);padding:8px 10px;cursor:pointer;
      border:1px solid var(--line);border-radius:var(--r-sm);background:var(--panel2)}
    .ap-opt:hover{background:var(--hover)}
    .ap-opt input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
    .ap-opt b{font-size:var(--t14);font-family:var(--ui-font)}
    .ap-opt small{color:var(--dim);font-size:var(--t11);line-height:1.3}
    .ap-opt:has(input:checked){border-color:var(--accent);background:var(--on-bg);box-shadow:0 0 0 1px var(--accent)}
    .ap-opt:has(input:checked) b{color:var(--accent)}
    .ap-opt:has(input:focus-visible){outline:2px solid var(--accent);outline-offset:2px}
    .ap-pic{display:grid;grid-template-rows:14px 1fr;height:84px;margin:0 0 4px;overflow:hidden;border:1px solid var(--line);border-radius:var(--r-xs);
      background:var(--bg);color:var(--text);font:600 12px/1 var(--ui-font)}
    .ap-pic>i{display:flex;align-items:center;padding-left:6px;background:var(--bg2);border-bottom:1px solid var(--line)}
    .ap-pic>i::before{content:'';width:6px;height:6px;border-radius:50%;background:var(--accent)}
    .ap-pic>span{display:grid;grid-template-columns:1fr auto auto;align-items:center;gap:4px;margin:5px;padding:4px 6px;
      background:var(--panel);border:1px solid var(--line);border-radius:var(--r-xs)}
    .ap-pic u{padding:4px 6px;font-size:10px;text-decoration:none;border-radius:var(--r-xs);background:var(--panel2);border:1px solid var(--line)}
    .ap-pic u.pri{background:var(--amber);border-color:var(--amber-d);color:var(--amber-ink)}
    .ap-pic s{grid-column:1/-1;height:5px;border-radius:var(--r-xs);background:linear-gradient(90deg,var(--accent) 62%,var(--line) 0)}
    .ap-foot{display:flex;gap:8px;justify-content:space-between;padding:10px 14px;border-top:1px solid var(--line);background:var(--bg2)}
    #style-btn{min-width:var(--touch);padding-inline:0}
    #style-btn svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
    #rail .rail-style{display:none}
    @media(max-width:760px){
      #style-btn{display:none}
      #rail .rail-style{display:flex;align-self:center}
      dialog.ap-dlg{margin:auto 0 0;width:100vw;height:min(66dvh,560px);border-width:1px 0 0;border-radius:var(--r) var(--r) 0 0}
    }
  `);

  const picture = id => E('span', { class: 'ap-pic', 'data-style': id, 'aria-hidden': 'true' },
    E('i'), E('span', {}, 'Aa 12:30', E('u', { class: 'pri' }, 'Go'), E('u', {}, 'Cue'), E('s')));
  const check = () => { for (const input of dlg.querySelectorAll('input')) input.checked = value[input.name.slice(3)] === input.value; };

  function build() {
    dlg = E('dialog', { class: 'dlg ap-dlg', 'aria-labelledby': 'ap-title' },
      E('div', { class: 'ap-head' }, E('h2', { id: 'ap-title' }, 'Appearance'),
        E('button', { class: 'btn sm', type: 'button', 'aria-label': 'Close appearance', onclick: () => dlg.close() }, '✕')),
      E('div', { class: 'ap-body' },
        E('p', {}, 'Changes apply at once and are kept in this browser, so a phone and a computer can look different.'),
        GROUPS.map(([key, title, options]) => E('fieldset', { class: 'ap-group', 'data-group': key }, E('legend', {}, title),
          E('div', { class: 'ap-opts' }, options.map(o => E('label', { class: 'ap-opt' },
            E('input', { type: 'radio', name: 'ap-' + key, value: o.id, onchange: () => set({ [key]: o.id }) }),
            key === 'style' && picture(o.id),
            E('b', key === 'font' ? { 'data-font': o.id } : {}, o.label), E('small', {}, o.note))))))),
      E('div', { class: 'ap-foot' },
        E('button', { class: 'btn', type: 'button', onclick: () => set(L.DEFAULTS) }, 'Original look'),
        E('button', { class: 'btn pri', type: 'button', onclick: () => dlg.close() }, 'Done')));
    dlg.addEventListener('click', e => {                                  // a tap on the desk behind the drawer
      const r = dlg.getBoundingClientRect();
      if (e.target === dlg && (e.clientX < r.left || e.clientY < r.top)) dlg.close();
    });
    document.body.append(dlg);
  }
  function open() {
    if (!dlg) build();
    check();
    if (!dlg.open) dlg.showModal();
    dlg.querySelector('input:checked').focus();
  }
  A.appearance = { get value() { return value; }, set, open };
  show(value);

  const top = E('button', { id: 'style-btn', class: 'btn', type: 'button', 'aria-label': 'Appearance', 'aria-haspopup': 'dialog',
    title: 'Appearance: style, density and fonts', onclick: open }, A.icon('style'));
  (document.getElementById('help-btn') || document.getElementById('access-actions')).before(top);
  A.on('ready', () => {
    A.view.btn.after(E('button', { class: 'rail-style', type: 'button', 'aria-label': 'Appearance', 'aria-haspopup': 'dialog', onclick: open },
      E('span', { class: 'ic' }, A.icon('style')), 'Style'));
    A.palette.register(() => [
      { title: 'Appearance…', group: 'Actions', hint: 'Style, density, fonts', keywords: 'theme css look colours compact dark light letter', run: open },
      ...GROUPS.flatMap(([key, title, options]) => options.map(o => ({ title: title + ': ' + o.label, group: 'Appearance', query: true,
        hint: value[key] === o.id ? 'In use' : o.note, keywords: 'appearance theme ' + o.note, run: () => set({ [key]: o.id }) }))),
    ]);
  });
})();
