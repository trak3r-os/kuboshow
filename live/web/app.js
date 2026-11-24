"use strict";

const API = {
  state: "/api/state",
  project: (id) => "/api/projects/" + encodeURIComponent(id),
  media: (name) => "/api/media/" + encodeURIComponent(name),
  live: "/api/live"
};

const $ = (id) => document.getElementById(id);

const els = {
  stageStatus: $("stage-status"),
  stageStatusText: $("stage-status-text"),
  projectSelect: $("project-select"),
  projectNew: $("project-new"),
  projectRename: $("project-rename"),
  projectSave: $("project-save"),
  projectDelete: $("project-delete"),
  projectNameContainer: $("project-name-container"),
  projectName: $("project-name"),
  projectIdContainer: $("project-id-container"),
  projectId: $("project-id"),
  mediaUpload: $("media-upload"),
  mediaProgress: $("media-progress"),
  mediaList: $("media-list"),
  cueAdd: $("cue-add"),
  cueDuplicate: $("cue-duplicate"),
  cueList: $("cue-list"),
  cueEditSection: $("cue-edit-section"),
  cueName: $("cue-name"),
  cueKind: $("cue-kind"),
  cueCaptureParams: $("cue-capture-params"),
  cueCaptureSource: $("cue-capture-source"),
  cueSceneParams: $("cue-scene-params"),
  cueSource: $("cue-source"),
  cueSpeed: $("cue-speed"),
  cueSpeedValue: $("cue-speed-value"),
  cueHue: $("cue-hue"),
  cueHueValue: $("cue-hue-value"),
  cueVideoParams: $("cue-video-params"),
  cueVideoSource: $("cue-video-source"),
  outputZoom: $("output-zoom"),
  outputZoomValue: $("output-zoom-value"),
  outputX: $("output-x"),
  outputXValue: $("output-x-value"),
  outputY: $("output-y"),
  outputYValue: $("output-y-value"),
  outputKeystone: $("output-keystone"),
  outputKeystoneValue: $("output-keystone-value"),
  cueSave: $("cue-save"),
  cueCancel: $("cue-cancel"),
  goButton: $("go-button"),
  prevButton: $("prev-button"),
  nextButton: $("next-button"),
  stopButton: $("stop-button"),
  blackoutButton: $("blackout-button"),
  liveStatus: $("live-status"),
  liveStatusText: $("live-status-text"),
  liveError: $("live-error")
};

const SCENE_SOURCES = ["tunnel", "waves", "grid"];
const CUE_KINDS = ["scene", "video", "capture"];
const SCENE_LABELS = {
  tunnel: "Neon tunnel",
  waves: "Waves",
  grid: "Grid (calibration)"
};

const state = {
  projects: [],
  media: [],
  live: {
    project: null,
    index: null,
    blackout: false,
    stage: { mode: "unknown", decoder: null, error: null }
  },
  draft: null,
  draftOriginal: null,
  selectedIndex: null,
  dirty: false,
  saving: false,
  loadingProject: false,
  lastProjectsKey: "",
  lastMediaKey: "",
  pollTimer: null,
  busy: false
};

function show(el, visible) {
  if (!el) return;
  el.classList.toggle("hidden", !visible);
}

function setText(el, text) {
  if (el) el.textContent = text;
}

function setError(message) {
  setText(els.liveError, message || "");
  show(els.liveError, Boolean(message));
}

function humanError(err) {
  if (!err) return "Unknown error.";
  if (typeof err === "string") return err;
  if (err.message) return err.message;
  return "Unknown error.";
}

async function apiFetch(url, options = {}) {
  const opts = Object.assign({}, options);
  if ((opts.method || 'GET') !== 'GET' && !OperatorAccess.guard()) throw new Error('Guest mode');
  opts.headers = Object.assign({}, opts.headers || {});
  if (opts.body && !(opts.body instanceof FormData) && !opts.headers["Content-Type"]) {
    opts.headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, opts);
  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch (e) {
      data = null;
    }
  }
  if (!res.ok) {
    const msg = data && data.error ? data.error : "Error HTTP " + res.status;
    throw new Error(msg);
  }
  return data;
}

