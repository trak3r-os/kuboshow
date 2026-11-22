(() => {
  const el = App.el;
  const { button, config, field, save } = App.music;
  const defaults = ['preview', 'cues', 'clips', 'macros'];
  const labels = { preview: 'Monitors', cues: 'Cues', clips: 'Clips', macros: 'Macros',
    event: 'Event rundown', morph: 'XY Morph' };

  function monitors() {
    const program = el('img', { alt: 'Program monitor', hidden: true });
    const staged = el('img', { alt: 'Staged preview', hidden: true });
    const previewStatus = el('p', { class: 'dim', role: 'status' });
    const programToggle = button('Enable program monitor', () =>
      App.post('/api/preview', { enabled: !App.state.preview.enabled }));
    const root = el('div', { class: 'music-stack' },
      el('div', { class: 'music-monitor' },
        el('div', {}, el('strong', {}, 'Program'), program),
        el('div', {}, el('strong', {}, 'Preview'), staged, previewStatus)), programToggle);
    function image(img, src) {
      img.hidden = !src;
      if (src && img.getAttribute('src') !== src && (!img.hasAttribute('src') || img.complete)) img.src = src;
      if (!src && img.hasAttribute('src')) img.removeAttribute('src');
    }
    return { root, render(state) {
      const live = state.preview;
      const preview = state.stagedPreview;
      image(program, live.enabled && live.version && !live.error ? '/preview.jpg?v=' + live.version : '');
      image(staged, state.scene.staged && preview.version && !preview.error
        ? '/staged-preview.jpg?revision=' + preview.revision + '&v=' + preview.version : '');
      previewStatus.textContent = preview.error || state.scene.staged?.name || 'No staged cue';
      programToggle.setAttribute('aria-pressed', String(live.enabled));
      programToggle.textContent = live.enabled ? 'Disable program monitor' : 'Enable program monitor';
    } };
  }

  function eventWidget() {
    const current = el('strong', {});
    const next = el('p', {});
    const notes = el('p', { class: 'dim' });
    const timer = el('output', { class: 'mono' });
    const title = el('input', { maxLength: 64 });
    const form = el('form', { class: 'music-row', onsubmit: event => {
      event.preventDefault();
      App.post('/api/update', { text: title.value });
    } }, field('Lower third', title), el('button', { type: 'submit', class: 'btn' }, 'Send to program'));
    const root = el('div', { class: 'music-stack' }, current, next, notes, timer, form,
      button('Open Event panel', () => App.select('event')));
    return { root, render(state) {
      const report = state.confidence;
      current.textContent = report.current || 'No live cue';
      next.textContent = report.next ? 'Next · ' + report.next : 'No upcoming cue';
      notes.textContent = report.notes || report.nextNotes || '';
      timer.value = report.timer == null ? '' : App.fmtTime(report.timer);
    } };
  }

  let view;
  App.panel({
    id: 'workspace', title: 'Live Workspace', order: 16,
    init(root) {
      const widgets = {
        preview: monitors(), cues: App.cueControls(), clips: App.clipLauncher(),
        macros: App.macroControls(), event: eventWidget(),
        morph: { root: button('Open XY Morph', () => App.select('morph')) }
      };
      const cards = Object.fromEntries(Object.entries(widgets).map(([key, widget]) => [
        key, el('section', { class: 'card music-stack' }, el('h2', {}, labels[key]), widget.root)
      ]));
      const layout = el('div', { class: 'music-workspace' });
      const selectors = el('div', { class: 'music-stack' });
      const editor = el('details', { class: 'card edit-only' }, el('summary', {}, 'Customize workspace'), selectors);
      root.append(el('div', { class: 'music-panel' }, editor, layout));
      let signature;
      function change(next) { save(cfg => { cfg.layout = next; }); }
      view = state => {
        const selected = config(state).layout || defaults;
        const next = JSON.stringify(selected);
        if (next !== signature) {
          signature = next;
          layout.replaceChildren(...selected.map(key => cards[key]));
          const keys = [...selected, ...Object.keys(labels).filter(key => !selected.includes(key))];
          selectors.replaceChildren(...keys.map(key => {
            const index = selected.indexOf(key);
            const check = el('input', { type: 'checkbox', checked: index >= 0, onchange: () =>
              change(check.checked ? [...selected, key] : selected.filter(item => item !== key)) });
            const move = offset => {
              const reordered = [...selected];
              [reordered[index], reordered[index + offset]] = [reordered[index + offset], reordered[index]];
              change(reordered);
            };
            const up = button('Move up', () => move(-1));
            const down = button('Move down', () => move(1));
            up.disabled = index < 1;
            down.disabled = index < 0 || index >= selected.length - 1;
            return el('div', { class: 'music-queue-row' }, el('label', {}, check, ' ' + labels[key]), up, down);
          }));
        }
        for (const key of selected) widgets[key].render?.(state);
      };
    },
    render(state) { view(state); }
  });
})();
