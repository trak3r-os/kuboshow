/* wizard_step_zones.js — wizard step 3: project on the whole screen, apply a saved mapping, or go draw zones. */
(() => {
  'use strict';
  const E = App.el;
  const W = App.wizard;
  let sync = () => {};

  /* Projection panel -> its Zones tab. Uses App.projection.openZones when the panel offers it, else presses the tab. */
  const openZones = () => {
    App.select('proj');
    if (App.projection && App.projection.openZones) return App.projection.openZones();
    const tab = [...document.querySelectorAll('#p-proj .pj-views button')].find(b => /zones/i.test(b.textContent));
    if (tab) tab.click();
  };

  W.step({
    id: 'zones',
    title: 'Choose where to project',
    build(body) {
      const zoneList = E('ul', { class: 'wz-list', 'aria-label': 'Zones' });
      const mapHead = E('h3', { class: 'wz-h' }, 'Saved mappings');
      const mapNote = E('p', { class: 'wz-note' }, 'Reuse the zones of a venue or facade you saved. Its shapes are switched on; zones you already have keep their content.');
      const mapRow = E('div', { class: 'wz-row' });
      const noZones = E('button', { id: 'wz-nozones', type: 'button', class: 'btn pri wz-big' }, 'Project on the whole screen, no zones');
      const draw = E('button', { id: 'wz-draw', type: 'button', class: 'btn' }, 'Draw zones');
      body.append(
        E('p', { class: 'wz-note' }, 'A zone is an outline drawn over a real surface (a door, a window, a cube) that gets its own content, so you can light just that surface.'),
        zoneList, mapHead, mapNote, mapRow,
        E('div', { class: 'wz-row' }, noZones, draw));

      noZones.addEventListener('click', () => { if (!App.live.active) W.setAck({ noZones: true }); });
      draw.addEventListener('click', openZones);

      let zonesSig = '', mapSig = '';
      sync = state => {
        const zones = [];
        (state.show.outputs || []).forEach((output, index) => (output.zones || []).forEach(zone => zones.push([zone.name, output.name, index, zone.enabled])));
        const next = JSON.stringify(zones);
        if (next !== zonesSig) {
          zonesSig = next;
          zoneList.replaceChildren(...zones.map(([name, output]) => E('li', {},
            E('span', { class: 'wz-grow' }, name || 'Zone'), E('span', { class: 'dim' }, output || ''))));
        }
        zoneList.hidden = !zones.length;
        noZones.hidden = zones.length > 0;
        W.text(draw, zones.length ? 'Add or edit zones' : 'Draw zones');

        const maps = state.mappingTemplates || [];
        const sig = JSON.stringify(maps);
        if (sig !== mapSig) {
          mapSig = sig;
          mapRow.replaceChildren(...maps.map(name => E('button', { type: 'button', class: 'btn', 'data-mapping': name, onclick: async () => {
            if (App.live.active) return;
            // "Project on these shapes": they arrive switched on (the Projection panel leaves new ones off).
            const next = await App.post('/api/venue', { action: 'apply-mapping', name, enable: true });
            if (next && next.mappingResult) {
              const lit = next.show.outputs.reduce((n, output) => n + (output.zones || []).filter(zone => zone.enabled && zone.mode !== 'mask').length, 0);
              App.toast(`"${name}" is on: ${lit} lit ${lit === 1 ? 'zone' : 'zones'}.`, 'ok',
                { ms: 8000, action: { label: 'Undo', run: () => App.stepHistory('undo') } });
            }
          } }, 'Apply "' + name + '"')));
        }
        mapHead.hidden = mapNote.hidden = mapRow.hidden = !maps.length;
      };
    },
    render(state) { sync(state); },
  });
})();