function slugify(name) {
  const base = String(name || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
  return base || "proyecto";
}

function randomSuffix() {
  return Math.random().toString(36).slice(2, 8);
}

function uniqueProjectId(name) {
  const base = slugify(name);
  let id = base;
  let n = 0;
  while (state.projects.some((p) => p.id === id) || id.length > 48) {
    n += 1;
    id = (base.slice(0, 40) + "-" + randomSuffix()).slice(0, 48);
    if (n > 20) break;
  }
  return id;
}

function clampNumber(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

function makeDefaultCue() {
  return {
    name: "Scene 1",
    kind: "scene",
    source: "tunnel",
    speed: 1,
    hue: 0
  };
}

function makeDefaultProject(name) {
  return {
    id: uniqueProjectId(name),
    name: name || "New project",
    cues: [makeDefaultCue()],
    output: { zoom: 1, x: 0, y: 0 }
  };
}

function normalizeProject(project) {
  const cues = Array.isArray(project.cues) ? project.cues.slice(0, 64) : [];
  const normalizedCues = cues.map((cue) => {
    const kind = CUE_KINDS.includes(cue.kind) ? cue.kind : "scene";
    if (kind === "scene") {
      const source = SCENE_SOURCES.includes(cue.source) ? cue.source : "tunnel";
      return {
        name: String(cue.name || "Scene").slice(0, 64),
        kind: "scene",
        source,
        speed: clampNumber(cue.speed, 0.25, 3, 1),
        hue: clampNumber(cue.hue, 0, 360, 0)
      };
    } else if (kind === "capture") {
      const deviceNum = clampNumber(cue.source ? parseInt(cue.source.slice(10), 10) : 0, 0, 999, 0);
      return {
        name: String(cue.name || "Capture").slice(0, 64),
        kind: "capture",
        source: `/dev/video${deviceNum}`,
        speed: 1,
        hue: 0
      };
    }
    return {
      name: String(cue.name || "Video").slice(0, 64),
      kind: "video",
      source: String(cue.source || "").slice(0, 255),
      speed: 1,
      hue: 0
    };
  });
  if (normalizedCues.length === 0) normalizedCues.push(makeDefaultCue());
  return {
    id: String(project.id || "").slice(0, 48),
    name: String(project.name || "Project").slice(0, 64),
    cues: normalizedCues,
    output: {
      zoom: clampNumber(project.output && project.output.zoom, 1, 2, 1),
      x: clampNumber(project.output && project.output.x, -1, 1, 0),
      y: clampNumber(project.output && project.output.y, -1, 1, 0),
      keystone: clampNumber(project.output && project.output.keystone, -0.6, 0.6, 0)
    }
  };
}

function cloneProject(project) {
  return JSON.parse(JSON.stringify(project));
}

function projectSummaryKey(projects) {
  return projects.map((p) => p.id + ":" + p.name).join("|");
}

function mediaKey(media) {
  return media.join("|");
}

function renderProjects() {
  const select = els.projectSelect;
  const current = select.value;
  select.innerHTML = "";
  const optNew = document.createElement("option");
  optNew.value = "";
  optNew.textContent = "New project";
  select.appendChild(optNew);
  for (const p of state.projects) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.name + " (" + p.id + ")";
    select.appendChild(opt);
  }
  if (current && state.projects.some((p) => p.id === current)) {
    select.value = current;
  } else if (state.draft && state.draft.id) {
    select.value = state.draft.id;
  } else {
    select.value = "";
  }
}

function renderMedia() {
  const list = els.mediaList;
  list.innerHTML = "";
  if (state.media.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No videos uploaded.";
    list.appendChild(li);
    return;
  }
  for (const name of state.media) {
    const li = document.createElement("li");
    li.textContent = name;
    list.appendChild(li);
  }
}

function renderVideoOptions() {
  const select = els.cueVideoSource;
  select.innerHTML = "";
  if (state.media.length === 0) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "No videos available";
    select.appendChild(opt);
    return;
  }
  for (const name of state.media) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    select.appendChild(opt);
  }
}

