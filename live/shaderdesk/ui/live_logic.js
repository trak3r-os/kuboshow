/* live_logic.js — pure rules of running a show: what moves by itself over time, who is changing the picture right now
   (the chip of shell_chip.js) and which keys step the scenes. Tested in ui/test/live_logic.test.js. */
const LiveLogic = (() => {
  /* The screens where Previous and GO sit at the bottom (base.css uses the same two widths). */
  const PHONE = '(max-width:760px),(max-height:500px) and (max-width:1000px)';

  /* What in a show happens over time: [{what, count, one, many, panel}], only the kinds it has. */
  const timed = show => {
    const zones = (show.outputs || []).flatMap(output => output.zones || []);
    return [
      ['tracks', (show.tracks || []).length, 'animated control', 'animated controls', 'timeline'],
      ['events', ((show.performance || {}).events || []).length, 'timed event', 'timed events', 'arrangement'],
      ['zones', zones.filter(z => (z.acts || []).length || (z.keys || []).length).length,
        'zone that changes over time', 'zones that change over time', 'proj'],
      ['cues', (show.projectionCues || []).length, 'projection cue', 'projection cues', 'proj'],
      ['song', ((show.song || {}).markers || []).filter(m => m.scene).length, 'song marker', 'song markers', 'song'],
    ].filter(row => row[1]).map(([what, count, one, many, panel]) => ({ what, count, one, many, panel }));
  };
  const hasTimeline = show => timed(show).length > 0;
  const counted = item => item.count + ' ' + (item.count === 1 ? item.one : item.many);

  /* Seconds until a timed event launches a scene, or null. */
  const nextSceneIn = state => {
    const bpm = (state.show.tempo || {}).bpm, now = (state.musical || {}).arrangementBeat;
    if (!bpm || now === undefined) return null;
    const waits = (((state.show.performance || {}).events) || []).filter(e => e.scene && e.beat > now)
      .map(e => (e.beat - now) * 60 / bpm);
    return waits.length ? Math.min(...waits) : null;
  };

  const clock = seconds => {
    const s = Math.max(0, Math.floor(seconds || 0));
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  };

  /* Who is changing the picture: {kind, text, button, more?} or null when nobody is. The most immediate one only;
     `more` is a small second line inside the same strip. */
  const chip = state => {
    const auto = state.scene.auto, pilot = (state.play || {}).autopilot;
    if (auto.on) {
      const n = Math.ceil(auto.remaining || 0);
      return { kind: 'auto', button: 'Stop', text: 'Auto · ' + (auto.waiting ? 'waiting for the clock'
        : auto.unit === 'bars' ? `next in ${n} bar${n === 1 ? '' : 's'}` : `next in ${n} s`) };
    }
    if (pilot && pilot.on) return { kind: 'autopilot', button: 'Stop', text: 'Autopilot · next in ' + Math.ceil(pilot.remaining || 0) + ' s' };
    if (state.playing) {
      const wait = nextSceneIn(state), soon = wait === null || wait > 600 ? null : Math.ceil(wait);
      if (state.held) return { kind: 'held', button: 'Resume animation',
        text: 'Held by scene ' + state.held.scene, more: soon === null ? '' : `The timeline changes it in ${soon} s` };
      if (hasTimeline(state.show)) return { kind: 'timeline', button: 'Pause',
        text: 'Timeline ' + clock(state.position) + (soon === null ? '' : ` · next scene in ${soon} s`) };
    }
    if (auto.interrupted && state.show.cues.length) return { kind: 'stopped', button: 'Resume',
      text: auto.interrupted === 'blackout' ? 'Auto stopped by blackout' : 'Auto stopped by your look' };
    return null;
  };

  /* Presentation clickers send PageUp / PageDown or the arrows. */
  const STEP_KEYS = { PageDown: 'next', ArrowRight: 'next', ArrowDown: 'next', PageUp: 'previous', ArrowLeft: 'previous', ArrowUp: 'previous' };
  const stepKey = key => Object.prototype.hasOwnProperty.call(STEP_KEYS, key) ? STEP_KEYS[key] : null;

  return { PHONE, timed, hasTimeline, counted, nextSceneIn, clock, chip, stepKey };
})();
if (typeof module !== 'undefined') module.exports = LiveLogic;
