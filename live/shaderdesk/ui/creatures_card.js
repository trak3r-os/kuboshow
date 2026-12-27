/* creatures_card.js — the "Drawings" card on Play: put the creatures on the wall, say yes or no to what guests
   drew, clear or keep them. Over POST /api/creatures (creatures.py); what it shows is state.creatures. */
(() => {
  'use strict';
  const E = App.el;
  const WORLDS = [['aquarium', 'Aquarium'], ['night', 'Night sky'], ['jungle', 'Jungle'], ['top', 'Over the wall']];
  App.addCSS(`
.pl-draw{display:grid;gap:calc(10px*var(--sp));order:9}
.pl-draw.active{order:1}
@media(min-width:1000px){.pl-draw.active{order:-1}}
.pl-draw .pl-head{margin:0}
.cr-worlds{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.cr-worlds .btn{min-height:max(48px,var(--touch));font-weight:600}
.cr-worlds .btn[aria-pressed=true]{background:var(--accent);border-color:var(--accent-d);color:var(--accent-ink)}
.cr-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.cr-row .btn{min-height:max(44px,var(--touch));flex:1 1 130px}
.cr-auto{display:flex;align-items:center;gap:10px;min-height:var(--touch)}
.cr-auto input{width:22px;height:22px}
.cr-wait{display:grid;gap:8px;justify-items:center;border:2px solid var(--amber);border-radius:var(--r);padding:10px}
.cr-wait img{width:min(100%,224px);aspect-ratio:1;border-radius:var(--r-sm);background:radial-gradient(#3b5aa0,#141d45)}
.cr-wait .cr-row{width:100%}
.cr-wait .btn{min-height:56px;font-size:var(--t15);font-weight:700}
.cr-note{margin:0;color:var(--dim);font-size:var(--t13);overflow-wrap:anywhere}
`);

  let refs = null, shown = '';
  const send = command => App.post('/api/creatures', command);
  const button = (label, onclick, cls = '', attrs = {}) => E('button', { type: 'button', class: 'btn ' + cls, onclick, ...attrs }, label);

  async function clear() {
    if (await send({ action: 'clear' })) {
      App.toast('The wall is clear.', 'ok', { action: { label: 'Undo', run: () => send({ action: 'restore' }) }, ms: 8000 });
    }
  }

  function card() {
    if (refs) return refs.card;
    refs = {};
    refs.worlds = E('div', { class: 'cr-worlds', role: 'group', 'aria-label': 'World behind the creatures' },
      WORLDS.map(([id, label]) => button(label, () => send({ action: 'start', world: id }), '', { 'data-world': id, 'aria-pressed': 'false' })));
    refs.title = E('span', {});
    refs.stop = button('Stop the creatures', () => send({ action: 'stop' }), 'cr-stop');
    refs.auto = E('input', { type: 'checkbox', onchange: () => send({ action: 'auto', on: refs.auto.checked }) });
    refs.picture = E('img', { alt: 'The drawing that is waiting' });
    refs.more = E('p', { class: 'cr-note', role: 'status' });
    const answer = action => () => refs.id && send({ action, id: refs.id });
    refs.wait = E('div', { class: 'cr-wait', hidden: true }, refs.more, refs.picture,
      E('div', { class: 'cr-row' }, button('Show', answer('approve'), 'pri cr-yes'), button('No', answer('reject'), 'cr-no')));
    refs.count = E('p', { class: 'cr-note' });
    refs.clear = button('Clear the wall', clear, 'cr-clear');
    refs.keep = button('Keep these drawings', async () => {
      if (await send({ action: 'keep' })) App.toast('Kept: they will be there after a restart.');
    }, 'cr-keep', { title: 'Save the drawings of the wall on the desk. Without this a restart forgets them.' });
    refs.forget = button('Forget the kept ones', async () => {
      if (await App.confirm('The kept drawings are deleted from the desk. Those on the wall stay until a restart.',
        { title: 'Forget the kept drawings?', ok: 'Forget', danger: true })) send({ action: 'forget' });
    }, 'cr-forget');
    refs.url = E('p', { class: 'cr-note' });
    refs.card = E('section', { class: 'card pl-draw' },
      E('div', { class: 'pl-head' }, E('h2', {}, 'Drawings'), refs.title),
      refs.worlds, refs.wait,
      E('label', { class: 'cr-auto' }, refs.auto, 'Show drawings at once, without asking me'),
      E('div', { class: 'cr-row' }, refs.stop), refs.count,
      E('div', { class: 'cr-row' }, refs.clear, refs.keep, refs.forget), refs.url);
    render(App.state);
    return refs.card;
  }

  function render(state) {
    const c = state && state.creatures;
    if (!refs) return;
    refs.card.hidden = !c;
    if (!c) return;
    const key = JSON.stringify(c);
    if (key === shown) return;
    shown = key;
    refs.card.classList.toggle('active', c.on || c.waiting.length > 0);
    refs.title.textContent = c.on ? 'On the wall now' : 'Guests draw on their phones. Start with:';
    for (const node of refs.worlds.children) node.setAttribute('aria-pressed', String(c.on && node.dataset.world === c.world));
    refs.stop.hidden = !c.on;
    refs.stop.parentNode.hidden = !c.on;
    refs.auto.checked = c.auto;
    const next = c.waiting[0];
    refs.wait.hidden = !next;
    if (next && refs.id !== next.id) refs.picture.src = '/api/creatures/picture/' + next.id + '.png';
    refs.id = next ? next.id : null;
    refs.more.textContent = c.waiting.length > 1 ? `${c.waiting.length} drawings are waiting` : 'A new drawing is waiting';
    refs.count.textContent = c.wall ? `${c.wall} ${c.wall === 1 ? 'drawing' : 'drawings'} on the wall` + (c.kept ? ` · ${c.kept} kept` : '')
      : c.kept ? `${c.kept} kept` : 'Nobody has drawn yet: our own creatures keep the wall company.';
    refs.clear.hidden = !c.wall && !c.waiting.length;
    refs.keep.hidden = !c.wall;
    refs.forget.hidden = !c.kept;
    refs.url.textContent = c.url ? 'Guests open ' + c.url + ' (the wall shows its QR code now and then).'
      : 'The desk has no network address: guests cannot join yet.';
  }
  App.on('state', render);
  App.creaturesCard = card;
  // What Play calls the picture while a world hides the scene (over the wall, the scene is still what is seen).
  App.worldOnWall = state => {
    const c = state.creatures, world = c && c.on && c.world !== 'top' && WORLDS.find(row => row[0] === c.world);
    return world ? { title: world[1], note: 'The audience’s drawings are on the wall. Stop the creatures to get your show back.' } : null;
  };
})();
