/* ui/panel_lib.js — Biblioteca: shaders, demos y proyectos */
(() => {
  'use strict';

  const P = 'lib';

  App.addCSS(`
    .${P}-wrap { display: flex; flex-direction: column; gap: 18px; }
    .${P}-sec { background: var(--panel); border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px; }
    .${P}-sec h2 { margin: 0 0 10px; font-size: 15px; letter-spacing: .04em; text-transform: uppercase; color: var(--dim); font-weight: 600; }
    .${P}-sec h2 .cnt { color: var(--accent); font-family: var(--mono); font-size: 12px; margin-left: 8px; }
    .${P}-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
    .${P}-bar input[type=search] { background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: 8px; padding: 7px 10px; font-size: 13px; min-width: 160px; }
    .${P}-bar input[type=search]:focus-visible { outline: 2px solid var(--accent); }
    .${P}-bar select { background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: 8px; padding: 7px 10px; font-size: 13px; }
    .${P}-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
    .${P}-card { position: relative; background: var(--panel2); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; cursor: pointer; transition: border-color .15s, transform .15s; }
    .${P}-card:hover { border-color: var(--accent); transform: translateY(-1px); }
    .${P}-card.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
    .${P}-card.dead { opacity: .45; cursor: not-allowed; }
    .${P}-card.dead:hover { border-color: var(--line); transform: none; }
    .${P}-banner { aspect-ratio: 16/9; background: var(--bg); overflow: hidden; }
    .${P}-banner img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .${P}-open { position: absolute; inset: 0; z-index: 1; background: transparent; border: 0; cursor: pointer; }
    .${P}-open:focus-visible { outline-offset: -3px; }
    .${P}-author a { position: relative; z-index: 2; }
    .${P}-body { padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; }
    .${P}-title { font-size: 13px; font-weight: 600; color: var(--text); line-height: 1.25; }
    .${P}-author { font-size: 11px; color: var(--dim); }
    .${P}-author a { color: var(--accent); text-decoration: none; }
    .${P}-author a:hover { text-decoration: underline; }
    .${P}-chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 4px; }
    .${P}-note { font-size: 11px; color: var(--dim); margin-top: 10px; line-height: 1.4; }
    .${P}-demos { display: flex; gap: 8px; flex-wrap: wrap; }
    .${P}-proj { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 10px; }
    .${P}-proj input[type=text] { flex: 1 1 220px; background: var(--panel2); border: 1px solid var(--line); color: var(--text); border-radius: 8px; padding: 7px 10px; font-size: 13px; }
    .${P}-proj input[type=text]:focus { outline: none; border-color: var(--accent); }
    .${P}-plist { display: flex; flex-direction: column; gap: 6px; }
    .${P}-prow { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--panel2); border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
    .${P}-prow .name { font-size: 13px; color: var(--text); font-family: var(--mono); }
    .${P}-io { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .${P}-io input[type=file] { color: var(--dim); font-size: 12px; }
    .${P}-empty { color: var(--dim); font-size: 12px; padding: 6px 0; }
    @media (max-width: 760px) {
      .${P}-grid { grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); }
      .${P}-proj input[type=text] { flex: 1 1 100%; }
    }
  `);

  function fmtDemo(n) {
    const s = String(n).replace(/_/g, ' ');
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  function validProjectName(n) {
    if (!n || !n.trim()) return false;
    if (n.length > 96) return false;
    if (/[\/\\]/.test(n)) return false;
    if (/[\u0000-\u001f\u007f]/.test(n)) return false;
    return true;
  }

  const COST = { low: ['ok', 'bajo'], medium: ['warn', 'medio'], high: ['bad', 'alto'] };

  App.panel({
    id: P,
    title: 'Biblioteca',
    icon: '📚',
    order: 50,

    init(root) {
      const wrap = App.el('div', { class: `${P}-wrap` });

      /* ---------- SHADERS ---------- */
      const shadersSec = App.el('div', { class: `${P}-sec` });
      const shadersH = App.el('h2', {}, 'Shaders', App.el('span', { class: `${P}-cnt` }, ''));
      const shadersBar = App.el('div', { class: `${P}-bar` });
      const searchInput = App.el('input', {
        type: 'search',
        'aria-label': 'Buscar shaders',
        placeholder: 'Buscar título o autor…',
        oninput: () => { state.search = searchInput.value; renderShaders(); }
      });
      const costSel = App.el('select', {
        onchange: () => { state.cost = costSel.value; renderShaders(); }
      });
      costSel.append(App.el('option', { value: '' }, 'Todos los costes'));
      costSel.append(App.el('option', { value: 'low' }, 'Bajo'));
      costSel.append(App.el('option', { value: 'medium' }, 'Medio'));
      costSel.append(App.el('option', { value: 'high' }, 'Alto'));
      shadersBar.append(searchInput, costSel);
      const shadersGrid = App.el('div', { class: `${P}-grid` });
      const shadersNote = App.el('div', { class: `${P}-note` },
        'Los shaders de Shadertoy con CC BY-NC-SA 3.0 son de uso no comercial.'
      );
      shadersSec.append(shadersH, shadersBar, shadersGrid, shadersNote);

      /* ---------- DEMOS ---------- */
      const demosSec = App.el('div', { class: `${P}-sec` });
      const demosH = App.el('h2', {}, 'Demos');
      const demosBox = App.el('div', { class: `${P}-demos` });
      demosSec.append(demosH, demosBox);

      const audioPresets = App.el('div', { class: `${P}-sec` },
        App.el('h2', {}, 'Presets de audio'),
        App.el('p', { class: `${P}-note` }, 'Selecciona una entrada de audio o activa Ensayo en Dispositivos.'));
      const audioPresetList = App.el('div', { class: `${P}-plist` });
      for (const preset of App.state.audioPresets || []) {
        const apply = App.el('button', {
          class: 'btn sm',
          'aria-label': 'Cargar ' + preset.name,
          onclick: async () => {
            if (!confirm('¿Cargar «' + preset.name + '»? Se reemplazará el show actual.')) return;
            if (await App.post('/api/audio-preset', { id: preset.id })) App.toast('Preset cargado · ' + preset.name, 'ok');
          }
        }, 'Cargar');
        audioPresetList.append(App.el('div', { class: `${P}-prow` },
          App.el('div', {}, App.el('div', { class: `${P}-title` }, preset.name),
            App.el('div', { class: `${P}-author` }, preset.description)), apply));
      }
      audioPresets.append(audioPresetList);

      /* ---------- PROYECTOS ---------- */
      const projSec = App.el('div', { class: `${P}-sec` });
      const projH = App.el('h2', {}, 'Proyectos');
      const projBar = App.el('div', { class: `${P}-proj` });
      const projInput = App.el('input', {
        type: 'text',
        placeholder: 'Nombre del proyecto',
        maxlength: 96
      });
      const saveBtn = App.el('button', {
        class: 'btn pri sm',
        onclick: () => {
          const n = projInput.value.trim();
          if (!validProjectName(n)) { App.toast('Nombre inválido (no vacío, sin / \\ ni control, ≤96)', 'bad'); return; }
          App.project('save', n);
          App.toast('Proyecto guardado: ' + n, 'ok');
        }
      }, 'Guardar');
      projBar.append(projInput, saveBtn);
      const projList = App.el('div', { class: `${P}-plist` });
      projSec.append(projH, projBar, projList);

      /* ---------- EXPORTAR / IMPORTAR ---------- */
      const ioSec = App.el('div', { class: `${P}-sec` });
      const ioH = App.el('h2', {}, 'Exportar / importar show');
      const ioBar = App.el('div', { class: `${P}-io` });
      const dlBtn = App.el('button', {
        class: 'btn sm',
        onclick: () => {
          if (!App.state || !App.state.show) { App.toast('No hay show para exportar', 'bad'); return; }
          const blob = new Blob([JSON.stringify(App.state.show, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = App.el('a', { href: url, download: 'shaderdesk-show.json' });
          document.body.append(a);
          a.click();
          a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          App.toast('Show descargado', 'ok');
        }
      }, 'Descargar JSON');
      const fileInput = App.el('input', {
        type: 'file',
        accept: '.json,application/json',
        onchange: () => {
          const f = fileInput.files && fileInput.files[0];
          if (!f) return;
          const reader = new FileReader();
          reader.onload = () => {
            let doc;
            try { doc = JSON.parse(String(reader.result)); }
            catch (e) { App.toast('JSON inválido: ' + e.message, 'bad'); fileInput.value = ''; return; }
            if (!doc || typeof doc !== 'object') { App.toast('JSON no es un objeto', 'bad'); fileInput.value = ''; return; }
            App.configure(doc);
            App.toast('Show importado', 'ok');
            fileInput.value = '';
          };
          reader.onerror = () => { App.toast('No se pudo leer el archivo', 'bad'); fileInput.value = ''; };
          reader.readAsText(f);
        }
      });
      ioBar.append(dlBtn, fileInput);
      ioSec.append(ioH, ioBar);

      wrap.append(audioPresets, shadersSec, demosSec, App.videoLibrary(), projSec, ioSec);
      root.append(wrap);

      /* ---------- estado local del panel ---------- */
      const shaderCards = new Map();
      const state = {
        search: '',
        cost: '',
        shaders: null,
        shadersErr: false,
        fetched: false,
        sigShaders: '',
        sigDemos: '',
        sigProjects: ''
      };

      async function loadShaders() {
        if (state.fetched) return;
        state.fetched = true;
        try {
          const r = await fetch('/api/shaders');
          if (!r.ok) throw new Error('HTTP ' + r.status);
          const j = await r.json();
          state.shaders = Array.isArray(j.shaders) ? j.shaders : [];
          state.shadersErr = false;
        } catch (e) {
          state.shaders = null;
          state.shadersErr = true;
        }
        renderShaders();
      }

      function renderShaders() {
        const list = state.shaders || [];
        const q = state.search.trim().toLowerCase();
        const costFilter = state.cost;
        const filtered = list.filter(s => {
          if (costFilter && s.cost !== costFilter) return false;
          if (!q) return true;
          const t = String(s.title || '').toLowerCase();
          const a = String(s.author || '').toLowerCase();
          return t.includes(q) || a.includes(q);
        });
        const sig = JSON.stringify([state.shadersErr, state.shaders == null, filtered]);
        if (sig === state.sigShaders) {
          for (const [id, card] of shaderCards) setActive(card, id === App.state.shader);
          return;
        }
        state.sigShaders = sig;

        shadersGrid.textContent = '';
        shaderCards.clear();
        if (state.shadersErr) {
          shadersGrid.append(App.el('div', { class: `${P}-empty` }, 'No se pudo cargar la biblioteca. ',
            App.el('button', { type: 'button', class: 'btn', onclick: () => {
              state.fetched = false;
              loadShaders();
            } }, 'Reintentar')));
          return;
        }
        if (state.shaders == null) {
          shadersGrid.append(App.el('div', { class: `${P}-empty` }, 'Cargando shaders…'));
          return;
        }
        if (!filtered.length) {
          shadersGrid.append(App.el('div', { class: `${P}-empty` }, 'Sin resultados.'));
          return;
        }
        const active = App.state && App.state.shader;
        for (const s of filtered) {
          const runnable = !!s.runnable;
          const card = App.el('article', {
            class: `${P}-card${runnable ? '' : ' dead'}${s.id === active ? ' on' : ''}`,
            title: s.title || s.id
          });
          const banner = App.el('div', { class: `${P}-banner` });
          if (s.thumbnail) banner.append(App.el('img', { src: s.thumbnail, alt: '', loading: 'lazy',
            width: 320, height: 180, onerror: event => event.target.remove() }));
          const body = App.el('div', { class: `${P}-body` });
          body.append(App.el('div', { class: `${P}-title` }, String(s.title || s.id || '')));

          const authorLine = App.el('div', { class: `${P}-author` });
          const author = String(s.author || '');
          const url = String(s.url || '');
          if (url.startsWith('https://')) {
            authorLine.append(App.el('a', {
              href: url,
              target: '_blank',
              rel: 'noopener noreferrer'
            }, author || 'autor'));
          } else {
            authorLine.append(author || '—');
          }
          body.append(authorLine);

          const chips = App.el('div', { class: `${P}-chips` });
          const c = COST[s.cost] || ['warn', s.cost || '?'];
          chips.append(App.el('span', { class: `chip ${c[0]}` }, c[1]));
          if (Number.isFinite(s.dual_gpu_ms)) {
            const ms = s.dual_gpu_ms.toLocaleString('es', { maximumFractionDigits: 1 });
            chips.append(App.el('span', { class: 'chip ok', title: 'Dos pasadas de proyección en GPU, con malla y solape' }, `${ms} ms GPU`));
          } else if (Number.isFinite(s.drm_fps)) {
            const fps = s.drm_fps.toLocaleString('es', { maximumFractionDigits: 1 });
            chips.append(App.el('span', { class: 'chip ok', title: 'Mínimo medido en la Pi 4 a 720p' }, `${fps} fps`));
          }
          if (s.uses_channels) chips.append(App.el('span', { class: 'chip acc' }, 'canales'));
          if (!runnable) chips.append(App.el('span', { class: 'chip bad' }, 'NO ejecutable'));
          if (s.license_note) chips.append(App.el('span', { class: 'chip' }, s.license_note));
          body.append(chips);

          card.append(banner, body);

          if (runnable) card.append(App.el('button', {
            type: 'button', class: `${P}-open`, 'aria-label': s.title || s.id,
            onclick: () => App.shader(s.id)
          }));
          shaderCards.set(s.id, card);
          setActive(card, s.id === active);
          shadersGrid.append(card);
        }
      }

      function setActive(card, active) {
        card.classList.toggle('on', active);
        const button = card.querySelector(`.${P}-open`);
        if (button && button.getAttribute('aria-pressed') !== String(active)) {
          button.setAttribute('aria-pressed', String(active));
        }
      }

      function renderDemos() {
        const demos = (App.state && Array.isArray(App.state.demos)) ? App.state.demos : [];
        const sig = JSON.stringify(demos);
        if (sig === state.sigDemos) return;
        state.sigDemos = sig;
        demosBox.textContent = '';
        if (!demos.length) {
          demosBox.append(App.el('div', { class: `${P}-empty` }, 'No hay demos disponibles.'));
          return;
        }
        for (const n of demos) {
          const btn = App.el('button', {
            class: 'btn sm',
            onclick: () => {
              if (!confirm('¿Cargar la demo "' + fmtDemo(n) + '"? Se reemplazará el show actual.')) return;
              App.demo(n);
              App.toast('Demo: ' + fmtDemo(n), 'ok');
            }
          }, fmtDemo(n));
          demosBox.append(btn);
        }
      }

      function renderProjects() {
        const projects = (App.state && Array.isArray(App.state.projects)) ? App.state.projects : [];
        const sig = JSON.stringify(projects);
        if (sig === state.sigProjects) return;
        state.sigProjects = sig;
        projList.textContent = '';
        if (!projects.length) {
          projList.append(App.el('div', { class: `${P}-empty` }, 'No hay proyectos guardados.'));
          return;
        }
        for (const n of projects) {
          const row = App.el('div', { class: `${P}-prow` });
          row.append(App.el('span', { class: 'name' }, String(n)));
          row.append(App.el('button', {
            class: 'btn sm',
            onclick: () => {
              App.project('load', n);
              App.toast('Proyecto cargado: ' + n, 'ok');
            }
          }, 'Cargar'));
          projList.append(row);
        }
      }

      /* precarga nombre del show actual en el input (solo si el usuario no ha escrito) */
      function prefillProjectName() {
        if (!App.state || !App.state.show) return;
        if (projInput.value) return;
        const name = String(App.state.show.name || '');
        if (name) projInput.value = name;
      }

      /* ---------- render(state) ---------- */
      function render(s) {
        if (!s) return;
        renderShaders();
        renderDemos();
        renderProjects();
        prefillProjectName();
      }

      /* exponer para el render del panel */
      root._libRender = render;

      /* carga inicial de shaders */
      loadShaders();
    },

    render(state) {
      const root = this.root;
      if (!root || !root._libRender) return;
      root._libRender(state);
    }
  });
})();
