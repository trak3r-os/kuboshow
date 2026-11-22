(function () {
  'use strict';

  var el = App.el;

  // ---------------------------------------------------------------------------
  // CSS
  // ---------------------------------------------------------------------------
  App.addCSS([
    '.lp-wrap{display:flex;flex-direction:column;gap:14px;width:100%}',
    '@media (min-width:820px){.lp-wrap{flex-direction:row;align-items:flex-start}.lp-main{flex:1 1 auto;min-width:0}.lp-side{flex:0 0 320px;width:320px}}',
    '.lp-toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}',
    '.lp-toolbar select{max-width:230px}',
    '.lp-note{width:100%;font-size:11px;color:var(--dim)}',
    '.lp-gridwrap{width:min(100%,520px);margin:0 auto}',
    '.lp-grid{display:grid;grid-template-columns:repeat(9,1fr);gap:4px;width:100%}',
    '.lp-cell{position:relative;aspect-ratio:1/1;border-radius:6px;border:1px solid var(--line);background:var(--panel2);color:var(--text);font-size:10px;line-height:1.1;padding:2px;overflow:hidden;display:flex;align-items:center;justify-content:center;text-align:center;cursor:pointer;box-sizing:border-box}',
    '.lp-cell.round{border-radius:50%;transform:scale(.82)}',
    '.lp-cell .lp-clabel{width:100%;height:100%;display:flex;align-items:center;justify-content:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:1px}',
    '.lp-cell.sel{outline:2px solid var(--accent);outline-offset:1px}',
    '.lp-cell.lit{filter:brightness(1.35)}',
    '.lp-cell .lp-bar{position:absolute;left:20%;right:20%;bottom:14%;height:3px;border-radius:2px;background:currentColor;opacity:.85}',
    '.lp-insp{display:flex;flex-direction:column;gap:10px}',
    '.lp-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}',
    '.lp-row label{font-size:11px;color:var(--dim);min-width:64px}',
    '.lp-row select,.lp-row input{flex:1 1 auto;min-width:0}',
    '.lp-swatches{display:flex;gap:6px;flex-wrap:wrap}',
    '.lp-swatch{width:22px;height:22px;border-radius:50%;border:2px solid var(--line);cursor:pointer;padding:0}',
    '.lp-swatch.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}',
    '.lp-legend{font-size:11px;color:var(--dim);display:flex;flex-direction:column;gap:3px}',
    '.lp-legend b{color:var(--text);font-weight:600}',
    '.lp-hint{font-size:12px;color:var(--dim)}'
  ].join('\n'));

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------
  var draft = null;
  var dirty = false;
  var selected = null;      // source number or null
  var sliderMode = false;   // waiting for second cell to build a slider
  var sliderParam = '';     // param key chosen for the pending slider

  var gridKey = '';         // JSON signature of the grid data
  var inspKey = '';         // JSON signature of the inspector data
  var cellEls = {};         // source -> button element
  var lastInputs = {};      // source -> last seen value (device-assisted select)

  var MODES = ['momentary', 'toggle', 'step', 'set', 'scene'];

  function cfg() {
    if (draft) return draft;
    var s = App.state && App.state.show && App.state.show.launchpad;
    return s || { model: 'mini_mk3', pads: [], sliders: [] };
  }

  function commit(newCfg) {
    draft = newCfg;
    dirty = true;
    refreshGrid();
    refreshInspector();
  }

  function sceneNames() {
    var sc = App.state && App.state.show && App.state.show.scenes;
    return (sc || []).map(function (s) { return s.name; });
  }

  function schema() {
    return (App.state && App.state.schema) || {};
  }

  // ---------------------------------------------------------------------------
  // Grid
  // ---------------------------------------------------------------------------
  function gridSignature() {
    var c = cfg();
    return JSON.stringify({ m: c.model });
  }

  function cellContent(source) {
    var c = cfg();
    var pad = LaunchpadLogic.findPad(c, source);
    var slider = LaunchpadLogic.findSlider(c, source);
    if (slider) {
      return { text: LaunchpadLogic.describe(slider, schema()), color: slider.color, bar: true };
    }
    if (pad) {
      return { text: LaunchpadLogic.describe(pad, schema()), color: pad.color };
    }
    return null;
  }

  function buildGrid() {
    var c = cfg();
    var grid = LaunchpadLogic.grid(c.model);
    var wrap = el('div', { class: 'lp-gridwrap' });
    var gridEl = el('div', { class: 'lp-grid' });
    cellEls = {};

    if (grid) {
      for (var r = 0; r < grid.length; r++) {
        for (var col = 0; col < grid[r].length; col++) {
          var cell = grid[r][col];
          if (!cell) { gridEl.appendChild(el('span', { class: 'lp-gap' })); continue; }
          var btn = el('button', {
            class: 'lp-cell' + (cell.kind === 'pad' ? '' : ' round'),
            type: 'button',
            onclick: (function (src) { return function () { onCellClick(src); }; })(cell.source)
          });
          var label = el('span', { class: 'lp-clabel' }, '');
          btn.appendChild(label);
          if (cell.kind !== 'pad') btn.appendChild(el('span', { class: 'lp-bar' }));
          cellEls[cell.source] = btn;
          gridEl.appendChild(btn);
        }
      }
    }
    wrap.appendChild(gridEl);
    return wrap;
  }

  function paintCell(source) {
    var btn = cellEls[source];
    if (!btn) return;
    var info = cellContent(source);
    var label = btn.querySelector('.lp-clabel');
    var bar = btn.querySelector('.lp-bar');

    if (info) {
      var hex = LaunchpadLogic.CSS_COLOR[info.color] || '#888';
      btn.style.borderColor = hex;
      btn.style.background = hex + '22';
      btn.style.color = 'var(--text)';
      if (bar) { bar.style.background = hex; bar.style.display = ''; }
      label.textContent = info.text || '';
    } else {
      btn.style.borderColor = '';
      btn.style.background = '';
      btn.style.color = '';
      if (bar) { bar.style.background = ''; bar.style.display = 'none'; }
      label.textContent = '';
    }

    // selection outline
    if (source === selected) btn.classList.add('sel');
    else btn.classList.remove('sel');

    // LED mirror
    var lit = App.state && App.state.launchpad && App.state.launchpad.lit;
    var entry = lit ? lit[source] : null;
    if (entry && entry.on) {
      btn.classList.add('lit');
      if (info) {
        var h2 = LaunchpadLogic.CSS_COLOR[info.color] || '#888';
        btn.style.background = h2;
        btn.style.color = '#000';
      } else {
        btn.style.background = 'var(--accent)';
      }
    } else {
      btn.classList.remove('lit');
    }
  }

  function refreshGrid() {
    var sig = gridSignature();
    if (sig !== gridKey) {
      gridKey = sig;
      var old = root.querySelector('.lp-gridwrap');
      var fresh = buildGrid();
      if (old) root.replaceChild(fresh, old);
      else root.appendChild(fresh);
    }
    for (var src in cellEls) paintCell(src);
  }

  // ---------------------------------------------------------------------------
  // Inspector
  // ---------------------------------------------------------------------------
  function paramOptions(params, selectedKey) {
    var groups = {};
    var order = [];
    params.forEach(function (p) {
      var g = p.group || 'General';
      if (!groups[g]) { groups[g] = []; order.push(g); }
      groups[g].push(p);
    });
    var out = [];
    order.forEach(function (g) {
      var opts = groups[g].map(function (p) {
        return el('option', { value: p.key, selected: p.key === selectedKey }, p.label);
      });
      out.push(el('optgroup', { label: g }, opts));
    });
    return out;
  }

  function findParam(key) {
    var s = schema();
    return s[key] || null;
  }

  function valueEditor(param, value, onCommit) {
    // returns an element bound to `value`; onCommit(newVal) called on change
    if (!param) return el('span', { class: 'dim' }, '—');
    if (param.type === 'number') {
      var num = el('input', {
        type: 'number', min: param.min, max: param.max, step: 0.01,
        value: (value == null ? '' : String(value)),
        onchange: function (e) {
          var v = Number(e.target.value);
          if (!isNaN(v)) onCommit(v);
        }
      });
      return num;
    }
    if (param.type === 'bool') {
      var sel = el('select', {
        onchange: function (e) { onCommit(e.target.value === 'true'); }
      }, [
        el('option', { value: 'true', selected: value === true }, 'true'),
        el('option', { value: 'false', selected: value !== true }, 'false')
      ]);
      return sel;
    }
    if (param.type === 'enum') {
      var opts = (param.options || []).map(function (o) {
        return el('option', { value: o, selected: o === value }, o);
      });
      return el('select', { onchange: function (e) { onCommit(e.target.value); } }, opts);
    }
    // text
    return el('input', {
      type: 'text', value: value == null ? '' : String(value),
      onchange: function (e) { onCommit(e.target.value); }
    });
  }

  function buildInspector() {
    var c = cfg();
    var src = selected;
    var box = el('div', { class: 'lp-insp' });

    if (src == null) {
      box.appendChild(el('div', { class: 'lp-hint' }, 'Select a pad on the grid (or press it on the device) to edit it.'));
      return box;
    }

    box.appendChild(el('div', { class: 'mono dim' }, 'source ' + src));

    var slider = LaunchpadLogic.findSlider(c, src);
    var pad = LaunchpadLogic.findPad(c, src);

    // ---- Slider cell ----
    if (slider) {
      box.appendChild(el('div', { class: 'chip' }, 'Slider on ' + (findParam(slider.param) ? findParam(slider.param).label : slider.param)));

      // colour
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Colour'),
        swatchRow(slider.color, function (col) {
          var s2 = LaunchpadLogic.findSlider(c, src);
          if (!s2) return;
          commit(LaunchpadLogic.addSlider(c, s2.param, s2.sources, col));
        })
      ]));

      // label
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Label'),
        el('input', {
          type: 'text', maxlength: 24, value: slider.label || '',
          onchange: function (e) {
            var s2 = LaunchpadLogic.findSlider(c, src);
            if (!s2) return;
            var copy = Object.assign({}, s2); copy.label = e.target.value;
            // rebuild sliders list with updated label via add/remove round-trip
            var idx = c.sliders.indexOf(s2);
            var sliders = c.sliders.slice(); sliders[idx] = copy;
            commit(Object.assign({}, c, { sliders: sliders }));
          }
        })
      ]));

      // parameter select
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Parameter'),
        el('select', { onchange: function (e) {
          var s2 = LaunchpadLogic.findSlider(c, src);
          if (!s2) return;
          commit(LaunchpadLogic.addSlider(c, e.target.value, s2.sources, s2.color));
        } }, paramOptions(LaunchpadLogic.paramsFor(schema(), 'slider'), slider.param))
      ]));

      box.appendChild(el('div', { class: 'lp-row' }, [
        el('button', { class: 'btn', onclick: function () { commit(LaunchpadLogic.removeSlider(c, c.sliders.indexOf(slider))); } }, 'Remove slider')
      ]));
      return box;
    }

    // ---- Pad cell (or empty) ----
    var mode = pad ? pad.mode : 'none';

    // Function select
    var fnOpts = [
      el('option', { value: 'none', selected: mode === 'none' }, 'None'),
      el('option', { value: 'momentary', selected: mode === 'momentary' }, 'Hold (momentary)'),
      el('option', { value: 'toggle', selected: mode === 'toggle' }, 'Toggle'),
      el('option', { value: 'step', selected: mode === 'step' }, 'Step +/−'),
      el('option', { value: 'set', selected: mode === 'set' }, 'Set value'),
      el('option', { value: 'scene', selected: mode === 'scene' }, 'Launch scene'),
      el('option', { value: '__slider__', selected: false }, 'Slider…')
    ];
    box.appendChild(el('div', { class: 'lp-row' }, [
      el('label', {}, 'Function'),
      el('select', { onchange: function (e) { onFunctionChange(e.target.value); } }, fnOpts)
    ]));

    if (sliderMode) {
      box.appendChild(el('div', { class: 'lp-hint' }, 'Slider mode: click two cells in the same row to create a slider.'));
    }

    // Mode-specific fields
    if (mode === 'momentary' || mode === 'toggle') {
      var pkey = pad ? pad.param : '';
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Parameter'),
        el('select', { onchange: function (e) { onParamChange(e.target.value); } }, paramOptions(LaunchpadLogic.paramsFor(schema(), mode), pkey))
      ]));
      var p = findParam(pkey);
      if (p && p.type === 'number') {
        box.appendChild(el('div', { class: 'lp-row' }, [
          el('label', {}, 'On value'),
          valueEditor(p, pad.on != null ? pad.on : p.max, function (v) { editPad({ on: v }); })
        ]));
        box.appendChild(el('div', { class: 'lp-row' }, [
          el('label', {}, 'Off value'),
          valueEditor(p, pad.off != null ? pad.off : p.min, function (v) { editPad({ off: v }); })
        ]));
      }
    } else if (mode === 'step') {
      var sp = pad ? pad.param : '';
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Parameter'),
        el('select', { onchange: function (e) { onParamChange(e.target.value); } }, paramOptions(LaunchpadLogic.paramsFor(schema(), 'step'), sp))
      ]));
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Delta'),
        el('input', {
          type: 'number', step: 0.01, value: pad && pad.delta != null ? String(pad.delta) : '',
          onchange: function (e) {
            var v = Number(e.target.value);
            if (isNaN(v) || v === 0) return;
            onDeltaChange(v);
          }
        })
      ]));
    } else if (mode === 'set') {
      var kp = pad ? pad.param : '';
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Parameter'),
        el('select', { onchange: function (e) { onParamChange(e.target.value); } }, paramOptions(LaunchpadLogic.paramsFor(schema(), 'set'), kp))
      ]));
      var kp2 = findParam(kp);
      if (kp2) {
        box.appendChild(el('div', { class: 'lp-row' }, [
          el('label', {}, 'Value'),
          valueEditor(kp2, pad ? pad.value : (kp2.default != null ? kp2.default : ''), function (v) { onValueChange(v); })
        ]));
      }
    } else if (mode === 'scene') {
      var names = sceneNames();
      var cur = pad ? pad.name : '';
      var sopts = names.map(function (n) { return el('option', { value: n, selected: n === cur }, n); });
      if (cur && names.indexOf(cur) === -1) {
        sopts.push(el('option', { value: cur, selected: true }, cur + ' (missing)'));
      }
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, 'Scene'),
        el('select', { onchange: function (e) { onSceneChange(e.target.value); } }, sopts)
      ]));
      if (!names.length) box.appendChild(el('div', { class: 'lp-hint' }, 'No scenes yet: save one in the Scenes panel first.'));
    }

    // Colour swatches
    box.appendChild(el('div', { class: 'lp-row' }, [
      el('label', {}, 'Colour'),
      swatchRow(pad ? pad.color : 'red', function (col) { onColorChange(col); })
    ]));

    // Label
    box.appendChild(el('div', { class: 'lp-row' }, [
      el('label', {}, 'Label'),
      el('input', {
        type: 'text', maxlength: 24, value: pad ? (pad.label || '') : '',
        onchange: function (e) { onLabelChange(e.target.value); }
      })
    ]));

    // Remove pad
    box.appendChild(el('div', { class: 'lp-row' }, [
      el('button', { class: 'btn', onclick: function () { commit(LaunchpadLogic.removePad(c, src)); } }, 'Remove pad')
    ]));

    return box;
  }

  function swatchRow(current, onPick) {
    var row = el('div', { class: 'lp-swatches' });
    LaunchpadLogic.COLORS.forEach(function (name) {
      var hex = LaunchpadLogic.CSS_COLOR[name] || '#888';
      row.appendChild(el('button', {
        class: 'lp-swatch' + (name === current ? ' on' : ''),
        type: 'button',
        title: name,
        style: { background: hex },
        onclick: (function (n) { return function () { onPick(n); }; })(name)
      }));
    });
    return row;
  }

  // ---- pad edit handlers (operate on current draft) ----
  function currentPad() { return LaunchpadLogic.findPad(cfg(), selected); }

  function onFunctionChange(fn) {
    var c = cfg();
    if (fn === '__slider__') { sliderMode = true; refreshInspector(); return; }
    sliderMode = false;
    if (fn === 'none') { commit(LaunchpadLogic.removePad(c, selected)); return; }
    var old = currentPad();
    var fresh = LaunchpadLogic.defaultPad(selected, schema(), fn, sceneNames());
    if (old) { fresh.color = old.color || fresh.color; fresh.label = old.label || ''; }
    commit(LaunchpadLogic.setPad(c, fresh));
  }

  // Merge a patch into the selected pad and keep the rest of its settings.
  function editPad(patch, drop) {
    var pad = currentPad();
    if (!pad) return;
    var next = Object.assign({}, pad, patch);
    (drop || []).forEach(function (k) { delete next[k]; });
    commit(LaunchpadLogic.setPad(cfg(), next));
  }

  function onParamChange(key) {
    var pad = currentPad();
    if (!pad) return;
    var def = schema()[key] || {};
    var patch = { param: key };
    if (pad.mode === 'step') patch.delta = Math.round(0.1 * ((def.max || 1) - (def.min || 0)) * 1000) / 1000 || 0.1;
    if (pad.mode === 'set') patch.value = def.default;
    editPad(patch, ['on', 'off']);
  }
  function onValueChange(v) { editPad({ value: v }); }
  function onDeltaChange(v) { editPad({ delta: v }); }
  function onSceneChange(name) { editPad({ name: name }); }
  function onColorChange(col) { editPad({ color: col }); }
  function onLabelChange(label) { editPad({ label: label }); }

  function refreshInspector() {
    var sig = JSON.stringify({
      sel: selected,
      mode: sliderMode,
      sp: sliderParam,
      pad: currentPad(),
      slider: LaunchpadLogic.findSlider(cfg(), selected),
      schema: schema(),
      scenes: sceneNames()
    });
    if (sig === inspKey) return;
    inspKey = sig;
    var old = root.querySelector('.lp-insp');
    var fresh = buildInspector();
    if (old) old.replaceWith(fresh);
    else inspHost.appendChild(fresh);
  }

  // ---------------------------------------------------------------------------
  // Cell click / slider creation
  // ---------------------------------------------------------------------------
  function onCellClick(src) {
    if (sliderMode) {
      var c = cfg();
      var grid = LaunchpadLogic.grid(c.model);
      var rowA = null, colA = null, rowB = null, colB = null;
      for (var r = 0; r < grid.length; r++) {
        for (var col = 0; col < grid[r].length; col++) {
          if (grid[r][col] && grid[r][col].source === selected) { rowA = r; colA = col; }
          if (grid[r][col] && grid[r][col].source === src) { rowB = r; colB = col; }
        }
      }
      if (rowA == null || rowB == null || rowA !== rowB) {
        App.toast('Pick two cells in the same row', 'bad');
        return;
      }
      var lo = Math.min(colA, colB), hi = Math.max(colA, colB);
      if (hi - lo < 1) { App.toast('Need at least 2 cells', 'bad'); return; }
      var param = sliderParam || (LaunchpadLogic.paramsFor(schema(), 'slider')[0] || {}).key;
      if (!param) { App.toast('No parameter available', 'bad'); return; }
      var sources = LaunchpadLogic.rowSources(c.model, rowA, lo, hi);
      commit(LaunchpadLogic.addSlider(c, param, sources, 'red'));
      sliderMode = false;
      selected = src;
      return;
    }
    selected = src;
    refreshGrid();
    refreshInspector();
  }

  // ---------------------------------------------------------------------------
  // Device-assisted selection (best effort)
  // ---------------------------------------------------------------------------
  function pollInputs() {
    try {
      var inputs = App.state && App.state.inputs;
      if (!inputs) return;
      var c = cfg();
      var grid = LaunchpadLogic.grid(c.model);
      if (!grid) return;
      var sources = [];
      for (var r = 0; r < grid.length; r++) {
        for (var col = 0; col < grid[r].length; col++) if (grid[r][col]) sources.push(grid[r][col].source);
      }
      sources.forEach(function (src) {
        var key = 'midi.note.1.' + src;
        var v = inputs[key];
        var now = (typeof v === 'number' && v > 0) ? 1 : 0;
        var prev = lastInputs[src] || 0;
        if (now === 1 && prev === 0) {
          selected = src;
          refreshGrid();
          refreshInspector();
        }
        lastInputs[src] = now;
      });
    } catch (e) { /* never break rendering */ }
  }

  // ---------------------------------------------------------------------------
  // Panel lifecycle
  // ---------------------------------------------------------------------------
  var root = null;
  var inspHost = null;

  function init(r) {
    root = r;
    draft = cfg();
    dirty = false;

    var wrap = el('div', { class: 'lp-wrap' });

    // Toolbar card
    var modelSel = el('select', {
      onchange: function (e) {
        var c = cfg();
        commit(Object.assign({}, c, { model: e.target.value }));
        App.toast('Changing the model changes the pad addresses: re-check the mapping', 'ok');
      }
    }, [
      el('option', { value: 'mini_mk3' }, 'Launchpad Mini MK3'),
      el('option', { value: 'mini_legacy' }, 'Launchpad Mini MK1/MK2 (legacy)')
    ]);

    var saveBtn = el('button', { class: 'btn pri', onclick: function () {
      App.launchpad(draft).then(function (res) {
        if (res) { dirty = false; refreshGrid(); refreshInspector(); }
      });
    } }, 'Save');

    var toolbar = el('div', { class: 'card lp-toolbar' }, [
      modelSel,
      saveBtn,
      el('button', { class: 'btn', onclick: function () { draft = cfg(); dirty = false; selected = null; sliderMode = false; refreshGrid(); refreshInspector(); } }, 'Revert'),
      el('button', { class: 'btn', onclick: function () {
        if (!confirm('Clear all pads and sliders?')) return;
        commit({ model: cfg().model, pads: [], sliders: [] });
      } }, 'Clear all'),
      el('div', { class: 'lp-note' }, 'Press a pad on the device to select it')
    ]);

    // Main column: grid + legend
    var main = el('div', { class: 'lp-main' });
    var legend = el('div', { class: 'card lp-legend' }, [
      el('div', {}, [el('b', {}, 'Hold'), ' — momentary: value while pressed, reverts on release.']),
      el('div', {}, [el('b', {}, 'Toggle'), ' — flip the parameter between two values.']),
      el('div', {}, [el('b', {}, 'Step +/−'), ' — nudge a numeric parameter by a delta.']),
      el('div', {}, [el('b', {}, 'Set value'), ' — set the parameter to a fixed value.']),
      el('div', {}, [el('b', {}, 'Launch scene'), ' — trigger a named scene.']),
      el('div', {}, [el('b', {}, 'Slider'), ' — a row of pads acting as one fader.']),
      el('div', {}, 'Unverified on real hardware: the Mini MK3 exposes two MIDI ports; pick the output port in Devices.')
    ]);

    // Side column: inspector
    inspHost = el('div', { class: 'card' });
    var side = el('div', { class: 'lp-side' }, [inspHost]);

    wrap.appendChild(toolbar);
    wrap.appendChild(main);
    wrap.appendChild(side);
    r.appendChild(wrap);

    // initial paint
    refreshGrid();
    refreshInspector();

    // keep toolbar model select in sync + save disabled state on render via closure
    root._modelSel = modelSel;
    root._saveBtn = saveBtn;
  }

  function render() {
    if (!root) return;

    // Sync draft when server config changes and we are not dirty
    var server = App.state && App.state.show && App.state.show.launchpad;
    var serverCfg = server || { model: 'mini_mk3', pads: [], sliders: [] };
    if (!dirty && JSON.stringify(serverCfg) !== JSON.stringify(draft)) {
      draft = serverCfg;
      gridKey = ''; inspKey = '';
    }

    // toolbar sync
    if (root._modelSel) root._modelSel.value = cfg().model;
    if (root._saveBtn) root._saveBtn.disabled = !dirty;

    refreshGrid();
    refreshInspector();
    pollInputs();
  }

  App.panel({ id: 'launchpad', title: 'Launchpad', order: 20, init: init, render: render });
})();
