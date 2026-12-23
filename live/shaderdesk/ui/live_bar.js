/* live_bar.js — running the show from a phone: in Perform mode, Previous, GO and Play/Pause stay at the bottom of
   every panel (base.css decides when the bar shows). Cues go through App.cueStep, the same as the Scenes panel. */
(() => {
  const A = App, E = A.el;
  const button = (cls, attrs, ...kids) => E('button', { type: 'button', class: 'btn ' + cls, ...attrs }, ...kids);
  const prev = button('cue-step lb-prev', { 'aria-label': 'Previous cue', title: 'Previous cue',
    onclick: () => A.cueStep('previous') }, '‹');
  const kicker = E('span', { class: 'lb-kicker' }), cueName = E('span', { class: 'lb-name' });
  const go = button('pri cue-step lb-go', { onclick: () => A.cueStep('next') }, kicker, cueName);
  const none = E('p', { class: 'lb-none' }, 'No cue list yet');
  const play = button('lb-play', { onclick: () => A.transport(A.state.playing ? 'pause' : 'play') });
  const bar = E('div', { id: 'live-bar', role: 'group', 'aria-label': 'Live show controls' }, prev, go, none, play);
  document.getElementById('app').append(bar);
  // Notices stack above the bar (base.css): say how much of the bottom of the window it takes, with the rail.
  new ResizeObserver(() => {
    const box = bar.getBoundingClientRect();
    if (box.height) document.body.style.setProperty('--dock', innerHeight - box.top + 'px');
  }).observe(bar);

  let playing = null, label = null;
  function render(state) {
    if (!state || !A.live.active) return;
    const cues = state.show.cues;
    const steps = SceneLogic.cueSteps(state.scene.cue, cues.length);
    prev.hidden = go.hidden = !cues.length;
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
    if (playing !== !!state.playing) {
      playing = !!state.playing;
      play.replaceChildren(A.icon(playing ? 'pause' : 'play'), E('span', {}, playing ? 'Pause' : 'Play'));
      play.setAttribute('aria-label', playing ? 'Pause show' : 'Play show');
    }
  }
  A.on('state', render);
  A.on('perform', () => render(A.state));
})();
