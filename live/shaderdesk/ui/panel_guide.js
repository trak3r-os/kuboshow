/* panel_guide.js — "Create event" wizard shell: step accordion, progress, next buttons, Perform lock and glossary.
   The steps live in ui/wizard_step_*.js and register with App.wizard.step({id, title, stay?, build(body), render(state, body)});
   stay: true keeps the step open when it becomes done (the user moves on with the Next button);
   build runs once, render runs on every state poll while the step is open, so it must only touch what changed.
   Pure logic (progress, summaries, advance) is in ui/wizard_logic.js. */
(() => {
  'use strict';
  const E = App.el;

  const TERMS = [
    ['Project', 'The complete show saved with name: scenes, cues, bindings, timeline, outputs, and zones.'],
    ['Show and clock', 'The show has a duration and a clock (playhead) that advances with Play. What is animated in time follows it.'],
    ['Shader', 'A program that draws the image on the GPU. There are hundreds in Library, with their cost (low, medium, high).'],
    ['Deck A and B', 'Two image sources (shader, image, 3D object, text, video...). Mix mixes them.'],
    ['Control', 'A value that can be moved: hue, speed, level, knob 1 to 4… Those that go from 0 to 1 are shown from 0 to 100.'],
    ['Scene', 'A photo of the look: shader, decks, and controls, with their fade.'],
    ['Cue', 'A step in the show list that launches a scene. Navigate with Previous and Next.'],
    ['Stage and Take', 'Stage prepares a scene in the preview without touching the output; Take sends it to the output.'],
    ['Output', 'A physical projector, with its canvas region, geometry, color and edge blending.'],
    ['Zone', 'An outline of 3 to 16 points drawn over a real surface, with its own content.'],
    ['Outline (outline)', 'Zone that only draws its border, animated: chase, draw, contour loop, dashes…'],
    ['Mask', 'Zone that leaves a dark hole and covers what is below.'],
    ['Act', 'A time segment in the line of a zone, with its content and movement.'],
    ['Keyframe', 'A value set at a moment in the show; between two keys the value is interpolated.'],
    ['Source', 'A live signal: a MIDI knob, an audio band, an OSC message, an LFO…'],
    ['Binding', 'Links a source to a control with a range: moving the knob moves the control.'],
    ['Blackout', 'Blackout output without stopping anything. “● LIVE” button or B key.'],
    ['Perform', 'Mode that locks editing in this tab to not break anything during the event.'],
  ];

  App.addCSS(`
.p-guide{max-width:880px}
.p-guide h1{font-size:var(--t20);margin:0 0 6px}
.p-guide .gd-lead{color:var(--dim);line-height:1.5;margin:0 0 10px}
.p-guide .gd-facade{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin:0 0 14px}
.p-guide .gd-facade a{text-decoration:none;display:inline-flex;align-items:center}
.p-guide .gd-facade span{flex:1 1 240px;color:var(--dim);line-height:1.45;overflow-wrap:anywhere}
.p-guide .wz-progress{font-weight:600;margin:0 0 14px}
.p-guide ol.wz-steps{list-style:none;padding:0;margin:0 0 12px;display:grid;gap:10px}
.wz-step{border:1px solid var(--line-soft);border-radius:var(--r-sm);background:var(--panel2);overflow:hidden}
.wz-step.open{border-color:var(--accent)}
.wz-head{display:grid;grid-template-columns:30px minmax(0,1fr) auto;grid-template-areas:"num title badge" "num sum badge";
  gap:0 12px;align-items:center;width:100%;min-height:var(--touch);padding:8px 12px;background:none;border:0;
  color:inherit;font:inherit;text-align:left;cursor:pointer}
.wz-head:hover{background:var(--hover)}
.wz-num{grid-area:num;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;
  background:var(--line);color:var(--text);font-weight:700}
.wz-step.open .wz-num{background:var(--accent);color:var(--bg)}
.wz-step.done .wz-num{background:var(--accent-d);color:var(--text)}
.wz-title{grid-area:title;font-weight:600;font-size:var(--t15)}
.wz-sum{grid-area:sum;color:var(--dim);font-size:var(--t13);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wz-sum:empty,.wz-badge:empty{display:none}
.wz-step.open .wz-sum{display:none}
.wz-badge{grid-area:badge;padding:2px 8px;border-radius:99px;border:1px solid var(--line);color:var(--dim);font-size:var(--t11)}
.wz-step.done .wz-badge{color:var(--ok);border-color:var(--ok-line)}
.wz-body{padding:2px 12px 14px 54px}
.wz-fields{border:0;margin:0;padding:0;min-width:0;display:flex;flex-direction:column;gap:10px}
.wz-fields:disabled{opacity:.55}
.wz-lock{margin:0 0 8px;color:var(--warn)}
.wz-foot{display:flex;justify-content:flex-end;margin-top:12px;padding-top:10px;border-top:1px solid var(--line-soft)}
.wz-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.wz-row>label{display:flex;gap:6px;align-items:center}
.wz-row input[type=text]{flex:1 1 180px;min-height:var(--touch)}
.wz-row input[type=number]{width:84px;min-height:var(--touch)}
.wz-note{color:var(--dim);line-height:1.45;margin:0}
.wz-note:empty{display:none}
.wz-h{margin:6px 0 0;font-size:var(--t13);color:var(--dim);font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.wz-list{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.wz-list li{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;min-height:var(--touch);padding:4px 8px;
  border:1px solid var(--line-soft);border-radius:var(--r-sm);background:var(--bg2)}
.wz-list .wz-grow{flex:1 1 140px;min-width:0;overflow-wrap:anywhere}
.wz-ok{color:var(--ok)}
.p-guide .btn.wz-big{min-height:calc(48px*(.4 + .6*var(--sp)));font-size:var(--t14)}
.wz-restart{display:flex;justify-content:flex-end;margin:0 0 6px}
.p-guide dl{display:grid;grid-template-columns:minmax(120px,190px) minmax(0,1fr);gap:8px 16px;margin:0}
.p-guide dt{font-weight:600;color:var(--accent)}
.p-guide dd{margin:0;line-height:1.45}
.p-guide details.wz-glossary{margin-top:18px}
.p-guide details.wz-glossary summary{font-size:var(--t16);font-weight:600;cursor:pointer;min-height:var(--touch);display:flex;align-items:center}
.p-guide .gd-tips{border-left:3px solid var(--amber);padding:8px 12px;margin:12px 0 24px;background:var(--panel2);line-height:1.5}
@media(max-width:560px){.p-guide dl{grid-template-columns:1fr}.p-guide dd{margin-bottom:6px}.wz-body{padding-left:12px}}
`);

  const L = WizardLogic;
  const steps = [];            // step definitions, in registration order
  const refs = {};             // step id -> { li, head, num, badge, sum, body, fields, lock, foot, next }
  let progressEl = null;
  let phoneNote = null;        // where the phone finds the facade page
  let openId;                  // undefined until the first render, then a step id or null (all collapsed)
  let prevProg = null;         // progress of the previous render, to notice a step becoming done
  let lastOpen;

  const clear = () => { try { localStorage.removeItem('desk.wizard'); } catch (_) {} };

  App.wizard = {
    step(def) { steps.push(def); },
    /* Confirmations that are not visible in the show ({fit, noZones, skipAnimate}), kept in this browser. */
    ack() {
      try {
        const parsed = JSON.parse(localStorage.getItem('desk.wizard') || '{}');
        return parsed && typeof parsed === 'object' ? parsed : {};
      } catch (_) { return {}; }
    },
    setAck(patch) {
      const merged = { ...this.ack(), ...patch };
      for (const key of Object.keys(merged)) if (merged[key] === null) delete merged[key];
      try { localStorage.setItem('desk.wizard', JSON.stringify(merged)); } catch (_) {}
      this.render(App.state);
    },
    reset() {
      clear();
      openId = undefined;
      prevProg = null;
      this.render(App.state);
    },
    open(id) {
      openId = id;
      this.render(App.state);
    },
    next() {
      const following = openId && L.nextStep(L.progress(App.state, this.ack()), openId);
      if (following) this.open(following);
    },
    get locked() { return !!(App.live && App.live.active); },
    /* helpers for step render(): touch the DOM only when something differs, and never overwrite a field being edited */
    text(node, text) { if (node.textContent !== text) node.textContent = text; },
    value(input, value) {
      const text = String(value);
      if (document.activeElement !== input && input.value !== text) input.value = text;
    },
    render(state) {
      if (!state || !progressEl) return;
      const ack = App.wizard.ack();
      const prog = L.progress(state, ack);
      const sums = L.summaries(state, ack);
      if (openId === undefined) openId = L.firstOpen(prog) || 'save';
      else openId = L.advance(prevProg, prog, openId, steps.filter(def => def.stay).map(def => def.id));
      prevProg = prog;
      App.wizard.text(progressEl, L.progressText(prog));
      const locked = App.wizard.locked;
      prog.forEach(step => {
        const r = refs[step.id];
        if (!r) return;
        const open = step.id === openId;
        r.li.classList.toggle('done', step.done);
        r.li.classList.toggle('open', open);
        r.head.setAttribute('aria-expanded', String(open));
        App.wizard.text(r.num, step.done ? '✓' : String(prog.indexOf(step) + 1));
        App.wizard.text(r.sum, step.done ? sums[step.id] : '');
        App.wizard.text(r.badge, step.done ? 'Done' : (step.optional ? 'Optional' : ''));
        r.body.hidden = !open;
        if (!open) return;
        r.fields.disabled = locked;
        r.lock.hidden = !locked;
        const following = L.nextStep(prog, step.id);
        r.foot.hidden = !following;
        if (following) {
          const title = refs[following].title;
          App.wizard.text(r.next, (step.done ? 'Next: ' : 'Skip to: ') + title + ' →');
          r.next.classList.toggle('pri', step.done);
        }
        try { r.def.render(state, r.fields); } catch (e) { console.error('wizard step ' + step.id + ': ' + (e && e.stack || e)); }
      });
      if (lastOpen !== undefined && openId && openId !== lastOpen && App.current === 'guide') {
        refs[openId].li.scrollIntoView({ block: 'nearest' });
      }
      lastOpen = openId;
    },
  };

  App.panel({
    id: 'guide', title: 'Create event', order: 1,
    init(root) {
      const list = E('ol', { class: 'wz-steps' });
      progressEl = E('p', { class: 'wz-progress', role: 'status' });
      steps.forEach(def => {
        const bodyId = 'wz-body-' + def.id;
        const r = refs[def.id] = { def, title: def.title };
        r.num = E('span', { class: 'wz-num' });
        r.sum = E('span', { class: 'wz-sum' });
        r.badge = E('span', { class: 'wz-badge' });
        r.head = E('button', { class: 'wz-head', type: 'button', 'aria-expanded': 'false', 'aria-controls': bodyId, onclick: () => {
          openId = openId === def.id ? null : def.id;
          App.wizard.render(App.state);
        } }, r.num, E('span', { class: 'wz-title' }, def.title), r.sum, r.badge);
        r.lock = E('p', { class: 'wz-lock', hidden: true }, 'Perform mode is on: this checklist is read-only. Leave Perform to change anything.');
        r.fields = E('fieldset', { class: 'wz-fields' });
        r.next = E('button', { type: 'button', class: 'btn wz-next', onclick: () => App.wizard.next() });
        r.foot = E('div', { class: 'wz-foot' }, r.next);
        r.body = E('div', { class: 'wz-body', id: bodyId, hidden: true }, r.lock, r.fields, r.foot);
        r.li = E('li', { class: 'wz-step', 'data-step': def.id }, r.head, r.body);
        list.append(r.li);
        try { def.build(r.fields); } catch (e) { console.error('wizard step ' + def.id + ': ' + (e && e.stack || e)); }
      });
      phoneNote = E('span', {});
      root.append(
        E('h1', {}, 'Create an event'),
        E('p', { class: 'gd-lead' }, 'Five steps, plus an optional animation, take you from an empty show to a saved project you can perform. The other panels stay in the rail if you want finer control.'),
        E('p', { class: 'gd-facade' },
          E('a', { class: 'btn wz-big', href: '/facade', target: '_blank', rel: 'noopener' }, 'Set up a facade from your phone'), phoneNote),
        progressEl, list,
        E('div', { class: 'wz-restart' },
          E('button', { id: 'wz-restart', type: 'button', class: 'btn sm', title: 'Forget the "looks right", "no zones" and "skip" confirmations kept in this browser',
            onclick: () => { App.wizard.reset(); App.toast('Checklist reset'); } }, 'Reset checklist')),
        E('details', { class: 'wz-glossary' },
          E('summary', {}, 'Glossary'),
          E('dl', {}, TERMS.map(([term, text]) => [E('dt', {}, term), E('dd', {}, text)])),
          E('div', { class: 'gd-tips' },
            E('strong', {}, 'To move values: '),
            'the values from 0 to 1 are displayed from 0 to 100. With the mouse over a field or slider, the wheel moves it by a step and Shift + wheel, a fine step. Ctrl+Z undoes.')));
    },
    render(state) {
      const url = state.network && state.network.urls[0];
      App.wizard.text(phoneNote, 'Projecting on a building? One photo from the street finds the windows and doors and fits a look to them.'
        + (url ? ' On the phone, open ' + url.url + '/facade' : ''));
      App.wizard.render(state);
    },
  });
})();
