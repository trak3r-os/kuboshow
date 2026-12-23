// The "Video" and "Image" content cards of a zone and the row naming what it shows. A zone shows a clip or a picture
// when one act fills the whole show (ZoneLogic.fullMedia); projection_zones.js decides what a pick changes.
'use strict';
const ZoneMediaCard = (() => {
  const KINDS = {
    video: ['Video', 'Plays a clip, looping for the whole show.'],
    image: ['Image', 'A picture or a logo of yours, for the whole show.'],
  };

  App.addCSS(`
    .pz-media{display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px}
    .pz-media img{width:96px;aspect-ratio:16/9;object-fit:contain;border-radius:var(--r-xs);background:#05080d}
    .pz-media strong{flex:1 1 100px;min-width:0;overflow-wrap:anywhere}
    .pz-media .btn,.pz-media select{min-height:var(--touch,44px)}
    .pz-media label{display:flex;align-items:center;gap:6px;color:var(--dim);font-size:var(--t12)}
  `);

  // pick(kind) opens the chooser; setFit('cover' | 'contain').
  function create({pick, setFit}) {
    const cards = Object.fromEntries(Object.entries(KINDS).map(([kind, [label, hint]]) => [kind,
      App.el('button', {type: 'button', class: 'pz-card', 'aria-pressed': 'false', onclick: () => pick(kind)},
        label, App.el('small', {}, hint))]));
    let shown = null, signature = '';
    const thumb = App.el('img', {alt: '', onerror: () => { thumb.hidden = true; }});
    const name = App.el('strong', {});
    const change = App.el('button', {type: 'button', class: 'btn sm', onclick: () => pick(shown)}, 'Change');
    const fit = App.el('select', {onchange: () => setFit(fit.value)},
      App.el('option', {value: 'cover'}, 'Fill'), App.el('option', {value: 'contain'}, 'Whole picture'));
    const row = App.el('div', {class: 'pz-media', role: 'group', 'aria-label': 'Media of this zone', hidden: true},
      thumb, name, change, App.el('label', {}, 'Fit', fit));

    function show(url) {
      thumb.hidden = !url;
      if (url) thumb.src = url;
    }
    // A clip has a title and a poster only when its pack says so.
    function describe(media, wanted) {
      fetch('/api/zone-media').then(response => response.json()).then(data => {
        const item = ClipGallery.items(data).find(entry => entry.name === media);
        if (!item || signature !== wanted) return;
        if (item.title) name.textContent = item.title;
        show(item.poster);
      }).catch(() => {});
    }

    return {
      cards, row,
      // `act` is the zone's whole-show media act, or null.
      render(act) {
        for (const [kind, card] of Object.entries(cards)) card.setAttribute('aria-pressed', String(act?.content === kind));
        row.hidden = !act;
        if (!act) return;
        shown = act.content;
        if (document.activeElement !== fit) fit.value = act.fit;
        const next = act.content + '|' + act.media;
        if (next === signature) return;
        signature = next;
        name.textContent = ZoneLogic.mediaLabel(act.media);
        thumb.hidden = true;
        if (act.content === 'image') show(`/media/thumbs/${encodeURIComponent(act.media)}.jpg`);
        else describe(act.media, next);
      },
    };
  }
  return {create};
})();
