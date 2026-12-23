// Editor of the frame times in Projection → Zones → Animate: add one, keep the frame always lit, and edit the
// selected one. The controls are built once and only their values change, so the keyboard focus stays put.
(() => {
  'use strict';
  const round = value => Math.round(value * 100) / 100;

  App.addCSS(`
    .zft .za-toolbar{margin:8px 0}
    .zft h4{margin:10px 0 0;font-size:var(--t12);color:var(--text)}
    .zft input[type=number]{width:75px}
    .zft p{margin:0}
  `);

  // change(times, select, message) stores the new times of the selected zone; `select` is the start of the time
  // to keep selected.
  window.ZoneFrameTimes = {
    create({playhead, change}) {
      const el = App.el;
      const button = (name, handler) => el('button', {type: 'button', class: 'btn sm', onclick: handler}, name);
      let times = [], index = -1, duration = 1;
      const apply = result => {
        if (App.live.active) return;
        if (result.error) { show(); return App.toast(result.error, 'bad'); }
        change(result.times, result.select);
      };
      const edit = patch => apply(FrameTimes.editTime(times, index, patch, duration));
      const inputs = Object.fromEntries(['start', 'end', 'drawIn', 'drawOut'].map(key =>
        [key, el('input', {type: 'number', min: 0, step: 'any', onchange: event => {
          const value = event.currentTarget.valueAsNumber;
          if (Number.isFinite(value)) edit({[key]: value});
          else show();
        }})]));
      const field = (name, input) => el('label', {class: 'pz-field'}, el('span', {}, name), input);
      const note = el('p', {class: 'pj-note'});
      const add = button('Add frame time', () => apply(FrameTimes.addTime(times, {playhead: playhead(), duration})));
      add.title = 'Lights the frame for a few seconds from the playhead';
      const always = button('Always lit', () => {
        if (!App.live.active) change([], null, 'The frame is now always lit.');
      });
      always.title = 'Removes every frame time';
      const remove = button('Remove', () => {
        if (App.live.active) return;
        const next = times.filter((_, at) => at !== index);
        change(next, null, next.length ? '' : 'No frame times left, so the frame is always lit.');
      });
      remove.classList.add('bad');
      const title = el('h4', {});
      const selected = el('div', {},
        title,
        el('div', {class: 'za-toolbar'}, field('Start (s)', inputs.start), field('End (s)', inputs.end),
          field('Draw in (s)', inputs.drawIn), field('Erase (s)', inputs.drawOut)),
        el('div', {class: 'za-toolbar'},
          button('Go to start', () => App.transport('seek', {position: times[index].start})),
          button('Move to playhead', () => {
            const start = round(playhead());
            edit({start, end: round(start + times[index].end - times[index].start)});
          }),
          button('Duplicate', () => apply(FrameTimes.duplicateTime(times, index, duration))),
          remove));
      const root = el('div', {class: 'za-console zft', hidden: true, role: 'group', 'aria-label': 'Frame times'},
        el('h3', {}, 'Frame times'), note, el('div', {class: 'za-toolbar'}, add, always), selected);

      function show() {
        selected.hidden = index < 0;
        if (index < 0) return;
        const time = times[index];
        title.textContent = `Selected frame time ${index + 1} of ${times.length}`;
        for (const [key, input] of Object.entries(inputs)) {
          if (document.activeElement !== input || input.value === '') input.value = round(time[key] || 0);
        }
      }

      let signature = '';
      return {
        el: root,
        render(zone, selectedStart, length) {
          root.hidden = !zone?.frame;
          if (root.hidden) { signature = ''; return; }
          const next = JSON.stringify([zone.name, zone.frame.times, selectedStart, length]);
          if (next === signature) return;
          signature = next;
          times = zone.frame.times;
          duration = length;
          index = times.findIndex(time => time.start === selectedStart);
          note.textContent = times.length ?
            'The frame is lit only during its times. Tap a frame bar to edit it, or drag it.' :
            'The frame is always lit. Add a frame time to light it only at some moments.';
          add.disabled = times.length >= FrameTimes.MAX_TIMES;
          always.disabled = !times.length;
          for (const input of Object.values(inputs)) if (input !== document.activeElement) input.value = '';
          show();
        },
      };
    },
  };
})();
