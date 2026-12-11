/* wizard_step_event.js — wizard step 1: name the event (start a new one or rename the current show). */
(() => {
  'use strict';
  const E = App.el;
  const W = App.wizard;
  let sync = () => {};     // set by build: copies the show name into the field

  W.step({
    id: 'event',
    title: 'Name the event',
    build(body) {
      let lastName;          // the show name last copied into the field: typing is never overwritten by a poll
      let armed = null;      // timer of the two-tap confirmation of "Start new event"
      const input = E('input', { id: 'wz-name', type: 'text', maxLength: 64, placeholder: 'e.g. Saturday gala', 'aria-label': 'Event name', autocomplete: 'off' });
      const keep = E('input', { id: 'wz-keep', type: 'checkbox', checked: true });
      const fresh = E('button', { id: 'wz-new', type: 'button', class: 'btn pri' }, 'Start new event');
      const rename = E('button', { id: 'wz-rename', type: 'button', class: 'btn' }, 'Rename current show');
      const hint = E('p', { class: 'wz-note', id: 'wz-event-hint' });
      body.append(
        E('p', { class: 'wz-note' }, 'Give the event a name. Start new event begins an empty show; Rename keeps everything and only changes the name.'),
        E('div', { class: 'wz-row' }, input),
        E('label', { class: 'wz-row' }, keep, 'Keep the projector setup (outputs and quality)'),
        E('div', { class: 'wz-row' }, fresh, rename),
        hint);

      const name = () => {
        const valid = WizardLogic.validName(input.value, 64);
        if (!valid) App.toast('Enter a name without / or \\', 'bad');
        return valid;
      };
      const disarm = () => {
        clearTimeout(armed);
        armed = null;
        fresh.textContent = 'Start new event';
        fresh.classList.add('pri');
        hint.textContent = '';
      };
      fresh.addEventListener('click', async () => {
        if (App.live.active) return;
        const valid = name();
        if (!valid) return;
        const show = App.show();
        const hasWork = (show.scenes || []).length > 0 || (show.outputs || []).some(o => (o.zones || []).length > 0);
        if (hasWork && !armed) {
          fresh.textContent = 'Tap again to clear the current show';
          fresh.classList.remove('pri');
          hint.textContent = 'This removes the scenes, cues, zones, timeline, bindings, triggers and launchpad of "' + show.name + '". Ctrl+Z undoes it.';
          armed = setTimeout(disarm, 5000);
          return;
        }
        disarm();
        const next = await App.configure(WizardLogic.blankShow(valid, show, keep.checked));
        if (next) {
          W.setAck({ noZones: null, skipAnimate: null, ...(keep.checked ? {} : { fit: null }) });
          App.toast('New event "' + valid + '" ready');
        }
      });
      rename.addEventListener('click', async () => {
        if (App.live.active) return;
        const valid = name();
        if (!valid) return;
        const next = await App.configure({ ...App.show(), name: valid });
        if (next) App.toast('Renamed to "' + valid + '"');
      });
      input.addEventListener('keydown', event => { if (event.key === 'Enter') fresh.click(); });

      sync = state => {
        const shown = state.show.name === 'Untitled' ? '' : state.show.name;
        if (shown !== lastName && document.activeElement !== input) { input.value = shown; lastName = shown; }
        rename.disabled = state.show.name === 'Untitled';
      };
    },
    render(state) { sync(state); },
  });
})();
