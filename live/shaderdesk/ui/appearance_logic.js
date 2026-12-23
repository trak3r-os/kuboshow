/* appearance_logic.js — pure logic of the Appearance options (style, density, font, text size). desk.html loads it before
   the stylesheets and applies the stored choice, so the page never flashes another style. Tested with
   `node --test ui/test/appearance_logic.test.js`. */
const AppearanceLogic = (() => {
  const KEY = 'desk.appearance';

  const STYLES = [
    { id: 'midnight', label: 'Midnight', note: 'The original dark blue and teal' },
    { id: 'graphite', label: 'Graphite', note: 'Neutral and flat, like an editing suite' },
    { id: 'console', label: 'Console', note: 'Raised buttons of a mixing desk' },
    { id: 'neon', label: 'Neon', note: 'Violet and pink, with glow' },
    { id: 'glass', label: 'Glass', note: 'Translucent panels over deep blue' },
    { id: 'terminal', label: 'Terminal', note: 'Green phosphor and square corners' },
    { id: 'night', label: 'Night', note: 'Dim red, keeps your eyes in the dark' },
    { id: 'contrast', label: 'Contrast', note: 'Strongest contrast, easy to read' },
    { id: 'daylight', label: 'Daylight', note: 'Light, for setting up by day' }
  ];

  const DENSITIES = [
    { id: 'comfortable', label: 'Comfortable', note: 'Large controls, best for touch' },
    { id: 'compact', label: 'Compact', note: 'Smaller text, tighter rows' },
    { id: 'dense', label: 'Dense', note: 'Fits the most on a big screen' }
  ];

  const FONTS = [
    { id: 'auto', label: 'Automatic', note: 'The one of the style' },
    { id: 'system', label: 'System', note: 'The font of this device' },
    { id: 'condensed', label: 'Condensed', note: 'Narrow letters, more per line' },
    { id: 'tech', label: 'Technical', note: 'Narrow and squared' },
    { id: 'mono', label: 'Monospace', note: 'Every letter as wide' }
  ];

  const SIZES = [
    { id: 'small', label: 'Small', note: 'More on the screen' },
    { id: 'normal', label: 'Normal', note: 'The usual size' },
    { id: 'large', label: 'Large', note: 'Easier from a distance' }
  ];

  const DEFAULTS = Object.freeze({ style: 'midnight', density: 'comfortable', font: 'auto', size: 'normal' });

  const normalize = (input) => {
    if (!input || typeof input !== 'object') return { ...DEFAULTS };
    const out = { ...DEFAULTS };
    if (STYLES.some(s => s.id === input.style)) out.style = input.style;
    if (DENSITIES.some(d => d.id === input.density)) out.density = input.density;
    if (FONTS.some(f => f.id === input.font)) out.font = input.font;
    if (SIZES.some(s => s.id === input.size)) out.size = input.size;
    return out;
  };

  const read = (storage) => {
    if (!storage) return { ...DEFAULTS };
    try {
      const raw = storage.getItem(KEY);
      if (!raw) return { ...DEFAULTS };
      const parsed = JSON.parse(raw);
      return normalize(parsed);
    } catch {
      return { ...DEFAULTS };
    }
  };

  const write = (storage, options) => {
    if (!storage) return false;
    try {
      storage.setItem(KEY, JSON.stringify(normalize(options)));
      return true;
    } catch {
      return false;
    }
  };

  const apply = (root, options) => {
    const normalized = normalize(options);
    for (const [key, value] of Object.entries(normalized)) {
      root.dataset[key] = value;
    }
    return normalized;
  };

  return { KEY, STYLES, DENSITIES, FONTS, SIZES, DEFAULTS, normalize, read, write, apply };
})();

if (typeof module !== 'undefined') module.exports = AppearanceLogic;
