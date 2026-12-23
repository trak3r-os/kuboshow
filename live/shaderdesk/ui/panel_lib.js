/* ui/panel_lib.js — Library: start a show, projects, shaders, demos, audio presets, clips, export */
(() => {
  'use strict';

  const P = 'lib';
  const L = LibraryLogic;
  const CHUNK = 36;                                   // shader cards drawn per step (keeps a phone smooth)

  App.addCSS(`
    .${P}-wrap { display: flex; flex-direction: column; gap: 18px; }
    .${P}-sec { background: var(--panel); border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px; }
    .${P}-sec h2 { margin: 0 0 6px; }
    .${P}-sec h2 .${P}-cnt { color: var(--accent); font-family: var(--mono); font-size: var(--t12); margin-left: 8px; }
    .${P}-lead { margin: 0 0 12px; color: var(--dim); font-size: var(--t13); line-height: 1.4; }
    .${P}-replaces { margin: 0 0 12px; font-size: var(--t12); color: var(--amber); }
    .${P}-bar { display: flex; gap: 8px 10px; align-items: center; flex-wrap: wrap; margin-bottom: 10px; }
    .${P}-bar input[type=search] { background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: var(--r-sm); padding: 7px 10px; font-size: var(--t14); min-height: var(--touch); flex: 1 1 200px; min-width: 0; }
    .${P}-bar input[type=search]:focus-visible { outline: 2px solid var(--accent); }
    .${P}-chips { display: flex; gap: 6px; flex-wrap: wrap; }
    .${P}-chips .btn { padding-inline: 12px; }
    .${P}-label { color: var(--dim); font-size: var(--t12); }
    .${P}-count { font-size: var(--t12); color: var(--dim); margin: 0 0 10px; }
    .${P}-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }
    .${P}-card { position: relative; background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); overflow: hidden; display: flex; flex-direction: column; cursor: pointer; transition: border-color .15s; content-visibility: auto; contain-intrinsic-size: auto 240px; }
    .${P}-card:hover { border-color: var(--accent); }
    .${P}-card.on { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent) inset; }
    .${P}-card.dead { opacity: .45; cursor: not-allowed; }
    .${P}-banner { aspect-ratio: 16/9; background: var(--bg); overflow: hidden; }
    .${P}-banner img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .${P}-onair { position: absolute; top: 6px; left: 6px; z-index: 2; background: var(--accent); color: var(--accent-ink); font-size: var(--t11); font-weight: 700; letter-spacing: .05em; text-transform: uppercase; border-radius: 99px; padding: 2px 9px; }
    .${P}-card:not(.on) .${P}-onair { display: none; }
    .${P}-open { position: absolute; inset: 0; z-index: 1; background: transparent; border: 0; cursor: pointer; }
    .${P}-open:focus-visible { outline-offset: -3px; }
    .${P}-author a { position: relative; z-index: 2; }
    .${P}-body { padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; }
    .${P}-title { font-size: var(--t14); font-weight: 600; color: var(--text); line-height: 1.25; overflow-wrap: anywhere; }
    .${P}-author { font-size: var(--t12); color: var(--dim); }
    .${P}-author a { color: var(--accent); text-decoration: none; }
    .${P}-author a:hover { text-decoration: underline; }
    .${P}-cardchips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
    .${P}-decks { position: relative; z-index: 2; display: flex; gap: 6px; padding: 0 12px 10px; }
    .${P}-decks .btn { flex: 1; }
    .${P}-note { font-size: var(--t12); color: var(--dim); margin-top: 10px; line-height: 1.4; }
    .${P}-more { display: flex; justify-content: center; margin-top: 12px; }
    .${P}-proj { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 10px; }
    .${P}-proj input[type=text] { flex: 1 1 220px; min-width: 0; min-height: var(--touch); background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: var(--r-sm); padding: 7px 10px; font-size: var(--t14); }
    .${P}-proj input[type=text]:focus { outline: none; border-color: var(--accent); }
    .${P}-plist { display: flex; flex-direction: column; gap: 6px; }
    .${P}-prow { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); padding: 6px 10px; }
    .${P}-prow.now { border-color: var(--accent); }
    .${P}-prow .name { font-size: var(--t14); color: var(--text); overflow-wrap: anywhere; }
    .${P}-prow .${P}-author { margin-top: 2px; }
    .${P}-io { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .${P}-io input[type=file] { color: var(--dim); font-size: var(--t13); max-width: 100%; }
    .${P}-empty { color: var(--dim); font-size: var(--t13); padding: 6px 0; }
    .${P}-shows { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }
    .${P}-show { background: var(--panel2); border: 1px solid var(--line); border-radius: var(--r-sm); overflow: hidden; display: flex; flex-direction: column; }
    .${P}-poster { aspect-ratio: 16/9; background: linear-gradient(135deg, #12202b, #1c1530); display: grid; place-items: center; color: var(--dim); font-size: var(--t13); overflow: hidden; }
    .${P}-poster video { width: 100%; height: 100%; object-fit: cover; display: block; cursor: pointer; }
    .${P}-show .${P}-body { flex: 1; }
    .${P}-show h3 { margin: 0; font-size: var(--t14); font-weight: 600; color: var(--text); }
    .${P}-show p { margin: 0; font-size: var(--t12); color: var(--dim); line-height: 1.4; }
    .${P}-acts { display: flex; gap: 6px; margin-top: auto; padding-top: 6px; }
    .${P}-acts .btn:first-child { flex: 1; }
    .${P}-fav { position: absolute; top: 6px; right: 6px; z-index: 2; background: var(--panel2); border: 1px solid var(--line); color: var(--dim); border-radius: var(--r-sm); min-width: 40px; min-height: var(--touch-m); font-size: var(--t16); cursor: pointer; }
    .${P}-fav:hover { border-color: var(--accent); color: var(--accent); }
    .${P}-fav.on { color: var(--amber); border-color: var(--amber); }
    .${P}-fav:focus-visible { outline: 2px solid var(--accent); }
    .${P}-own { position: relative; z-index: 2; display: flex; justify-content: flex-end; padding: 0 12px 10px; margin-top: auto; }
    dialog.dlg.${P}-import { width: min(560px, 92vw); }
    .${P}-import form { display: grid; gap: 10px; }
    .${P}-import label { display: grid; gap: 4px; color: var(--dim); font-size: var(--t12); min-width: 0; }
    .${P}-import input, .${P}-import textarea { background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: var(--r-sm); padding: 7px 10px; font: inherit; font-size: var(--t14); min-width: 0; width: 100%; box-sizing: border-box; }
    .${P}-import input { min-height: var(--touch); }
    .${P}-import textarea { font-family: var(--mono); font-size: var(--t12); resize: vertical; white-space: pre; }
    .${P}-result { margin: 0; font-size: var(--t13); line-height: 1.4; white-space: pre-wrap; overflow-wrap: anywhere; max-height: 30vh; overflow: auto; }
    .${P}-result.bad { color: var(--bad); font-family: var(--mono); font-size: var(--t12); }
    .${P}-result:empty { display: none; }
    @media (max-width: 760px) {
      .${P}-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
      .${P}-shows { grid-template-columns: 1fr; }
      .${P}-poster { aspect-ratio: 21/9; }
      .${P}-proj input[type=text] { flex: 1 1 100%; }
      .${P}-body { padding: 8px 10px; }
      .${P}-decks { padding: 0 10px 8px; }
    }
  `);

  const fmtDemo = n => { const s = String(n).replace(/_/g, ' '); return s.charAt(0).toUpperCase() + s.slice(1); };

  function validProjectName(n) {
    if (!n || !n.trim()) return false;
    if (n.length > 96) return false;
    if (/[\/\\]/.test(n)) return false;
    if (/[\u0000-\u001f\u007f]/.test(n)) return false;
    return true;
  }

  const COST = { low: ['ok', 'low'], medium: ['warn', 'medium'], high: ['bad', 'high'] };
  const COST_HELP = {
    low: 'Runs smoothly on the Raspberry Pi',
    medium: 'Fine on the Pi, may slow down with heavy effects',
    high: 'Heavy: can drop frames on the Pi',
  };

  const ask = (message, opts) => App.confirm ? App.confirm(message, opts) : Promise.resolve(confirm(message));

  /* The three start-a-show recipes, in this order, then every other demo. */
  const TEMPLATES = [
    { id: 'song_visualizer', title: 'Song Visualizer', desc: 'Three audio-reactive looks ready for live audio. No song import needed.' },
    { id: 'live_camera_remix', title: 'Live Camera Remix', desc: 'Three looks with a sample clip; it can also use a camera.' },
    { id: 'event_rundown', title: 'Event Rundown', desc: 'Three looks you step through by hand (manual cues), with notes per cue.' },
  ];
  const TEMPLATE_IDS = new Set(TEMPLATES.map(t => t.id));
  const PREVIEWS = new Set(['song_visualizer', 'live_camera_remix', 'event_rundown', 'history_remix', 'glitch_chain', 'flow_ribbons',
    'diffusion_regimes', 'print_lab', 'terrain_loops', 'moire_gratings', 'truchet_connections', 'motion_installation', 'kinetic_type']);
  /* One plain line per demo (what you get), so nobody has to load it to find out. */
  const DEMO_INFO = {
    apertura: 'A 30-second opening with a timeline of animated changes.',
    audio_reactivo: 'An image and a grid that react to the audio input.',
    cenit_nocturno: 'Three looks, sound-linked sliders and trigger rules. 3 minutes.',
    espectro_de_apertura: 'Three looks, sound-linked sliders and trigger rules. 3 minutes.',
    marea_y_cristal: 'Three looks, sound-linked sliders and trigger rules. 3 minutes.',
    trama_de_cobre: 'Three looks, sound-linked sliders and trigger rules. 3 minutes.',
    christmas_eve: 'Three projection zones with a 36-second festive loop.',
    diffusion_regimes: 'Three looks of the Diffusion Garden shader.',
    dos_proyectores: 'An image and a grid laid out for two projectors. 90 seconds.',
    facade_mapping: 'Five projection zones for mapping a building facade.',
    living_facade: 'Twelve walls that react to the windows: fire, rain, ivy, cracks… and a window that changes shape.',
    flow_ribbons: 'Two looks of flowing ribbons, with one sound link.',
    generative_studies: 'Three generative-art looks.',
    glitch_chain: 'Three glitch looks chained one after another.',
    history_remix: 'Four remixed looks you can launch from the Scenes panel.',
    kinetic_type: 'Three looks built on moving typography.',
    midi_live: 'A video deck mixed with a shader, with 8 links ready for MIDI knobs.',
    pulsar_night: 'Ten looks that draw the recent sound as ridges, tunnels, a skyline and a galaxy.',
    moire_gratings: 'Two moire-pattern looks with a sound link.',
    motion_installation: 'Three looks for a gallery installation, with sample footage.',
    neon_stage: 'Four projection zones on a neon stage grid.',
    prism_hall: 'One scene across five panels, with a chasing outline and four travelling pulses.',
    print_lab: 'Three print-style looks.',
    terrain_loops: 'Two looping terrain looks with a sound link.',
    truchet_connections: 'Two Truchet-tile pattern looks with a sound link.',
  };

  App.panel({
    id: P,
    title: 'Library',
    icon: '📚',
    order: 50,

    init(root) {
      const wrap = App.el('div', { class: `${P}-wrap` });
      const replaceNotes = [];                          // paragraphs that say what a Load would replace
      const replacesNote = () => { const p = App.el('p', { class: `${P}-replaces`, role: 'note' }); replaceNotes.push(p); return p; };

      const showStatus = () => (App.projectStatus ? App.projectStatus() : null);
      /* A Load replaces the whole show: ask only when something not yet saved as a project would be lost. */
      async function confirmReplace(what) {
        const show = App.state && App.state.show;
        if (!L.hasContent(show) || showStatus() === 'saved') return true;
        return ask(`${what} replaces ${L.replacesText(show)}. Anything not saved as a project is lost.`,
          { danger: true, ok: 'Replace', title: 'Replace the open show?' });
      }
      function replacesText(show) {
        if (!L.hasContent(show)) return 'Nothing to lose: the open show is empty.';
        const saved = showStatus() === 'saved';
        return `Loading replaces ${L.replacesText(show)}.` + (saved ? ' It is saved as a project, so nothing is lost.' : ' It has changes not saved as a project: save it under Projects first to keep it.');
      }

      /* ---------- START A SHOW ---------- */
      const startSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Start a show' });
      const startGrid = App.el('div', { class: `${P}-shows` });
      startSec.append(App.el('h2', {}, 'Start a show'),
        App.el('p', { class: `${P}-lead` }, 'Pick a ready-made show to build on. Each one comes with scenes and a cue list.'),
        replacesNote(), startGrid);

      /* ---------- PROJECTS ---------- */
      const projSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Projects' });
      const projInput = App.el('input', { type: 'text', 'aria-label': 'Project name', placeholder: 'Project name, e.g. Gala 2026', maxlength: 96 });
      const saveBtn = App.el('button', {
        type: 'button', class: 'btn pri',
        onclick: async () => {
          const n = projInput.value.trim();
          if (!validProjectName(n)) { App.toast('Invalid name (not empty, no / \\ or control, ≤96)', 'bad'); return; }
          const exists = (App.state.projects || []).includes(n);
          if (exists && n !== App.state.show.name
            && !await ask(`A project called "${n}" already exists. Replace it with the show on screen?`, { danger: true, ok: 'Replace', title: 'Replace project?' })) return;
          if (await App.project('save', n)) App.toast('Project saved: ' + n, 'ok');
        }
      }, 'Save project');
      const projList = App.el('div', { class: `${P}-plist` });
      projSec.append(App.el('h2', {}, 'Projects'),
        App.el('p', { class: `${P}-lead` }, 'A project is the whole show saved under a name: scenes, links, timeline and projection. Save before you load something else.'),
        App.el('div', { class: `${P}-proj` }, projInput, saveBtn), projList);

      /* ---------- SHADERS ---------- */
      const shadersSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Shaders' });
      const shadersH = App.el('h2', {}, 'Shaders', App.el('span', { class: `${P}-cnt` }, ''));
      const searchInput = App.el('input', {
        type: 'search', 'aria-label': 'Search shaders', placeholder: 'Search title or author…',
        oninput: () => { state.search = searchInput.value; refilter(); }
      });
      const toggle = (text, key, label) => {
        const b = App.el('button', {
          type: 'button', class: 'btn sm', 'aria-pressed': 'false', 'aria-label': label || text,
          onclick: () => { state[key] = !state[key]; b.setAttribute('aria-pressed', String(state[key])); b.classList.toggle('on', state[key]); refilter(); }
        }, text);
        return b;
      };
      const costButtons = [['', 'All'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High']].map(([value, text]) => {
        const b = App.el('button', {
          type: 'button', class: 'btn sm' + (value === '' ? ' on' : ''), 'aria-pressed': String(value === ''), title: COST_HELP[value] || 'Every shader',
          'aria-label': value ? text + ' cost' : 'All costs',
          onclick: () => { state.cost = value; costButtons.forEach(c => { const on = c.value === value; c.el.classList.toggle('on', on); c.el.setAttribute('aria-pressed', String(on)); }); refilter(); }
        }, text);
        return { value, text, el: b };
      });
      const favToggle = toggle('★ Favorites', 'favOnly', 'Favorites only');
      const licenseToggle = toggle('Commercial use', 'commercial', 'Commercial use only');
      const knobsToggle = toggle('With knobs', 'knobsOnly', 'Only shaders whose Knob 1–4 are named, so you know what they do');
      const measuredToggle = toggle('Measured only', 'measuredOnly');
      measuredToggle.setAttribute('aria-pressed', 'true');
      measuredToggle.classList.add('on');
      measuredToggle.title = 'Hides shaders with no frame rate measured on the Pi. Your imports are always listed.';
      const importedToggle = toggle('Imported', 'userOnly', 'Imported shaders only');
      measuredToggle.hidden = importedToggle.hidden = true;      // until there is something to filter
      const importBtn = App.el('button', { type: 'button', class: 'btn sm edit-only', onclick: () => openImport() }, 'Import shader');
      const shadersBar = App.el('div', { class: `${P}-bar` }, searchInput,
        App.el('div', { class: `${P}-chips`, role: 'group', 'aria-label': 'Cost' },
          App.el('span', { class: `${P}-label` }, 'Cost'), ...costButtons.map(c => c.el)),
        App.el('div', { class: `${P}-chips` }, favToggle, knobsToggle, licenseToggle, measuredToggle, importedToggle, importBtn));
      const shadersCount = App.el('p', { class: `${P}-count`, role: 'status' }, 'Loading shaders…');
      const shadersGrid = App.el('div', { class: `${P}-grid` });
      const moreBtn = App.el('button', { type: 'button', class: 'btn', hidden: true, onclick: () => drawMore() }, 'Show more');
      const shadersNote = App.el('div', { class: `${P}-note` },
        'Shadertoy shaders (CC BY-NC-SA 3.0) are for non-commercial use.');
      shadersSec.append(shadersH,
        App.el('p', { class: `${P}-lead` }, 'Tap a shader to put it on screen. Cost is how hard it makes the GPU work: the Raspberry Pi runs Low smoothly, High can drop frames, so test it before the show.'),
        shadersBar, shadersCount, shadersGrid, App.el('div', { class: `${P}-more` }, moreBtn), shadersNote);

      /* ---------- DEMOS ---------- */
      const demosSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Demos' });
      const demosBox = App.el('div', { class: `${P}-shows` });
      demosSec.append(App.el('h2', {}, 'Demos'),
        App.el('p', { class: `${P}-lead` }, 'Example shows to learn from or adapt.'), replacesNote(), demosBox);

      /* ---------- AUDIO PRESETS ---------- */
      const audioSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Audio presets' });
      const audioList = App.el('div', { class: `${P}-plist` });
      audioSec.append(App.el('h2', {}, 'Audio presets'),
        App.el('p', { class: `${P}-lead` }, 'Ready-made sound reactions. Pick an audio input or turn on Rehearsal in Devices to hear them move. A preset keeps your projector setup and replaces the rest of the show.'),
        replacesNote(), audioList);
      for (const preset of App.state.audioPresets || []) {
        audioList.append(App.el('div', { class: `${P}-prow` },
          App.el('div', {}, App.el('div', { class: `${P}-title` }, preset.name),
            App.el('div', { class: `${P}-author` }, preset.description)),
          App.el('button', {
            type: 'button', class: 'btn sm', 'aria-label': 'Load ' + preset.name,
            onclick: async () => {
              if (!await confirmReplace(`The preset "${preset.name}"`)) return;
              if (await App.post('/api/audio-preset', { id: preset.id })) App.toast('Preset loaded · ' + preset.name, 'ok');
            }
          }, 'Load')));
      }

      /* ---------- EXPORT / IMPORT ---------- */
      const ioSec = App.el('section', { class: `${P}-sec`, 'aria-label': 'Export and import' });
      const dlBtn = App.el('button', {
        type: 'button', class: 'btn sm',
        onclick: () => {
          if (!App.state || !App.state.show) { App.toast('No show to export', 'bad'); return; }
          const blob = new Blob([JSON.stringify(App.state.show, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = App.el('a', { href: url, download: 'shaderdesk-show.json' });
          document.body.append(a);
          a.click();
          a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          App.toast('Show downloaded', 'ok');
        }
      }, 'Download show file');
      const fileInput = App.el('input', {
        type: 'file', accept: '.json,application/json', 'aria-label': 'Show file to import',
        onchange: () => {
          const f = fileInput.files && fileInput.files[0];
          if (!f) return;
          const reader = new FileReader();
          reader.onload = async () => {
            let doc;
            try { doc = JSON.parse(String(reader.result)); }
            catch (e) { App.toast('That file is not a valid show: ' + e.message, 'bad'); fileInput.value = ''; return; }
            if (!doc || typeof doc !== 'object' || Array.isArray(doc)) { App.toast('That file is not a show', 'bad'); fileInput.value = ''; return; }
            if (await confirmReplace(`The file "${f.name}"`)) {
              if (await App.configure(doc)) App.toast('Show imported', 'ok');
            }
            fileInput.value = '';
          };
          reader.onerror = () => { App.toast('Could not read the file', 'bad'); fileInput.value = ''; };
          reader.readAsText(f);
        }
      });
      ioSec.append(App.el('h2', {}, 'Export / import show'),
        App.el('p', { class: `${P}-lead` }, 'Take a show to another machine as a file, or bring one in. Importing replaces the open show.'),
        App.el('div', { class: `${P}-io` }, dlBtn, fileInput));

      wrap.append(startSec, App.videoLibrary(), App.brandLibrary(), projSec, shadersSec, demosSec, audioSec, ioSec);
      root.append(wrap);

      /* ---------- local panel state ---------- */
      const state = {
        search: '', cost: '', commercial: false, favOnly: false, knobsOnly: false, measuredOnly: true, userOnly: false,
        shaders: null, shadersErr: false, fetched: false,
        list: [], shown: 0, activeKey: null, sigDemos: '', sigProjects: ''
      };
      const shaderCards = new Map();

      const FAV_KEY = 'kuboshow.lib.favs';
      const favs = (() => {
        try {
          const arr = JSON.parse(localStorage.getItem(FAV_KEY) || '[]');
          return new Set(Array.isArray(arr) ? arr.filter(x => typeof x === 'string') : []);
        } catch (e) { return new Set(); }
      })();
      const saveFavs = () => { try { localStorage.setItem(FAV_KEY, JSON.stringify([...favs])); } catch (e) { /* storage unavailable */ } };

      function loadShaders() {
        if (state.fetched) return;
        state.fetched = true;
        // Not App.shaderCatalog: the Library also lists the unmeasured shaders, which no other chooser offers.
        fetch('/api/shaders').then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          .then(j => { state.shaders = ShaderRank.sort((j.shaders || []).concat(j.unmeasured || [])); state.shadersErr = false; })
          .catch(() => { state.shaders = null; state.shadersErr = true; })
          .finally(() => refilter());
      }

      /* The shaders "Measured only" leaves; the counts of the header and the cost chips are about these. */
      const pool = () => (state.shaders || []).filter(s => !(state.measuredOnly && L.isUnmeasured(s)));
      function countShaders() {
        if (!state.shaders) return;
        const list = pool();
        const counts = L.countByCost(list);
        costButtons.forEach(c => { c.el.textContent = c.value ? `${c.text} · ${counts[c.value]}` : `All · ${list.length}`; });
        shadersH.querySelector(`.${P}-cnt`).textContent = String(list.length);
        measuredToggle.hidden = !state.shaders.some(L.isUnmeasured);
        importedToggle.hidden = !state.shaders.some(s => s.user) && !state.userOnly;
      }

      /* Every chooser re-reads the list after an import or a delete. */
      function shadersChanged() {
        App.emit('shaders');
        state.fetched = false;
        loadShaders();
      }

      async function sendShader(body) {
        const response = await fetch('/api/shader/import', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        let reply = {};
        try { reply = await response.json(); } catch (e) { /* reported by the status below */ }
        return { status: response.status, reply };
      }

      function openImport() {
        const code = App.el('textarea', { rows: 10, spellcheck: false, 'aria-label': 'Shader code', placeholder: 'Shadertoy (mainImage), a GLSL fragment with void main(), or ISF' });
        const title = App.el('input', { type: 'text', maxlength: 80, 'aria-label': 'Title' });
        const author = App.el('input', { type: 'text', maxlength: 120, 'aria-label': 'Author (optional)' });
        const license = App.el('input', { type: 'text', maxlength: 120, 'aria-label': 'Licence (optional)', placeholder: 'e.g. MIT, CC BY-NC-SA 3.0' });
        const result = App.el('p', { class: `${P}-result`, role: 'alert' });
        const file = App.el('input', {
          type: 'file', accept: L.SHADER_FILES, 'aria-label': 'Shader file',
          onchange: () => {
            const chosen = file.files && file.files[0];
            if (!chosen) return;
            if (chosen.size > L.MAX_SHADER_BYTES) { say('The shader is larger than 128 KB.', true); file.value = ''; return; }
            const reader = new FileReader();
            reader.onload = () => { code.value = String(reader.result); if (!title.value.trim()) title.value = L.titleFromFile(chosen.name); say(''); };
            reader.onerror = () => say('Could not read the file.', true);
            reader.readAsText(chosen);
          }
        });
        const say = (text, bad) => { result.textContent = text; result.classList.toggle('bad', !!bad); };
        const submit = App.el('button', { type: 'submit', class: 'btn pri' }, 'Import');
        const close = App.el('button', { type: 'button', class: 'btn', onclick: () => dlg.close() }, 'Cancel');

        async function run(overwrite) {
          const body = { code: code.value, title: title.value.trim(), author: author.value.trim(), license: license.value.trim(), overwrite };
          const { status, reply } = await sendShader(body);
          if (status === 409 && !overwrite) {
            if (await ask(reply.error + ' Replace it?', { danger: true, ok: 'Replace', title: 'Replace imported shader?' })) return run(true);
            return say('Nothing was changed. Use another title to keep both.', false);
          }
          if (status !== 200) return say(reply.error || 'Error ' + status, true);
          say([reply.message, ...(reply.notes || [])].join('\n'), false);
          submit.hidden = true;
          close.textContent = 'Close';
          state.userOnly = true;                       // show what has just arrived
          importedToggle.setAttribute('aria-pressed', 'true');
          importedToggle.classList.add('on');
          shadersChanged();
        }

        const dlg = App.el('dialog', { class: `dlg ${P}-import`, 'aria-labelledby': `${P}-import-title` },
          App.el('h2', { id: `${P}-import-title` }, 'Import shader'),
          App.el('form', {
            novalidate: true,
            onsubmit: async event => {
              event.preventDefault();
              if (submit.disabled) return;
              const problem = L.importProblem(code.value, title.value);
              if (problem) return say(problem, true);
              if (!OperatorAccess.guard()) return;
              submit.disabled = true;
              say('Checking the shader…', false);
              try { await run(false); }
              catch (e) { say('No connection to the desk. Nothing was saved.', true); }
              finally { submit.disabled = false; }
            }
          },
          App.el('label', {}, 'File (.glsl, .frag, .fs, .txt)', file),
          App.el('label', {}, 'Code', code),
          App.el('label', {}, 'Title', title),
          App.el('label', {}, 'Author (optional)', author),
          App.el('label', {}, 'Licence (optional)', license),
          result,
          App.el('div', { class: 'dlg-actions' }, close, submit)));
        dlg.addEventListener('close', () => dlg.remove());
        document.body.append(dlg);
        dlg.showModal();
        code.focus();
      }

      async function deleteShader(s) {
        if (!await ask(`Delete the imported shader "${s.title || s.id}"? Scenes, zones and layers that use it will no longer find it.`,
          { danger: true, ok: 'Delete', title: 'Delete shader?' })) return;
        if (!await App.post('/api/shader/delete', { id: s.id })) return;
        if (favs.delete(s.id)) saveFavs();
        App.toast('Shader deleted', 'ok');
        if (!state.shaders.some(other => other.user && other.id !== s.id)) {
          state.userOnly = false;
          importedToggle.setAttribute('aria-pressed', 'false');
          importedToggle.classList.remove('on');
        }
        shadersChanged();
      }

      /* Pick a shader and make sure a deck is showing shaders (otherwise tapping would change nothing on the output). */
      async function useShader(id, deck) {
        const result = await App.shader(id);
        if (!result) return;
        const v = App.state.values || {};
        if (deck) App.set({ [deck]: 'neon' });
        else if (v.deckA !== 'neon' && v.deckB !== 'neon') {
          App.set({ deckA: 'neon' });
          App.toast('Deck A now shows shaders', 'ok');
        }
      }

      function shaderCard(s) {
        const runnable = !!s.runnable;
        const fav = favs.has(s.id);
        const card = App.el('article', { class: `${P}-card${runnable ? '' : ' dead'}`, title: s.title || s.id, 'data-shader': s.id });
        const banner = App.el('div', { class: `${P}-banner` });
        if (s.thumbnail) banner.append(App.el('img', { src: s.thumbnail, alt: '', loading: 'lazy', decoding: 'async',
          width: 320, height: 180, onerror: event => event.target.remove() }));
        const body = App.el('div', { class: `${P}-body` }, App.el('div', { class: `${P}-title` }, String(s.title || s.id || '')));
        const authorLine = App.el('div', { class: `${P}-author` });
        const author = String(s.author || '');
        const url = String(s.url || '');
        if (url.startsWith('https://')) {
          authorLine.append(App.el('a', { href: url, target: '_blank', rel: 'noopener noreferrer' }, author || 'author'));
        } else authorLine.append(author || '—');
        body.append(authorLine);

        const chips = App.el('div', { class: `${P}-cardchips` });
        const c = COST[s.cost] || ['warn', s.cost || '?'];
        chips.append(App.el('span', { class: `chip ${c[0]}`, title: COST_HELP[s.cost] || '' }, c[1]));
        const knobText = ShaderRank.knobBadge(s);
        if (knobText) chips.append(App.el('span', { class: 'chip acc', title: 'Named knobs: ' + Object.values(ShaderRank.knobNames(s)).join(' · ') }, knobText));
        if (Number.isFinite(s.dual_gpu_ms)) {
          const ms = s.dual_gpu_ms.toLocaleString('en', { maximumFractionDigits: 1 });
          chips.append(App.el('span', { class: 'chip ok', title: 'Two GPU projection passes, with mesh and overlap' }, `${ms} ms GPU`));
        } else if (Number.isFinite(s.drm_fps)) {
          const fps = s.drm_fps.toLocaleString('en', { maximumFractionDigits: 1 });
          chips.append(App.el('span', { class: 'chip ok', title: 'Minimum measured on the Pi 4 at 720p' }, `${fps} fps`));
        }
        for (const chip of L.measureChips(s)) chips.append(App.el('span', { class: 'chip warn', title: chip.title }, chip.text));
        if (s.user) chips.append(App.el('span', { class: 'chip acc', title: 'Imported into this desk' }, 'imported'));
        if (s.uses_channels) chips.append(App.el('span', { class: 'chip acc', title: 'Reads textures or other buffers' }, 'textures'));
        if (s.license_note) chips.append(App.el('span', { class: 'chip' }, s.license_note));
        body.append(chips);
        card.append(App.el('span', { class: `${P}-onair` }, 'On screen'), banner, body);

        const favBtn = App.el('button', {
          type: 'button', class: `${P}-fav${fav ? ' on' : ''}`,
          'aria-label': (fav ? 'Remove from favorites: ' : 'Add to favorites: ') + (s.title || s.id),
          'aria-pressed': String(fav),
          onclick: ev => {
            ev.stopPropagation();
            if (favs.has(s.id)) favs.delete(s.id); else favs.add(s.id);
            saveFavs();
            refilter();                                  // favorites come first
          }
        }, fav ? '★' : '☆');
        card.append(favBtn);
        if (runnable) {
          card.append(App.el('button', {
            type: 'button', class: `${P}-open`, 'aria-label': s.title || s.id, 'aria-pressed': 'false',
            onclick: () => useShader(s.id)
          }));
          card.append(App.el('div', { class: `${P}-decks advanced` },
            App.el('button', { type: 'button', class: 'btn sm', 'aria-label': `Use ${s.title || s.id} on deck A`, onclick: () => useShader(s.id, 'deckA') }, 'Deck A'),
            App.el('button', { type: 'button', class: 'btn sm', 'aria-label': `Use ${s.title || s.id} on deck B`, onclick: () => useShader(s.id, 'deckB') }, 'Deck B')));
        }
        if (s.user) card.append(App.el('div', { class: `${P}-own edit-only` },
          App.el('button', { type: 'button', class: 'btn sm', 'aria-label': `Delete ${s.title || s.id}`, onclick: () => deleteShader(s) }, 'Delete')));
        shaderCards.set(s.id, card);
        return card;
      }

      /* New filter or sort: recompute the list and draw its first chunk. */
      function refilter() {
        countShaders();
        state.list = L.filterShaders(state.shaders || [], { q: state.search, cost: state.cost, license: state.commercial ? 'commercial' : '', favOnly: state.favOnly, knobsOnly: state.knobsOnly, measuredOnly: state.measuredOnly, userOnly: state.userOnly, favs });
        state.shown = 0;
        state.activeKey = null;
        shaderCards.clear();
        shadersGrid.textContent = '';
        if (state.shadersErr) {
          shadersCount.textContent = '';
          shadersGrid.append(App.el('div', { class: `${P}-empty` }, 'Could not load the shader list. ',
            App.el('button', { type: 'button', class: 'btn', onclick: () => { state.fetched = false; shadersCount.textContent = 'Loading shaders…'; loadShaders(); } }, 'Retry')));
          moreBtn.hidden = true;
          return;
        }
        if (state.shaders == null) { moreBtn.hidden = true; return; }
        if (!state.list.length) {
          shadersCount.textContent = '';
          shadersGrid.append(App.el('div', { class: `${P}-empty` }, state.favOnly && !favs.size ? 'No favorites yet. Tap the star on a shader to keep it here.' : 'No results.'));
          moreBtn.hidden = true;
          return;
        }
        drawMore();
        applyActive();
      }

      /* Draw the next chunk of cards; an observer on the button calls this when it scrolls into view. */
      function drawMore() {
        const end = L.nextChunk(state.shown, state.list.length, CHUNK);
        const frag = document.createDocumentFragment();
        for (const s of state.list.slice(state.shown, end)) frag.append(shaderCard(s));
        shadersGrid.append(frag);
        state.shown = end;
        const left = state.list.length - end;
        moreBtn.hidden = left <= 0;
        moreBtn.textContent = `Show more (${left} left)`;
        const total = pool().length;
        shadersCount.textContent = `Showing ${end} of ${state.list.length} shaders`
          + (state.list.length !== total ? ` (${total} in the library)` : '');
        applyActive();
      }
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(entries => {
          if (entries.some(e => e.isIntersecting) && !moreBtn.hidden) drawMore();
        }, { rootMargin: '400px' }).observe(moreBtn);
      }

      /* Mark the shader on screen; cheap enough for every poll. */
      function applyActive() {
        const v = App.state.values || {};
        const showing = v.deckA === 'neon' || v.deckB === 'neon';
        const key = App.state.shader + '|' + showing + '|' + shaderCards.size;
        if (key === state.activeKey) return;
        state.activeKey = key;
        for (const [id, card] of shaderCards) {
          const on = id === App.state.shader;
          card.classList.toggle('on', on);
          const open = card.querySelector(`.${P}-open`);
          if (open) open.setAttribute('aria-pressed', String(on));
          const mark = card.querySelector(`.${P}-onair`);
          const text = showing ? 'On screen' : 'Selected';
          if (mark.textContent !== text) mark.textContent = text;
        }
      }

      /* ---------- shows: start recipes and demos ---------- */
      let posterWatch = null;
      function poster(id, title) {
        const box = App.el('div', { class: `${P}-poster` });
        if (!PREVIEWS.has(id)) { box.append(title); return box; }
        const video = App.el('video', { muted: true, loop: true, playsinline: true, preload: 'none', 'aria-label': `Preview of ${title}`, title: 'Click to play the preview' });
        video.dataset.src = `/assets/preview/${id}.mp4#t=0.1`;
        video.addEventListener('click', () => { if (video.paused) video.play().catch(() => {}); else video.pause(); });
        video.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') video.play().catch(() => {}); });
        video.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') video.pause(); });
        box.append(video);
        if ('IntersectionObserver' in window) {
          posterWatch = posterWatch || new IntersectionObserver((entries, observer) => {
            for (const e of entries) if (e.isIntersecting) { e.target.src = e.target.dataset.src; e.target.preload = 'metadata'; observer.unobserve(e.target); }
          }, { rootMargin: '200px' });
          posterWatch.observe(video);
        } else video.src = video.dataset.src;
        return box;
      }

      function showCard(id, title, desc, loaded) {
        const acts = App.el('div', { class: `${P}-acts` },
          App.el('button', {
            type: 'button', class: 'btn pri', 'aria-label': 'Load ' + title,
            onclick: async () => {
              if (!await confirmReplace(`"${title}"`)) return;
              if (await App.demo(id)) { App.toast('Show: ' + title, 'ok'); loaded && App.select('mesa'); }
            }
          }, 'Load'),
          App.el('button', {
            type: 'button', class: 'btn advanced', 'aria-label': 'Stage ' + title,
            title: 'Prepares the show in the preview without touching the output',
            onclick: async () => { if (await App.post('/api/demo-stage', { name: id })) App.select('mesa'); }
          }, 'Stage'));
        return App.el('div', { class: `${P}-show` }, poster(id, title),
          App.el('div', { class: `${P}-body` }, App.el('h3', {}, title), App.el('p', {}, desc), acts));
      }

      function renderDemos() {
        const demos = (App.state && Array.isArray(App.state.demos)) ? App.state.demos : [];
        const sig = JSON.stringify(demos);
        if (sig === state.sigDemos) return;
        state.sigDemos = sig;
        startGrid.replaceChildren(...TEMPLATES.filter(t => demos.includes(t.id)).map(t => showCard(t.id, t.title, t.desc, true)));
        const others = demos.filter(n => !TEMPLATE_IDS.has(n));
        demosBox.replaceChildren(...(others.length
          ? others.map(n => showCard(n, fmtDemo(n), DEMO_INFO[n] || 'An example show.', false))
          : [App.el('div', { class: `${P}-empty` }, 'No demos available.')]));
      }

      /* ---------- projects ---------- */
      function renderProjects() {
        const projects = (App.state && Array.isArray(App.state.projects)) ? App.state.projects : [];
        const current = App.state && App.state.show ? App.state.show.name : '';
        const status = showStatus();
        const sig = JSON.stringify([projects, current, status]);
        if (sig === state.sigProjects) return;
        state.sigProjects = sig;
        if (!projects.length) {
          projList.replaceChildren(App.el('div', { class: `${P}-empty` }, 'No saved projects yet. Type a name above and press Save project.'));
          return;
        }
        projList.replaceChildren(...projects.map(n => {
          const now = n === current;
          const note = !now ? '' : status === 'dirty' ? 'Open now · unsaved changes' : 'Open now';
          return App.el('div', { class: `${P}-prow${now ? ' now' : ''}` },
            App.el('div', {}, App.el('div', { class: 'name' }, String(n)), note ? App.el('div', { class: `${P}-author` }, note) : null),
            App.el('button', {
              type: 'button', class: 'btn sm', 'aria-label': 'Load project ' + n,
              onclick: async () => {
                const unsaved = ['dirty', 'unsaved'].includes(showStatus());
                if (unsaved && !await ask(`The show on screen has changes that are not saved. Load "${n}" anyway?`,
                  { danger: true, ok: 'Load', title: 'Load project?' })) return;
                if (await App.project('load', n)) App.toast('Project loaded: ' + n, 'ok');
              }
            }, 'Load'));
        }));
      }

      /* preload the current show name in the input (only if the user has not typed) */
      function prefillProjectName() {
        if (!App.state || !App.state.show || projInput.value || document.activeElement === projInput) return;
        const name = String(App.state.show.name || '');
        if (name && name !== 'Untitled') projInput.value = name;
      }

      function renderNotes() {
        const text = replacesText(App.state.show);
        for (const p of replaceNotes) if (p.textContent !== text) p.textContent = text;
      }

      function render(s) {
        if (!s) return;
        renderDemos();
        renderProjects();
        prefillProjectName();
        renderNotes();
        if (state.shaders) applyActive();
      }

      root._libRender = render;
      loadShaders();
    },

    render(state) {
      const root = this.root;
      if (!root || !root._libRender) return;
      root._libRender(state);
    }
  });
})();
