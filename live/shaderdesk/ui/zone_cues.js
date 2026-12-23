(() => {
  'use strict';

  App.addCSS(`
    .zc{padding:12px;margin:10px 0;border:1px solid var(--line);border-radius:var(--r-sm)}
    .zc[hidden],.zc [hidden]{display:none}
    .zc-heading{display:block;margin-bottom:8px}
    .zc-actions,.zc-fields{display:flex;align-items:flex-end;flex-wrap:wrap;gap:8px}
    .zc-actions select,.zc-fields select,.zc-fields input[type=text]{max-width:100%;width:215px}
    .zc-go{font-weight:800;min-width:70px;min-height:44px}
    .zc-field{display:grid;gap:4px;color:var(--dim);font-size:var(--t12)}
    .zc-fields input[type=number]{width:92px}
    .zc-status{margin:8px 0 0;color:var(--dim);font-size:var(--t12)}
    .zc-editor{margin-top:10px}
    .zc-editor summary{cursor:pointer}
    .zc-fields{margin-top:8px}
  `);

  function timestamp(time) {
    const ms = Math.round(time * 1000);
    const minutes = Math.floor(ms / 60000);
    const seconds = Math.floor(ms / 1000) % 60;
    const decimals = String(ms % 1000).padStart(3, '0').replace(/0+$/, '');
    return `${minutes}:${String(seconds).padStart(2, '0')}${decimals ? '.' + decimals : ''}`;
  }

  function create({editable = false} = {}) {
    const el = App.el;
    const option = (value, text) => el('option', {value}, text);
    const button = (text, onclick, attrs) => el('button', {type: 'button', class: 'btn sm', onclick, ...attrs}, text);
    const label = (text, control) => el('label', {class: 'zc-field'}, el('span', {}, text), control);
    let cues = [], state, busy = false, selection = '', signature = '', loaded = '';
    const cueOptions = () => cues.map(cue => option(cue.id, `${timestamp(cue.time)} · ${cue.name}`));
    const find = id => cues.find(cue => cue.id === id);
    const arm = el('select', {onchange: () => {
      if (arm.value) send({action: 'arm', id: arm.value});
      else render(state);
    }});
    const go = button('GO', () => {
      const id = state?.zoneCues?.armed;
      if (id && !state.zoneCues.blocked) send({action: 'go', id});
    }, {'aria-label': 'GO projection cue', class: 'btn pri zc-go'});
    const status = el('p', {class: 'zc-status', role: 'status'});
    const hold = el('input', {type: 'checkbox', onchange: () => send({action: 'hold', enabled: hold.checked})});
    const add = button('Add cue at playhead', () => {
      const before = new Set(cues.map(cue => cue.id));
      send({action: 'add'}, result => {
        const added = result.show.projectionCues.find(cue => !before.has(cue.id));
        editor.open = true;
        chooseEdit(added?.id || '');
      });
    });
    const editSelect = el('select', {onchange: () => chooseEdit(editSelect.value)});
    const name = el('input', {type: 'text', maxLength: 48, oninput: updateButtons});
    const time = el('input', {type: 'number', min: 0, step: 'any', oninput: updateButtons});
    const save = button('Save cue', () => {
      const cue = find(selection);
      if (!cue || !validDraft()) return;
      send({action: 'edit', id: cue.id, ...draftChanges(cue)}, () => { loaded = ''; });
    });
    const remove = button('Remove cue', () => {
      const cue = find(selection);
      if (cue) send({action: 'remove', id: cue.id}, () => chooseEdit(''));
    }, {class: 'btn sm bad'});
    const fields = el('div', {class: 'zc-fields'}, label('Edit projection cue', editSelect),
      label('Cue name', name), label('Cue time (s)', time), save, remove);
    const editor = el('details', {class: 'zc-editor'}, el('summary', {}, 'Edit cue list'), fields);
    const root = el('section', {class: 'zc', 'aria-label': 'Projection cues'},
      el('strong', {class: 'zc-heading'}, 'Projection cues'),
      el('div', {class: 'zc-actions'}, label('Armed projection cue', arm), go),
      status, editable && el('div', {class: 'zc-fields'}, add, label('Hold for next GO', hold)), editable && editor);

    function draftChanges(cue) {
      const patch = {};
      if (name.value.trim() !== cue.name) patch.name = name.value.trim();
      if (time.valueAsNumber !== cue.time) patch.time = time.valueAsNumber;
      return patch;
    }

    function validDraft() {
      const value = time.valueAsNumber;
      return name.value.trim().length > 0 && Number.isFinite(value) && value >= 0 && value < state.show.duration;
    }

    function updateButtons() {
      const cue = find(selection);
      save.disabled = busy || !cue || !validDraft() || !Object.keys(draftChanges(cue)).length;
      remove.disabled = busy || !cue;
    }

    function chooseEdit(id) {
      selection = find(id) ? id : cues[0]?.id || '';
      loaded = '';
      render(state);
    }

    async function send(command, after) {
      if (busy || (App.live.active && !['arm', 'go'].includes(command.action))) return;
      busy = true;
      render(state);
      let receipt;
      try {
        receipt = await App.post('/api/zone-cue', command);
      } finally {
        busy = false;
        render(receipt || App.state);
      }
      if (receipt && after) {
        after(receipt);
        render(receipt);
      }
    }

    function render(next) {
      state = next;
      if (!next) return;
      cues = next.show.projectionCues || [];
      const run = next.zoneCues || {};
      root.hidden = !editable && !cues.length;
      const nextSignature = JSON.stringify(cues);
      if (nextSignature !== signature) {
        signature = nextSignature;
        arm.replaceChildren(option('', cues.length ? 'Arm a cue' : 'No projection cues'), ...cueOptions());
        arm.options[0].disabled = true;
        editSelect.replaceChildren(...cueOptions());
      }
      const armed = find(run.armed);
      const last = find(run.last);
      arm.value = armed?.id || '';
      arm.disabled = busy || !cues.length;
      go.disabled = busy || !armed || !!run.blocked;
      const ready = armed ? `${run.holding ? 'Holding for GO at' : 'Ready at'} ${timestamp(armed.time)}` :
        (cues.length ? 'Arm a cue to continue.' : 'Add a cue at the show playhead.');
      const message = [last ? `Last GO · ${last.name}` : '', run.blocked || ready]
        .filter(Boolean).join(' · ');
      if (status.textContent !== message) status.textContent = message;
      if (!editable) return;
      editor.hidden = !cues.length;
      hold.checked = next.show.projectionCueHold !== false;
      hold.disabled = busy;
      add.disabled = busy || cues.length >= 64 || next.position >= next.show.duration;
      const edited = find(selection) || cues[0];
      if (edited) {
        const previous = find(selection);
        const dirty = previous && document.activeElement?.closest('.zc-fields') === fields;
        const entry = JSON.stringify(edited);
        if (loaded !== entry && (!dirty || !loaded || edited.id !== selection)) {
          loaded = entry;
          name.value = edited.name;
          time.value = edited.time;
        }
        selection = edited.id;
        editSelect.value = selection;
      }
      time.max = next.show.duration;
      updateButtons();
    }

    return {root, render};
  }

  window.ZoneCues = {create};
})();
