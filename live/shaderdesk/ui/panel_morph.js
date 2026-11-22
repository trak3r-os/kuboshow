/* ui/panel_morph.js — XY Morph (KuboShow) */
(() => {
  'use strict';

  const CORNER_LABELS = ['A', 'B', 'C', 'D'];
  const CORNER_NAMES = ['Corner A', 'Corner B', 'Corner C', 'Corner D'];
  const PARAM_LABELS = { hue: 'Hue', level: 'Level', speed: 'Speed', feedback: 'Feedback',
    feedback_warp: 'Feedback warp', mask_strength: 'Mask strength' };
  const DEFAULT_PARAMS = Object.keys(PARAM_LABELS);
  const THROTTLE_MS = 30;

  let pad, padLabel, padReadout, pendingRing, appliedDot, cornerBadges = [];
  let cornerCards = [], configCard;
  let signature = '';
  let cornerSignature = '';
  let configSignature = '';
  let inFlight = false;
  let latestPoint = null;
  let releaseQueued = false;
  let activePointerId = null;
  let lastFlushAt = 0;

  const cornerCard = (i) => {
    const nameInput = App.el('input', {
      type: 'text',
      placeholder: 'name (optional)',
      maxlength: 40,
      'aria-label': `${CORNER_NAMES[i]} name`
    });
    const sceneSelect = App.el('select', { 'aria-label': `${CORNER_NAMES[i]} scene` });
    const captureBtn = App.el('button', { class: 'btn pri', type: 'button' }, 'Capture');
    const clearBtn = App.el('button', { class: 'btn', type: 'button' }, 'Clear');
    const status = App.el('p', { class: 'morph-status' });
    const values = App.el('p', { class: 'morph-values' });

    captureBtn.addEventListener('click', () => {
      if (!OperatorAccess.guard()) return;
      const body = { action: 'capture', corner: i };
      const name = nameInput.value.trim();
      if (name) body.name = name;
      const scene = sceneSelect.value;
      if (scene) body.scene = scene;
      App.post('/api/morph', body);
    });

    clearBtn.addEventListener('click', () => {
      if (!OperatorAccess.guard()) return;
      App.post('/api/morph', { action: 'clear', corner: i });
    });

    const card = App.el('div', { class: 'morph-corner', 'aria-label': CORNER_NAMES[i] },
      App.el('h3', {}, CORNER_LABELS[i]),
      App.el('div', { class: 'morph-corner-row' }, nameInput, sceneSelect),
      App.el('div', { class: 'morph-corner-actions' }, captureBtn, clearBtn),
      status, values);

    return { card, nameInput, sceneSelect, status, values };
  };

  /* ---------- pointer capture on pad ---------- */
  function padPointFromEvent(ev) {
    const rect = pad.getBoundingClientRect();
    const x = App.clamp((ev.clientX - rect.left) / rect.width, 0, 1);
    const y = App.clamp((ev.clientY - rect.top) / rect.height, 0, 1);
    return { x, y };
  }

  function queueMove(point) {
    latestPoint = point;
    if (!inFlight) flush();
  }

  function flush() {
    if (inFlight) return;
    if (releaseQueued) {
      releaseQueued = false;
      latestPoint = null;
      if (!OperatorAccess.guard()) return;
      inFlight = true;
      App.post('/api/morph', { action: 'release' }).then(() => {
        inFlight = false;
        if (latestPoint) flush();
      });
      return;
    }
    if (!latestPoint) return;
    const now = performance.now();
    if (now - lastFlushAt < THROTTLE_MS) {
      setTimeout(flush, THROTTLE_MS - (now - lastFlushAt));
      return;
    }
    if (!OperatorAccess.guard()) { latestPoint = null; return; }
    const p = latestPoint;
    latestPoint = null;
    lastFlushAt = now;
    inFlight = true;
    App.post('/api/morph', { action: 'move', x: p.x, y: p.y }).then(() => {
      inFlight = false;
      if (latestPoint) flush();
      else if (releaseQueued) flush();
    });
  }

  function onPointerDown(ev) {
    if (ev.button !== undefined && ev.button !== 0) return;
    if (!OperatorAccess.guard()) return;
    if (activePointerId !== null || !hasLooks()) return;
    activePointerId = ev.pointerId;
    pad.setPointerCapture(ev.pointerId);
    releaseQueued = false;
    queueMove(padPointFromEvent(ev));
  }

  function onPointerMove(ev) {
    if (ev.pointerId !== activePointerId) return;
    queueMove(padPointFromEvent(ev));
  }

  function onPointerUp(ev) {
    if (ev.pointerId !== activePointerId) return;
    try { pad.releasePointerCapture(ev.pointerId); } catch (_) {}
    activePointerId = null;
  }

  function onPointerCancel(ev) {
    if (ev.pointerId !== activePointerId) return;
    activePointerId = null;
  }

  function release() {
    if (!OperatorAccess.guard()) return;
    releaseQueued = true;
    flush();
  }

  const hasLooks = () => App.state?.show?.morph?.corners.some(Boolean);

  /* ---------- keyboard on pad ---------- */
  function onKeyDown(ev) {
    if (ev.key === 'Escape') {
      ev.preventDefault();
      release();
      return;
    }
    if (!hasLooks() || !OperatorAccess.guard()) return;
    const step = ev.shiftKey ? 0.1 : 0.02;
    let dx = 0, dy = 0;
    switch (ev.key) {
      case 'ArrowLeft': dx = -step; break;
      case 'ArrowRight': dx = step; break;
      case 'ArrowUp': dy = -step; break;
      case 'ArrowDown': dy = step; break;
      default: return;
    }
    ev.preventDefault();
    const state = App.state.morph;
    const cur = latestPoint ?? state.pending ?? state;
    const point = {
      x: App.clamp(cur.x + dx, 0, 1),
      y: App.clamp(cur.y + dy, 0, 1)
    };
    queueMove(point);
  }

  /* ---------- config ---------- */
  function buildConfig() {
    const paramsGroup = App.el('fieldset', { class: 'morph-params', 'aria-label': 'Morph parameters' });
    const paramChecks = {};
    for (const name of DEFAULT_PARAMS) {
      const cb = App.el('input', { type: 'checkbox', 'aria-label': PARAM_LABELS[name] });
      paramChecks[name] = cb;
      paramsGroup.append(App.el('label', { class: 'morph-field morph-check' },
        cb, App.el('span', {}, PARAM_LABELS[name])));
    }

    const quantizeSelect = App.el('select', { 'aria-label': 'Quantize' },
      App.el('option', { value: 'off' }, 'Off'),
      App.el('option', { value: 'beat' }, 'Beat'));
    const applyBtn = App.el('button', { class: 'btn pri', type: 'button' }, 'Apply config');

    applyBtn.addEventListener('click', () => {
      if (!OperatorAccess.guard()) return;
      const params = DEFAULT_PARAMS.filter(n => paramChecks[n].checked);
      App.post('/api/morph', {
        action: 'configure',
        params,
        quantize: quantizeSelect.value
      });
    });

    return {
      card: App.el('div', { class: 'morph-config' },
        App.el('h3', {}, 'Configuration'),
        paramsGroup,
        App.el('div', { class: 'morph-config-row' }, quantizeSelect),
        applyBtn),
      paramChecks,
      quantizeSelect
    };
  }

  /* ---------- init ---------- */
  function init(root) {
    padLabel = App.el('p', { class: 'morph-pad-label', id: 'morph-pad-label' },
      'XY Morph pad — drag to move, arrow keys to nudge (Shift for larger step), Esc to release');

    padReadout = App.el('p', { class: 'morph-readout' });

    pad = App.el('div', {
      class: 'morph-pad',
      role: 'application',
      tabindex: 0,
      'aria-labelledby': 'morph-pad-label',
      style: { touchAction: 'none' }
    });

    pendingRing = App.el('div', { class: 'morph-ring morph-ring-pending', 'aria-hidden': 'true' });
    appliedDot = App.el('div', { class: 'morph-dot morph-dot-applied', 'aria-hidden': 'true' });
    pad.append(pendingRing, appliedDot);

    cornerBadges = [];
    for (let i = 0; i < 4; i++) {
      const badge = App.el('div', { class: `morph-badge morph-badge-${i}`, 'aria-hidden': 'true' }, CORNER_LABELS[i]);
      cornerBadges.push(badge);
      pad.append(badge);
    }

    pad.addEventListener('pointerdown', onPointerDown);
    pad.addEventListener('pointermove', onPointerMove);
    pad.addEventListener('pointerup', onPointerUp);
    pad.addEventListener('pointercancel', onPointerCancel);
    pad.addEventListener('keydown', onKeyDown);

    const releaseBtn = App.el('button', { class: 'btn pri morph-release', type: 'button' }, 'Release');
    releaseBtn.addEventListener('click', release);

    const grid = App.el('div', { class: 'morph-grid' });
    cornerCards = [];
    for (let i = 0; i < 4; i++) {
      const c = cornerCard(i);
      cornerCards.push(c);
      grid.append(c.card);
    }

    const cfg = buildConfig();
    configCard = cfg;

    root.append(App.el('section', { class: 'card morph-panel' },
      padLabel, pad, padReadout,
      App.el('div', { class: 'morph-pad-actions' }, releaseBtn),
      grid, cfg.card));
  }

  /* ---------- render ---------- */
  function render(state) {
    const morph = state.morph || {};
    const showMorph = state.show && state.show.morph;

    const x = morph.x ?? 0.5;
    const y = morph.y ?? 0.5;
    const pending = morph.pending ? ` · pending ${morph.pending.x.toFixed(3)}, ${morph.pending.y.toFixed(3)}` : '';
    const active = morph.active ? ' · active' : '';
    pad.setAttribute('aria-disabled', String(!hasLooks()));
    const label = `x=${x.toFixed(3)} y=${y.toFixed(3)}${pending}${active}`;
    if (padReadout.textContent !== label) padReadout.textContent = label;

    appliedDot.style.opacity = morph.active ? '1' : '.45';
    appliedDot.style.left = `${x * 100}%`;
    appliedDot.style.top = `${y * 100}%`;

    if (morph.pending) {
      pendingRing.style.display = 'block';
      pendingRing.style.left = `${morph.pending.x * 100}%`;
      pendingRing.style.top = `${morph.pending.y * 100}%`;
    } else {
      pendingRing.style.display = 'none';
    }

    const corners = (showMorph && showMorph.corners) || [null, null, null, null];
    const cornerKey = JSON.stringify(corners);
    if (cornerKey !== cornerSignature) {
      cornerSignature = cornerKey;
      for (let i = 0; i < 4; i++) {
        const c = cornerCards[i];
        const data = corners[i];
        if (data) {
          c.status.textContent = `Captured: ${data.name || CORNER_LABELS[i]}`;
          c.values.textContent = data.values ? Object.entries(data.values).map(([k, v]) => `${k}=${v}`).join(' · ') : '';
          cornerBadges[i].classList.add('morph-badge-active');
        } else {
          c.status.textContent = 'Empty';
          c.values.textContent = '';
          cornerBadges[i].classList.remove('morph-badge-active');
        }
      }
    }

    const params = (showMorph && showMorph.params) || DEFAULT_PARAMS;
    const cfgKey = JSON.stringify({ params, quantize: showMorph && showMorph.quantize || 'off' });
    if (cfgKey !== configSignature) {
      configSignature = cfgKey;
      for (const name of DEFAULT_PARAMS) {
        configCard.paramChecks[name].checked = params.includes(name);
      }
      configCard.quantizeSelect.value = (showMorph && showMorph.quantize) || 'off';
    }

    const scenes = (state.show && state.show.scenes) || [];
    const sceneKey = JSON.stringify(scenes.map(s => s.name));
    if (sceneKey !== signature) {
      signature = sceneKey;
      for (const c of cornerCards) {
        const current = c.sceneSelect.value;
        c.sceneSelect.innerHTML = '';
        c.sceneSelect.append(App.el('option', { value: '' }, 'live look'));
        for (const s of scenes) {
          c.sceneSelect.append(App.el('option', { value: s.name }, s.name));
        }
        if (current) c.sceneSelect.value = current;
      }
    }
  }

  App.addCSS(`
    .morph-panel { display: flex; flex-direction: column; gap: 12px; }
    .morph-pad-label { margin: 0; font-size: 0.85rem; color: var(--muted, #888); }
    .morph-pad {
      position: relative;
      width: 100%;
      aspect-ratio: 1 / 1;
      max-width: 420px;
      border-radius: 12px;
      background:
        linear-gradient(135deg, rgba(255,255,255,0.06), rgba(0,0,0,0.15)),
        radial-gradient(circle at 30% 30%, var(--accent-soft, #2a3a4a), var(--bg-deep, #101820));
      border: 1px solid var(--border, #2a2f38);
      box-shadow: inset 0 0 40px rgba(0,0,0,0.35);
      cursor: crosshair;
      outline: none;
    }
    .morph-pad:focus-visible { box-shadow: 0 0 0 2px var(--accent, #4aa3ff); }
    .morph-dot {
      position: absolute;
      width: 14px; height: 14px;
      border-radius: 50%;
      transform: translate(-50%, -50%);
      pointer-events: none;
    }
    .morph-dot-applied {
      background: var(--accent, #4aa3ff);
      box-shadow: 0 0 12px var(--accent, #4aa3ff);
    }
    .morph-ring {
      position: absolute;
      width: 22px; height: 22px;
      border-radius: 50%;
      border: 2px dashed var(--accent-soft, #7fb8ff);
      transform: translate(-50%, -50%);
      pointer-events: none;
    }
    .morph-badge {
      position: absolute;
      width: 22px; height: 22px;
      border-radius: 6px;
      background: rgba(0,0,0,0.35);
      color: var(--muted, #888);
      font-size: 0.75rem;
      font-weight: 600;
      display: flex; align-items: center; justify-content: center;
      pointer-events: none;
    }
    .morph-badge-0 { top: 8px; left: 8px; }
    .morph-badge-1 { top: 8px; right: 8px; }
    .morph-badge-2 { bottom: 8px; left: 8px; }
    .morph-badge-3 { bottom: 8px; right: 8px; }
    .morph-badge-active {
      background: var(--accent, #4aa3ff);
      color: #fff;
      box-shadow: 0 0 10px var(--accent, #4aa3ff);
    }
    .morph-readout { margin: 0; font-size: 0.85rem; color: var(--muted, #888); font-variant-numeric: tabular-nums; }
    .morph-pad-actions { display: flex; gap: 8px; }
    .morph-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .morph-values { overflow-wrap: anywhere; }
    @media (max-width: 540px) {
      .morph-corner-row { flex-direction: column; }
      .morph-corner-actions { flex-wrap: wrap; }
    }
    .morph-corner {
      padding: 10px;
      border-radius: 10px;
      background: var(--card-bg, #1a2028);
      border: 1px solid var(--border, #2a2f38);
    }
    .morph-corner h3 { margin: 0 0 8px; font-size: 0.9rem; }
    .morph-corner-row { display: flex; gap: 6px; margin-bottom: 8px; }
    .morph-corner-row input, .morph-corner-row select { flex: 1; min-width: 0; }
    .morph-corner-actions { display: flex; gap: 6px; margin-bottom: 8px; }
    .morph-status, .morph-values { margin: 0; font-size: 0.8rem; color: var(--muted, #888); }
    .morph-config {
      padding: 10px;
      border-radius: 10px;
      background: var(--card-bg, #1a2028);
      border: 1px solid var(--border, #2a2f38);
    }
    .morph-config h3 { margin: 0 0 8px; font-size: 0.9rem; }
    .morph-params { display: flex; flex-wrap: wrap; gap: 8px; border: none; padding: 0; margin: 0 0 8px; }
    .morph-config-row { display: flex; gap: 6px; margin-bottom: 8px; }
    .morph-field { display: flex; align-items: center; gap: 6px; font-size: 0.85rem; }
    .morph-check { cursor: pointer; }
    .morph-field input[type="number"], .morph-field input[type="text"], .morph-field select {
      padding: 4px 6px;
      border-radius: 6px;
      border: 1px solid var(--border, #2a2f38);
      background: var(--bg-deep, #101820);
      color: inherit;
    }
    .morph-panel .btn { padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border, #2a2f38); background: var(--card-bg, #1a2028); color: inherit; cursor: pointer; }
    .btn.pri { background: var(--accent, #4aa3ff); color: #fff; border-color: transparent; }
    .morph-panel .btn:hover { filter: brightness(1.1); }
  `);

  App.panel({ id: 'morph', title: 'XY Morph', order: 30, init, render });
})();
