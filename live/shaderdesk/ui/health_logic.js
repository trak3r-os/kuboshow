/* health_logic.js — pure rules of the health light (state.health, made by health.py). No DOM:
   `node --test ui/test/health_logic.test.js`. */
const HealthLogic = (() => {
  const TEXT = { ok: 'OK', warn: 'Check', bad: 'Problem' };
  const RANK = { ok: 0, warn: 1, bad: 2 };
  const REPEAT_MS = 180000;     // one toast per item in this time at most

  /* What the top bar and the popover show; {visible:false} without a sampler or without any reading. */
  const model = health => {
    const items = health && Array.isArray(health.items) ? health.items : [];
    if (!items.length) return { visible: false };
    const sorted = [...items].sort((a, b) => RANK[b.level] - RANK[a.level]);     // stable: worst first
    const level = sorted[0].level;
    const flagged = sorted.filter(i => i.level !== 'ok');
    return {
      visible: true, level, text: TEXT[level], items: sorted,
      label: 'System health: ' + TEXT[level]
        + (flagged.length ? '. ' + flagged.map(i => i.label + ': ' + i.value).join('. ') : ''),
    };
  };

  /* Returns (health, nowMs) -> the items to announce: only those that have just become bad. The frame rate goes up
     and down with every scene and the picture already shows it: the light is enough, a toast would cover controls. */
  const alerter = () => {
    let levels = {};
    const told = {};
    return (health, now) => {
      const items = health && Array.isArray(health.items) ? health.items : [];
      const fresh = items.filter(i => i.level === 'bad' && i.id !== 'fps' && levels[i.id] !== 'bad'
        && !(now - told[i.id] < REPEAT_MS));
      for (const i of fresh) told[i.id] = now;
      levels = Object.fromEntries(items.map(i => [i.id, i.level]));
      return fresh;
    };
  };

  return { TEXT, REPEAT_MS, model, alerter };
})();
if (typeof module !== 'undefined') module.exports = HealthLogic;