function renderCueList() {
  const list = els.cueList;
  list.innerHTML = "";
  if (!state.draft) return;
  state.draft.cues.forEach((cue, index) => {
    const li = document.createElement("li");
    li.className = "cue-item";
    if (index === state.selectedIndex) li.classList.add("selected");
    if (state.live.project === state.draft.id && index === state.live.index) li.classList.add("playing");

    const kindChip = document.createElement("span");
    kindChip.className = `cue-kind ${cue.kind === "scene" ? `scene-${cue.source}` : "video"}`;
    
    const main = document.createElement("div");
    main.className = "cue-main";
    const label = document.createElement("span");
    label.className = "cue-label";
    label.textContent = (index + 1) + ". " + cue.name + " — " + (cue.kind === "scene" ? SCENE_LABELS[cue.source] || cue.source : cue.source);
    main.appendChild(kindChip);
    main.appendChild(label);

    const controls = document.createElement("div");
    controls.className = "cue-controls";

    const up = document.createElement("button");
    up.type = "button";
    up.textContent = "↑";
    up.title = "Upload";
    up.disabled = index === 0;
    up.addEventListener("click", () => moveCue(index, -1));
    controls.appendChild(up);

    const down = document.createElement("button");
    down.type = "button";
    down.textContent = "↓";
    down.title = "Lower";
    down.disabled = index === state.draft.cues.length - 1;
    down.addEventListener("click", () => moveCue(index, 1));
    controls.appendChild(down);

    const del = document.createElement("button");
    del.type = "button";
    del.textContent = "Delete";
    del.className = "danger";
    del.disabled = state.draft.cues.length <= 1;
    del.addEventListener("click", () => deleteCue(index));
    controls.appendChild(del);

    li.appendChild(main);
    li.appendChild(controls);

    li.addEventListener("click", (event) => {
      if (event.target && event.target.tagName === "BUTTON") return;
      selectCue(index);
    });

    list.appendChild(li);
  });
}

function updateLiveLabels() {
  const live = state.live;
  const stage = live.stage || {};
  const stageOk = !stage.error;
  els.stageStatus.classList.toggle("ok", stageOk);
  els.stageStatus.classList.toggle("error", !stageOk);
  setText(els.stageStatusText, stageOk ? "Stage: " + (stage.mode === "headless" ? "rehearsal" : (stage.mode || "?")) + " / " + (stage.decoder || "?") : "Stage: " + (stage.error || "error"));

  const cueListItems = els.cueList.querySelectorAll(".cue-item");
  cueListItems.forEach(item => item.classList.remove("playing"));

  if (live.project && live.index !== null && live.index !== undefined) {
    const project = state.projects.find((p) => p.id === live.project);
    const projectName = project ? project.name : live.project;
    const cueName = live.cue || ("Cue " + (live.index + 1));
    setText(els.liveStatusText, "Live: " + projectName + " — " + cueName);
    els.liveStatus.classList.toggle("ok", true);
    
    if (state.draft && state.draft.id === live.project && live.cue) {
      cueListItems.forEach((item, idx) => {
        if (state.draft.cues[idx] && state.draft.cues[idx].name === live.cue) item.classList.add("playing");
      });
    }
  } else {
    setText(els.liveStatusText, "Stopped");
    els.liveStatus.classList.toggle("ok", false);
  }
  els.liveStatus.classList.toggle("blackout", Boolean(live.blackout));
  els.blackoutButton.textContent = live.blackout ? "Blackout active" : "Blackout";
  els.blackoutButton.setAttribute("aria-pressed", live.blackout);
}

function applyState(data) {
  if (!data) return;
  const projects = Array.isArray(data.projects) ? data.projects : [];
  const media = Array.isArray(data.media) ? data.media : [];
  const live = data.live || { project: null, index: null, blackout: false, stage: { mode: "unknown", decoder: null, error: null } };

  const pKey = projectSummaryKey(projects);
  if (pKey !== state.lastProjectsKey) {
    state.projects = projects;
    state.lastProjectsKey = pKey;
    renderProjects();
  }

  const mKey = mediaKey(media);
  if (mKey !== state.lastMediaKey) {
    state.media = media;
    state.lastMediaKey = mKey;
    renderMedia();
    renderVideoOptions();
  }

  state.live = live;
  updateLiveLabels();
}

