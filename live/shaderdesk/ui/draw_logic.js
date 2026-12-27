// The rules of the phone page at /draw: words, ids, what to say when the desk says no, the fill bucket and the
// stickers. No DOM here (ui/test/draw_logic.test.js).
(root => {
  'use strict';
  const WORDS = {
    en: {
      title: 'Draw a creature', pick: 'Choose a body. Then colour it.', back: 'Back', undo: 'Undo',
      brush: 'Brush', small: 'Thin brush', medium: 'Brush', large: 'Fat brush', fill: 'Fill', eyes: 'Eyes', mouth: 'Mouth',
      done: 'Done', hint: 'Tap one to change them, tap it again for one more. Drag to move, drag out to remove.',
      send: 'Send it to the wall', sending: 'Sending…', wait: 'Send in {n} s', empty: 'Paint something first.',
      onWall: 'It is on the wall!', waiting: 'Almost there…', waitingNote: 'Someone has to say OK.',
      offNote: 'It will appear when the creatures are on the wall.', wallNote: 'Look up and find it.',
      jump: 'Make it jump', another: 'Draw another', gone: 'It swam away.', goneNote: 'Draw a new friend.',
      no: 'Not this time.', noNote: 'Try another drawing.',
      offline: 'No connection. Check that you are on the right Wi-Fi.', reload: 'Reload the page and try again.',
      queue: 'Your drawings are still waiting for the OK.', full: 'Many drawings are waiting. Try again in a minute.',
      failed: 'It did not go. Try again.', code: 'Type the event code', codeNote: 'Ask the person who runs the wall.',
      enter: 'Enter', wrong: 'That code is not right.', strokeHint: 'Paint with your finger',
    },
    es: {
      title: 'Dibuja un bicho', pick: 'Elige un cuerpo. Luego píntalo.', back: 'Atrás', undo: 'Deshacer',
      brush: 'Pincel', small: 'Pincel fino', medium: 'Pincel', large: 'Pincel gordo', fill: 'Rellenar', eyes: 'Ojos', mouth: 'Boca',
      done: 'Listo', hint: 'Toca uno para cambiarlos, otra vez para añadir. Arrastra para mover, fuera para quitar.',
      send: 'Mandar a la pared', sending: 'Enviando…', wait: 'Mandar en {n} s', empty: 'Pinta algo primero.',
      onWall: '¡Ya está en la pared!', waiting: 'Casi…', waitingNote: 'Alguien tiene que dar el OK.',
      offNote: 'Aparecerá cuando los bichos estén en la pared.', wallNote: 'Mira y búscalo.',
      jump: '¡Que salte!', another: 'Dibujar otro', gone: 'Se ha ido nadando.', goneNote: 'Dibuja un amigo nuevo.',
      no: 'Esta vez no.', noNote: 'Prueba con otro dibujo.',
      offline: 'Sin conexión. Mira que estés en la wifi correcta.', reload: 'Recarga la página y prueba otra vez.',
      queue: 'Tus dibujos aún esperan el OK.', full: 'Hay muchos dibujos esperando. Prueba en un minuto.',
      failed: 'No ha llegado. Prueba otra vez.', code: 'Escribe el código del evento', codeNote: 'Pídelo a quien lleva la pared.',
      enter: 'Entrar', wrong: 'Ese código no es.', strokeHint: 'Pinta con el dedo',
    },
  };
  const language = list => /^(es|ca|gl|eu)\b/i.test((list && list[0]) || '') ? 'es' : 'en';
  const words = lang => (key, values = {}) =>
    (WORDS[lang] || WORDS.en)[key].replace(/\{(\w+)\}/g, (_, name) => values[name]);

  const COLOURS = ['#ff4757', '#ff9f1a', '#ffd32a', '#2ed573', '#17c0eb', '#3742fa', '#8e44ec', '#ff6bcb', '#ffffff', '#1e1e2e'];
  const BRUSHES = [['small', 18], ['medium', 40], ['large', 84]];

  const validPhone = id => typeof id === 'string' && /^[a-z0-9]{8,32}$/.test(id);
  const phoneId = bytes => Array.from(bytes, b => (b % 36).toString(36)).join('');

  // What the person reads when the desk refuses: {text, seconds to wait}.
  function refusal(t, status, body) {
    const code = body && body.code, retry = Math.max(0, Math.min(120, (body && body.retry) || 0));
    if (status === 429 && code === 'wait') return { text: t('wait', { n: retry || 1 }), seconds: retry || 1 };
    if (status === 429 && (code === 'queue' || code === 'full')) return { text: t(code), seconds: retry };
    if (code === 'empty') return { text: t('empty'), seconds: 0 };
    if (code === 'phone' || code === 'kind' || status === 403) return { text: t('reload'), seconds: 0 };
    return { text: t('failed'), seconds: 0 };
  }

  // The done screen for what the desk says about the drawing.
  function verdict(state, on) {
    if (state === 'wall') return { title: 'onWall', note: on ? 'wallNote' : 'offNote', jump: on };
    if (state === 'waiting') return { title: 'waiting', note: 'waitingNote', jump: false };
    if (state === 'no') return { title: 'no', note: 'noNote', jump: false };
    return { title: 'gone', note: 'goneNote', jump: false };
  }

  // Fills, in the RGBA array `data`, the area round (x, y) that has its colour and lies where `allow(i)` says, then
  // grows it a little so that no light seam is left beside the strokes. With `open` false, an area that reaches the
  // border is not filled (a blank page is not a shape). Returns the number of pixels, 0 if nothing was done.
  function floodFill(data, width, height, x, y, rgb, allow, open = true) {
    x = Math.round(x); y = Math.round(y);
    if (x < 0 || y < 0 || x >= width || y >= height || !allow(y * width + x)) return 0;
    const at = (y * width + x) * 4, seed = [data[at], data[at + 1], data[at + 2], data[at + 3]];
    const like = i => {
      const k = i * 4;
      if (seed[3] < 128) return data[k + 3] < 128;
      return data[k + 3] >= 128 && Math.abs(data[k] - seed[0]) + Math.abs(data[k + 1] - seed[1]) + Math.abs(data[k + 2] - seed[2]) < 70;
    };
    const seen = new Uint8Array(width * height), found = [y * width + x];
    seen[found[0]] = 1;
    for (let n = 0; n < found.length; n++) {
      const i = found[n], px = i % width, py = (i - px) / width;
      if (!open && (px === 0 || py === 0 || px === width - 1 || py === height - 1)) return 0;
      for (const [j, inside] of [[i - 1, px > 0], [i + 1, px < width - 1], [i - width, py > 0], [i + width, py < height - 1]]) {
        if (inside && !seen[j] && allow(j) && like(j)) { seen[j] = 1; found.push(j); }
      }
    }
    let edge = found.slice();               // a copy: found grows while it is walked
    for (let pass = 0; pass < 3; pass++) {
      const next = [];
      for (const i of edge) {
        const px = i % width, py = (i - px) / width;
        for (const [j, inside] of [[i - 1, px > 0], [i + 1, px < width - 1], [i - width, py > 0], [i + width, py < height - 1]]) {
          if (inside && !seen[j]) { seen[j] = 1; next.push(j); found.push(j); }
        }
      }
      edge = next;
    }
    for (const i of found) { const k = i * 4; data[k] = rgb[0]; data[k + 1] = rgb[1]; data[k + 2] = rgb[2]; data[k + 3] = 255; }
    return found.length;
  }

  const family = type => ['smile', 'teeth', 'oh', 'fangs'].includes(type) ? 'mouth' : 'eye';

  // Tapping a sticker of the tray: the first time it restyles the eyes (or mouth) there are, and once they all
  // look like that, or when there are none, it adds one more. `home` is where a new one appears. Returns a new list.
  function applySticker(faces, type, home) {
    const kin = family(type), same = faces.filter(f => family(f.type) === kin);
    if (same.length && same.some(f => f.type !== type)) return faces.map(f => family(f.type) === kin ? { ...f, type } : f);
    const extra = same.length - home.length;                // beyond the body's own places: a little aside
    const spot = home.length && extra < 0 ? home[same.length]
      : { x: 256, y: kin === 'eye' ? 150 : 350, r: kin === 'eye' ? 30 : 64 };
    const shift = Math.max(0, extra) % 5 * 34;
    return [...faces, { type, x: spot.x + shift, y: spot.y, r: spot.r }].slice(-12);
  }

  // The sticker under (x, y), the one on top first; -1 if none. A finger is fat: they catch a little outside.
  function stickerAt(faces, x, y) {
    for (let i = faces.length - 1; i >= 0; i--) {
      const f = faces[i], reach = family(f.type) === 'mouth' ? Math.max(30, f.r * .55) : Math.max(30, f.r * 1.15);
      if (Math.hypot(x - f.x, y - f.y) <= reach) return i;
    }
    return -1;
  }

  const api = { WORDS, language, words, COLOURS, BRUSHES, validPhone, phoneId, refusal, verdict, floodFill, applySticker, stickerAt, family };
  if (typeof module !== 'undefined') module.exports = api; else root.DrawLogic = api;
})(this);
