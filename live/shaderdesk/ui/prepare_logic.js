/* prepare_logic.js — what the "Get the show ready" block says. Pure, tested in ui/test/prepare_logic.test.js. */
var PrepareLogic = (() => {
  'use strict';
  const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

  /* Seconds to go, roughly: nobody needs them one by one. */
  const timeLeft = seconds => seconds == null ? ''
    : seconds >= 90 ? `about ${Math.round(seconds / 60)} min left`
    : seconds >= 45 ? 'about 1 min left'
    : 'less than a minute left';

  const progress = p => [`${Math.min(p.done + 1, p.total)} of ${p.total}`, timeLeft(p.left)].filter(Boolean).join(', ');

  /* idle | running | again (done before the desk restarted) | ready | stopped | unavailable */
  const mode = p => {
    if (!p || !p.available) return 'unavailable';
    if (p.running) return 'running';
    if (p.report && p.report.now && !p.report.complete) return 'stopped';
    if (p.again) return 'again';
    return p.ready ? 'ready' : 'idle';
  };

  const NOTES = {
    idle: 'Before the audience arrives: one walk through every scene, so that nothing freezes later, each scene gets its picture and missing files are listed. The wall keeps its current picture meanwhile.',
    again: 'The desk has restarted since you got this show ready. Do it again, or effects will freeze the first time.',
    unavailable: 'This desk draws no picture, so there is nothing to get ready.',
  };

  const note = p => {
    const kind = mode(p), report = p && p.report;
    if (kind === 'running') return `${progress(p)}. The wall keeps its picture; anything you do on the desk stops this.`;
    if (kind === 'ready') return report.problems ? `All ${report.total} gone through. Have a look below before you play.`
      : `Ready: all ${report.total} checked, nothing missing.`;
    if (kind === 'stopped') return `Stopped after ${report.done} of ${report.total}. Run it again to finish.`;
    return NOTES[kind];
  };

  const button = p => ['ready', 'stopped'].includes(mode(p)) ? 'Run it again' : 'Get the show ready';

  const summary = problems => problems.length ? `${count(problems.length, 'thing')} to look at` : '';

  /* The scenes of one line: the first few, and how many more. */
  const scenes = (names, most = 4) => ({ shown: names.slice(0, most), more: Math.max(0, names.length - most) });

  /* Changes when there is another report to fetch. */
  const signature = state => {
    const r = state.prepare && state.prepare.report;
    return r ? [state.show.name, r.when, r.done, r.total, r.problems].join('|') : '';
  };

  return { timeLeft, progress, mode, note, button, summary, scenes, signature };
})();
if (typeof module !== 'undefined') module.exports = PrepareLogic;
