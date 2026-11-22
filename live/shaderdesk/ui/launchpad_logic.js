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

  function addSlider(cfg, param, sources, color) {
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

    next.sliders.push({
      param,
      sources: sources.slice(),
      color,
      label: ''
    });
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
    if (mode === 'scene') {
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

  return {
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
