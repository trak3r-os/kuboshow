/* live_bar.js — the phone remote: Previous, GO, Auto and Play/Pause at the bottom of Play and Scenes, and of every
   panel in Perform mode (base.css decides on which screens it shows). Cues go through App.cueStep, the same as the
   Scenes panel. */
(() => {
  const A = App, E = A.el;
  const PAGES = ['play', 'scenes'];          // where it shows without Perform, once there is a cue list
  const STORE = 'desk.auto';
  const button = (cls, attrs, ...kids) => E('button', { type: 'button', class: 'btn ' + cls, ...attrs }, ...kids);
  const prev = button('cue-step lb-prev', { 'aria-label': 'Previous cue', title: 'Previous cue',
    onclick: () => A.cueStep('previous') }, '‹');
  const kicker = E('span', { class: 'lb-kicker' }), cueName = E('span', { class: 'lb-name' });
  const go = button('pri cue-step lb-go', { onclick: () => A.cueStep('next') }, kicker, cueName);
  const none = E('p', { class: 'lb-none' }, 'No cue list yet');
  const every = E('small', {});
  const auto = button('lb-auto', { 'aria-pressed': 'false', onclick: () => toggleAuto() }, E('span', {}, 'Auto'), every);
  const play = button('lb-play', { onclick: () => A.transport(A.state.playing ? 'pause' : 'play') });
  const bar = E('div', { id: 'live-bar', role: 'group', 'aria-label': 'Live show controls' }, prev, go, none, auto, play);
  document.getElementById('app').append(bar);
  A.addCSS(`
#live-bar .lb-auto{min-width:54px;padding-inline:6px;font-weight:700}
#live-bar .lb-auto small{font-size:var(--t11);font-weight:500}
#live-bar .lb-auto[aria-pressed=true]{background:var(--accent);border-color:var(--accent-d);color:var(--accent-ink)}
`);
  // Notices stack above the bar (base.css): say how much of the bottom of the window it takes, with the rail.
  new ResizeObserver(() => {
    const box = bar.getBoundingClientRect();
    if (box.height) document.body.style.setProperty('--dock', innerHeight - box.top + 'px');
  }).observe(bar);

  /* The last interval used on this phone: Auto starts again with it, also after the desk restarted. */
  let choice = null;
  try { choice = JSON.parse(localStorage.getItem(STORE)); } catch (_) {}
  A.autoChoice = (unit, interval) => {
    if (!(interval >= 1) || (choice && choice.unit === unit && choice.interval === interval)) return;
    choice = { unit, interval };
    try { localStorage.setItem(STORE, JSON.stringify(choice)); } catch (_) {}
  };
  const picked = () => choice || A.state.scene.auto;
  function toggleAuto() {
    const now = A.state.scene.auto, use = now.on ? now : picked();
    A.post('/api/scene', { action: 'auto', on: !now.on, unit: use.unit, interval: use.interval });
  }

  let playing = null, label = null;
  function render(state) {
    if (!state) return;
    const cues = state.show.cues;
    const shown = A.live.active || (PAGES.includes(A.current) && cues.length > 0);
    document.body.classList.toggle('has-bar', shown);
    if (state.scene.auto.on) A.autoChoice(state.scene.auto.unit, state.scene.auto.interval);
    if (!shown) return;
    const steps = SceneLogic.cueSteps(state.scene.cue, cues.length, state.scene.left);
    prev.hidden = go.hidden = auto.hidden = !cues.length;
    none.hidden = !!cues.length;
    prev.disabled = steps.previous == null;
    go.disabled = steps.next == null;
    // With a musical grid, Go and Previous wait for the next bar: say which cue is waiting.
    const queued = state.musical?.pending.find(item => item.kind === 'scene');
    const waiting = queued && (queued.payload.name ?? cues[queued.payload.index]);
    const name = waiting || (steps.next == null ? '' : cues[steps.next]);
    const text = waiting ? 'Queued' : steps.next == null ? 'End of the list' : 'GO ›';
    if (label !== text + '|' + name) {
      label = text + '|' + name;
      kicker.textContent = text;
      cueName.textContent = name;
      go.setAttribute('aria-label', waiting ? 'Queued: ' + name : name ? 'Go to ' + name : text);
    }
    const on = state.scene.auto.on, use = on ? state.scene.auto : picked();
    const interval = use.interval + (use.unit === 'bars' ? ' bars' : ' s');
    if (every.textContent !== interval) every.textContent = interval;
    if (auto.getAttribute('aria-pressed') !== String(on)) auto.setAttribute('aria-pressed', String(on));
    const says = on ? 'Stop auto' : 'Start auto, every ' + interval;
    if (auto.getAttribute('aria-label') !== says) auto.setAttribute('aria-label', says);
    play.hidden = !(state.playing || LiveLogic.hasTimeline(state.show));
    if (playing !== !!state.playing) {
      playing = !!state.playing;
      play.replaceChildren(A.icon(playing ? 'pause' : 'play'), E('span', {}, playing ? 'Pause' : 'Play'));
      play.setAttribute('aria-label', playing ? 'Pause show' : 'Play show');
    }
  }
  A.on('state', render);
  A.on('select', () => render(A.state));
  A.on('perform', () => render(A.state));
})();
