/* shell_chip.js — one line on every page that says what is changing the picture by itself, with the button that stops
   it (or takes it up again). Nothing on screen when nobody is. It floats over the bottom of the panel, which makes room
   below its last line, so nothing jumps when it comes and goes. Rules in live_logic.js. */
(() => {
  const A = App, E = A.el;

  A.addCSS(`
#live-chip{grid-column:2;grid-row:2;align-self:end;justify-self:center;z-index:30;display:flex;align-items:center;gap:8px;
  max-width:calc(100% - 16px);margin:0 8px 8px;padding:3px 3px 3px 14px;border:1px solid var(--accent-d);border-radius:99px;
  background:var(--panel2);box-shadow:0 6px 22px var(--shade);font-size:var(--t13);font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
#live-chip span{min-width:0;line-height:1.25}
#live-chip :is(span b,small){display:block;overflow:hidden;text-overflow:ellipsis;font-weight:inherit}
#live-chip small{color:var(--dim);font-size:var(--t11)}
#live-chip .btn{flex:none;min-height:44px;border-radius:99px;padding-inline:16px}
#live-chip[data-kind=stopped],#live-chip[data-kind=held]{border-color:var(--amber)}
body.has-chip #main{padding-bottom:72px}
/* The chip shares the panel's cell of the grid, so the panel has to name it too. */
@media(min-width:761px){#main{grid-column:2;grid-row:2}}
@media(max-width:760px){
  #live-chip{grid-column:1}
  body.has-chip #toasts{bottom:calc(152px + env(safe-area-inset-bottom))}
  body.has-chip.has-bar #toasts{bottom:calc(var(--dock,150px) + 62px)}
}
`);

  const main = E('b', {}), more = E('small', {}), words = E('span', { role: 'status' }, main, more);
  const action = E('button', { type: 'button', class: 'btn', onclick: () => press() });
  const chip = E('div', { id: 'live-chip', hidden: true }, words, action);
  document.getElementById('app').append(chip);
  let kind = '';

  const auto = on => A.post('/api/scene', { action: 'auto', on, unit: A.state.scene.auto.unit, interval: A.state.scene.auto.interval });
  function press() {
    // What comes next shows in the same place: a second tap on a shaking hand must not press that one too.
    action.disabled = true;
    setTimeout(() => { action.disabled = false; }, 600);
    if (kind === 'auto') auto(false);
    else if (kind === 'stopped') auto(true);
    else if (kind === 'autopilot') A.post('/api/play', { action: 'autopilot', on: false });
    else if (kind === 'held') A.transport('resume');
    else A.transport('pause');
  }

  A.on('state', state => {
    const model = LiveLogic.chip(state);
    if (chip.hidden !== !model) {
      chip.hidden = !model;
      document.body.classList.toggle('has-chip', !!model);
    }
    if (!model) return;
    if (kind !== model.kind) kind = chip.dataset.kind = model.kind;
    if (main.textContent !== model.text) main.textContent = main.title = model.text;
    if (more.textContent !== (model.more || '')) more.textContent = model.more || '';
    more.hidden = !model.more;
    if (action.textContent !== model.button) action.textContent = model.button;
  });
})();
