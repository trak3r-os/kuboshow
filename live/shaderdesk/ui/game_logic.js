// The rules of the phone page at /game, without the page: what it says, where the thumb is, when to talk to the desk.
(root => {
  'use strict';
  const WORDS = {
    en: {
      heading: 'Play on the wall', lead: 'Your phone is the controller. Watch the building.', play: 'Play',
      joining: 'Joining…', lost: 'No connection. Stay on the wall’s Wi-Fi.',
      waiting: 'Waiting for the game', waitingNote: 'Keep this page open. It starts by itself.',
      full: 'The wall is full', fullNote: 'Wait a moment and try again.', retry: 'Try again',
      next: 'Waiting for the next round', look: 'Look at the building!',
      you: { '#2ee6c5': 'CYAN', '#ff4fa3': 'PINK', '#ffd43b': 'YELLOW', '#5b9dff': 'BLUE', '#ff9f43': 'ORANGE', '#7cf25a': 'GREEN' },
      left: '← Left team', right: 'Right team →', number: n => 'Player ' + n,
      hint: { x: 'Slide ← → to move your paddle', y: 'Slide ↑ ↓ to move your team’s paddle', tap: 'Tap when your colour lights up' },
      tap: 'TAP!', soon: 'Too soon', score: n => 'Score ' + n, yours: n => 'you ' + n, vs: (a, b) => a + ' – ' + b,
    },
    es: {
      heading: 'Juega en la fachada', lead: 'Tu móvil es el mando. Mira al edificio.', play: 'Jugar',
      joining: 'Entrando…', lost: 'Sin conexión. Sigue en el Wi-Fi de la fachada.',
      waiting: 'Esperando la partida', waitingNote: 'Deja esta página abierta. Empieza sola.',
      full: 'La fachada está llena', fullNote: 'Espera un momento y vuelve a probar.', retry: 'Probar otra vez',
      next: 'Esperando la siguiente ronda', look: '¡Mira al edificio!',
      you: { '#2ee6c5': 'TURQUESA', '#ff4fa3': 'ROSA', '#ffd43b': 'AMARILLO', '#5b9dff': 'AZUL', '#ff9f43': 'NARANJA', '#7cf25a': 'VERDE' },
      left: '← Equipo izquierdo', right: 'Equipo derecho →', number: n => 'Jugador ' + n,
      hint: { x: 'Desliza ← → para mover tu pala', y: 'Desliza ↑ ↓ para mover la pala del equipo', tap: 'Toca cuando se encienda tu color' },
      tap: '¡TOCA!', soon: 'Muy pronto', score: n => 'Puntos ' + n, yours: n => 'tú ' + n, vs: (a, b) => a + ' – ' + b,
    },
  };
  const language = tag => /^es\b/i.test(tag || '') ? 'es' : 'en';
  const clamp = v => Math.max(0, Math.min(1, v));
  // Where the finger is, 0..1. A margin at both ends: the edge of the wall is reached before the edge of the glass.
  const at = (axis, x, y, box) => axis === 'y'
    ? clamp((y - box.top - box.height * .14) / (box.height * .68))
    : clamp((x - box.left - box.width * .12) / (box.width * .76));
  // Milliseconds until the next message: fast while the thumb moves, a heartbeat otherwise.
  const pause = ({ on, every, dirty, sinceMove }) =>
    !on ? 1500 : dirty || sinceMove < 300 ? every || 66 : 400;
  const screen = (joined, reply) => !joined ? 'join' : !reply || !reply.on ? 'wait' : 'play';
  function score(words, reply) {
    if (reply.game === 'pong') return words.vs(reply.score[0], reply.score[1]);
    if (reply.game === 'whack') return words.score(reply.mine);
    return words.score(reply.score[0]) + (reply.mine ? ' · ' + words.yours(reply.mine) : '');
  }
  const api = { WORDS, language, at, pause, screen, score };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.GameLogic = api;
})(this);
