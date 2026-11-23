(() => {
  const A = App;
  const LIVE_PANELS = ['mesa', 'scenes', 'morph', 'workspace', 'clips', 'macros', 'event'];

  A.live = {
    active: false,
    allowed(id) { return !this.active || LIVE_PANELS.includes(id); },
    init() {
      const btn = document.getElementById('direct');
      btn.addEventListener('click', () => this.toggle());
      document.addEventListener('keydown', (e) => this.onKey(e));
    },
    toggle() {
      this.active = !this.active;
      if (this.active) {
        A.learn.cancel();
        if (A.state?.zoneCalibration) A.output({action: 'calibrate', zone: null});
      }
      document.body.classList.toggle('is-direct', this.active);
      document.getElementById('direct').setAttribute('aria-pressed', String(this.active));
      for (const panel of A.panels) panel.btn.disabled = !this.allowed(panel.id);
      if (!this.allowed(A.current)) A.select('mesa');
    },
    onKey(e) {
      const target = e.target;
      if (e.repeat || e.ctrlKey || e.metaKey || target.closest('input, textarea, select, [contenteditable="true"]')) return;
      if (!e.altKey && e.key.toLowerCase() === 'b') {
        A.set({ blackout: !A.state.values.blackout });
      } else if (!e.altKey && e.key === ' ' && !target.closest('button, a')) {
        A.transport(A.state.playing ? 'pause' : 'play');
      } else if (e.altKey && /^Digit[1-9]$/.test(e.code)) {
        const panel = A.panels.filter(p => this.allowed(p.id))[Number(e.code.slice(-1)) - 1];
        if (!panel) return;
        A.select(panel.id);
      } else return;
      e.preventDefault();
    }
  };
})();
