'use strict';
/* ui/inputs_logic.js - pure helpers shared by the Inputs, Devices and Triggers panels: friendly names for input
   sources, one-tap link recipes, binding sentences, smoothing presets, trigger sentences and device status. */

const InputsLogic = (() => {
  const FAMILIES = [
    { id: 'audio', label: 'Sound', hint: 'Microphone or line input: bass, mids, treble, beat.' },
    { id: 'midi', label: 'MIDI', hint: 'Knobs, faders, pads and keys of a MIDI controller.' },
    { id: 'osc', label: 'OSC', hint: 'Messages from a phone or tablet app (TouchOSC, Lemur...).' },
    { id: 'clock', label: 'Tempo', hint: 'The beat and bar of the show clock.' },
    { id: 'lfo', label: 'Slow waves (LFO)', hint: 'Waves that move on their own, in time with the tempo.' },
    { id: 'pad', label: 'Gamepad', hint: 'USB or Bluetooth gamepad axes and buttons.' },
    { id: 'gpio', label: 'Buttons (GPIO)', hint: 'Physical buttons wired to the Raspberry Pi.' },
    { id: 'dmx', label: 'Lighting desk (DMX)', hint: 'Channels from a lighting desk over Art-Net or sACN.' },
    { id: 'adc', label: 'Analog knobs', hint: 'Potentiometers and faders on the ADS1115 board.' },
    { id: 'bands', label: 'Sound bands', hint: 'Eight octave bands of the sound and their hits.', advanced: true },
    { id: 'camera', label: 'Camera', hint: 'How much moves in front of the camera, and where.' },
    { id: 'other', label: 'Other', hint: '' },
  ];
  const CAMERA_NAMES = { motion: 'Camera: movement', x: 'Camera: where, left to right', y: 'Camera: where, bottom to top' };
  const BAND_HZ = ['40-80', '80-160', '160-320', '320-640', '640-1.3k', '1.3k-2.6k', '2.6k-5k', '5k-10k'];
  const AUDIO_NAMES = {
    rms: 'Volume', level: 'Volume (level)', bass: 'Bass', mid: 'Mids', high: 'Treble', beat: 'Beat',
    bpm: 'Tempo heard in the sound',
  };

  const SOURCE_RE = /^(midi\.(cc|note)\.\d+\.\d+|midi\.pitch\.\d+|audio\.(rms|level|bass|mid|high|beat|bpm|[bo][1-8])|clock\.(beat|bar|running|bpm|phase\.(1|2|4|8|16))|lfo\.[1-4]|osc\.[a-z0-9_]+(\.[a-z0-9_]+){0,2}|gpio\.\d+|pad\.(a\.(1[0-5]|\d)|b\.(3[01]|[12]?\d))|dmx\.([1-9]\d{0,1}|[1-4]\d\d|50\d|51[0-2])|adc\.[0-7]|camera\.(motion|x|y))$/;
  const isSource = s => typeof s === 'string' && s.length <= 48 && SOURCE_RE.test(s);

  function familyOf(id) {
    const p = String(id || '').split('.');
    if (p[0] === 'audio') return /^[bo][1-8]$/.test(p[1] || '') ? 'bands' : 'audio';
    return FAMILIES.some(f => f.id === p[0]) && p[0] !== 'bands' && p[0] !== 'other' ? p[0] : 'other';
  }
  const family = id => FAMILIES.find(f => f.id === familyOf(id));

  /* Friendly name of a source: { family, label, short } where label is a plain phrase and short is a compact form. */
  function describe(id) {
    id = String(id || '');
    const p = id.split('.');
    const fam = familyOf(id);
    let label = id;
    switch (p[0]) {
      case 'audio': {
        const m = /^([bo])([1-8])$/.exec(p[1] || '');
        if (m) label = m[1] === 'b' ? 'Sound band ' + m[2] + ' (' + BAND_HZ[m[2] - 1] + ' Hz)' : 'Hit in sound band ' + m[2];
        else label = AUDIO_NAMES[p[1]] || id;
        break;
      }
      case 'midi':
        if (p[1] === 'cc') label = 'MIDI knob ' + p[3] + (p[2] !== '1' ? ' (channel ' + p[2] + ')' : '');
        else if (p[1] === 'note') label = 'MIDI note ' + p[3] + (p[2] !== '1' ? ' (channel ' + p[2] + ')' : '');
        else if (p[1] === 'pitch') label = 'MIDI pitch wheel' + (p[2] !== '1' ? ' (channel ' + p[2] + ')' : '');
        break;
      case 'clock':
        if (p[1] === 'beat') label = 'Beat pulse (tempo)';
        else if (p[1] === 'bar') label = 'Bar pulse (tempo)';
        else if (p[1] === 'running') label = 'Clock running';
        else if (p[1] === 'bpm') label = 'Clock BPM';
        else if (p[1] === 'phase') label = 'Phrase phase, ' + p[2] + (p[2] === '1' ? ' bar' : ' bars');
        break;
      case 'lfo': label = 'Slow wave ' + p[1]; break;
      case 'osc': label = 'OSC /' + p.slice(1).join('/'); break;
      case 'gpio': label = 'Button on pin ' + p[1]; break;
      case 'pad': label = p[1] === 'a' ? 'Gamepad axis ' + p[2] : 'Gamepad button ' + p[2]; break;
      case 'dmx': label = 'DMX channel ' + p[1]; break;
      case 'adc': label = 'Analog knob ' + (Number(p[1]) + 1); break;
      case 'camera': label = CAMERA_NAMES[p[1]] || id; break;
    }
    const f = family(id);
    return { id, family: fam, familyLabel: f ? f.label : 'Other', label };
  }

  /* Sort: family order, then natural order inside the family. */
  function groupSources(ids) {
    const buckets = new Map(FAMILIES.map(f => [f.id, []]));
    for (const id of ids) buckets.get(familyOf(id)).push(id);
    const collator = new Intl.Collator('en', { numeric: true });
    return FAMILIES.map(f => ({ family: f, ids: buckets.get(f.id).sort(collator.compare) })).filter(g => g.ids.length);
  }

  /* ---- one-tap link recipes ---- */
  const RECIPES = [
    { id: 'bass-level', title: 'Bass → Level', source: 'audio.bass', param: 'level', hint: 'Brighter on every kick.' },
    { id: 'beat-pulse', title: 'Beat → Pulse', source: 'audio.beat', param: 'pulse', response: { release: 250 }, hint: 'The 3D object throbs with the beat.' },
    { id: 'treble-hue', title: 'Treble → Hue', source: 'audio.high', param: 'hue', hint: 'Colours shift with the high notes.' },
    { id: 'mids-glow', title: 'Mids → Glow', source: 'audio.mid', param: 'bloom', hint: 'A glow that follows voices and synths.' },
    { id: 'wave-speed', title: 'Slow wave → Speed', source: 'lfo.1', param: 'speed', low: 0.3, high: 1.5, needsLfo: true, hint: 'The motion speeds up and slows down by itself.' },
  ];
  const KNOB_PARAMS = ['mando1', 'mando2', 'mando3', 'mando4'];

  /* The recipes whose control exists in this schema, each with its current state. */
  function recipeStates(bindings, hasParam) {
    return RECIPES.filter(r => hasParam(r.param)).map(r => {
      const b = (bindings || []).find(x => x.param === r.param);
      return Object.assign({}, r, { active: !!b && b.source === r.source, taken: !!b && b.source !== r.source ? b.source : null });
    });
  }

  /* The binding a recipe creates; low/high default to the control's full range. */
  function recipeBinding(recipe, spec) {
    const b = { source: recipe.source, param: recipe.param };
    b.low = recipe.low !== undefined ? recipe.low : (spec && spec.type === 'number' ? spec.min : false);
    b.high = recipe.high !== undefined ? recipe.high : (spec && spec.type === 'number' ? spec.max : true);
    if (recipe.response) b.response = Object.assign({}, recipe.response);
    return b;
  }

  /* ---- bindings ---- */
  const SMOOTHING = [
    { id: 'off', label: 'Off (instant)', attack: 0, release: 0 },
    { id: 'fade', label: 'Fade out (pulses)', attack: 0, release: 250 },
    { id: 'light', label: 'Light', attack: 40, release: 150 },
    { id: 'medium', label: 'Medium', attack: 120, release: 400 },
    { id: 'heavy', label: 'Heavy', attack: 300, release: 900 },
  ];
  function smoothingOf(response) {
    const a = Math.round((response && response.attack) || 0), r = Math.round((response && response.release) || 0);
    const hit = SMOOTHING.find(s => s.attack === a && s.release === r);
    return hit ? hit.id : 'custom';
  }
  /* A response object with only what differs from the defaults (the server drops defaults too). */
  function makeResponse(r) {
    const out = {};
    const th = Math.max(0, Math.min(1, Number(r.threshold) || 0));
    const at = Math.max(0, Math.min(5000, Math.round(Number(r.attack) || 0)));
    const re = Math.max(0, Math.min(5000, Math.round(Number(r.release) || 0)));
    if (th) out.threshold = th;
    if (at) out.attack = at;
    if (re) out.release = re;
    if (['smoothstep', 'square'].includes(r.curve)) out.curve = r.curve;
    return out;
  }
  const invertRange = b => Object.assign({}, b, { low: b.high, high: b.low });
  const isInverted = b => typeof b.low === 'number' && typeof b.high === 'number' && b.low > b.high;

  /* Position 0..1 of a value inside a parameter's range (for the range bar). */
  function norm(value, spec) {
    if (!spec || spec.type !== 'number' || !(spec.max > spec.min)) return 0;
    return Math.max(0, Math.min(1, (value - spec.min) / (spec.max - spec.min)));
  }

  /* Plain sentence for a link: "Bass (Sound) -> Level". */
  function bindingSentence(b, spec) {
    const d = describe(b.source);
    return { from: d.label, fromFamily: d.familyLabel, to: spec ? spec.label : b.param };
  }

  /* ---- triggers ---- */
  const COND = [
    { t: 'rise', label: 'goes up past', kind: 'level' },
    { t: 'above', label: 'is above', kind: 'level' },
    { t: 'fall', label: 'drops below', kind: 'level' },
    { t: 'below', label: 'is below', kind: 'level' },
    { t: 'every', label: 'pulses, every', kind: 'count' },
  ];
  const condOf = t => COND.find(c => c.t === t) || COND[0];
  function condPhrase(c) {
    const meta = condOf(c.type);
    if (c.type === 'every') {
      const n = Math.round(c.n || 1);
      return n === 1 ? 'pulses (every time)' : 'pulses, every ' + n + ' times';
    }
    return meta.label + ' ' + Math.round((c.level == null ? 0.5 : c.level) * 100) + '%';
  }
  /* The signal sequence that makes a rule fire when tested. */
  function testSequence(rule) {
    const c = rule.cond || {};
    if (c.type === 'every') return Array.from({ length: Math.round(c.n || 1) }, () => [0, 1]).flat().slice(0, 128);
    if (c.type === 'fall' || c.type === 'below') return [1, 0];
    return [0, 1];
  }

  /* ---- devices ---- */
  /* How a family looks to the user: off / stopped / waiting / receiving / quiet.  `seen` are the live input ids. */
  function deviceStatus(key, enabled, hubRunning, seen, level) {
    if (!enabled) return { state: 'off', text: 'Off' };
    if (!hubRunning) return { state: 'stopped', text: 'On, but the hub is not running' };
    const prefix = { midi: 'midi.', audio: 'audio.', osc: 'osc.', gpio: 'gpio.', joystick: 'pad.', artnet: 'dmx.', sacn: 'dmx.', adc: 'adc.' }[key];
    if (!prefix) return { state: 'on', text: 'On' };
    const n = seen.filter(s => s.startsWith(prefix)).length;
    if (key === 'audio' && n && level != null && level < 0.02) return { state: 'quiet', text: 'Listening, but the sound is very quiet' };
    if (n) return { state: 'receiving', text: 'Receiving data (' + n + (n === 1 ? ' signal)' : ' signals)') };
    return { state: 'waiting', text: key === 'audio' ? 'No signal: nothing is coming in' : 'On, waiting for the first signal' };
  }

  return {
    FAMILIES, SOURCE_RE, isSource, familyOf, family, describe, groupSources,
    RECIPES, KNOB_PARAMS, recipeStates, recipeBinding,
    SMOOTHING, smoothingOf, makeResponse, invertRange, isInverted, norm, bindingSentence,
    COND, condOf, condPhrase, testSequence, deviceStatus,
  };
})();

if (typeof module !== 'undefined') module.exports = InputsLogic;
