(() => {
  const command = (action, values = {}) => App.post('/api/scene', { action, ...values });
  const button = (text, action, attrs = {}) =>
    App.el('button', { type: 'button', class: 'btn', onclick: action, ...attrs }, text);

  App.addCSS(`
    .cue-bar, .scene-form, .scene-row { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
    .cue-bar { margin-bottom: 1rem; }
    .cue-bar button:disabled, .scene-row button:disabled { opacity: .4; cursor: default; }
    .cue-position { color: var(--dim); margin-inline-start: .25rem; }
    .scene-layout { display: grid; gap: 1rem; }
    .scene-pads { display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: .65rem; }
    .scene-pad { justify-content: space-between; text-align: left; min-height: 74px; overflow-wrap: anywhere; }
    .scene-form label { display: grid; gap: .25rem; color: var(--dim); }
    .scene-form input, .scene-form select { min-height: var(--touch); }
    .scene-form input[type=number] { width: 7ch; }
    .scene-list { padding-inline-start: 1.5rem; margin-block-end: 0; }
    .scene-list li + li { margin-top: .45rem; }
    .scene-name { flex: 1; justify-content: flex-start; overflow-wrap: anywhere; }
    .scene-row { flex-wrap: nowrap; }
  `);

  App.cueControls = () => {
    const prev = button('‹ Anterior', () => command('previous'), { 'aria-label': 'Cue anterior' });
    const next = button('Siguiente ›', () => command('next'), { 'aria-label': 'Cue siguiente' });
    const status = App.el('span', { class: 'cue-position', role: 'status' });
    const root = App.el('div', { class: 'cue-bar' }, prev, next, status);
    return {
      root,
      render(state) {
        const { current, cue } = state.scene;
        const size = state.show.cues.length;
        prev.disabled = cue == null || cue === 0;
        next.disabled = size === 0 || cue === size - 1;
        const label = cue == null ? (current || '') : `${cue + 1}/${size} · ${current}`;
        if (status.textContent !== label) status.textContent = label;
      }
    };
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
      pads.replaceChildren(...(refs.length ? refs : [App.el('p', { class: 'dim' }, 'Guarda el estado de la Mesa para crear una escena.')]));
      const previous = bank.value;
      bank.replaceChildren(...scenes.map(({ name }) => App.el('option', { value: name }, name)));
      if (scenes.some(s => s.name === previous)) bank.value = previous;
    }
    const nextCues = JSON.stringify(cues);
    if (listKey !== nextCues) {
      listKey = nextCues;
      rows = cues.map((name, index) => button(name, () => command('launch', { index }), { class: 'btn scene-name' }));
      list.replaceChildren(...rows.map((control, i) => App.el('li', {},
        App.el('div', { class: 'scene-row' }, control,
          button('↑', () => editCue(i, -1), { 'aria-label': `Subir cue ${i + 1}`, class: 'btn edit-only', disabled: i === 0 }),
          button('↓', () => editCue(i, 1), { 'aria-label': `Bajar cue ${i + 1}`, class: 'btn edit-only', disabled: i === rows.length - 1 }),
          button('×', () => editCue(i, 0), { 'aria-label': `Quitar cue ${i + 1}`, class: 'btn edit-only' })))));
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
