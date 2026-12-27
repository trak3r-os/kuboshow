/* wizard_step_finish.js — wizard steps 5 and 6: optional animation, then save the project and go to Perform. */
(() => {
  'use strict';
  const E = App.el;
  const W = App.wizard;
  let syncAnimate = () => {};
  let syncSave = () => {};

  W.step({
    id: 'animate',
    title: 'Animate over time (optional)',
    build(body) {
      const duration = E('input', { id: 'wz-duration', type: 'number', min: 1, max: 3600, step: 1, 'aria-label': 'Show duration in seconds' });
      const control = E('button', { id: 'wz-animate', type: 'button', class: 'btn pri', hidden: true }, 'Animate a control…');
      const skip = E('button', { id: 'wz-skip', type: 'button', class: 'btn' }, 'Skip, no animation');
      const found = E('p', { class: 'wz-note wz-ok' });
      body.append(
        E('p', { class: 'wz-note' }, 'Make things change by themselves: a control that moves over the show (a colour that drifts, a level that swells), or acts that change what a zone shows. You can skip this and come back later.'),
        E('div', { class: 'wz-row' }, E('label', {}, 'Show length (s) ', duration)),
        E('div', { class: 'wz-row' }, control,
          E('button', { id: 'wz-timeline', type: 'button', class: 'btn', onclick: () => App.select('timeline') }, 'Open Timeline'),
          E('button', { id: 'wz-zone-acts', type: 'button', class: 'btn', onclick: () => App.select('proj') }, 'Zone timelines (Projection)')),
        found,
        E('div', { class: 'wz-row' }, skip));

      duration.addEventListener('change', async () => {
        if (App.live.active) return;
        const v = Math.round(Number(duration.value));
        if (!Number.isFinite(v) || v < 1 || v > 3600) { duration.value = App.state.show.duration; return; }
        const doc = App.show();
        await App.configure({ ...doc, duration: v, outputs: ZoneLogic.stretchOutputs(doc.outputs, doc.duration, v) });
      });
      control.addEventListener('click', () => { if (!App.live.active && App.animate && App.animate.open) App.animate.open(); });
      skip.addEventListener('click', () => { if (!App.live.active) W.setAck({ skipAnimate: true }); });

      syncAnimate = state => {
        W.value(duration, state.show.duration);
        control.hidden = !(App.animate && typeof App.animate.open === 'function');
        const tracks = (state.show.tracks || []).length;
        W.text(found, tracks ? `${tracks} animated control${tracks === 1 ? '' : 's'} so far.` : '');
        skip.hidden = tracks > 0 || !!W.ack().skipAnimate;
      };
    },
    render(state) { syncAnimate(state); },
  });

  W.step({
    id: 'save',
    title: 'Save and perform',
    build(body) {
      let lastName, armed = null;
      const input = E('input', { id: 'wz-project', type: 'text', maxLength: 64, 'aria-label': 'Project name', placeholder: 'Project name', autocomplete: 'off' });
      const perform = E('button', { id: 'wz-perform', type: 'button', class: 'btn wz-big', onclick: () => { if (!App.live.active) App.live.toggle(); } }, 'Start Perform mode');
      const save = E('button', { id: 'wz-save', type: 'button', class: 'btn pri' }, 'Save project');
      const note = E('p', { class: 'wz-note wz-saved', role: 'status' });
      body.append(
        E('p', { class: 'wz-note' }, 'Save the project so it survives a restart of the Pi. Perform then locks editing and keeps only the live controls; the ● LIVE button blacks the output out at once.'),
        E('div', { class: 'wz-row' }, input, save),
        note,
        E('div', { class: 'wz-row' }, perform));
      if (App.prepare) body.append(App.prepare.card());      // prepare.js: the walk before the audience arrives

      const doSave = async () => {
        if (App.live.active) return;
        const name = WizardLogic.validName(input.value, 64);
        if (!name) { App.toast('Enter a project name without / or \\', 'bad'); return; }
        const projects = App.state.projects || [];
        if (name !== App.state.show.name && projects.includes(name) && armed !== name) {
          armed = name;                                   // saving over another project needs a second tap
          save.textContent = `Tap again to replace "${name}"`;
          return;
        }
        armed = null;
        save.textContent = 'Save project';
        if (await App.project('save', name)) App.toast(`Project "${name}" saved`);
      };
      input.addEventListener('input', () => { if (armed) { armed = null; save.textContent = 'Save project'; } });
      save.addEventListener('click', doSave);
      input.addEventListener('keydown', event => { if (event.key === 'Enter') doSave(); });

      syncSave = state => {
        const shown = state.show.name === 'Untitled' ? '' : state.show.name;
        if (shown !== lastName && document.activeElement !== input) { input.value = shown; lastName = shown; }
        const saved = (state.projects || []).includes(state.show.name);
        W.text(note, saved ? `Saved as "${state.show.name}".` : 'Not saved yet.');
        note.classList.toggle('wz-ok', saved);
        save.classList.toggle('pri', !saved);
        perform.classList.toggle('pri', saved);
      };
    },
    render(state) { syncSave(state); },
  });
})();
