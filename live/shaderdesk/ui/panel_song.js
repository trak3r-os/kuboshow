App.panel({
  id: 'song',
  title: 'Song',
  order: 20,
  init(root) {
    root.innerHTML = '';
    const card = App.el('div', { class: 'card' });
    const status = App.el('div', { class: 'status', role: 'status', 'aria-live': 'polite' });

    const listLabel = App.el('label', { for: 'song-select' }, 'Song');
    const select = App.el('select', { id: 'song-select' });

    const uploadLabel = App.el('label', { for: 'song-upload' }, 'Upload song');
    const upload = App.el('input', { id: 'song-upload', type: 'file', accept: 'audio/*' });
    const uploadBtn = App.el('button', { class: 'btn', type: 'button' }, 'Upload');

    const audio = App.el('audio', { controls: true, preload: 'metadata' });
    const canvas = App.el('canvas', {
      width: 600,
      height: 120,
      role: 'img',
      'aria-label': 'Waveform'
    });

    const markerForm = App.el('form', {});
    const markerNameLabel = App.el('label', { for: 'marker-name' }, 'Marker name');
    const markerName = App.el('input', { id: 'marker-name', type: 'text' });
    const markerTimeLabel = App.el('label', { for: 'marker-time' }, 'Time (seconds)');
    const markerTime = App.el('input', {
      id: 'marker-time',
      type: 'number',
      step: '0.1',
      min: '0'
    });
    const markerSceneLabel = App.el('label', { for: 'marker-scene' }, 'Scene');
    const markerScene = App.el('select', { id: 'marker-scene' });
    const markerLyricLabel = App.el('label', { for: 'marker-lyric' }, 'Lyrics');
    const markerLyric = App.el('input', { id: 'marker-lyric', type: 'text' });
    const addBtn = App.el('button', { class: 'btn', type: 'submit' }, 'Add marker');
    const beatBtn = App.el('button', { class: 'btn', type: 'button' }, 'Use nearest beat');
    const markerList = App.el('ul', {});

    // Put form children inside the form
    markerForm.append(
      markerNameLabel, markerName,
      markerTimeLabel, markerTime,
      markerSceneLabel, markerScene,
      markerLyricLabel, markerLyric,
      addBtn, beatBtn
    );

    const field = (label, control) => App.el('div', { class: 'fld' }, [label, control]);
    markerForm.className = 'song-form';
    markerForm.replaceChildren(
      field(markerNameLabel, markerName),
      field(markerTimeLabel, markerTime),
      field(markerSceneLabel, markerScene),
      field(markerLyricLabel, markerLyric),
      App.el('div', { class: 'row song-actions' }, [addBtn, beatBtn])
    );
    markerList.className = 'song-markers';
    canvas.className = 'song-wave';
    card.className = 'card song-panel';

    card.append(
      field(listLabel, select),
      field(uploadLabel, App.el('div', { class: 'row' }, [upload, uploadBtn])),
      audio, canvas,
      markerForm,
      markerList
    );
    root.append(card, status);

    const model = {
      songs: [],
      songId: null,
      song: null,
      waveform: [],
      beats: [],
      markers: [],
      duration: 0,
      loading: false
    };

    // Track fetch races so stale responses don't overwrite newer state
    let songsReq = 0;
    let songReq = 0;
    let persisting = false;
    let lastSceneKey = '';

    function setStatus(msg) {
      status.textContent = msg || '';
    }

    async function loadSongs() {
      if (OperatorAccess.guest) return;
      const req = ++songsReq;
      model.loading = true;
      setStatus('Loading songs…');
      try {
        const res = await fetch('/api/songs');
        if (!res.ok) throw new Error('Failed to load songs');
        const data = await res.json();
        if (req !== songsReq) return; // stale
        model.songs = Array.isArray(data.songs) ? data.songs : [];
        renderSelect();
        setStatus('');
      } catch (e) {
        if (req !== songsReq) return;
        setStatus(e.message || 'Error loading songs');
      } finally {
        if (req === songsReq) model.loading = false;
      }
    }

    function renderSelect() {
      select.innerHTML = '';
      for (const s of model.songs) {
        const opt = App.el('option', { value: String(s.id) }, s.name || String(s.id));
        select.append(opt);
      }
      if (model.songId != null) select.value = String(model.songId);
    }

    function hydrate(state) {
      if (persisting) return;

      fillScenes();

      const song = state && state.show && state.show.song;
      const remoteId = song && song.id != null ? String(song.id) : null;

      if (remoteId === null) {
        if (model.songId != null) {
          model.songId = null;
          model.markers = [];
          select.value = '';
          renderMarkers();
        }
      } else {
        if (remoteId !== String(model.songId)) {
          model.songId = remoteId;
          model.markers = Array.isArray(song.markers) ? song.markers.slice() : [];
          select.value = model.songId;
          renderMarkers();
          loadSong(remoteId);
        } else if (Array.isArray(song.markers)) {
          const newMarkers = song.markers.slice();
          const oldMarkers = model.markers || [];
          const changed = newMarkers.length !== oldMarkers.length || newMarkers.some((m, i) => {
            const o = oldMarkers[i];
            return !o || m.name !== o.name || m.time !== o.time || m.scene !== o.scene || m.lyric !== o.lyric;
          });
          if (changed) {
            model.markers = newMarkers;
            renderMarkers();
          }
        }
      }

      if (state.show && state.show.duration != null && model.duration === 0) {
        model.duration = Number(state.show.duration) || 0;
      }

      if (!model.songs.length && !model.loading) {
        loadSongs();
      }
    }

    async function loadSong(id) {
      const req = ++songReq;
      setStatus('Loading song…');
      try {
        const res = await fetch('/api/songs/' + encodeURIComponent(id));
        if (!res.ok) throw new Error('Failed to load song');
        const data = await res.json();
        if (req !== songReq) return; // stale
        model.song = data;
        model.waveform = Array.isArray(data.waveform) ? data.waveform : [];
        model.beats = Array.isArray(data.beats) ? data.beats : [];
        model.duration = Number(data.duration) || 0;
        audio.src = '/songs/' + encodeURIComponent(id);
        drawWaveform();
        renderMarkers();
        setStatus('');
      } catch (e) {
        if (req !== songReq) return;
        setStatus(e.message || 'Error loading song');
      }
    }

    function drawWaveform() {
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const peaks = model.waveform;
      if (!peaks.length) return;

      // Normalize peaks to [-1, 1] range
      let maxAbs = 0;
      for (const p of peaks) {
        const v = Math.abs(Number(p));
        if (Number.isFinite(v) && v > maxAbs) maxAbs = v;
      }
      if (maxAbs === 0) maxAbs = 1;

      ctx.fillStyle = App.ink('accent');
      const mid = canvas.height / 2;
      const barW = Math.max(1, canvas.width / peaks.length);
      for (let i = 0; i < peaks.length; i++) {
        const v = Number(peaks[i]);
        if (!Number.isFinite(v)) continue;
        const norm = v / maxAbs;
        const h = Math.abs(norm) * mid;
        const x = (i / peaks.length) * canvas.width;
        ctx.fillRect(x, mid - h, barW, h * 2);
      }
    }

    function renderMarkers() {
      markerList.innerHTML = '';
      for (const m of model.markers) {
        const li = App.el('li', { class: 'row' });
        li.append(App.el('span', { class: 'sp' }, `${m.name} @ ${m.time}s`));
        if (m.scene) li.append(App.el('span', { class: 'chip' }, `scene ${m.scene}`));
        if (m.lyric) li.append(App.el('span', { class: 'chip' }, `lyric ${m.lyric}`));
        const rm = App.el('button', { class: 'btn sm bad', type: 'button' }, 'Remove');
        rm.addEventListener('click', async () => {
          const pending = persisting;
          persisting = true;
          try {
            model.markers = model.markers.filter(x => x !== m);
            renderMarkers();
            await persist();
          } finally {
            persisting = pending;
          }
        });
        li.append(rm);
        markerList.append(li);
      }
    }

    async function persist() {
      const doc = App.show();
      if (!doc) return;
      if (model.songId != null) {
        const existing = doc.song && String(doc.song.id) === String(model.songId);
        if (!existing) {
          doc.song = { id: model.songId, markers: model.markers.slice() };
          doc.duration = Math.max(1, model.duration);
        } else {
          doc.song.markers = model.markers.slice();
        }
      }
      persisting = true;
      try {
        await App.configure(doc);
      } finally {
        persisting = false;
      }
    }

    select.addEventListener('change', async () => {
      const id = select.value;
      if (!id) return;
      const pending = persisting;
      persisting = true;
      try {
        model.songId = id;
        model.markers = [];
        await loadSong(id);
        await persist();
      } finally {
        persisting = pending;
      }
    });

    App.on('state', hydrate);

    uploadBtn.addEventListener('click', async () => {
      if (!OperatorAccess.guard()) return;
      const file = upload.files && upload.files[0];
      if (!file) {
        setStatus('Choose a file first');
        return;
      }
      setStatus('Uploading…');
      const pending = persisting;
      persisting = true;
      try {
        const res = await fetch('/api/songs/upload/' + encodeURIComponent(file.name), {
          method: 'PUT',
          body: file
        });
        if (!res.ok) throw new Error('Upload failed');
        const meta = await res.json();
        model.songId = String(meta.id);
        await loadSongs();
        select.value = model.songId;
        await loadSong(model.songId);
        await persist();
        setStatus('Uploaded');
      } catch (e) {
        setStatus(e.message || 'Upload error');
      } finally {
        persisting = pending;
      }
    });

    canvas.addEventListener('click', (ev) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width) return;
      const ratio = (ev.clientX - rect.left) / rect.width;
      const pos = Math.max(0, Math.min(model.duration, ratio * model.duration));
      audio.currentTime = pos;
    });

    // Transport API: App.transport(action, payload)
    audio.addEventListener('play', () => {
      App.transport('play', { position: audio.currentTime });
    });
    audio.addEventListener('pause', () => {
      App.transport('pause', { position: audio.currentTime });
    });
    audio.addEventListener('seeked', () => {
      App.transport('seek', { position: audio.currentTime });
    });

    markerForm.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const name = markerName.value.trim();
      const time = Number(markerTime.value);
      if (!name || !Number.isFinite(time)) {
        setStatus('Name and time required');
        return;
      }
      const scene = markerScene.value || null;
      const lyric = markerLyric.value || '';
      model.markers.push({ name, time, scene, lyric });
      renderMarkers();
      await persist();
      setStatus('Marker added');
    });

    beatBtn.addEventListener('click', () => {
      if (!model.beats.length) {
        setStatus('No beats available');
        return;
      }
      const t = Number(markerTime.value);
      if (!Number.isFinite(t)) {
        setStatus('Enter a time first');
        return;
      }
      let best = model.beats[0];
      let bestDist = Math.abs(best - t);
      for (const b of model.beats) {
        const d = Math.abs(b - t);
        if (d < bestDist) {
          best = b;
          bestDist = d;
        }
      }
      markerTime.value = String(best);
    });

    function fillScenes() {
      const doc = App.show();
      const scenes = (doc && doc.scenes) || [];
      const key = scenes.map(s => typeof s === 'string' ? s : (s.id || s.name)).join('|');
      if (key === lastSceneKey) return;
      lastSceneKey = key;
      const currentVal = markerScene.value;
      markerScene.innerHTML = '';
      markerScene.append(App.el('option', { value: '' }, 'None'));
      for (const s of scenes) {
        const id = typeof s === 'string' ? s : (s.id || s.name);
        markerScene.append(App.el('option', { value: String(id) }, String(s.name || id)));
      }
      if (currentVal) markerScene.value = currentVal;
    }

    fillScenes();
    loadSongs();

    root._songModel = model;
  }
});