async function loadState() {
  try {
    const data = await apiFetch(API.state);
    applyState(data);
  } catch (err) {
    setError("Could not load state: " + humanError(err));
  }
}

async function loadProject(id) {
  if (!id) return null;
  const project = await apiFetch(API.project(id));
  return normalizeProject(project);
}

function setDraft(project, preserveSelection) {
  state.draft = cloneProject(project);
  state.draftOriginal = cloneProject(project);
  state.dirty = !state.projects.some((p) => p.id === project.id);
  if (!preserveSelection || state.selectedIndex === null || state.selectedIndex >= state.draft.cues.length) {
    state.selectedIndex = 0;
  }
  renderCueList();
  renderEditor();
  updateButtonStates();
}

function renderEditor() {
  if (!state.draft || state.selectedIndex === null) {
    show(els.cueEditSection, false);
    return;
  }
  const cue = state.draft.cues[state.selectedIndex];
  if (!cue) {
    show(els.cueEditSection, false);
    return;
  }
  show(els.cueEditSection, true);

  els.cueName.value = cue.name;
  els.cueKind.value = cue.kind;

  show(els.cueSceneParams, cue.kind === "scene");
  show(els.cueVideoParams, cue.kind === "video");
  show(els.cueCaptureParams, cue.kind === "capture");
  if (cue.kind === "capture") {
    els.cueCaptureSource.value = cue.source.slice(10);
  }

  if (cue.kind === "scene") {
    els.cueSource.value = cue.source;
    els.cueSpeed.value = cue.speed;
    els.cueSpeedValue.textContent = Number(cue.speed).toFixed(2);
    els.cueHue.value = cue.hue;
    els.cueHueValue.textContent = String(Math.round(cue.hue));
  } else {
    renderVideoOptions();
    if (cue.source && state.media.includes(cue.source)) {
      els.cueVideoSource.value = cue.source;
    } else if (state.media.length > 0) {
      els.cueVideoSource.value = state.media[0];
    } else {
      els.cueVideoSource.value = "";
    }
  }

  els.outputZoom.value = state.draft.output.zoom;
  els.outputZoomValue.textContent = Number(state.draft.output.zoom).toFixed(2);
  els.outputX.value = state.draft.output.x;
  els.outputXValue.textContent = Number(state.draft.output.x).toFixed(2);
  els.outputY.value = state.draft.output.y;
  els.outputYValue.textContent = Number(state.draft.output.y).toFixed(2);
  els.outputKeystone.value = state.draft.output.keystone;
  els.outputKeystoneValue.textContent = Number(state.draft.output.keystone).toFixed(2);
}

function markDirty() {
  state.dirty = true;
  updateButtonStates();
}

function selectCue(index) {
  if (!state.draft || index < 0 || index >= state.draft.cues.length) return;
  state.selectedIndex = index;
  renderCueList();
  renderEditor();
}

function moveCue(index, delta) {
  if (!state.draft) return;
  const target = index + delta;
  if (target < 0 || target >= state.draft.cues.length) return;
  const cues = state.draft.cues;
  const tmp = cues[index];
  cues[index] = cues[target];
  cues[target] = tmp;
  state.selectedIndex = target;
  markDirty();
  renderCueList();
  renderEditor();
}

function deleteCue(index) {
  if (!state.draft || state.draft.cues.length <= 1) return;
  state.draft.cues.splice(index, 1);
  if (state.selectedIndex >= state.draft.cues.length) {
    state.selectedIndex = state.draft.cues.length - 1;
  } else if (state.selectedIndex > index) {
    state.selectedIndex -= 1;
  }
  markDirty();
  renderCueList();
  renderEditor();
}

function addCue() {
  if (!state.draft) return;
  if (state.draft.cues.length >= 64) {
    setError("Maximum 64 cues per project.");
    return;
  }
  const cue = makeDefaultCue();
  cue.name = "Scene " + (state.draft.cues.length + 1);
  state.draft.cues.push(cue);
  state.selectedIndex = state.draft.cues.length - 1;
  markDirty();
  renderCueList();
  renderEditor();
}

