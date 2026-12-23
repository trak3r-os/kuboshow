'use strict';
/* Clip gallery: poster grid with search, collection filter and credits, used by Library > Clips and
   the zone pickers. The pure helpers are tested in ui/test/clip_gallery.test.js. */
const ClipGallery = (() => {
  const PAGE = 48;                       // cards added per step: a library can hold hundreds of clips

  /* One entry per clip of a catalog response {clips, packs, info}; only `clips` is required. */
  const items = data => {
    const packs = new Map((data?.packs || []).map(pack => [pack.id, pack]));
    return (data?.clips || []).map(name => {
      const info = (data.info || {})[name] || {}, pack = packs.get(info.pack) || {};
      return { name, title: info.title || '', collection: info.collection || '', pack: pack.name || info.pack || '',
        author: pack.author || '', license: pack.license || '', url: info.url || pack.url || '',
        poster: info.poster ? `/media/posters/${encodeURIComponent(name.slice(0, -4))}.jpg` : '' };
    });
  };

  /* Every word must appear in the title, the collection or the file name. */
  const filter = (list, query = '', collection = '') => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    return list.filter(item => {
      if (collection && item.collection !== collection) return false;
      const text = `${item.title} ${item.collection} ${item.name}`.toLowerCase();
      return words.every(word => text.includes(word));
    });
  };

  const collections = list => [...new Set(list.map(item => item.collection).filter(Boolean))].sort((a, b) => a.localeCompare(b));

  /* The clip name on the desk: the file name made safe, and never one that already exists (the server refuses it). */
  const uploadName = (fileName, taken = []) => {
    const stem = fileName.slice(0, -4).replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^[^A-Za-z0-9]+/, '').slice(0, 118) || 'clip';
    const used = new Set(taken);
    let name = stem + '.mp4';
    for (let n = 2; used.has(name); n++) name = `${stem}-${n}.mp4`;
    return name;
  };

  return { PAGE, items, filter, collections, uploadName };
})();

