'use strict';
/* Pure helpers for "Logos and fonts" (ui/brand_assets.js). Tested in ui/test/brand_logic.test.js. */
const BrandLogic = (() => {
  const LIMITS = { logos: 1024 * 1024, fonts: 5 * 1024 * 1024 };
  const FRONT = { rotX: 0, rotY: 0, rotZ: 0, spin: 0, pulse: 0, posX: 0, posY: 0 };

  /* What a chosen file is, or why it cannot be uploaded. */
  const checkFile = (name, size) => {
    const ext = (String(name).match(/\.(svg|ttf|otf)$/i) || [])[1];
    if (!ext) return { error: 'Choose an SVG logo, or a TTF or OTF font.' };
    const kind = ext.toLowerCase() === 'svg' ? 'logos' : 'fonts';
    if (!size) return { error: 'That file is empty.' };
    if (size > LIMITS[kind]) return { error: `That file is too big: the limit is ${LIMITS[kind] / 1048576} MB.` };
    return { kind, ext: ext.toLowerCase() };
  };

  /* File name sent to the desk: the typed name if there is one, else the file's own. */
  const uploadName = (typed, fileName, ext) => {
    const stem = (String(typed).trim() || String(fileName).replace(/\.[^.]*$/, '')).replace(/[\/\\?#]+/g, ' ').slice(0, 48);
    return `${stem.trim()}.${ext}`;
  };

  const previewPath = contours => contours.map(c => 'M' + c.map(p => `${p[0]} ${p[1]}`).join('L') + 'Z').join('');

  /* Does the show name this logo or font anywhere (look, scenes, layers, tracks, links, triggers)? */
  const usesAsset = (show, id) => {
    const walk = node => {
      if (Array.isArray(node)) return node.some(walk);
      if (!node || typeof node !== 'object') return false;
      if (node.model === id || node.font === id || (node.type === 'object' && node.name === id)) return true;
      if ((node.param === 'model' || node.param === 'font')
        && ([node.value, node.low, node.high, node.on, node.off].includes(id) || (node.keys || []).some(k => k && k.value === id))) return true;
      return Object.values(node).some(walk);
    };
    return walk(show);
  };

  /* Deck B takes the upload; deck A moves off a source that would share its settings. */
  const onDeckB = (values, source, patch) => Object.assign(values.deckA === source ? { deckA: 'neon' } : {},
    { deckB: source, mix: 1 }, patch);
  const maskPatch = (id, values = {}) => onDeckB(values, 'object', Object.assign({ model: id, blend: 'mask', scale: 1.3 }, FRONT,
    ['alambre', 'rayosx'].includes(values.material) ? { material: 'cromo' } : {}));
  const objectPatch = (id, values = {}) => onDeckB(values, 'object', Object.assign({ model: id, blend: 'over', scale: 1 }, FRONT, { spin: 0.3 }));
  const textPatch = (id, values = {}) => onDeckB(values, 'text', { font: id, blend: 'over' });

  /* Aspect of the projector picture, which zone coordinates are relative to. */
  const aspectOf = performance => {
    const p = performance || {};
    const ratio = p.projectionWidth / p.projectionHeight || p.canvasWidth / p.canvasHeight;
    return ratio >= 0.2 && ratio <= 8 ? ratio : 16 / 9;
  };

  return { checkFile, uploadName, previewPath, usesAsset, maskPatch, objectPatch, textPatch, aspectOf };
})();
if (typeof module !== 'undefined') module.exports = BrandLogic;