function duplicateCue() {
  if (!state.draft || state.selectedIndex === null) return;
  if (state.draft.cues.length >= 64) {
    setError("Maximum 64 cues per project.");
    return;
  }
  const cue = state.draft.cues[state.selectedIndex];
  const copy = cloneProject(cue);
  copy.name = cue.name + " (copia)";
  state.draft.cues.splice(state.selectedIndex + 1, 0, copy);
  state.selectedIndex += 1;
  markDirty();
  renderCueList();
  renderEditor();
}

function bindField(el, apply) {
  const handler = () => {
    if (!state.draft) return;
    apply(el.value);
    markDirty();
  };
  el.addEventListener("input", handler);
  el.addEventListener("change", handler);
}

function bindEditorFields() {
  bindField(els.cueName, (value) => {
    if (state.selectedIndex === null) return;
    state.draft.cues[state.selectedIndex].name = String(value).slice(0, 64);
  });

  bindField(els.cueKind, (value) => {
    if (state.selectedIndex === null) return;
    const cue = state.draft.cues[state.selectedIndex];
    cue.kind = value === "video" ? "video" : value === "capture" ? "capture" : "scene";
    if (cue.kind === "scene") {
      cue.source = SCENE_SOURCES.includes(cue.source) ? cue.source : "tunnel";
      cue.speed = clampNumber(cue.speed, 0.25, 3, 1);
      cue.hue = clampNumber(cue.hue, 0, 360, 0);
    } else if (cue.kind === "capture") {
      cue.source = `/dev/video${clampNumber(parseInt(cue.source.slice(10), 10) || 0, 0, 999, 0)}`;
    } else {
      cue.source = state.media.length > 0 ? state.media[0] : "";
    }
    renderEditor();
  });

  bindField(els.cueSource, (value) => {
    if (state.selectedIndex === null) return;
    state.draft.cues[state.selectedIndex].source = SCENE_SOURCES.includes(value) ? value : "tunnel";
  });

  bindField(els.cueSpeed, (value) => {
    if (state.selectedIndex === null) return;
    const n = clampNumber(value, 0.25, 3, 1);
    state.draft.cues[state.selectedIndex].speed = n;
    els.cueSpeedValue.textContent = n.toFixed(2);
  });

  bindField(els.cueHue, (value) => {
    if (state.selectedIndex === null) return;
    const n = clampNumber(value, 0, 360, 0);
    state.draft.cues[state.selectedIndex].hue = n;
    els.cueHueValue.textContent = String(Math.round(n));
  });

  bindField(els.cueVideoSource, (value) => {
    if (state.selectedIndex === null) return;
    state.draft.cues[state.selectedIndex].source = String(value).slice(0, 255);
  });

  bindField(els.cueCaptureSource, (value) => {
    if (state.selectedIndex === null) return;
    const n = clampNumber(Number(value), 0, 999, 0);
    state.draft.cues[state.selectedIndex].source = `/dev/video${n}`;
  });

  bindField(els.outputZoom, (value) => {
    const n = clampNumber(value, 1, 2, 1);
    state.draft.output.zoom = n;
    els.outputZoomValue.textContent = n.toFixed(2);
  });

  bindField(els.outputX, (value) => {
    const n = clampNumber(value, -1, 1, 0);
    state.draft.output.x = n;
    els.outputXValue.textContent = n.toFixed(2);
  });

  bindField(els.outputY, (value) => {
    const n = clampNumber(value, -1, 1, 0);
    state.draft.output.y = n;
    els.outputYValue.textContent = n.toFixed(2);
  });

  bindField(els.outputKeystone, (value) => {
    const n = clampNumber(value, -0.6, 0.6, 0);
    state.draft.output.keystone = n;
    els.outputKeystoneValue.textContent = n.toFixed(2);
  });
}

function cancelCueEdit() {
  if (!state.draft || !state.draftOriginal) return;
  if (!state.projects.some((p) => p.id === state.draft.id)) return;
  const ok = window.confirm("Revert project to last saved. Discard all changes?");
  if (!ok) return;
  setDraft(state.draftOriginal, false);
  els.projectName.value = state.draft.name;
}

