App.panel({
  id: 'event',
  title: 'Event',
  order: 19,
  init(root) {
    root.innerHTML = `
      <div class="card ev-status">
        <div><b>Current:</b> <span id="ev-current">—</span></div>
        <div><b>Next:</b> <span id="ev-next">—</span></div>
        <div><b>Cue:</b> <span id="ev-cue">—</span></div>
        <div><b>Cue count:</b> <span id="ev-cuecount">—</span></div>
        <div><b>Timer:</b> <span id="ev-timer">—</span></div>
        <div><b>Score:</b> <span id="ev-score">—</span></div>
        <div id="ev-warnings" class="ev-warnings" hidden></div>
      </div>
            <form id="ev-form" class="card ev-form">
        <div class="ev-field">
          <label for="ev-scene-notes">Scene</label>
          <select id="ev-scene-notes"></select>
        </div>
        <div class="ev-field">
          <label for="ev-notes">Notes</label>
          <textarea id="ev-notes" rows="3" placeholder="note for selected scene"></textarea>
        </div>
        <div class="ev-field">
          <label for="ev-scene-timer">Scene</label>
          <select id="ev-scene-timer"></select>
        </div>
        <div class="ev-field">
          <label for="ev-timer-input">Timer (seconds)</label>
          <input id="ev-timer-input" type="number" min="0" max="9999" placeholder="seconds for selected scene">
        </div>
        <div class="ev-field">
          <label for="ev-home">Score home</label>
          <input id="ev-home" type="number" min="0" max="999" value="0">
        </div>
        <div class="ev-field">
          <label for="ev-away">Score away</label>
          <input id="ev-away" type="number" min="0" max="999" value="0">
        </div>
        <div class="ev-field">
          <label for="ev-fallback">Fallback scene</label>
          <select id="ev-fallback"></select>
        </div>
        <div class="ev-field">
          <label for="ev-lower">Lower third text</label>
          <input id="ev-lower" type="text" placeholder="text">
        </div>
        <div class="ev-actions">
          <button type="button" class="btn pri" id="ev-save">Save</button>
          <button type="button" class="btn" id="ev-send-lower">Send lower third</button>
          <button type="button" class="btn" id="ev-go">Next</button>
          <button type="button" class="btn" id="ev-repeat">Repeat</button>
          <button type="button" class="btn" id="ev-skip">Skip</button>
        </div>
      </form>
      <p><a class="btn" href="/confidence">Confidence</a></p>
    `;

    const $ = id => root.querySelector('#' + id);

    const installationToggle = document.createElement('button');
    installationToggle.className = 'btn';
    installationToggle.textContent = 'Enable installation';
    installationToggle.hidden = !App.state.show?.installation;
    root.appendChild(installationToggle);

    App.on('state', s => {
      const enabled = s.show?.installation?.enabled;
      installationToggle.hidden = !s.show?.installation;
      installationToggle.textContent = enabled ? 'Disable installation' : 'Enable installation';
    });

    installationToggle.addEventListener('click', () => {
      const doc = App.show();
      if (doc.installation) {
        doc.installation.enabled = !doc.installation.enabled;
        App.configure(doc);
      }
    });

    const sceneNames = () => {
      const scenes = App.state?.show?.scenes;
      if (!Array.isArray(scenes)) return [];
      return scenes.map(s => (typeof s === 'string' ? s : s?.name)).filter(Boolean);
    };

    const fillSelect = (sel, names, includeEmpty) => {
      const prev = sel.value;
      sel.innerHTML = '';
      if (includeEmpty) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.textContent = '— none —';
        sel.appendChild(opt);
      }
      for (const n of names) {
        const opt = document.createElement('option');
        opt.value = n;
        opt.textContent = n;
        sel.appendChild(opt);
      }
      if (prev && names.includes(prev)) sel.value = prev;
    };

    let lastShowKey = null;
    let lastScenesKey = null;

    const syncSelects = () => {
      const names = sceneNames();
      fillSelect($('ev-scene-notes'), names, false);
      fillSelect($('ev-scene-timer'), names, false);
      fillSelect($('ev-fallback'), names, true);
    };

    const loadDraft = () => {
      const doc = App.show();
      const ev = doc?.event || {};
      const notes = ev.notes || {};
      const timers = ev.timers || {};
      const score = ev.score || { home: 0, away: 0 };

      const names = sceneNames();
      if (names.length) {
        if (!$('ev-scene-notes').value) $('ev-scene-notes').value = names[0];
        if (!$('ev-scene-timer').value) $('ev-scene-timer').value = names[0];
      }

      const nScene = $('ev-scene-notes').value;
      const tScene = $('ev-scene-timer').value;

      $('ev-notes').value = nScene ? (notes[nScene] ?? '') : '';
      $('ev-timer-input').value = tScene && timers[tScene] != null ? String(timers[tScene]) : '';
      $('ev-home').value = String(score.home ?? 0);
      $('ev-away').value = String(score.away ?? 0);
      $('ev-fallback').value = ev.fallback ?? '';
    };

    syncSelects();
    loadDraft();

    $('ev-scene-notes').addEventListener('change', () => {
      const doc = App.show();
      const notes = doc?.event?.notes || {};
      const scene = $('ev-scene-notes').value;
      $('ev-notes').value = scene ? (notes[scene] ?? '') : '';
    });

    $('ev-scene-timer').addEventListener('change', () => {
      const doc = App.show();
      const timers = doc?.event?.timers || {};
      const scene = $('ev-scene-timer').value;
      $('ev-timer-input').value = scene && timers[scene] != null ? String(timers[scene]) : '';
    });

    $('ev-save').addEventListener('click', async () => {
      const doc = App.show();
      const prev = doc?.event || {};
      const notes = { ...(prev.notes || {}) };
      const timers = { ...(prev.timers || {}) };

      const nScene = $('ev-scene-notes').value;
      if (nScene) {
        const text = $('ev-notes').value.trim();
        if (text) notes[nScene] = text;
        else delete notes[nScene];
      }

      const tScene = $('ev-scene-timer').value;
      if (tScene) {
        const raw = $('ev-timer-input').value.trim();
        if (raw !== '') {
          const n = parseInt(raw, 10);
          if (!Number.isNaN(n)) timers[tScene] = n;
        } else {
          delete timers[tScene];
        }
      }

      const fallback = $('ev-fallback').value || null;

      doc.event = {
        notes,
        timers,
        score: {
          home: parseInt($('ev-home').value, 10) || 0,
          away: parseInt($('ev-away').value, 10) || 0
        },
        fallback
      };
      await App.configure(doc);
    });

    $('ev-send-lower').addEventListener('click', async () => {
      const text = $('ev-lower').value.trim();
      if (!text) return;
      App.overlayLowerThird(text);
    });

    const launch = async (action, index) => {
      await App.post('/api/scene', { action, index });
    };

    $('ev-go').addEventListener('click', () => launch('next'));
    $('ev-repeat').addEventListener('click', () => {
      const idx = App.state.confidence?.cue;
      if (idx != null) launch('launch', idx);
    });
    $('ev-skip').addEventListener('click', () => {
      const idx = App.state.confidence?.cue;
      if (idx != null && idx + 2 < App.state.confidence.cueCount) launch('launch', idx + 2);
    });

    this._syncSelects = syncSelects;
    this._loadDraft = loadDraft;
    this._lastShowKey = lastShowKey;
    this._lastScenesKey = lastScenesKey;
  },

  render(state) {
    const root = this.root;
    const $ = id => root.querySelector('#' + id);
    const conf = state.confidence || {};
    $('ev-current').textContent = conf.current ?? '—';
    $('ev-next').textContent = conf.next ?? '—';
    $('ev-cue').textContent = conf.cue ?? '—';
    $('ev-cuecount').textContent = conf.cueCount ?? '—';
    $('ev-timer').textContent = conf.timer != null ? Math.ceil(conf.timer) + 's' : '—';
    const s = conf.score || { home: 0, away: 0 };
    $('ev-score').textContent = `${s.home} – ${s.away}`;

    const warnings = conf.warnings;
    const warnEl = $('ev-warnings');
    if (Array.isArray(warnings) && warnings.length) {
      warnEl.hidden = false;
      warnEl.textContent = warnings.join(' · ');
    } else {
      warnEl.hidden = true;
      warnEl.textContent = '';
    }

    const showKey = state.show ? JSON.stringify([state.show.name, state.show.event]) : null;
    const scenesKey = state.show?.scenes ? JSON.stringify(state.show.scenes) : null;

    if (showKey !== this._lastShowKey || scenesKey !== this._lastScenesKey) {
      this._lastShowKey = showKey;
      this._lastScenesKey = scenesKey;
      this._syncSelects();
      this._loadDraft();
    }
  }
});
