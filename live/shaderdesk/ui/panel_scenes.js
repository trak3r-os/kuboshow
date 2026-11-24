(() => {
  const command = (action, values = {}) => {
    const grid = App.music?.config(App.state).grid || 'off';
    if (grid !== 'off') {
      if (action === 'take') return App.music.queue('take', values, grid);
      if (action === 'launch') return App.music.queue('scene', values, grid);
      if (action === 'next' || action === 'previous') {
        const index = (App.state.scene.cue ?? -1) + (action === 'next' ? 1 : -1);
        return App.music.queue('scene', { index }, grid);
      }
    }
    return App.post('/api/scene', { action, ...values });
  };
  const button = (text, action, attrs = {}) =>
    App.el('button', { type: 'button', class: 'btn', onclick: action, ...attrs }, text);

  App.addCSS(`
    .cue-bar, .scene-form { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
    .cue-bar { margin-bottom: 1rem; }
    .cue-bar button:disabled, .scene-row button:disabled { opacity: .4; cursor: default; }
    .cue-position { color: var(--dim); margin-inline-start: .25rem; }
    .cue-group { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; padding: .35rem .5rem; border: 1px solid var(--line); border-radius: 6px; }
    .cue-group-label { color: var(--dim); font-size: .85rem; }
    .cue-stage { color: var(--accent); }
    .scene-layout { display: grid; gap: 1rem; }
    .scene-pads { display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: .65rem; }
    .scene-pad { justify-content: space-between; text-align: left; min-height: 74px; overflow-wrap: anywhere; }
    .scene-form label { display: grid; gap: .25rem; color: var(--dim); }
    .scene-form input, .scene-form select { min-height: var(--touch); }
    .scene-form input[type=number] { width: 7ch; }
    .scene-list { padding-inline-start: 1.5rem; margin-block-end: 0; }
    .scene-list li + li { margin-top: .45rem; }
    .scene-name { flex: 1; justify-content: flex-start; overflow-wrap: anywhere; }
    .scene-row { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; }
    .stage-row-btn { min-height: var(--touch); }
    @media (max-width: 390px) {
      .cue-bar, .cue-group, .scene-row { gap: .35rem; }
      .scene-pad { min-height: var(--touch); }
    }
  `);

  // Shared cue controls used by Desk and Scenes.
  App.cueControls = () => {
    const prev = button('‹ Anterior', () => command('previous'), { 'aria-label': 'Cue anterior' });
    const next = button('Siguiente ›', () => command('next'), { 'aria-label': 'Cue siguiente' });

    const liveStatus = App.el('span', { class: 'cue-position', role: 'status' });
    const stagedStatus = App.el('span', { class: 'cue-position cue-stage', role: 'status' });

    const stageNext = button('Stage next', () => stageNextAction(), { class: 'btn' });
    const take = button('Take', () => takeAction(), { class: 'btn pri' });
    const clear = button('Clear staged cue', () => clearAction(), { class: 'btn bad' });

    const liveGroup = App.el('div', { class: 'cue-group' },
      App.el('span', { class: 'cue-group-label' }, 'Live'),
      prev, next, liveStatus);
    // Stage/Take is an operator workflow; the basic view keeps only Previous/Next.
    const stagedGroup = App.el('div', { class: 'cue-group advanced' },
      App.el('span', { class: 'cue-group-label' }, 'Staged'),
      stageNext, take, clear, stagedStatus);

    const root = App.el('div', { class: 'cue-bar' }, liveGroup, stagedGroup);

    let pending = false;
    let renderedRevision = null;

    function stageNextAction() {
      if (pending) return;
      const { cue } = App.state.scene;
      const size = App.state.show.cues.length;
      const index = cue == null ? 0 : cue + 1;
      if (size === 0 || index >= size) return;
      pending = true;
      stageNext.disabled = true;
      command('stage', { index }).finally(() => {
        pending = false;
        stageNext.disabled = false;
        render(App.state);
      });
    }

    function takeAction() {
      if (pending || renderedRevision == null) return;
      const revision = renderedRevision;
      pending = true;
      take.disabled = true;
      clear.disabled = true;
      command('take', { revision }).finally(() => {
        pending = false;
        render(App.state);
      });
    }

    function clearAction() {
      if (pending || renderedRevision == null) return;
      const revision = renderedRevision;
      pending = true;
      take.disabled = true;
      clear.disabled = true;
      command('clear_stage', { revision }).finally(() => {
        pending = false;
        render(App.state);
      });
    }

    function render(state) {
      const { current, cue, staged } = state.scene;
      const size = state.show.cues.length;

      prev.disabled = cue == null || cue === 0;
      next.disabled = size === 0 || cue === size - 1;

      const liveLabel = cue == null
        ? (current ? `Live: ${current}` : 'Live: no cue')
        : `Live: ${cue + 1}/${size} · ${current}`;
      if (liveStatus.textContent !== liveLabel) liveStatus.textContent = liveLabel;

      renderedRevision = staged ? staged.revision : null;

      const stageNextIndex = cue == null ? 0 : cue + 1;
      stageNext.disabled = pending || size === 0 || stageNextIndex >= size;

      take.disabled = pending || !staged;
      clear.disabled = pending || !staged;

      let stagedLabel;
      if (!staged) {
        stagedLabel = 'Staged: none';
      } else {
        const cueNum = staged.cue == null ? 'no cue' : `cue ${staged.cue + 1}`;
        const fade = staged.fade === 0 ? 'Cut' : `${staged.fade} s`;
        stagedLabel = `Staged: ${cueNum} · ${staged.name} · ${fade}`;
      }
      const queued = state.musical?.pending.find(item => item.kind === 'take' || item.kind === 'scene');
      if (queued) stagedLabel += ' · Queued for ' + App.music.location(queued.at, state);
      if (stagedStatus.textContent !== stagedLabel) stagedStatus.textContent = stagedLabel;
    }

    return { root, render };
  };

  let pads, list, bank, nav, editName, refs, rows;
  let padsKey, listKey;

  function init(root) {
    nav = App.cueControls();
    pads = App.el('div', { class: 'scene-pads' });
    list = App.el('ol', { class: 'scene-list' });
    bank = App.el('select', { 'aria-label': 'Escena para la lista' });
    editName = App.el('input', { type: 'text', maxLength: 64, required: true });
    const fade = App.el('input', { type: 'number', min: 0, max: 15, step: .1, value: 0, required: true });
    const form = App.el('form', {
      class: 'scene-form edit-only',
      onsubmit: async event => {
        event.preventDefault();
        const name = editName.value.trim();
        if (!name) return;
        if (await command('save', { name, fade: fade.valueAsNumber })) {
          editName.value = '';
          editName.focus();
        }
      }
    }, App.el('label', {}, 'Nombre de escena', editName),
    App.el('label', {}, 'Fundido (s)', fade),
    App.el('button', { class: 'btn pri', type: 'submit' }, 'Guardar escena'));
    const editCues = App.el('div', { class: 'scene-form edit-only' }, bank,
      button('Añadir cue', () => {
        if (bank.value) setCues([...App.state.show.cues, bank.value]);
      }),
      button('Borrar escena', () => {
        if (bank.value && confirm(`¿Borrar «${bank.value}» y sus cues?`)) command('delete', { name: bank.value });
      }, { class: 'btn bad' }));
    root.append(nav.root, App.el('div', { class: 'scene-layout' },
      App.el('section', { class: 'card' }, App.el('h2', {}, 'Escenas'), pads, form),
      App.el('section', { class: 'card' }, App.el('h2', {}, 'Lista de cues'), editCues, list)));
  }

  function setCues(cues) {
    return command('set_cues', { cues });
  }

  function editCue(index, offset) {
    const cues = [...App.state.show.cues];
    if (offset === 0) cues.splice(index, 1);
    else [cues[index], cues[index + offset]] = [cues[index + offset], cues[index]];
    setCues(cues);
  }

  function render(state) {
    nav.render(state);
    const { scenes, cues } = state.show;
    const { current, cue } = state.scene;
    const nextPads = JSON.stringify(scenes.map(({ name, fade }) => [name, fade]));
    if (padsKey !== nextPads) {
      padsKey = nextPads;
      refs = scenes.map(({ name, fade }) => button(name, () => command('launch', { name }), {
        class: 'btn scene-pad',
        'aria-label': 'Lanzar ' + name, title: fade ? `Fundido de ${fade} s` : 'Cambio inmediato'
      }));
      pads.replaceChildren(...(refs.length ? refs.map((launchButton, index) => {
        const name = scenes[index].name;
        return App.el('div', { class: 'scene-row' }, launchButton, button('Stage', () => command('stage', { name }), { class: 'btn stage-row-btn advanced', 'aria-label': 'Stage scene ' + name }));
      }) : [App.el('p', { class: 'dim' }, 'Guarda el estado de la Mesa para crear una escena.')]));
      const previous = bank.value;
      bank.disabled = !scenes.length;
      bank.replaceChildren(...(scenes.length
        ? scenes.map(({ name }) => App.el('option', { value: name }, name))
        : [App.el('option', { value: '' }, 'Primero guarda una escena')]));
      if (scenes.some(s => s.name === previous)) bank.value = previous;
    }
    const nextCues = JSON.stringify(cues);
    if (listKey !== nextCues) {
      listKey = nextCues;
      rows = cues.map((name, index) => button(name, () => command('launch', { index }), { class: 'btn scene-name' }));
      list.replaceChildren(...rows.map((control, i) => App.el('li', {},
        App.el('div', { class: 'scene-row' }, control,
          button(`Stage cue ${i + 1} [${cues[i]}]`, () => command('stage', { index: i }), {
            class: 'btn stage-row-btn advanced',
            'aria-label': `Stage cue ${i + 1} ${cues[i]}`
          }),
          button('↑', () => editCue(i, -1), { 'aria-label': `Subir cue ${i + 1}`, class: 'btn edit-only', disabled: i === 0 }),
          button('↓', () => editCue(i, 1), { 'aria-label': `Bajar cue ${i + 1}`, class: 'btn edit-only', disabled: i === rows.length - 1 }),
          button('×', () => editCue(i, 0), { 'aria-label': `Quitar cue ${i + 1}`, class: 'btn edit-only' })))));
      if (!rows.length) list.replaceChildren(App.el('li', { class: 'dim', style: 'list-style:none' },
        'Sin cues. Elige una escena y pulsa «Añadir cue»: Anterior y Siguiente recorren la lista en orden.'));
    }
    refs.forEach((element, i) => pressed(element, scenes[i].name === current));
    rows.forEach((element, i) => pressed(element, i === cue));
  }

  function pressed(element, active) {
    element.classList.toggle('on', active);
    if (element.getAttribute('aria-pressed') !== String(active)) element.setAttribute('aria-pressed', String(active));
  }

  App.panel({ id: 'scenes', title: 'Escenas', order: 15, init, render });
})();