async function saveProject() {
  if (!state.draft) return;
  if (state.saving) return;
  state.saving = true;
  try {
    const project = normalizeProject(state.draft);
    const saved = await apiFetch(API.project(project.id), {
      method: "PUT",
      body: JSON.stringify(project)
    });
    const normalized = normalizeProject(saved);
    await loadState();
    setDraft(normalized, true);
    setError("");
  } catch (err) {
    setError("Could not save the project: " + humanError(err));
  } finally {
    state.saving = false;
  }
}

async function switchProject(id) {
  if (state.dirty) {
    const ok = window.confirm("There are unsaved changes. Discard them and switch to another Project?");
    if (!ok) {
      els.projectSelect.value = state.draft ? state.draft.id : "";
      return;
    }
  }
  if (!id) {
    const name = "New project";
    const project = makeDefaultProject(name);
    setDraft(project, false);
    els.projectSelect.value = "";
    show(els.projectNameContainer, true);
    els.projectName.value = project.name;
    els.projectId.value = project.id;
    setError("");
    return;
  }
  state.loadingProject = true;
  try {
    const project = await loadProject(id);
    setDraft(project, false);
    els.projectSelect.value = project.id;
    show(els.projectNameContainer, true);
    els.projectName.value = project.name;
    els.projectId.value = project.id;
    setError("");
  } catch (err) {
    setError("Could not load the project: " + humanError(err));
  } finally {
    state.loadingProject = false;
  }
}

async function newProject() {
  if (state.dirty) {
    const ok = window.confirm("There are unsaved changes. Discard them and create a new Project?");
    if (!ok) return;
  }
  const name = "New project";
  const project = makeDefaultProject(name);
  setDraft(project, false);
  els.projectSelect.value = "";
  show(els.projectNameContainer, true);
  els.projectName.value = project.name;
  els.projectId.value = project.id;
  setError("");
}

function renameProject() {
  if (!state.draft) return;
  show(els.projectNameContainer, true);
  els.projectName.focus();
}

async function deleteProject() {
  if (!state.draft) return;
  const id = state.draft.id;
  if (!id) return;
  const ok = window.confirm("Delete the project " + id + "? This action cannot be undone.");
  if (!ok) return;
  try {
    await apiFetch(API.project(id), { method: "DELETE" });
    if (state.live.project === id) {
      await liveAction({ action: "stop" });
    }
    state.dirty = false;
    state.draft = null;
    state.draftOriginal = null;
    state.selectedIndex = null;
    show(els.cueEditSection, false);
    els.cueList.innerHTML = "";
    els.projectSelect.value = "";
    els.projectId.value = "";
    els.projectName.value = "";
    show(els.projectNameContainer, false);
    await loadState();
    setError("");
  } catch (err) {
    setError("Could not delete the project: " + humanError(err));
  }
}

async function uploadMedia(file) {
  if (!file || !OperatorAccess.guard()) return;
  if (!/\.mp4$/i.test(file.name)) {
    setError("The file must be a .mp4.");
    return;
  }
  const safeName = file.name
    .replace(/[^A-Za-z0-9._-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 120);
  if (!safeName) {
    setError("Invalid file name.");
    return;
  }
  els.mediaProgress.value = 0;
  try {
    const data = await uploadWithProgress(API.media(safeName), file);
    if (data && data.error) throw new Error(data.error);
    await loadState();
    setError("");
  } catch (err) {
    setError("Could not upload the video: " + humanError(err));
  } finally {
    els.mediaProgress.value = 0;
    els.mediaUpload.value = "";
  }
}

function uploadWithProgress(url, file) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url, true);
    xhr.setRequestHeader("Content-Type", "video/mp4");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        els.mediaProgress.value = Math.round((event.loaded / event.total) * 100);
      }
    };
    xhr.onload = () => {
      let data = null;
      try {
        data = JSON.parse(xhr.responseText || "null");
      } catch (e) {
        data = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        reject(new Error(data && data.error ? data.error : "Error HTTP " + xhr.status));
      }
    };
    xhr.onerror = () => reject(new Error("Network error during upload."));
    xhr.send(file);
  });
}

