/* cost_view.js: shows CostLogic's estimate of how a look will run on the Raspberry Pi 4: a badge per scene and one
   line on the Desk. It only informs: nothing is ever blocked. Recomputes when the looks or the shader list change. */
(() => {
  App.addCSS(`
    .cost-badge { display: inline-flex; align-items: center; gap: .3rem; border: 1px solid var(--line); border-radius: 99px;
      padding: .1rem .55rem; font-size: .75rem; color: var(--dim); }
    .cost-badge[hidden], .cost-line[hidden] { display: none; }
    .cost-badge.ok, .cost-line.ok > summary b { color: var(--ok); }
    .cost-badge.warn, .cost-line.warn > summary b { color: var(--amber); }
    .cost-badge.bad, .cost-line.bad > summary b { color: var(--bad); }
    .cost-badge.ok, .cost-badge.warn, .cost-badge.bad { border-color: currentColor; }
    .cost-badge.unknown { border-style: dashed; }
    .cost-line { margin: 0 0 .75rem; border: 1px solid var(--line); border-radius: var(--r-sm); padding: 0 .75rem; font-size: .85rem; }
    .cost-line > summary { min-height: var(--touch); padding: .5rem 0; cursor: pointer; line-height: 1.45; }
    .cost-line ul { margin: 0 0 .5rem; padding: 0; list-style: none; }
    .cost-line li { display: flex; justify-content: space-between; gap: 1rem; border-top: 1px solid var(--line-soft); padding: .2rem 0; }
    .cost-line li span:last-child { white-space: nowrap; font-family: var(--mono); color: var(--dim); }
    .cost-line p { margin: 0 0 .5rem; color: var(--dim); }
  `);
  const MARKS = {ok: '●', warn: '▲', bad: '■', unknown: '?'};
  let env = null, version = 0;
  let scenesKey = null, scenesMap = new Map(), liveKey = null, liveResult = null;

  const labels = state => Object.fromEntries(Object.keys(CostLogic.EFFECTS)
    .filter(key => state.schema[key]).map(key => [key, state.schema[key].label]));
  const byCost = parts => parts.slice().sort((a, b) => (b.ms === null ? Infinity : b.ms) - (a.ms === null ? Infinity : a.ms));
  const msText = ms => ms === null ? 'not measured' : `${ms < 1 ? '<1' : Math.round(ms)} ms`;
  const about = result => `Estimate for the Raspberry Pi 4 at ${result.width}×${result.height}, from measurements made on one. ` +
    'It is not a measurement of this look, and it never blocks a launch.';

  function scenes(state) {
    if (!env) return new Map();
    const {show} = state;
    // The zones and the quality belong to the show: picked once, not once per scene.
    const {outputs, quality} = CostLogic.lookOf({outputs: show.outputs, quality: show.quality});
    const looks = show.scenes.map(scene => [scene.name,
      CostLogic.lookOf({values: scene.base, shader: scene.shader, layers: scene.layers || show.layers})]);
    const key = version + JSON.stringify([outputs, quality, looks]);
    if (key !== scenesKey) {
      scenesKey = key;
      const context = {...env, labels: labels(state)};
      scenesMap = new Map(looks.map(([name, look]) => [name, CostLogic.estimate({...look, outputs, quality}, context)]));
    }
    return scenesMap;
  }

  function live(state) {
    if (!env) return null;
    const look = CostLogic.lookOf({values: state.values, shader: state.shader, layers: state.activeLayers,
      outputs: state.show.outputs, quality: state.show.quality});
    const key = version + JSON.stringify(look);
    if (key !== liveKey) {
      liveKey = key;
      liveResult = CostLogic.estimate(look, {...env, labels: labels(state)});
    }
    return liveResult;
  }

  const badge = () => App.el('span', {class: 'cost-badge', hidden: true});

  function paint(node, result) {
    if (node.costResult === result) return;
    node.costResult = result;
    node.hidden = !result;
    if (!result) return;
    node.className = 'cost-badge ' + result.level;
    node.textContent = `${MARKS[result.level]} Pi: ${CostLogic.summary(result)}`;
    node.title = [about(result), ...byCost(result.parts).slice(0, 5).map(item => `${item.label}: ${msText(item.ms)}`),
      ...result.notes, result.suggestion ? 'Remove first: ' + result.suggestion + '.' : ''].filter(Boolean).join('\n');
  }

  function line() {
    const word = App.el('b'), rest = App.el('span'), list = App.el('ul'), notes = App.el('div');
    const root = App.el('details', {class: 'cost-line', hidden: true}, App.el('summary', {}, word, rest), list, notes);
    let shown;
    return {
      root,
      render(state) {
        const result = live(state);
        if (result === shown) return;
        shown = result;
        root.hidden = !result;
        if (!result) return;
        root.className = 'cost-line ' + result.level;
        root.title = about(result);
        word.textContent = `${MARKS[result.level]} Pi estimate: ${CostLogic.summary(result)}`;
        const sorted = byCost(result.parts);
        const heaviest = sorted.slice(0, 2).map(item => `${item.label} (${msText(item.ms)})`).join(', ');
        rest.textContent = ` · Heaviest: ${heaviest}` + (result.suggestion ? ` · Remove first: ${result.suggestion}.` : '');
        list.replaceChildren(...sorted.slice(0, 8).map(item =>
          App.el('li', {}, App.el('span', {}, item.label), App.el('span', {}, msText(item.ms)))));
        notes.replaceChildren(...[...result.notes, about(result)].map(text => App.el('p', {}, text)));
      },
    };
  }

  App.cost = {
    // The answer of /api/shaders, which the Desk already asks for.
    setShaders(data) {
      env = {mode: data.outputMode, dual: !!data.dual,
        shaders: new Map([...(data.shaders || []), ...(data.unmeasured || [])].map(row => [row.id, row]))};
      version++;
    },
    scenes, live, badge, paint, line,
  };
})();
