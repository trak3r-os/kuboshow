/* play_logic.js — pure rules of the Play page (panel_play.js): which moods are offered, what the big button and the
   sound line say, the speed slider and the keys. Tested in ui/test/play_logic.test.js. */
const PlayLogic = (() => {
  const SCENES = 'scenes';
  const EVERY = [[10, '10 s'], [20, '20 s'], [30, '30 s'], [60, '1 min'], [180, '3 min'], [600, '10 min']];
  const LOOK_KEYS = '12345678', HIT_KEYS = 'asdfghjk';

  const hasZones = state => (state.show.outputs || []).some(o => (o.zones || []).some(z => z.enabled !== false));

  const hasCamera = state => !!(state.camera && state.camera.present);

  /* Tabs of the page: the scenes of the show come first when it has any; the looks around the walls need zones to
     draw around, and those of the camera need one. */
  const moods = (catalogue, state) => {
    const list = catalogue.moods.filter(m => m.id === 'walls' ? hasZones(state) : m.id !== 'camera' || hasCamera(state));
    return (state.show.scenes || []).length ? [{ id: SCENES, label: 'My scenes', color: 'white' }, ...list] : list;
  };

  /* The scenes in the order the show runs: the cue list first (at its first place there), then the rest.
     [{scene, cue}], cue from 1 or null. */
  const inCueOrder = show => {
    const cues = show.cues || [];
    return show.scenes.map(scene => ({ scene, at: cues.indexOf(scene.name) }))
      .sort((a, b) => (a.at < 0 ? cues.length : a.at) - (b.at < 0 ? cues.length : b.at))
      .map(({ scene, at }) => ({ scene, cue: at < 0 ? null : at + 1 }));
  };

  /* The tiles of a tab: [{key, name, thumb, on, scene | look}]; a scene also has its cue number and the files it
     misses. */
  const tiles = (catalogue, state, mood) => mood === SCENES
    ? inCueOrder(state.show).map(({ scene: s, cue }) => ({ key: 'scene:' + s.name, name: s.name, thumb: s.shader,
      on: state.scene.current === s.name, scene: s.name, cue, missing: (state.missing || {})[s.name] || null }))
    : catalogue.looks.filter(l => l.mood === mood)
      .map(l => ({ key: l.id, name: l.name, thumb: 'look_' + l.id, on: state.play.look === l.id, look: l.id }));

  const moodName = (catalogue, id) => id === 'all' ? 'all moods' : id === 'touch' ? 'Touch the wall' : (catalogue.moods.find(m => m.id === id) || {}).label || id;

  /* What is on the wall, in words. */
  const nowPlaying = (catalogue, state) => {
    if (state.values.blackout) return { title: 'Blackout', note: 'The picture is off.' };
    const look = catalogue.looks.find(l => l.id === state.play.look);
    if (look) return { title: look.name, note: moodName(catalogue, look.mood) };
    if (state.scene.current) return { title: state.scene.current, note: 'Scene of your show' };
    return { title: state.show.name === 'Untitled' ? 'Your show' : state.show.name, note: 'Tap any look below to start' };
  };

  const autopilot = (catalogue, state) => {
    const { on, mood, seconds, remaining } = state.play.autopilot;
    return on
      ? { title: 'Autopilot is on', note: 'Next look in ' + Math.ceil(remaining) + ' s · ' + moodName(catalogue, mood),
        progress: 1 - remaining / seconds }
      : { title: 'Autopilot', note: 'Changes the look by itself', progress: 0 };
  };

  /* The closest choice of the list to the seconds of the desk (a controller or another browser may set any value). */
  const every = seconds => EVERY.reduce((best, item) => Math.abs(item[0] - seconds) < Math.abs(best - seconds) ? item[0] : best, EVERY[0][0]);

  const sound = play => !play.music ? 'The picture ignores the sound.'
    : play.beat === 'audio' ? 'Moving with the sound.'
      : play.beat === 'tap' ? 'Moving with your taps.' : 'No sound heard: tap the beat.';

  /* Speed goes from still to 3x with "normal" in the middle: 0..1 on the slider. */
  const speedToSlider = speed => { const v = Math.max(0, Math.min(3, Math.abs(speed))); return v <= 1 ? v / 2 : .5 + (v - 1) / 4; };
  const sliderToSpeed = v => Math.round((v <= .5 ? v * 2 : 1 + (v - .5) * 4) * 100) / 100;

  /* Keyboard: 1..8 the tiles, A..K hold the effects, N next, R surprise, P autopilot, T tap. */
  const key = text => {
    const k = String(text).toLowerCase();
    if (k.length !== 1) return null;
    if (LOOK_KEYS.includes(k)) return { tile: LOOK_KEYS.indexOf(k) };
    if (HIT_KEYS.includes(k)) return { hit: HIT_KEYS.indexOf(k) };
    return { n: { action: 'next' }, r: { action: 'surprise' }, p: { action: 'autopilot' }, t: { action: 'tap' } }[k] || null;
  };

  return { SCENES, EVERY, HIT_KEYS, hasZones, moods, tiles, nowPlaying, autopilot, every, sound, speedToSlider, sliderToSpeed, key };
})();
if (typeof module !== 'undefined') module.exports = PlayLogic;