async function liveAction(payload) {
  if (state.busy) return;
  state.busy = true;
  try {
    const data = await apiFetch(API.live, {
      method: "POST",
      body: JSON.stringify(payload)
    });
    applyState(data);
    setError("");
  } catch (err) {
    setError("Could not execute the live action: " + humanError(err));
  } finally {
    state.busy = false;
  }
}

async function go() {
  if (!state.draft) {
    setError("Select or create a project before GO.");
    return;
  }
  if (state.dirty) {
    setError("Save the Project before GO.");
    return;
  }
  if (state.selectedIndex === null) {
    setError("Select a cue before GO.");
    return;
  }
  await liveAction({
    action: "go",
    project: state.draft.id,
    index: state.selectedIndex
  });
}

async function nextCue() {
  await liveAction({ action: "next" });
}

async function prevCue() {
  await liveAction({ action: "prev" });
}

async function stopLive() {
  await liveAction({ action: "stop" });
}

async function toggleBlackout() {
  const value = !state.live.blackout;
  await liveAction({ action: "blackout", value });
}

function pollLive() {
  apiFetch(API.state)
    .then((data) => {
      if (!data) return;
      const projects = Array.isArray(data.projects) ? data.projects : [];
      const media = Array.isArray(data.media) ? data.media : [];
      const pKey = projectSummaryKey(projects);
      if (pKey !== state.lastProjectsKey) {
        state.projects = projects;
        state.lastProjectsKey = pKey;
        renderProjects();
      }
      const mKey = mediaKey(media);
      if (mKey !== state.lastMediaKey) {
        state.media = media;
        state.lastMediaKey = mKey;
        renderMedia();
        renderVideoOptions();
      }
      state.live = data.live || state.live;
      updateLiveLabels();
    })
    .catch((err) => {
      setError("Could not update live state: " + humanError(err));
    });
}

function startPolling() {
  if (state.pollTimer) return;
  state.pollTimer = setInterval(pollLive, 1000);
}

function bindButtons() {
  els.projectSelect.addEventListener("change", () => {
    switchProject(els.projectSelect.value);
  });

  els.projectNew.addEventListener("click", newProject);
  els.projectRename.addEventListener("click", renameProject);
  els.projectSave.addEventListener("click", saveProject);
  els.projectDelete.addEventListener("click", deleteProject);

  els.projectName.addEventListener("input", () => {
    if (!state.draft) return;
    state.draft.name = String(els.projectName.value || "").slice(0, 64);
    markDirty();
  });

  els.mediaUpload.addEventListener("change", () => {
    const file = els.mediaUpload.files && els.mediaUpload.files[0];
    if (file) uploadMedia(file);
  });

  els.cueAdd.addEventListener("click", addCue);
  els.cueDuplicate.addEventListener("click", duplicateCue);
  els.cueSave.addEventListener("click", saveProject);
  els.cueCancel.addEventListener("click", cancelCueEdit);

  els.goButton.addEventListener("click", go);
  els.prevButton.addEventListener("click", prevCue);
  els.nextButton.addEventListener("click", nextCue);
  els.stopButton.addEventListener("click", stopLive);
  els.blackoutButton.addEventListener("click", toggleBlackout);
  
  // Initialize button states
  updateButtonStates();
}

async function initialLoad() {
  await OperatorAccess.init();
  await loadState();
  let preferred = null;
  if (state.projects.some((p) => p.id === "demo")) {
    preferred = "demo";
  } else if (state.projects.length > 0) {
    preferred = state.projects[0].id;
  }
  if (preferred) {
    await switchProject(preferred);
  } else {
    await newProject();
  }
  startPolling();
}

window.addEventListener("beforeunload", (event) => {
  if (state.dirty) {
    event.preventDefault();
    event.returnValue = "There are unsaved changes.";
  }
});

bindEditorFields();
bindButtons();
initialLoad();

function updateButtonStates() {
  els.projectSave.textContent = state.dirty ? "Save changes" : "Saved";
  els.goButton.disabled = state.dirty || !state.draft || state.selectedIndex === null;
}
