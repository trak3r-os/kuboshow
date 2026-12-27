/* prepare.js — "Get the show ready": the button, its progress and its report (prepare.py does the walk), the
   pictures of scenes on the cards and tiles, and the notice while an effect is being built. */
(() => {
  'use strict';
  const E = App.el, L = PrepareLogic;
  const PREPARING = 'Preparing this effect for the first time…';

  App.addCSS(`
.pr-card p{margin:0 0 .6rem;color:var(--dim)}
.pr-card[data-mode=again] p{color:var(--amber)}
.pr-card[data-mode=ready] p{color:var(--ok)}
.pr-card progress{width:100%;height:10px;margin-bottom:.6rem;accent-color:var(--amber)}
.pr-actions{display:flex;flex-wrap:wrap;gap:.5rem}
.pr-actions .btn{min-height:var(--touch)}
.pr-report{margin-top:.6rem}
.pr-report summary{min-height:var(--touch);display:flex;align-items:center;cursor:pointer;gap:.4rem;list-style-position:inside}
.pr-report ul{list-style:none;margin:0;padding:0;display:grid;gap:.6rem}
.pr-report li{border-left:3px solid var(--amber);padding-left:.6rem;overflow-wrap:anywhere}
.pr-report li[data-kind=missing],.pr-report li[data-kind=broken],.pr-report li[data-kind=error]{border-color:var(--bad)}
.pr-links{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.35rem;align-items:center;color:var(--dim)}
.pr-links .btn{min-height:var(--touch);max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sc-card.pr-found{outline:3px solid var(--amber);outline-offset:2px}
#pr-chip{position:fixed;z-index:60;left:50%;transform:translateX(-50%);top:calc(var(--top-h, 56px) + 8px);
  display:flex;align-items:center;gap:.6rem;width:max-content;max-width:calc(100vw - 24px);padding:.35rem .5rem .35rem .9rem;
  border:1px solid var(--amber-d);border-radius:var(--r-sm);background:var(--panel2);color:var(--text);box-shadow:0 8px 30px var(--shade)}
#pr-chip .btn{min-height:var(--touch);flex:none}
#pr-chip.plain{pointer-events:none;padding:.6rem .9rem}
`);

  const send = action => App.post('/api/prepare', { action });
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };
  const cards = [];
  let report = null, asked = '';

  /* ---- the block: on the Scenes page and at the end of the wizard ---- */
  function card() {
    const note = E('p', { role: 'status' });
    const bar = E('progress', { max: 1, value: 0, hidden: true, 'aria-label': 'Getting the show ready' });
    const go = E('button', { type: 'button', class: 'btn pr-go', onclick: () => send('start') });
    const stop = E('button', { type: 'button', class: 'btn bad pr-stop', hidden: true, onclick: () => send('stop') }, 'Stop');
    const later = E('button', { type: 'button', class: 'btn', hidden: true, onclick: () => send('dismiss') }, 'Not now');
    const list = E('ul', {}), title = E('summary', {});
    const details = E('details', { class: 'pr-report', hidden: true }, title, list);
    const root = E('section', { class: 'card pr-card edit-only', 'aria-label': 'Get the show ready' },
      E('h2', {}, 'Before the show'), note, bar, E('div', { class: 'pr-actions' }, go, stop, later), details);
    cards.push({ root, note, bar, go, stop, later, details, title, list, drawn: null });
    if (App.state) render(App.state);
    return root;
  }

  function show(name) {
    App.select('scenes');
    requestAnimationFrame(() => {
      const found = document.querySelector('.p-scenes .sc-card[data-scene="' + CSS.escape(name) + '"]');
      if (!found) return;
      found.scrollIntoView({ block: 'center' });
      found.classList.add('pr-found');
      setTimeout(() => found.classList.remove('pr-found'), 2500);
    });
  }

  function line(problem) {
    const { shown, more } = L.scenes(problem.scenes);
    const extra = [more ? `and ${more} more` : '', ...problem.where].filter(Boolean).join(', ');
    return E('li', { 'data-kind': problem.kind }, problem.text,
      E('div', { class: 'pr-links' }, shown.map(name => E('button', { type: 'button', class: 'btn sm',
        'aria-label': 'Show scene ' + name, onclick: () => show(name) }, name)), extra && E('span', {}, extra)));
  }

  async function fetchReport(signature) {
    asked = signature;
    if (!signature) { report = null; return; }
    try {
      const reply = await fetch('/api/prepare');
      if (!reply.ok) throw new Error('HTTP ' + reply.status);
      report = (await reply.json()).report;
      if (App.state) render(App.state);
    } catch (_) { asked = ''; }
  }

  function renderCard(c, p) {
    const mode = L.mode(p);
    c.root.dataset.mode = mode;
    text(c.note, L.note(p));
    c.bar.hidden = mode !== 'running';
    if (mode === 'running') { c.bar.max = p.total; c.bar.value = p.done; }
    text(c.go, L.button(p));
    c.go.hidden = mode === 'running';
    c.go.disabled = mode === 'unavailable';
    c.go.classList.toggle('pri', mode === 'idle' || mode === 'again' || mode === 'stopped');
    c.stop.hidden = mode !== 'running';
    c.later.hidden = mode !== 'again';
    const problems = mode !== 'running' && report ? report.problems : [];
    c.details.hidden = !problems.length;
    if (c.drawn !== report) {
      c.drawn = report;
      c.list.replaceChildren(...(report ? report.problems : []).map(line));
      c.details.open = !!(p.report && p.report.now);      // today's walk opens its list; an older one waits to be asked
    }
    text(c.title, L.summary(problems));
  }

  /* ---- the notice over every page ---- */
  const chipText = E('span', {});
  const chipStop = E('button', { type: 'button', class: 'btn bad', onclick: () => send('stop') }, 'Stop');
  const chip = E('div', { id: 'pr-chip', role: 'status', hidden: true }, chipText, chipStop);

  const inSight = node => {
    const box = node.getBoundingClientRect();
    return box.height > 0 && box.bottom > 60 && box.top < innerHeight - 40;
  };

  function renderChip(p) {
    const walking = p.running && !cards.some(c => inSight(c.root));
    chip.hidden = !walking && !p.preparing;
    if (chip.hidden) return;
    chip.classList.toggle('plain', !walking);
    chipStop.hidden = !walking;
    text(chipText, walking ? 'Getting the show ready: ' + L.progress(p) : PREPARING);
  }

  function render(state) {
    const p = state.prepare;
    if (!p) return;
    const signature = L.signature(state);
    if (signature !== asked && !p.running) fetchReport(signature);
    cards.forEach(c => renderCard(c, p));
    renderChip(p);
  }

  /* ---- pictures of scenes (hooks in panel_scenes.js and panel_play.js) ---- */
  const address = name => (App.state.scenePictures || {})[name];

  /* The thumbnail box of a scene card: its picture over whatever stood there. */
  function picture(box, name) {
    const url = address(name);
    let img = box.querySelector('img.pr-shot');
    if (!url) { if (img) img.remove(); return; }
    if (!img) {
      img = E('img', { class: 'pr-shot', alt: '', decoding: 'async', onerror: () => img.remove() });
      box.insertBefore(img, box.querySelector('.sc-live'));
    }
    if (img.getAttribute('src') !== url) img.src = url;
  }

  /* A tile of the Play page; `thumb` is the shader picture it has without one of its own. */
  function tile(node, { scene, thumb }) {
    const url = (scene && address(scene)) || '';
    if ((node.dataset.shot || '') === url) return;
    node.dataset.shot = url;
    node.style.backgroundImage = `url("${url || `/assets/thumbs/${encodeURIComponent(thumb)}.jpg`}")`;
  }

  App.prepare = { card, picture, tile };
  App.on('ready', () => {
    document.body.append(chip);
    const layout = document.querySelector('.p-scenes .sc-layout');
    if (layout) layout.prepend(card());
    render(App.state);
  });
  App.on('state', render);
  App.on('select', () => { if (App.state && App.state.prepare) renderChip(App.state.prepare); });
})();
