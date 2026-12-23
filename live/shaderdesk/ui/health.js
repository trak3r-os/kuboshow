/* health.js — the health light next to the connection dot: shape, colour and word for the worst reading, a
   popover with every reading, and a toast when something turns bad. Rules in health_logic.js. */
(() => {
  const A = App, E = A.el, H = HealthLogic;
  /* circle + tick, triangle + "!", octagon + cross: told apart without colour. */
  const SHAPES = {
    ok: ['M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z', 'M7.5 12.5l3 3l6-6.5'],
    warn: ['M12 3L22 20.500H2z', 'M12 10v4.500M12 17.500v.01'],
    bad: ['M8 2.500h8L21.500 8v8L16 21.500H8L2.500 16V8z', 'M8.500 8.500l7 7M15.500 8.500l-7 7'],
  };
  const shape = level => {
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'hl-shape hl-' + level);
    for (const d of SHAPES[level]) {
      const path = document.createElementNS(ns, 'path');
      path.setAttribute('d', d);
      svg.append(path);
    }
    return svg;
  };

  const named = (svg, label) => {
    svg.removeAttribute('aria-hidden');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', label);
    return svg;
  };

  A.addCSS(`
    #health-btn{min-width:36px;padding-inline:8px;flex:none}
    .hl-icon{display:flex}
    .hl-shape{width:20px;height:20px;flex:none;fill:currentColor;stroke:none}
    .hl-shape path+path{fill:none;stroke:var(--bg);stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
    .hl-ok{color:var(--ok)}.hl-warn{color:var(--warn)}.hl-bad{color:var(--bad)}
    #health-btn[data-level="warn"]{border-color:var(--amber-d)}
    #health-btn[data-level="bad"]{border-color:var(--bad);background:var(--bad-bg)}
    #health-btn.stale{opacity:.45}
    #health-pop{position:fixed;top:calc(var(--top-h) + 6px);right:8px;width:min(360px,calc(100vw - 16px));
      max-height:calc(100dvh - var(--top-h) - 16px);overflow:auto;z-index:66;padding:8px 12px 10px;
      border:1px solid var(--line);border-radius:var(--r);background:var(--panel);box-shadow:0 18px 50px var(--shade)}
    .hl-head{display:flex;align-items:center;gap:8px}
    .hl-head h2{margin:0;flex:1;font-size:var(--t15);letter-spacing:0;text-transform:none;color:var(--text)}
    #health-pop ul{list-style:none;margin:0;padding:0}
    #health-pop li{display:grid;grid-template-columns:20px minmax(0,1fr) auto;gap:2px 8px;align-items:center;
      padding:8px 0;border-top:1px solid var(--line-soft)}
    .hl-value{text-align:right;font-variant-numeric:tabular-nums;color:var(--dim)}
    .hl-hint{grid-column:2/-1;margin:0;font-size:var(--t12);color:var(--dim)}
    /* The top bar is full: below these widths others shrink so the project name keeps some room. */
    @media(max-width:1300px){#health-btn .hl-text,#brand div{display:none}}
    @media(max-width:1040px){#search-btn .lbl{display:none}}
    @media(max-width:560px){     /* phone: only when there is something to look at */
      #health-btn{min-width:40px;padding-inline:0;justify-content:center}
      #health-btn[data-level="ok"]{display:none}
      #top:has(#health-btn:not([hidden]):not([data-level="ok"])){gap:4px}
      #top:has(#health-btn:not([hidden]):not([data-level="ok"])) #direct{padding-inline:3px;font-size:var(--t11);letter-spacing:0}
    }
    @media(max-width:380px){#top:has(#health-btn:not([hidden]):not([data-level="ok"])) #search-btn{display:none}}
  `);

  const icon = E('span', { class: 'hl-icon' }), text = E('span', { class: 'hl-text' });
  const button = E('button', { id: 'health-btn', class: 'btn', type: 'button', hidden: true,
    'aria-haspopup': 'dialog', 'aria-expanded': 'false', onclick: () => (pop.hidden ? open() : close(true)) }, icon, text);
  const list = E('ul', {});
  const closer = E('button', { class: 'btn sm', type: 'button', 'aria-label': 'Close system health',
    onclick: () => close(true) }, '✕');
  const pop = E('div', { id: 'health-pop', role: 'dialog', 'aria-labelledby': 'health-title', hidden: true },
    E('div', { class: 'hl-head' }, E('h2', { id: 'health-title' }, 'System health'), closer), list);
  document.getElementById('conn').after(button);
  document.getElementById('app').append(pop);

  let shown = '', level = '';
  const alerts = H.alerter();

  function open() {
    pop.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    closer.focus();
  }
  function close(refocus) {
    if (pop.hidden) return;
    pop.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    if (refocus) button.focus();
  }
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || pop.hidden || document.querySelector('dialog[open]')) return;
    close(true);
    event.preventDefault();
    event.stopPropagation();
  }, true);
  document.addEventListener('pointerdown', event => {
    if (!pop.contains(event.target) && !button.contains(event.target)) close(false);
  });

  function paint(m) {
    button.hidden = !m.visible;
    if (!m.visible) { close(false); return; }
    if (m.level !== level) {
      level = m.level;
      button.dataset.level = level;
      icon.replaceChildren(shape(level));
      text.textContent = m.text;
    }
    button.setAttribute('aria-label', m.label);
    button.title = m.label;
    list.replaceChildren(...m.items.map(i => E('li', { 'data-id': i.id },
      named(shape(i.level), H.TEXT[i.level]), E('b', {}, i.label),
      E('span', { class: 'hl-value' }, i.value), i.hint ? E('p', { class: 'hl-hint' }, i.hint) : null)));
  }

  A.on('state', s => {
    const key = JSON.stringify(s.health || null);     // runs on every poll: touch the DOM only when it changed
    if (key === shown) return;
    shown = key;
    paint(H.model(s.health));
    for (const i of alerts(s.health, performance.now())) A.toast(i.label + ': ' + i.value + '. ' + i.hint, 'bad');
  });
  A.on('connection', ok => button.classList.toggle('stale', !ok));
})();
