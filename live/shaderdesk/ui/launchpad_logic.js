'use strict';

const LaunchpadLogic = (() => {

  const COLORS = ['white', 'red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'violet', 'pink'];

  const CSS_COLOR = {
    white: '#e8e8e8',
    red: '#ff3b30',
    orange: '#ff9500',
    yellow: '#ffcc00',
    green: '#34c759',
    cyan: '#00c7be',
    blue: '#007aff',
    violet: '#af52de',
    pink: '#ff2d55'
  };

  function grid(model) {
    const rows = [];
    for (let r = 0; r < 9; r++) {
      const row = [];
      for (let c = 0; c < 9; c++) {
        if (r === 0 && c === 8) {
          row.push(null);
          continue;
        }
        let source;
        let kind;
        if (r === 0) {
          kind = 'top';
          source = model === 'mini_mk3'
            ? 'midi.cc.1.' + (91 + c)
            : 'midi.cc.1.' + (104 + c);
        } else if (c === 8) {
          kind = 'side';
          source = model === 'mini_mk3'
            ? 'midi.cc.1.' + ((9 - r) * 10 + 9)
            : 'midi.note.1.' + (8 + 16 * (r - 1));
        } else {
          kind = 'pad';
          source = model === 'mini_mk3'
            ? 'midi.note.1.' + ((9 - r) * 10 + c + 1)
            : 'midi.note.1.' + (16 * (r - 1) + c);
        }
        row.push({ source, kind, row: r, col: c });
      }
      rows.push(row);
    }
    return rows;
  }

  function findPad(cfg, source) {
    for (const p of cfg.pads) {
      if (p.source === source) return p;
    }
    return null;
  }

  function findSlider(cfg, source) {
    for (const s of cfg.sliders) {
      if (s.sources.indexOf(source) !== -1) return s;
    }
    return null;
  }

  function cloneCfg(cfg) {
    return {
      model: cfg.model,
      pads: cfg.pads.map(p => Object.assign({}, p)),
      sliders: cfg.sliders.map(s => Object.assign({}, s, { sources: s.sources.slice() }))
    };
  }

  function setPad(cfg, pad) {
    const next = cloneCfg(cfg);

    // A pad dropped on a slider cell dissolves that slider (a slider with a hole would map wrongly).
    const sl = findSlider(next, pad.source);
    if (sl) next.sliders = next.sliders.filter(s => s !== sl);

    // Replace existing pad with same source, or append.
    const idx = next.pads.findIndex(p => p.source === pad.source);
    const copy = Object.assign({}, pad);
    if (idx !== -1) {
      next.pads[idx] = copy;
    } else {
      next.pads.push(copy);
    }
    return next;
  }

  function removePad(cfg, source) {
    const next = cloneCfg(cfg);
    next.pads = next.pads.filter(p => p.source !== source);
    return next;
  }

  function addSlider(cfg, param, sources, color, extra) {
    const next = cloneCfg(cfg);
    const srcSet = new Set(sources);

    // Take sources away from pads.
    next.pads = next.pads.filter(p => !srcSet.has(p.source));

    // Take sources away from other sliders.
    const keptSliders = [];
    for (const s of next.sliders) {
      const remaining = s.sources.filter(x => !srcSet.has(x));
      if (remaining.length >= 2) {
        s.sources = remaining;
        keptSliders.push(s);
      }
    }
    next.sliders = keptSliders;

    next.sliders.push(Object.assign({ label: '' }, extra, {
      param,
      sources: sources.slice(),
      color
    }));
    return next;
  }

  function removeSlider(cfg, index) {
    const next = cloneCfg(cfg);
    if (index >= 0 && index < next.sliders.length) {
      next.sliders.splice(index, 1);
    }
    return next;
  }

  function rowSources(model, row, fromCol, toCol) {
    const g = grid(model);
    const out = [];
    const step = fromCol <= toCol ? 1 : -1;
    for (let c = fromCol; c !== toCol + step; c += step) {
      const cell = g[row][c];
      if (cell) out.push(cell.source);
    }
    return out;
  }

  function paramsFor(schema, mode) {
    const result = [];
    for (const key of Object.keys(schema)) {
      const def = schema[key];
      let allowed = false;
      if (mode === 'step' || mode === 'slider') {
        allowed = def.type === 'number';
      } else if (mode === 'toggle' || mode === 'momentary') {
        allowed = def.type === 'number' || def.type === 'bool';
      } else if (mode === 'set') {
        allowed = def.type === 'number' || def.type === 'bool' || def.type === 'enum';
      } else if (mode === 'scene') {
        allowed = false;
      }
      if (allowed) {
        result.push({
          key,
          label: def.label,
          group: def.group,
          type: def.type,
          min: def.min,
          max: def.max,
          options: def.options,
          default: def.default
        });
      }
    }
    return result;
  }

  function defaultPad(source, schema, mode, sceneNames = []) {
    const pad = { source, mode };
    if (mode === 'play') {
      pad.command = { action: 'next' };
    } else if (mode === 'scene') {
      pad.name = sceneNames.length ? sceneNames[0] : '';
    } else {
      const params = paramsFor(schema, mode);
      const first = params[0];
      pad.param = first ? first.key : '';
      if (mode === 'step') {
        const def = schema[pad.param];
        const delta = 0.1 * (def.max - def.min);
        pad.delta = Math.round(delta * 1000) / 1000;
      } else if (mode === 'set') {
        pad.value = first ? first.default : undefined;
      }
    }
    pad.color = 'green';
    pad.label = '';
    return pad;
  }

  function retarget(pad, mode, schema, sceneNames) {
    const fresh = defaultPad(pad.source, schema, mode, sceneNames);
    fresh.color = pad.color;
    fresh.label = pad.label;
    return fresh;
  }

  function formatDelta(delta) {
    let s = String(delta);
    if (s.indexOf('.') !== -1) {
      s = s.replace(/0+$/, '').replace(/\.$/, '');
    }
    if (delta >= 0) return '+' + s;
    return s;
  }

  function describe(padOrSlider, schema) {
    if (padOrSlider.label && padOrSlider.label.length > 0) {
      return padOrSlider.label;
    }
    if (padOrSlider.sources) {
      const def = schema[padOrSlider.param];
      const label = def ? def.label : padOrSlider.param;
      return 'Slider ' + label;
    }
    const mode = padOrSlider.mode;
    if (mode === 'play') {
      return commandName(padOrSlider.command);
    }
    if (mode === 'scene') {
      return 'Scene ' + (padOrSlider.name || '');
    }
    const def = schema[padOrSlider.param];
    const label = def ? def.label : padOrSlider.param;
    if (mode === 'toggle') return 'Toggle ' + label;
    if (mode === 'momentary') return 'Hold ' + label;
    if (mode === 'step') return label + ' ' + formatDelta(padOrSlider.delta);
    if (mode === 'set') return label + ' = ' + padOrSlider.value;
    return label;
  }

  const DEVICE_MODELS = { mini_mk3: 'mini_mk3', x: 'mini_mk3', pro_mk3: 'mini_mk3', mini_legacy: 'mini_legacy' };

  const ACTIONS = [
    { id: 'look', name: 'Launch a look' },
    { id: 'hit', name: 'Effect while held' },
    { id: 'next', name: 'Next look' },
    { id: 'surprise', name: 'Surprise' },
    { id: 'autopilot', name: 'Autopilot' },
    { id: 'music', name: 'Move with the music' },
    { id: 'tap', name: 'Tap tempo' }
  ];

  /* The name of what a "play" pad does; `catalog` (looks, moods, hits) gives the real names when it is known. */
  function commandName(command, catalog) {
    if (!command) return '';
    const named = (list, id) => {
      const found = ((catalog || {})[list] || []).find(x => x.id === id);
      return found ? found.name : id;
    };
    if (command.action === 'look') return named('looks', command.id);
    if (command.action === 'hit') return named('hits', command.id);
    if (command.action === 'autopilot' && command.mood) {
      return 'Auto ' + (command.mood === 'all' ? 'all' : named('moods', command.mood));
    }
    const action = ACTIONS.find(a => a.id === command.action);
    return action ? action.name : command.action;
  }

  function withCommand(command, catalog) {
    const out = { action: command.action };
    const first = list => (((catalog || {})[list] || [])[0] || {}).id;
    if (command.action === 'look') out.id = command.id || first('looks');
    if (command.action === 'hit') out.id = command.id || first('hits');
    if (command.action === 'autopilot' && command.mood) out.mood = command.mood;
    return out;
  }

  /* What a cell of a slider stands for: the value it sets. */
  function sliderCell(slider, index, schema) {
    const def = schema[slider.param] || { min: 0, max: 1, label: slider.param };
    const low = slider.low != null ? slider.low : def.min;
    const high = slider.high != null ? slider.high : def.max;
    const value = low + (high - low) * index / (slider.sources.length - 1);
    if (slider.param === 'speed') return Math.round(value * 100) / 100 + '\u00d7';
    const name = slider.label || def.label;
    return name + ' ' + (index + 1);
  }

  /* The same map on the other model: a pad keeps its place on the grid. */
  function convert(cfg, model) {
    if (cfg.model === model) return cloneCfg(cfg);
    const from = grid(cfg.model).flat(), to = grid(model).flat();
    const moved = new Map(from.map((cell, i) => cell && [cell.source, to[i].source]).filter(Boolean));
    const move = source => moved.get(source) || source;
    const next = cloneCfg(cfg);
    next.model = model;
    next.pads.forEach(p => { p.source = move(p.source); });
    next.sliders.forEach(sl => { sl.sources = sl.sources.map(move); });
    return next;
  }

  /* Ready-made knob layouts, only for controllers whose factory CC numbers are published (all channel 1):
     - nanoKONTROL2 (CC mode): knobs CC 16-23, sliders CC 0-7.
     - APC mini mk2 (Akai communication protocol v1.0): faders 1-9 are CC 48-56. */
  const KNOB_PROFILES = [
    { id: 'nanokontrol2', name: 'Korg nanoKONTROL2', match: /nanokontrol2/i, hint: 'the eight knobs',
      knobs: { 16: 'hue', 17: 'speed', 18: 'level', 19: 'mando1', 20: 'mando2', 21: 'mando3', 22: 'mando4', 23: 'mix' } },
    { id: 'apcmini2', name: 'Akai APC mini mk2', match: /apc ?mini mk2/i, hint: 'faders 1-7 and the master fader',
      knobs: { 48: 'hue', 49: 'speed', 50: 'mando1', 51: 'mando2', 52: 'mando3', 53: 'mando4', 54: 'mix', 56: 'level' } }
  ];
  const KNOB_RANGES = { speed: [0, 2] };      // the whole -3..3 makes a knob hard to set

  /* The show's bindings with a profile applied: it takes over its own sources and parameters only. */
  function applyProfile(bindings, profile, schema) {
    const added = [];
    for (const [cc, param] of Object.entries(profile.knobs)) {
      const def = schema[param];
      if (!def) continue;
      const [low, high] = KNOB_RANGES[param] || [def.min, def.max];
      added.push({ source: 'midi.cc.1.' + cc, param, low, high });
    }
    const sources = new Set(added.map(b => b.source)), params = new Set(added.map(b => b.param));
    return (bindings || []).filter(b => !sources.has(b.source) && !params.has(b.param)).concat(added);
  }

  return {
    ACTIONS,
    DEVICE_MODELS,
    KNOB_PROFILES,
    applyProfile,
    commandName,
    withCommand,
    sliderCell,
    convert,
    grid,
    findPad,
    findSlider,
    setPad,
    removePad,
    addSlider,
    removeSlider,
    rowSources,
    paramsFor,
    defaultPad,
    retarget,
    describe,
    COLORS,
    CSS_COLOR
  };
})();

if (typeof module !== 'undefined') module.exports = LaunchpadLogic;
