/* Edit and stage a show’s composition. */
'use strict';

(function () {
  const MAX_LAYERS = 6;
  const SOURCES = ['live', 'texture', 'neon', 'particles', 'text', 'object', 'grid', 'sprite'];
  const BLENDS = ['normal', 'add', 'screen', 'multiply'];

  const SOURCE_PARAMS = {
    neon: ['hue', 'level', 'speed', 'mando1', 'mando2', 'mando3', 'mando4', 'mask_strength'],
    particles: ['hue', 'level', 'speed', 'mando1', 'mando2', 'mando3', 'mando4'],
    live: ['video', 'clip', 'fit', 'vin', 'vout', 'key', 'key_hue', 'key_tol', 'key_soft', 'key_spill', 'key_invert'],
    texture: ['image', 'fit', 'key', 'key_hue', 'key_tol', 'key_soft', 'key_spill', 'key_invert'],
    text: ['text', 'font', 'depth', 'hue', 'spin', 'luz', 'material'],
    object: ['model', 'material', 'spin', 'pulse', 'luz', 'hue'],
    grid: ['hue', 'level', 'speed'],
    sprite: ['sprite', 'sprite_play', 'sprite_speed', 'sprite_pos', 'sprite_scale', 'sprite_x', 'sprite_y', 'sprite_flip', 'sprite_smooth']
  };
  const FX_KEYS = ['bloom', 'aberration', 'kaleidoscope', 'pixelate', 'feedback', 'feedback_warp',
    'slit_scan', 'vignette', 'grain', 'ink_edges', 'screen_print', 'stipple', 'crosshatch',
    'duotone', 'thermal', 'pixel_sort', 'mirror', 'swirl', 'ripple', 'fluted', 'glitch', 'vhs', 'crt', 'led_wall',
    'neon_edges', 'blueprint', 'posterize', 'one_bit', 'night_vision', 'solarize', 'hologram', 'strobe'];
  const SOURCE_LABELS = { live: 'Camera / video clip', texture: 'Image', neon: 'Shader',
    particles: 'Particles', text: '3D Text', object: '3D Object', grid: 'Grid', sprite: 'Animated sprite' };
  const PARTICLE_LABELS = { mando1: 'Density', mando2: 'Drift', mando3: 'Particle size', mando4: 'Audio response' };

  // ---- helpers ----
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const uid = () => {
    let s = '';
    for (let i = 0; i < 8; i++) s += 'abcdefghijklmnopqrstuvwxyz0123456789'[Math.floor(Math.random() * 36)];
    return s;
  };
  const clampNum = (v, a, b) => Math.max(a, Math.min(b, v));

  function makeLayer(source) {
    return {
      id: uid(),
      name: source === 'neon' ? 'Neon' : source === 'particles' ? 'Particles' : source,
      source,
      enabled: true,
      opacity: 1.0,
      blend: 'normal',
      mask: null,
      params: {}
    };
  }

  function repairMasks(layers) {
    const below = new Set();
    for (const layer of layers) {
      if (layer.mask && !below.has(layer.mask.layer)) layer.mask = null;
      below.add(layer.id);
    }
  }

  let renderPanel;

  // ---- panel ----
  App.panel({
    id: 'layers',
    title: 'Layers',
    icon: 'layer-stack',
    order: 35,
    render(state) { renderPanel(state); },
    init(root) {
      const wrap = App.el('div', { class: 'layer-panel card' });
      const header = App.el('div', { class: 'layer-panel-header row' });
      const titleEl = App.el('h3', { class: 'layer-panel-title' }, 'Layers');
      const statusEl = App.el('span', { class: 'layer-panel-status' }, '');
      header.append(titleEl, statusEl);

      const toolbar = App.el('div', { class: 'layer-panel-toolbar row' });
      const addBtn = App.el('button', { class: 'btn layer-panel-add', type: 'button' }, 'Add');
      const dupBtn = App.el('button', { class: 'btn layer-panel-dup', type: 'button' }, 'Duplicate');
      const delBtn = App.el('button', { class: 'btn layer-panel-del', type: 'button' }, 'Delete');
      const upBtn = App.el('button', { class: 'btn layer-panel-up', type: 'button' }, 'Up');
      const downBtn = App.el('button', { class: 'btn layer-panel-down', type: 'button' }, 'Down');
      toolbar.append(addBtn, dupBtn, delBtn, upBtn, downBtn);

      const listEl = App.el('div', { class: 'layer-panel-list' });
      const inspectorEl = App.el('div', { class: 'layer-panel-inspector' });

      const actions = App.el('div', { class: 'layer-panel-actions row' });
      const applyBtn = App.el('button', { class: 'btn layer-panel-apply', type: 'button' }, 'Apply to program');
      const stageBtn = App.el('button', { class: 'btn pri layer-panel-stage', type: 'button' }, 'Stage preview');
      const discardBtn = App.el('button', { class: 'btn layer-panel-discard', type: 'button' }, 'Discard');
      actions.append(applyBtn, stageBtn, discardBtn);

      wrap.append(header, toolbar, listEl, actions, inspectorEl);
      const shaders = App.el('datalist', { id: 'layers-shader-options' });
      const clips = App.el('datalist', { id: 'layers-clip-options' });
      root.append(wrap, shaders, clips);

      // ---- local state ----
      let draft = [];
      let selectedId = null;
      let dirty = false;
      let lastActiveSig = '';
      let busy = false;
      let refreshedAt = -Infinity;
      App.on('shaders', () => { refreshedAt = -Infinity; });

      async function loadOptions(url, list, options) {
        try {
          const response = await fetch(url);
          if (!response.ok) return;
          list.replaceChildren(...options(await response.json()));
        } catch (_) { /* Keep manual entries available while offline. */ }
      }

      function setDirty(v) {
        dirty = v;
        statusEl.textContent = v ? 'Draft' : 'Program';
        statusEl.classList.toggle('layer-panel-dirty', v);
      }

      function activeLayers() {
        const s = App.state && App.state.activeLayers;
        return Array.isArray(s) ? clone(s) : [];
      }

      function loadFromActive() {
        draft = activeLayers();
        repairMasks(draft);
        if (!draft.find(l => l.id === selectedId)) selectedId = draft[0] ? draft[0].id : null;
        dirty = false;
        setDirty(false);
      }

      function findSelected() {
        return draft.find(l => l.id === selectedId) || null;
      }

      // ---- list rendering ----
      function renderList() {
        listEl.textContent = '';
        const index = draft.findIndex(layer => layer.id === selectedId);
        addBtn.disabled = draft.length >= MAX_LAYERS;
        dupBtn.disabled = index < 0 || addBtn.disabled;
        delBtn.disabled = index < 0;
        upBtn.disabled = index < 0 || index >= draft.length - 1;
        downBtn.disabled = index <= 0;
        if (!draft.length) {
          listEl.append(App.el('div', { class: 'layer-panel-empty' }, 'No layers yet. Add one to start.'));
          return;
        }
        draft.forEach(l => {
          const row = App.el('button', {
            type: 'button',
            class: 'layer-panel-row' + (l.id === selectedId ? ' layer-panel-row-selected' : ''),
            'aria-pressed': String(l.id === selectedId),
            onclick: () => { selectedId = l.id; renderList(); renderInspector(); }
          });
          const nameEl = App.el('span', { class: 'layer-panel-name' }, l.name);
          const srcEl = App.el('span', { class: 'layer-panel-source' }, SOURCE_LABELS[l.source]);
          const blendEl = App.el('span', { class: 'layer-panel-blend' }, l.blend);
          const opEl = App.el('span', { class: 'layer-panel-opacity' }, (l.opacity * 100).toFixed(0) + '%');
          const enabledEl = App.el('span', { class: 'layer-panel-enabled' + (l.enabled ? ' on' : ' off') }, l.enabled ? 'on' : 'off');
          row.append(nameEl, srcEl, blendEl, opEl, enabledEl);
          listEl.append(row);
        });
      }

      // ---- inspector ----
      function renderInspector() {
        inspectorEl.textContent = '';
        const l = findSelected();
        if (!l) return;

        // name
        const nameFld = App.el('div', { class: 'fld layer-panel-fld' });
        nameFld.append(App.el('label', {}, 'Name'));
        const nameInput = App.el('input', {
          type: 'text', maxlength: '64', value: l.name, 'aria-label': 'Name',
          oninput: (e) => { l.name = String(e.target.value).slice(0, 64); setDirty(true); renderList(); }
        });
        nameFld.append(nameInput);
        inspectorEl.append(nameFld);

        // source
        const srcFld = App.el('div', { class: 'fld layer-panel-fld' });
        srcFld.append(App.el('label', {}, 'Source'));
        const srcSel = App.el('select', { 'aria-label': 'Source',
          onchange: (e) => {
            l.source = e.target.value;
            delete l.shader;
            l.params = Object.fromEntries(Object.entries(l.params).filter(([key]) => FX_KEYS.includes(key)));
            setDirty(true);
            renderList(); renderInspector();
          }
        });
        for (const s of SOURCES) {
          const opt = App.el('option', { value: s }, SOURCE_LABELS[s]);
          if (s === l.source) opt.selected = true;
          srcSel.append(opt);
        }
        srcFld.append(srcSel);
        inspectorEl.append(srcFld);

        // enabled
        const enFld = App.el('div', { class: 'fld layer-panel-fld row' });
        const enChk = App.el('input', {
          type: 'checkbox', checked: l.enabled, 'aria-label': 'Enabled',
          onchange: (e) => { l.enabled = e.target.checked; setDirty(true); renderList(); }
        });
        enFld.append(enChk, App.el('label', {}, 'Enabled'));
        inspectorEl.append(enFld);

        // blend
        const blendFld = App.el('div', { class: 'fld layer-panel-fld' });
        blendFld.append(App.el('label', {}, 'Blend'));
        const blendSel = App.el('select', { 'aria-label': 'Blend',
          onchange: (e) => { l.blend = e.target.value; setDirty(true); renderList(); }
        });
        for (const b of BLENDS) {
          const opt = App.el('option', { value: b }, b);
          if (b === l.blend) opt.selected = true;
          blendSel.append(opt);
        }
        blendFld.append(blendSel);
        inspectorEl.append(blendFld);

        // opacity
        const opFld = App.el('div', { class: 'fld layer-panel-fld' });
        opFld.append(App.el('label', {}, 'Opacity'));
        const opRange = App.el('input', {
          type: 'range', min: '0', max: '1', step: '0.01', value: String(l.opacity), 'aria-label': 'Opacity',
          oninput: (e) => {
            l.opacity = clampNum(Number(e.target.value), 0, 1);
            setDirty(true); renderList();
          }
        });
        opFld.append(opRange);
        inspectorEl.append(opFld);

        // mask
        const maskFld = App.el('div', { class: 'fld layer-panel-fld' });
        maskFld.append(App.el('label', {}, 'Mask reference'));
        const maskSel = App.el('select', { 'aria-label': 'Mask reference',
          onchange: (e) => {
            const v = e.target.value;
            if (!v) l.mask = null;
            else l.mask = { layer: v, channel: l.mask ? l.mask.channel : 'alpha', invert: l.mask ? l.mask.invert : false };
            setDirty(true);
            renderInspector();
          }
        });
        const noneOpt = App.el('option', { value: '' }, 'None');
        if (!l.mask) noneOpt.selected = true;
        maskSel.append(noneOpt);
        const idxOf = draft.findIndex(x => x.id === l.id);
        for (let i = 0; i < idxOf; i++) {
          const cand = draft[i];
          const opt = App.el('option', { value: cand.id }, cand.name);
          if (l.mask && l.mask.layer === cand.id) opt.selected = true;
          maskSel.append(opt);
        }
        maskFld.append(maskSel);
        inspectorEl.append(maskFld);

        if (l.mask) {
          const chFld = App.el('div', { class: 'fld layer-panel-fld' });
          chFld.append(App.el('label', {}, 'Mask channel'));
          const chSel = App.el('select', { 'aria-label': 'Mask channel',
            onchange: (e) => { l.mask.channel = e.target.value; setDirty(true); }
          });
          for (const c of ['alpha', 'luma']) {
            const opt = App.el('option', { value: c }, c);
            if (c === l.mask.channel) opt.selected = true;
            chSel.append(opt);
          }
          chFld.append(chSel);
          inspectorEl.append(chFld);

          const invFld = App.el('div', { class: 'fld layer-panel-fld row' });
          const invChk = App.el('input', {
            type: 'checkbox', checked: l.mask.invert, 'aria-label': 'Invert mask',
            onchange: (e) => { l.mask.invert = e.target.checked; setDirty(true); }
          });
          invFld.append(invChk, App.el('label', {}, 'Invert mask'));
          inspectorEl.append(invFld);
        }

        if (l.source === 'neon') {
          inspectorEl.append(App.el('label', { class: 'layer-panel-fld' }, 'Shader',
            App.el('input', { type: 'text', maxLength: 64, value: l.shader || '', list: shaders.id,
              placeholder: App.state.shader, oninput: (e) => {
                const id = e.target.value.trim();
                if (id) l.shader = id; else delete l.shader;
                setDirty(true);
              } })));
        }

        function controls(container, keys, localEffects = false) {
          const state = App.state;
          for (const key of keys) {
            const spec = state.schema[key];
            if (!spec) continue;
            const value = l.params[key] ?? (localEffects ? spec.default : state.values[key]);
            const title = l.source === 'particles' && PARTICLE_LABELS[key] || spec.label;
            const change = (v) => { l.params[key] = v; setDirty(true); };
            let field;
            if (spec.type === 'number') {
              const readout = App.el('output', {}, String(value));
              field = App.el('div', { class: 'layer-panel-slider' },
                App.el('input', { type: 'range', 'aria-label': title,
                  min: spec.min, max: spec.max, step: spec.step, value,
                  oninput: e => { change(Number(e.target.value)); readout.value = e.target.value; } }),
                readout);
            } else if (spec.type === 'enum') {
              field = App.el('select', { onchange: e => change(e.target.value) },
                spec.options.map(option => App.el('option', {
                  value: option, selected: option === value
                }, spec.option_labels?.[option] || option)));
            } else if (spec.type === 'bool') {
              field = App.el('input', { type: 'checkbox', checked: value, onchange: e => change(e.target.checked) });
            } else {
              field = App.el('input', { type: 'text', maxLength: spec.max_len, value, list: key === 'clip' ? clips.id : null, oninput: e => change(e.target.value) });
            }
            const reset = App.el('button', { type: 'button', class: 'btn layer-panel-reset',
              title: localEffects ? 'Disable effect' : 'Inherit from the show',
              'aria-label': 'Reset ' + title, onclick: () => {
                delete l.params[key];
                setDirty(true);
                renderInspector();
              } }, '↶');
            container.append(App.el('div', { class: 'layer-panel-param' },
              App.el('label', { class: 'layer-panel-fld' }, title, field), reset));
          }
        }

        const params = App.el('div', { class: 'layer-panel-params' });
        controls(params, SOURCE_PARAMS[l.source]);
        inspectorEl.append(params);
        const fx = App.el('details', { class: 'layer-panel-fx' }, App.el('summary', {}, 'Layer effects'));
        const fxControls = App.el('div', { class: 'layer-panel-params' });
        controls(fxControls, FX_KEYS, true);
        fx.append(fxControls);
        inspectorEl.append(fx);
      }

      // ---- toolbar actions ----
      addBtn.addEventListener('click', () => {
        if (draft.length >= MAX_LAYERS) { App.toast('Maximum of ' + MAX_LAYERS + ' layers', 'bad'); return; }
        const src = draft.length === 0 ? 'neon' : 'particles';
        const l = makeLayer(src);
        draft.push(l);
        selectedId = l.id;
        setDirty(true);
        renderList(); renderInspector();
      });

      dupBtn.addEventListener('click', () => {
        const l = findSelected();
        if (!l) return;
        if (draft.length >= MAX_LAYERS) { App.toast('Maximum of ' + MAX_LAYERS + ' layers', 'bad'); return; }
        const copy = clone(l);
        copy.id = uid();
        copy.name = (l.name + ' copy').slice(0, 64);
        draft.push(copy);
        selectedId = copy.id;
        setDirty(true);
        renderList(); renderInspector();
      });

      delBtn.addEventListener('click', () => {
        const l = findSelected();
        if (!l) return;
        draft = draft.filter(x => x.id !== l.id);
        repairMasks(draft);
        selectedId = draft[0] ? draft[0].id : null;
        setDirty(true);
        renderList(); renderInspector();
      });

      downBtn.addEventListener('click', () => {
        const l = findSelected();
        if (!l) return;
        const i = draft.findIndex(x => x.id === l.id);
        if (i <= 0) return;
        [draft[i - 1], draft[i]] = [draft[i], draft[i - 1]];
        repairMasks(draft);
        setDirty(true);
        renderList(); renderInspector();
      });

      upBtn.addEventListener('click', () => {
        const l = findSelected();
        if (!l) return;
        const i = draft.findIndex(x => x.id === l.id);
        if (i < 0 || i >= draft.length - 1) return;
        [draft[i], draft[i + 1]] = [draft[i + 1], draft[i]];
        repairMasks(draft);
        setDirty(true);
        renderList(); renderInspector();
      });

      async function send(action) {
        if (busy) return;
        busy = true;
        applyBtn.disabled = stageBtn.disabled = true;
        const result = await App.post('/api/layers', { action, layers: draft });
        busy = false;
        applyBtn.disabled = stageBtn.disabled = false;
        if (!result) return;
        if (action === 'stage') {
          App.select('mesa');
        } else {
          loadFromActive();
          lastActiveSig = JSON.stringify(result.activeLayers);
          renderList(); renderInspector();
          App.toast('Layers applied to program');
        }
      }

      applyBtn.addEventListener('click', () => send('apply'));
      stageBtn.addEventListener('click', () => send('stage'));
      discardBtn.addEventListener('click', () => {
        loadFromActive();
        renderList(); renderInspector();
      });

      renderPanel = (state) => {
        const now = performance.now();
        if (now - refreshedAt > 30000) {
          refreshedAt = now;
          loadOptions('/api/escaletas', clips, data => (data.clips || []).map(value => App.el('option', { value })));
          loadOptions('/api/shaders', shaders, data => (data.shaders || []).map(shader =>
            App.el('option', { value: shader.id, label: shader.title })));
        }
        const signature = JSON.stringify(state.activeLayers);
        if (dirty) {
          if (signature === JSON.stringify(draft)) setDirty(false);
          else return;
        }
        if (lastActiveSig === signature) return;
        lastActiveSig = signature;
        loadFromActive();
        renderList(); renderInspector();
      };
    }
  });
})();
