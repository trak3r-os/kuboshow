(function () {
  'use strict';

  var el = App.el;

  // ---------------------------------------------------------------------------
  // CSS
  // ---------------------------------------------------------------------------
  App.addCSS([
    '.lp-wrap{display:flex;flex-direction:column;gap:12px;width:100%}',
    '@media (min-width:980px){.lp-body{display:flex;gap:14px;align-items:flex-start}.lp-main{flex:1 1 auto;min-width:0}.lp-side{flex:0 0 320px;width:320px}}',
    '.lp-body,.lp-main{display:flex;flex-direction:column;gap:12px}',
    '@media (min-width:980px){.lp-body{flex-direction:row}}',
    '.lp-status{display:flex;align-items:center;gap:12px;flex-wrap:wrap}',
    '.lp-dot{width:12px;height:12px;border-radius:50%;background:var(--dim);flex:none}',
    '.lp-dot.ok{background:var(--ok);box-shadow:0 0 12px var(--ok)}',
    '.lp-dot.warn{background:var(--warn)}',
    '.lp-stext{flex:1 1 220px;min-width:0}',
    '.lp-stext b{display:block;font-size:var(--t15)}',
    '.lp-stext span{font-size:calc(12.5px*var(--fs));color:var(--dim)}',
    '.lp-toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}',
    '.lp-toolbar select{max-width:230px}',
    '.lp-toolbar .lp-modes{display:flex}',
    '.lp-modes .btn{border-radius:0}.lp-modes .btn:first-child{border-radius:var(--r-sm) 0 0 8px}.lp-modes .btn:last-child{border-radius:0 8px 8px 0}',
    '.lp-modes .btn[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink);font-weight:700}',
    '.lp-gridwrap{width:min(100%,640px,100vh - 250px);min-width:min(100%,360px);margin:0 auto}',
    '.lp-grid{display:grid;grid-template-columns:repeat(9,minmax(0,1fr));gap:clamp(2px,.6vw,6px);padding:clamp(3px,1vw,12px);border-radius:var(--r);background:#05070a;border:1px solid var(--line)}',
    '.lp-cell{position:relative;aspect-ratio:1/1;min-width:0;border-radius:var(--r-xs);border:1px solid var(--line);background:var(--panel2);color:var(--text);font:600 clamp(8.5px,1vw,10px)/1.12 var(--ui-font);padding:1px;overflow:hidden;display:flex;align-items:center;justify-content:center;text-align:center;cursor:pointer;box-sizing:border-box;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none;-webkit-tap-highlight-color:transparent}',
    '.lp-play .lp-cell{touch-action:none}',
    '.lp-cell.round{border-radius:50%;transform:scale(.94);font-size:clamp(7.5px,.85vw,10px)}',
    '.lp-clabel{max-width:100%;overflow:hidden;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3}',
    '.lp-cell.mapped{border-color:color-mix(in srgb,var(--c) 60%,#000);background:color-mix(in srgb,var(--c) 17%,var(--panel2))}',
    '.lp-cell.lit{background:var(--c);border-color:var(--c);color:#05070a;box-shadow:0 0 10px color-mix(in srgb,var(--c) 70%,transparent)}',
    '.lp-cell.pulse{animation:lp-pulse 1s ease-in-out infinite;z-index:1}',
    '@keyframes lp-pulse{0%,100%{box-shadow:0 0 3px var(--c);filter:brightness(.75)}50%{box-shadow:0 0 18px 3px var(--c);filter:brightness(1.3)}}',
    '@media (prefers-reduced-motion:reduce){.lp-cell.pulse{animation:none;outline:2px solid #fff}}',
    '.lp-cell.down{transform:scale(.9);filter:brightness(1.5)}',
    '.lp-cell.round.down{transform:scale(.84)}',
    '.lp-cell.sel{outline:2px solid var(--accent);outline-offset:1px}',
    '.lp-insp{display:flex;flex-direction:column;gap:10px}',
    '.lp-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}',
    '.lp-row label{font-size:var(--t11);color:var(--dim);min-width:64px}',
    '.lp-row select,.lp-row input{flex:1 1 auto;min-width:0}',
    '.lp-swatches{display:flex;gap:6px;flex-wrap:wrap}',
    '.lp-swatch{width:28px;height:28px;border-radius:50%;border:2px solid var(--line);cursor:pointer;padding:0}',
    '.lp-swatch.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}',
    '.lp-legend{font-size:var(--t12);color:var(--dim);display:flex;flex-direction:column;gap:4px}',
    '.lp-legend b{color:var(--text);font-weight:600}',
    '.lp-hint{font-size:var(--t12);color:var(--dim)}',
    '@media (max-width:520px){.lp-gridwrap{width:calc(100% + 16px);margin:0 -8px}.lp-grid{gap:2px;padding:3px}.lp-cell{font-size:max(7.5px,calc(8px*var(--fs)));letter-spacing:-.2px;padding:0}.lp-cell.round{transform:none;font-size:max(7px,calc(7.5px*var(--fs)))}.lp-cell.down{transform:scale(.9)}}'
  ].join('\n'));

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------
  var draft = null;
  var dirty = false;
  var editing = false;      // false: the grid is a virtual Launchpad
  var status = null;        // POST /api/pads: the plugged device, the map in use, names of looks
  var statusError = '';
  var midiOff = false;
  var lastPoll = 0, lastHub = 0;
  var held = {};            // source -> true while a finger or key is down on it
  var sending = Promise.resolve();
  var selected = null;      // source number or null
  var sliderMode = false;   // waiting for second cell to build a slider
  var sliderParam = '';     // param key chosen for the pending slider

  var gridKey = '';         // JSON signature of the grid data
  var inspKey = '';         // JSON signature of the inspector data
  var cellEls = {};         // source -> button element
  var lastInputs = {};      // source -> last seen value (device-assisted select)

  var NO_MAP = { model: 'mini_mk3', pads: [], sliders: [] };

  /* The show's own map, else the default one the desk is using for the plugged device. */
  function serverCfg() {
    var own = App.state && App.state.show && App.state.show.launchpad;
    return own || (status && status.config) || NO_MAP;
  }

  function cfg() { return draft || serverCfg(); }

  function catalog() { return (status && status.catalog) || {}; }

  function commit(newCfg) {
    draft = newCfg;
    dirty = true;
    render();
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
    return cfg().model + (editing ? ':edit' : ':play');
  }

  function cellContent(source) {
    var c = cfg();
    var pad = LaunchpadLogic.findPad(c, source);
    var slider = LaunchpadLogic.findSlider(c, source);
    if (slider) {
      return { text: LaunchpadLogic.sliderCell(slider, slider.sources.indexOf(source), schema()), color: slider.color };
    }
    if (pad) {
      var text = pad.label || (pad.mode === 'play' ? LaunchpadLogic.commandName(pad.command, catalog()) : LaunchpadLogic.describe(pad, schema()));
      return { text: text, color: pad.color };
    }
    return null;
  }

  /* One request at a time, in order: a release must never overtake its press. */
  function send(source, value) {
    sending = sending.then(function () { return App.input(source, value); }).catch(function () {});
  }

  function press(source) {
    if (held[source] || !cellContent(source)) return;
    held[source] = true;
    if (cellEls[source]) cellEls[source].classList.add('down');
    send(source, 1);
  }

  function release(source) {
    if (!held[source]) return;
    delete held[source];
    if (cellEls[source]) cellEls[source].classList.remove('down');
    send(source, 0);
  }

  function releaseAll() { Object.keys(held).forEach(release); }

  function cellHandlers(source) {
    if (editing) return { onclick: function () { onCellClick(source); } };
    var key = function (e) { return e.key === 'Enter' || e.key === ' '; };
    return {
      onpointerdown: function (e) {
        if (e.button) return;
        e.preventDefault();
        try { e.currentTarget.setPointerCapture(e.pointerId); } catch (x) { /* the release still arrives by bubbling */ }
        press(source);
      },
      onpointerup: function () { release(source); },
      onpointercancel: function () { release(source); },
      onlostpointercapture: function () { release(source); },
      onkeydown: function (e) { if (key(e)) { e.preventDefault(); e.stopPropagation(); if (!e.repeat) press(source); } },
      onkeyup: function (e) { if (key(e)) { e.preventDefault(); release(source); } },
      onblur: function () { release(source); },
      oncontextmenu: function (e) { e.preventDefault(); }      // a long press on a phone holds the pad
    };
  }

  function buildGrid() {
    var grid = LaunchpadLogic.grid(cfg().model);
    var gridEl = el('div', { class: 'lp-grid' });
    releaseAll();
    cellEls = {};
    grid.forEach(function (row) {
      row.forEach(function (cell) {
        if (!cell) { gridEl.appendChild(el('span', { class: 'lp-gap' })); return; }
        var btn = el('button', Object.assign({
          class: 'lp-cell' + (cell.kind === 'pad' ? '' : ' round'), type: 'button'
        }, cellHandlers(cell.source)), el('span', { class: 'lp-clabel' }));
        cellEls[cell.source] = btn;
        gridEl.appendChild(btn);
      });
    });
    return el('div', { class: 'lp-gridwrap' + (editing ? '' : ' lp-play') }, gridEl);
  }

  function paintCell(source) {
    var btn = cellEls[source];
    if (!btn) return;
    var info = cellContent(source);
    var label = btn.firstChild;
    var text = info ? info.text : '';
    if (label.textContent !== text) label.textContent = text;
    var name = text || 'Empty pad';
    if (btn.title !== name) { btn.title = name; btn.setAttribute('aria-label', name); }

    var color = info ? LaunchpadLogic.CSS_COLOR[info.color] || '#888' : '';
    if (btn.lpColor !== color) { btn.lpColor = color; btn.style.setProperty('--c', color || 'transparent'); }
    btn.classList.toggle('mapped', !!info);
    btn.classList.toggle('sel', editing && source === selected);

    var lit = App.state && App.state.launchpad && App.state.launchpad.lit;
    var entry = info && lit ? lit[source] : null;
    btn.classList.toggle('lit', !!(entry && entry.on));
    btn.classList.toggle('pulse', !!(entry && entry.pulse));
  }

  function refreshGrid() {
    var sig = gridSignature();
    if (sig !== gridKey) {
      gridKey = sig;
      var old = root.querySelector('.lp-gridwrap');
      var fresh = buildGrid();
      if (old) old.replaceWith(fresh);
      else mainHost.prepend(fresh);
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
          commit(LaunchpadLogic.addSlider(c, s2.param, s2.sources, col, s2));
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
          commit(LaunchpadLogic.addSlider(c, e.target.value, s2.sources, s2.color, { label: '' }));
        } }, paramOptions(LaunchpadLogic.paramsFor(schema(), 'slider'), slider.param))
      ]));

      var spec = findParam(slider.param);
      if (spec) {
        [['low', 'First pad', spec.min], ['high', 'Last pad', spec.max]].forEach(function (end) {
          box.appendChild(el('div', { class: 'lp-row' }, [
            el('label', {}, end[1]),
            valueEditor(spec, slider[end[0]] != null ? slider[end[0]] : end[2], function (v) {
              var patch = {}; patch[end[0]] = v;
              commit(LaunchpadLogic.addSlider(c, slider.param, slider.sources, slider.color, Object.assign({}, slider, patch)));
            })
          ]));
        });
      }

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
      el('option', { value: 'play', selected: mode === 'play' }, 'Look, effect or autopilot'),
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
    if (mode === 'play') {
      appendCommandFields(box, pad.command);
    } else if (mode === 'momentary' || mode === 'toggle') {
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

    // Color swatches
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

  function appendCommandFields(box, command) {
    var names = catalog();
    var row = function (title, value, options, key) {
      box.appendChild(el('div', { class: 'lp-row' }, [
        el('label', {}, title),
        el('select', { onchange: function (e) {
          var next = Object.assign({}, command);
          if (e.target.value) next[key] = e.target.value; else delete next[key];
          onCommandChange(next);
        } }, options.map(function (o) { return el('option', { value: o.id, selected: o.id === value }, o.name); }))
      ]));
    };
    row('Does', command.action, LaunchpadLogic.ACTIONS, 'action');
    if (command.action === 'look') row('Look', command.id, names.looks || [{ id: command.id, name: command.id }], 'id');
    if (command.action === 'hit') row('Effect', command.id, names.hits || [{ id: command.id, name: command.id }], 'id');
    if (command.action === 'autopilot') {
      row('Mood', command.mood || '', [{ id: '', name: 'As it is (on / off)' }, { id: 'all', name: 'All' }].concat(names.moods || []), 'mood');
    }
  }

  function onCommandChange(command) {
    var next = LaunchpadLogic.withCommand(command, catalog());
    var patch = { command: next, label: LaunchpadLogic.commandName(next, catalog()).slice(0, 24) };
    editPad(patch);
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
      names: !!(status && status.catalog),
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
        var v = inputs[src];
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
  // Device status
  // ---------------------------------------------------------------------------
  function poll() {
    var now = Date.now();
    if (now - lastPoll < 1000) return;
    lastPoll = now;
    // Not App.post: a page that only looks must not be asked for the operator token every second.
    fetch('/api/pads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"full":true}' })
      .then(function (r) {
        statusError = r.ok ? '' : r.status === 401 ? 'locked' : 'unavailable';
        return r.ok ? r.json() : null;
      })
      .then(function (j) { if (j) status = j; render(); })
      .catch(function () {});
    if (status && !status.device && now - lastHub > 5000) {
      lastHub = now;
      fetch('/api/hub').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        midiOff = !!(j && j.config && !j.config.midi.enabled);
      }).catch(function () {});
    }
  }

  function statusWords() {
    var none = 'The pads below work as a virtual Launchpad.';
    if (!status) {
      return statusError === 'locked'
        ? { dot: 'warn', title: 'Operator access needed', sub: 'Unlock the desk (Access, top right) to see the device and play.' }
        : { dot: '', title: statusError ? 'Device status is not available' : 'Looking for a Launchpad\u2026', sub: none };
    }
    if (status.device) {
      var own = App.state.show.launchpad;
      if (own && own.model !== LaunchpadLogic.DEVICE_MODELS[status.device]) {
        return { dot: 'warn', title: status.name + ' connected', sub: 'This show\u2019s map was made for another model: \u201cReset to default map\u201d fixes it.' };
      }
      return { dot: 'ok', title: status.name + ' connected', sub: 'Press its pads: they light up on their own. The ones below do the same.' };
    }
    if (midiOff) return { dot: 'warn', title: 'MIDI is switched off', sub: 'Switch \u201cMIDI controller\u201d on in Devices.', devices: true };
    return { dot: 'warn', title: 'No Launchpad connected', sub: 'Plug a Launchpad Mini into a USB port of the desk and it starts by itself. ' + none };
  }

  function refreshStatus() {
    var w = statusWords(), r = refs;
    if (r.title.textContent !== w.title) r.title.textContent = w.title;
    if (r.sub.textContent !== w.sub) r.sub.textContent = w.sub;
    r.dot.className = 'lp-dot ' + w.dot;
    r.devices.hidden = !w.devices;
  }

  // ---------------------------------------------------------------------------
  // Panel lifecycle
  // ---------------------------------------------------------------------------
  var root = null, mainHost = null, inspHost = null, sideHost = null;
  var refs = {};

  function setEditing(on) {
    if (on === editing) return;
    releaseAll();
    editing = on;
    selected = null; sliderMode = false;
    render();
  }

  function resetDefault() {
    App.confirm('This show\u2019s own pad map is replaced by the default one.', { title: 'Reset to the default map?', ok: 'Reset map' })
      .then(function (yes) {
        if (!yes) return;
        return App.launchpad(null).then(function (res) {
          if (!res) return;
          draft = null; dirty = false; selected = null; lastPoll = 0;
          render();
          App.toast('Default map restored', 'ok');
        });
      });
  }

  function init(r) {
    root = r;
    var wrap = el('div', { class: 'lp-wrap' });

    refs.dot = el('span', { class: 'lp-dot', 'aria-hidden': 'true' });
    refs.title = el('b', { role: 'status' });
    refs.sub = el('span');
    refs.devices = el('button', { class: 'btn', type: 'button', onclick: function () { App.select('devices'); } }, 'Open Devices');
    var statusCard = el('div', { class: 'card lp-status' }, [refs.dot, el('div', { class: 'lp-stext' }, [refs.title, refs.sub]), refs.devices]);

    refs.play = el('button', { class: 'btn', type: 'button', onclick: function () { setEditing(false); } }, 'Play');
    refs.edit = el('button', { class: 'btn', type: 'button', onclick: function () { setEditing(true); } }, 'Edit');
    refs.model = el('select', {
      'aria-label': 'Launchpad model of this map',
      onchange: function (e) { commit(LaunchpadLogic.convert(cfg(), e.target.value)); }
    }, [
      el('option', { value: 'mini_mk3' }, 'Launchpad Mini MK3'),
      el('option', { value: 'mini_legacy' }, 'Launchpad Mini MK1/MK2 (legacy)')
    ]);
    refs.save = el('button', { class: 'btn pri', type: 'button', onclick: function () {
      App.launchpad(draft).then(function (res) { if (res) { dirty = false; render(); } });
    } }, 'Save');
    refs.revert = el('button', { class: 'btn', type: 'button', onclick: function () {
      draft = null; dirty = false; selected = null; sliderMode = false; render();
    } }, 'Revert');
    refs.clear = el('button', { class: 'btn', type: 'button', onclick: function () {
      App.confirm('Every pad and slider of this show\u2019s map is removed.', { title: 'Clear all pads?', ok: 'Clear all', danger: true })
        .then(function (yes) { if (yes) commit({ model: cfg().model, pads: [], sliders: [] }); });
    } }, 'Clear all');
    refs.reset = el('button', { class: 'btn', type: 'button', onclick: resetDefault }, 'Reset to default map');
    var toolbar = el('div', { class: 'lp-toolbar' }, [
      el('div', { class: 'lp-modes', role: 'group', 'aria-label': 'Use of the grid' }, [refs.play, refs.edit]),
      refs.model, refs.save, refs.revert, refs.clear, refs.reset
    ]);

    var legend = el('div', { class: 'card lp-legend' });
    refs.legend = legend;
    mainHost = el('div', { class: 'lp-main' }, legend);
    inspHost = el('div', { class: 'card' });
    sideHost = el('div', { class: 'lp-side' }, [inspHost]);
    wrap.append(statusCard, toolbar, el('div', { class: 'lp-body' }, [mainHost, sideHost]));
    r.appendChild(wrap);

    // A page that goes to the background never sees the finger lift.
    window.addEventListener('blur', releaseAll);
    document.addEventListener('visibilitychange', function () { if (document.hidden) releaseAll(); });
  }

  function legendLines() {
    if (editing) {
      return [['Edit', ' \u2014 click a pad, or press it on the device, and choose what it does. Save keeps the map with the show.'],
              ['Slider', ' \u2014 a row of pads acting as one fader: choose \u201cSlider\u2026\u201d, then click the other end.']];
    }
    if (App.state.show.launchpad) return [['This show has its own map.', ' Press a pad to try it; hold works like on the device.']];
    return [['Rows 1\u20135', ' \u2014 looks, one mood per row. The round button on the right runs that mood by itself.'],
            ['Row 6', ' \u2014 effects while you hold them.'],
            ['Rows 7 and 8', ' \u2014 colour and speed.'],
            ['Top', ' \u2014 brightness up and down, surprise, next, autopilot, music, tap tempo, freeze.'],
            ['Right, bottom three', ' \u2014 autopilot of everything, original colours, blackout.']];
  }

  function render() {
    if (!root || !App.state) return;
    poll();

    // Follow the server while there are no edits of our own.
    if (!dirty && JSON.stringify(serverCfg()) !== JSON.stringify(draft)) {
      draft = serverCfg();
      inspKey = '';
    }

    refreshStatus();
    refs.play.setAttribute('aria-pressed', String(!editing));
    refs.edit.setAttribute('aria-pressed', String(editing));
    [refs.model, refs.save, refs.revert, refs.clear].forEach(function (b) { b.hidden = !editing; });
    sideHost.hidden = !editing;
    refs.model.value = cfg().model;
    refs.save.disabled = refs.revert.disabled = !dirty;
    refs.reset.hidden = !App.state.show.launchpad && !dirty;

    var lines = legendLines(), sig = JSON.stringify(lines);
    if (refs.legend.lpSig !== sig) {
      refs.legend.lpSig = sig;
      refs.legend.replaceChildren.apply(refs.legend, lines.map(function (l) { return el('div', {}, [el('b', {}, l[0]), l[1]]); }));
    }

    refreshGrid();
    if (editing) { refreshInspector(); pollInputs(); }
  }

  App.panel({ id: 'launchpad', title: 'Launchpad', order: 20, init: init, render: render });
})();