if (typeof App !== 'undefined') {
  App.addCSS(`
    .clip-gallery{display:grid;gap:8px;min-width:0}
    .clip-gallery .cg-bar{display:flex;gap:8px;flex-wrap:wrap}
    .clip-gallery .cg-bar>*{flex:1 1 140px;min-width:0;min-height:var(--touch);max-width:100%}
    .clip-gallery input[type=search]{background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:var(--r-sm);
      padding:0 10px;font:inherit}
    .clip-gallery .cg-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:8px;align-content:start;
      max-height:min(52vh,460px);overflow:auto;padding:2px;-webkit-overflow-scrolling:touch}
    .clip-gallery .cg-card{display:grid;gap:4px;min-width:0;text-align:left;padding:4px;border:1px solid var(--line);border-radius:var(--r-sm);
      background:var(--panel2);color:var(--text);cursor:pointer;font:inherit;font-size:var(--t11)}
    .clip-gallery .cg-card.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
    .clip-gallery .cg-card img,.clip-gallery .cg-nothumb{display:grid;place-items:center;width:100%;aspect-ratio:16/9;
      object-fit:cover;border-radius:var(--r-xs);background:#05080d;color:var(--dim)}
    .clip-gallery .cg-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .clip-gallery .cg-more{grid-column:1/-1;justify-self:center}
    .clip-gallery .cg-count,.clip-gallery .cg-details{color:var(--dim);font-size:var(--t12);min-width:0;overflow-wrap:anywhere}
    .clip-gallery .cg-details b{display:block;color:var(--text);font-size:var(--t13)}
    .clip-gallery .cg-details a{color:var(--accent)}
  `);

  /* A gallery: {root, set(catalog), select(name), load(), value, names}. onSelect(name) follows a tap. */
  App.clipGallery = ({ onSelect = () => {} } = {}) => {
    let all = [], found = [], shown = 0, value = '', signature = '';
    const cards = new Map();
    const search = App.el('input', { type: 'search', placeholder: 'Search title, collection or file', 'aria-label': 'Search clips', oninput: apply });
    const collection = App.el('select', { 'aria-label': 'Clip collection', onchange: apply });
    const count = App.el('div', { class: 'cg-count', role: 'status' });
    const grid = App.el('div', { class: 'cg-grid', role: 'listbox', 'aria-label': 'Clips' });
    const more = App.el('button', { type: 'button', class: 'btn sm cg-more', onclick: append }, 'Show more');
    const details = App.el('div', { class: 'cg-details', 'aria-live': 'polite' });
    const root = App.el('div', { class: 'clip-gallery' }, App.el('div', { class: 'cg-bar' }, search, collection), count, grid, details);
    // The "Show more" button also loads by itself when it scrolls into view.
    const watcher = typeof IntersectionObserver === 'function'
      ? new IntersectionObserver(entries => { if (entries.some(entry => entry.isIntersecting)) append(); }, { root: grid, rootMargin: '200px' })
      : null;

    function card(item) {
      const blank = () => App.el('span', { class: 'cg-nothumb', 'aria-hidden': 'true' }, '▶');
      const picture = item.poster
        ? App.el('img', { src: item.poster, alt: '', loading: 'lazy', decoding: 'async', onerror: () => picture.replaceWith(blank()) })
        : blank();
      const button = App.el('button', { type: 'button', role: 'option', class: 'cg-card', title: item.name, 'data-clip': item.name,
        onclick: () => { select(item.name); onSelect(item.name); } },
        picture, App.el('span', { class: 'cg-name' }, item.title || item.name));
      mark(button, item.name === value);
      cards.set(item.name, button);
      return button;
    }

    function mark(button, on) {
      button.classList.toggle('on', on);
      button.setAttribute('aria-selected', String(on));
    }

    function append() {
      if (shown >= found.length) return;
      const next = found.slice(shown, shown + ClipGallery.PAGE);
      shown += next.length;
      more.before(...next.map(card));
      more.hidden = shown >= found.length;
      // Observing again reports the button if it is still in view after this step.
      if (watcher) { watcher.unobserve(more); if (!more.hidden) watcher.observe(more); }
    }

    function apply() {
      found = ClipGallery.filter(all, search.value, collection.value);
      shown = 0;
      cards.clear();
      grid.replaceChildren(more);
      grid.scrollTop = 0;
      more.hidden = true;
      count.textContent = !all.length ? 'No clips yet: upload one or copy them to the desk.'
        : !found.length ? 'No clips match.'
        : found.length === all.length ? `${all.length} clip${all.length > 1 ? 's' : ''}` : `${found.length} of ${all.length} clips`;
      append();
    }

    function describe() {
      const item = all.find(entry => entry.name === value);
      if (!item) { details.replaceChildren('No clip selected.'); return; }
      const where = [item.collection, item.pack].filter(Boolean).join(' · ');
      const credit = [item.author && 'By ' + item.author, item.license && 'Licence: ' + item.license].filter(Boolean).join(' · ');
      details.replaceChildren(App.el('b', {}, item.title || item.name),
        item.title ? App.el('div', {}, item.name) : '', where ? App.el('div', {}, where) : '', credit ? App.el('div', {}, credit) : '',
        /^https?:\/\//i.test(item.url) ? App.el('a', { href: item.url, target: '_blank', rel: 'noopener noreferrer' }, 'Source page') : '');
    }

    function select(name) {
      if (cards.has(value)) mark(cards.get(value), false);
      value = all.some(item => item.name === name) ? name : '';
      if (cards.has(value)) mark(cards.get(value), true);
      describe();
    }

    function set(data) {
      const next = ClipGallery.items(data), text = JSON.stringify(next);
      if (text === signature) return;                    // keep the scroll position
      signature = text;
      all = next;
      const chosen = collection.value, names = ClipGallery.collections(all);
      collection.replaceChildren(App.el('option', { value: '' }, 'All collections'), ...names.map(name => App.el('option', { value: name }, name)));
      collection.value = names.includes(chosen) ? chosen : '';
      collection.hidden = !names.length;
      if (!all.some(item => item.name === value)) value = '';
      apply();
      describe();
    }

    async function load() {
      const response = await fetch('/api/escaletas');
      if (!response.ok) throw new Error('Could not load the clips');
      const data = await response.json();
      set(data);
      return data;
    }

    set({ clips: [] });
    return { root, set, select, load, get value() { return value; }, get names() { return all.map(item => item.name); } };
  };
}
if (typeof module !== 'undefined') module.exports = ClipGallery;
