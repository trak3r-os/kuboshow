/* game_card.js — the "Games" card of the Play page: choose a wall game, start it, stop it, its speed. The games run
   in the desk (game_host.py) and phones play them at /game. Stop, Blackout or launching anything else brings back
   what was on the wall. */
(() => {
  'use strict';
  const E = App.el;
  const GAMES = [
    { id: 'breaker', name: 'Window Breaker', how: 'Break the windows with a ball. 1 to many players.' },
    { id: 'pong', name: 'Building Pong', how: 'Left against right: each team moves one paddle together.' },
    { id: 'whack', name: 'Whack the Window', how: 'Tap first when a window lights in your colour.' },
  ];
  const KEY = 'desk.game';
  const recall = () => { try { return localStorage.getItem(KEY); } catch (_) { return null; } };
  App.addCSS(`
.pl-games .pl-pick{display:grid;gap:6px;grid-template-columns:repeat(3,minmax(0,1fr));margin-bottom:8px}
.pl-games .pl-pick .btn{min-height:calc(56px*(.4 + .6*var(--sp)));font-weight:700;line-height:1.2;padding-inline:4px}
.pl-games .pl-pick .btn[aria-pressed=true]{border-color:var(--accent);color:var(--accent);background:var(--on-bg)}
.pl-games p{margin:0 0 8px;color:var(--dim);font-size:var(--t13)}
.pl-games .pl-run{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px}
.pl-games .pl-run .btn{min-height:calc(56px*(.4 + .6*var(--sp)));font-weight:700;font-size:var(--t15)}
.pl-games select{min-height:var(--touch)}
.pl-games .pl-run+p{margin-top:8px}
.pl-games .pl-where{margin:8px 0 0;overflow-wrap:anywhere}
.pl-games.live{border-color:var(--accent);box-shadow:0 0 18px -8px var(--accent)}
@media(max-width:999px){.pl-games{order:4}}
`);

  let picked = GAMES.some(g => g.id === recall()) ? recall() : GAMES[0].id;
  let refs = null;

  const send = command => App.post('/api/game/control', command);
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };

  function join(state) {
    const found = ((state.network || {}).urls || []).find(u => u.kind !== 'name');
    return (found ? found.url : location.origin).replace(/^https?:\/\//, '') + '/game';
  }

  function render(state) {
    if (!refs || !state || !state.game) return;
    const game = state.game, running = game.on && GAMES.find(g => g.id === game.game);
    if (running) picked = game.game;
    for (const [id, button] of refs.picks) button.setAttribute('aria-pressed', String(id === picked));
    refs.card.classList.toggle('live', !!game.on);
    text(refs.how, GAMES.find(g => g.id === picked).how);
    refs.go.hidden = !!game.on;
    refs.stop.hidden = !game.on;
    if (document.activeElement !== refs.speed) refs.speed.value = game.speed;
    const phones = game.players === 1 ? '1 phone' : game.players + ' phones';
    text(refs.status, running
      ? running.name + ' is on the wall · ' + (game.players ? phones + ' playing' : 'nobody yet: it plays itself and shows how to join')
        + (game.ownBuilding ? '. This show has no window zones, so the game draws its own building.' : '')
      : game.ended ? 'The game stopped: ' + game.ended.toLowerCase() + '.' : 'Phones play it. Your window zones are the windows of the game.');
    text(refs.where, 'Phones join at ' + join(state) + ' (same Wi-Fi as the desk).');
  }

  // What the picture of the Play page says while a game has the wall; null otherwise.
  App.gameOnWall = state => {
    const found = state.game && state.game.on && GAMES.find(g => g.id === state.game.game);
    return found ? { title: found.name, note: 'A game is on the wall. Stop it to get your show back.' } : null;
  };

  App.gamesCard = () => {
    const picks = new Map(GAMES.map(g => [g.id, E('button', { type: 'button', class: 'btn', 'aria-pressed': 'false', onclick: () => {
      picked = g.id;
      try { localStorage.setItem(KEY, g.id); } catch (_) {}
      if (App.state.game.on) send({ action: 'start', game: g.id }); else render(App.state);     // on: change game
    } }, g.name)]));
    const speed = E('select', { 'aria-label': 'Game speed', onchange: () => send({ action: 'speed', speed: speed.value }) },
      [['slow', 'Slow'], ['normal', 'Normal speed'], ['fast', 'Fast']].map(([value, label]) => E('option', { value }, label)));
    speed.value = 'normal';
    refs = {
      picks, speed, how: E('p'), status: E('p', { role: 'status' }), where: E('p', { class: 'pl-where' }),
      go: E('button', { type: 'button', class: 'btn pri', onclick: () => send({ action: 'start', game: picked, speed: speed.value }) }, 'Start game'),
      stop: E('button', { type: 'button', class: 'btn bad', hidden: true, onclick: () => send({ action: 'stop' }) }, 'Stop game'),
    };
    refs.card = E('section', { class: 'card pl-games' },
      E('div', { class: 'pl-head' }, E('h2', {}, 'Games on the wall')),
      E('div', { class: 'pl-pick', role: 'group', 'aria-label': 'Game' }, [...picks.values()]),
      refs.how, E('div', { class: 'pl-run' }, E('div', { class: 'grid' }, refs.go, refs.stop), speed), refs.status, refs.where);
    queueMicrotask(() => render(App.state));
    return refs.card;
  };
  App.on('state', render);
})();
