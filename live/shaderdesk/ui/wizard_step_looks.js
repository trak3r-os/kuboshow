/* wizard_step_looks.js — wizard step 4: pick a shader from a thumbnail grid, save looks as scenes, order the cue list. */
(() => {
  'use strict';
  const E = App.el;
  const W = App.wizard;
  const PAGE = 12;           // thumbnails rendered per page: keeps the grid light on a phone
  let sync = () => {};

  App.addCSS(`
.wz-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(108px,1fr));gap:8px}
.wz-card{display:flex;flex-direction:column;padding:0;overflow:hidden;border:1px solid var(--line);border-radius:var(--r-sm);
  background:var(--field);color:var(--text);cursor:pointer;text-align:left;font:inherit;position:relative;min-width:0}
.wz-card:hover{border-color:var(--accent-d)}
.wz-card:disabled{cursor:default}
.wz-card .wz-pic{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#05080c}
.wz-card .wz-cap{padding:4px 6px;font-size:var(--t11);line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wz-card .wz-cost{position:absolute;top:4px;right:4px;padding:0 6px;border-radius:99px;background:#000b;font-size:var(--t10);border:1px solid var(--line)}
.wz-card .wz-knobs{position:absolute;top:4px;left:4px;padding:0 6px;border-radius:99px;background:#000b;font-size:var(--t10);color:var(--accent);border:1px solid var(--accent-d)}
.wz-card .wz-cost.medium{color:var(--warn);border-color:var(--warn-line)}
.wz-card .wz-cost.high{color:var(--bad);border-color:var(--bad-line)}
.wz-card.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.wz-card.on .wz-cap{color:var(--accent)}
.wz-search{flex:1 1 200px;min-height:var(--touch)}
.wz-cues{margin:0}
.wz-cues .wz-n{color:var(--dim);min-width:1.6em}
`);

  W.step({
    id: 'looks',
    title: 'Choose looks',
    stay: true,
    build(body) {
      let shaders = null, requested = false;     // null until /api/shaders answers; [] after a failed request
      App.on('shaders', () => { requested = false; });
      let query = '', shown = PAGE;
      let cardSig = '', current = null, cueSig = null;

      const search = E('input', { id: 'wz-search', type: 'text', class: 'wz-search', placeholder: 'Search shaders (name or author)', 'aria-label': 'Search shaders', autocomplete: 'off' });
      const grid = E('div', { class: 'wz-grid', id: 'wz-grid' });
      const count = E('p', { class: 'wz-note', role: 'status' }, 'Loading shaders…');
      const more = E('button', { id: 'wz-more', type: 'button', class: 'btn', hidden: true }, 'Show more');
      const currentLook = E('p', { class: 'wz-note' });
      const sceneInput = E('input', { id: 'wz-scene', type: 'text', maxLength: 64, 'aria-label': 'Scene name', autocomplete: 'off' });
      const fadeInput = E('input', { id: 'wz-fade', type: 'number', min: 0, max: 30, step: 0.5, value: 2, 'aria-label': 'Fade in seconds' });
      const saveScene = E('button', { id: 'wz-save-scene', type: 'button', class: 'btn pri' }, 'Save as scene');
      const cues = E('ol', { class: 'wz-list wz-cues', 'aria-label': 'Cue list' });
      body.append(
        E('p', { class: 'wz-note' }, 'Tap a thumbnail to put that look on the output. When you like it, save it as a scene; every scene becomes a cue in the running order.'),
        E('div', { class: 'wz-row' }, search),
        grid, count, more, currentLook,
        E('div', { class: 'wz-row' }, sceneInput,
          E('label', {}, 'Fade (s)', fadeInput), saveScene),
        E('div', { class: 'wz-row' }, E('button', { id: 'wz-desk', type: 'button', class: 'btn', onclick: () => App.select('mesa') }, 'Fine-tune in Desk')),
        E('h3', { class: 'wz-h' }, 'Cue list'), cues);

      const card = shader => {
        const picture = shader.thumbnail
          ? E('img', { class: 'wz-pic', src: shader.thumbnail, alt: '', loading: 'lazy', decoding: 'async', width: 320, height: 180 })
          : E('span', { class: 'wz-pic' });
        return E('button', { type: 'button', class: 'wz-card', 'data-shader': shader.id, 'aria-label': 'Use shader ' + (shader.title || shader.id),
          onclick: () => { if (!App.live.active) App.shader(shader.id); } },
        picture, E('span', { class: 'wz-cap' }, shader.title || shader.id),
        shader.cost ? E('span', { class: 'wz-cost ' + shader.cost, title: 'Rendering cost on the Pi' }, shader.cost) : null,
        ShaderRank.knobBadge(shader) ? E('span', { class: 'wz-knobs', title: 'Named knobs: ' + Object.values(ShaderRank.knobNames(shader)).join(' · ') }, ShaderRank.knobBadge(shader)) : null);
      };
      const drawGrid = () => {
        const { items, total } = WizardLogic.matchShaders(shaders, query, shown);
        const sig = items.map(s => s.id).join('|');
        if (sig !== cardSig) { cardSig = sig; current = null; grid.replaceChildren(...items.map(card)); }
        W.text(count, shaders === null ? 'Loading shaders…' : total ? `Showing ${items.length} of ${total} shaders` : 'No shader matches that search.');
        more.hidden = items.length >= total;
      };
      const markCurrent = id => {
        if (id === current) return;
        current = id;
        for (const node of grid.children) node.classList.toggle('on', node.dataset.shader === id);
      };

      search.addEventListener('input', () => { query = search.value; shown = PAGE; drawGrid(); markCurrent(App.state.shader); });
      more.addEventListener('click', () => { shown += PAGE; drawGrid(); markCurrent(App.state.shader); });

      saveScene.addEventListener('click', async () => {
        if (App.live.active) return;
        const name = WizardLogic.validName(sceneInput.value || WizardLogic.sceneName(App.state.show.scenes), 64);
        if (!name) { App.toast('Enter a scene name without / or \\', 'bad'); return; }
        const fade = Math.min(30, Math.max(0, parseFloat(fadeInput.value) || 0));
        if (await App.post('/api/scene', { action: 'save', name, fade })) {
          sceneInput.value = '';
          App.toast('Saved scene "' + name + '"');
        }
      });

      const cueButton = (label, text, onclick) => E('button', { type: 'button', class: 'btn sm', 'aria-label': label, onclick: () => { if (!App.live.active) onclick(); } }, text);
      const setCues = list => App.post('/api/scene', { action: 'set_cues', cues: list });
      const drawCues = list => {
        cues.replaceChildren(...(list.length
          ? list.map((cue, index) => E('li', {},
            E('span', { class: 'wz-n' }, index + 1),
            E('span', { class: 'wz-grow' }, cue),
            cueButton(`Launch ${cue}`, '▶', () => App.post('/api/scene', { action: 'launch', name: cue })),
            cueButton(`Move ${cue} up`, '↑', () => setCues(WizardLogic.moveCue(list, index, -1))),
            cueButton(`Move ${cue} down`, '↓', () => setCues(WizardLogic.moveCue(list, index, 1))),
            cueButton(`Remove ${cue} from the cue list`, '✕', () => setCues(WizardLogic.moveCue(list, index, 0)))))
          : [E('li', { class: 'wz-note' }, 'No cues yet: save the look above.')]));
      };

      sync = state => {
        if (!requested) {
          requested = true;
          fetch('/api/shaders').then(r => r.json()).then(data => { shaders = ShaderRank.sort(data.shaders || []); drawGrid(); markCurrent(App.state.shader); })
            .catch(() => { shaders = []; W.text(count, 'Could not load the shader list.'); });
        }
        markCurrent(state.shader);
        const title = (shaders || []).find(s => s.id === state.shader);
        W.text(currentLook, 'Current look: ' + (title ? title.title : state.shader));
        sceneInput.placeholder = WizardLogic.sceneName(state.show.scenes);
        const list = state.show.cues || [];
        const sig = JSON.stringify(list);
        if (sig !== cueSig) { cueSig = sig; drawCues(list); }
      };
    },
    render(state) { sync(state); },
  });
})();
