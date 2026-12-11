/* wizard_step_projector.js — wizard step 2: check the image fills the projector (test pattern) or go fix it in Projection. */
(() => {
  'use strict';
  const E = App.el;
  const W = App.wizard;
  let sync = () => {};

  W.step({
    id: 'projector',
    title: 'Check the projector',
    build(body) {
      const info = E('p', { class: 'wz-note', id: 'wz-proj-info' });
      const list = E('ul', { class: 'wz-list', 'aria-label': 'Outputs' });
      const fit = E('button', { id: 'wz-fit', type: 'button', class: 'btn pri wz-big' }, 'It fills the screen: looks right');
      const fix = E('button', { id: 'wz-fix', type: 'button', class: 'btn' }, 'It does not: fix corners in Projection');
      body.append(
        E('p', { class: 'wz-note' }, 'Switch the test pattern on and look at the wall: the grid should reach every edge and the squares should look square.'),
        info, list,
        E('div', { class: 'wz-row' }, fit, fix));

      let signature = '';
      fix.addEventListener('click', () => App.select('proj'));
      fit.addEventListener('click', async () => {
        if (App.live.active) return;
        const outputs = App.state.show.outputs || [];
        // leave the wall clean: the pattern is only for checking
        await Promise.all(outputs.map((o, index) => o.testPattern ? App.output({ action: 'set', index, patch: { testPattern: false } }) : null));
        W.setAck({ fit: true });
      });

      sync = state => {
        const outputs = state.show.outputs || [];
        const mode = state.performance && state.performance.width ? `Rendering ${state.performance.width} × ${state.performance.height}. ` : '';
        W.text(info, mode + (outputs.length === 1 ? 'One output.' : `${outputs.length} outputs.`) + ' Several projectors? Arrange and blend them in Projection.');
        const next = JSON.stringify(outputs.map(o => [o.name, o.enabled, o.testPattern, o.region]));
        if (next !== signature) {
          signature = next;
          list.replaceChildren(...outputs.map((output, index) => {
            const on = !!output.testPattern;
            return E('li', {},
              E('span', { class: 'wz-grow' }, `${index + 1}. ${WizardLogic.describeOutput(output)}`),
              E('button', { type: 'button', class: 'btn sm' + (on ? ' on' : ''), 'aria-pressed': String(on),
                'aria-label': `Test pattern on output ${index + 1}`,
                onclick: () => { if (!App.live.active) App.output({ action: 'set', index, patch: { testPattern: !on } }); } },
              on ? '▦ Hide test pattern' : '▦ Show test pattern'));
          }));
        }
        const confirmed = !!W.ack().fit;
        W.text(fit, confirmed ? 'Looks right ✓ (tap to confirm again)' : 'It fills the screen: looks right');
      };
    },
    render(state) { sync(state); },
  });
})();
