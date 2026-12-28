// Drawn over the desk while it is recorded: pointer, click ripple, highlight ring, title card. It never takes a click.
(() => {
  if (window.top !== window || window.Tut) return;
  const CSS = `
  #tut{position:fixed;inset:0;width:100vw;height:100vh;max-width:none;max-height:none;margin:0;padding:0;border:0;
    background:none;overflow:hidden;pointer-events:none;color:#f3f1ea}
  #tut *{pointer-events:none;box-sizing:border-box}
  #tut .ptr{position:absolute;left:0;top:0;width:26px;height:30px;will-change:transform;opacity:0;transition:opacity .25s;
    filter:drop-shadow(0 2px 3px rgba(0,0,0,.65))}
  #tut .tap{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #ffb84d;
    animation:tut-tap .55s ease-out forwards}
  @keyframes tut-tap{from{transform:scale(.25);opacity:1}to{transform:scale(1.25);opacity:0}}
  #tut .ring{position:absolute;border:3px solid #ffb84d;border-radius:10px;opacity:0;transition:opacity .3s;
    box-shadow:0 0 0 2px rgba(0,0,0,.55),0 0 18px 3px rgba(255,184,77,.45)}
  #tut .ring.on{opacity:1}
  #tut .key{position:absolute;left:50%;bottom:34px;transform:translateX(-50%);display:flex;gap:10px;opacity:0;transition:opacity .2s}
  #tut .key.on{opacity:1}
  #tut .key b{font:700 24px/1 system-ui,sans-serif;padding:13px 18px;border-radius:10px;background:#10151d;border:2px solid #ffb84d;color:#ffd48a;
    box-shadow:0 6px 22px rgba(0,0,0,.6)}
  #tut .card{position:absolute;inset:0;background:#0a0d12;opacity:0;transition:opacity .45s;display:flex;flex-direction:column;
    justify-content:center;padding:0 110px}
  #tut .card.on{opacity:1}
  #tut .card.cut{transition:none}
  #tut .card .beam{position:absolute;right:-60px;top:0;bottom:0;width:640px;
    -webkit-mask-image:linear-gradient(90deg,transparent 0,#000 70%);mask-image:linear-gradient(90deg,transparent 0,#000 70%);
    background:conic-gradient(from 248deg at 100% 50%,transparent 0deg,rgba(61,220,197,.20) 9deg,rgba(255,184,77,.34) 22deg,rgba(255,92,138,.20) 35deg,transparent 44deg)}
  #tut .card .n{font:600 22px/1 "Desk Mono",ui-monospace,monospace;color:#ffb84d;margin-bottom:18px}
  #tut .card h1{font:700 60px/1.05 "Desk Tech","Desk Condensed",system-ui,sans-serif;margin:0 0 26px;max-width:860px;color:#fbf7ee}
  #tut .card ul{list-style:none;margin:0;padding:0;font:400 23px/1.6 "Desk Condensed",system-ui,sans-serif;color:#c3ccd6}
  #tut .phone{position:absolute;right:440px;top:14px;width:314px;height:628px;border-radius:36px;border:9px solid #2b333e;background:#000;overflow:hidden;
    box-shadow:0 18px 60px 10px #000;opacity:0;transform:translateX(60px);transition:opacity .4s,transform .5s;visibility:hidden}
  #tut .phone.on{opacity:1;transform:none;visibility:visible}
  #tut .phone iframe{width:390px;height:804px;border:0;transform:scale(.76);transform-origin:0 0;pointer-events:auto}
  #tut .wall{position:absolute;opacity:0;transition:opacity .4s;border:2px solid #ffb84d;border-radius:8px;overflow:hidden;background:#000;box-shadow:0 10px 40px 4px #000}
  #tut .wall.on{opacity:1}
  #tut .wall.big{box-shadow:0 0 0 2000px rgba(8,11,16,.96)}
  #tut .wall img{display:block;width:100%;aspect-ratio:16/9;background:#000}
  #tut .wall b{position:absolute;left:0;top:0;padding:5px 10px 6px;border-radius:0 0 8px 0;background:#ffb84d;color:#241500;font:700 13px/1 system-ui,sans-serif}
  #tut .house{position:absolute;opacity:0;transition:opacity .5s;border-radius:10px;overflow:hidden;background:#1c2230;isolation:isolate;box-shadow:0 0 0 2000px rgba(8,11,16,.96)}
  #tut .house.small{box-shadow:0 14px 50px 8px #000}
  #tut .house.on{opacity:1}
  #tut .house .light{position:absolute;left:0;top:0;width:640px;height:360px;transform-origin:0 0;mix-blend-mode:plus-lighter}
  #tut .house .paint{position:absolute;inset:0;width:100%;height:100%;mix-blend-mode:multiply}
  #tut .house b{position:absolute;left:0;top:0;padding:5px 10px 6px;border-radius:0 0 8px 0;background:#ffb84d;color:#241500;font:700 13px/1 system-ui,sans-serif}
  #tut .mark{position:absolute;inset:0;background:#ff00ff;display:none}`;
  const root = document.createElement('div');
  root.id = 'tut';
  root.setAttribute('popover', 'manual');
  root.setAttribute('aria-hidden', 'true');
  root.innerHTML = `<div class="ring"></div><div class="ring"></div><div class="ring"></div><div class="wall"><img alt=""><b>On the wall</b></div><div class="house"><img class="light" alt=""><img class="paint" alt=""><b>The building (drawn)</b></div><div class="phone"></div><div class="key"></div>
    <svg class="ptr" viewBox="0 0 26 30"><path d="M3 2 L3 24 L9 18.6 L13 27.5 L17 25.7 L13.1 17 L21 16.6 Z" fill="#fff" stroke="#11151c" stroke-width="1.8" stroke-linejoin="round"/></svg>
    <div class="card"><div class="beam"></div><div class="n"></div><h1></h1><ul></ul></div><div class="mark"></div>`;
  const $ = s => root.querySelector(s);
  let x = 640, y = 330, dialogs = 0, ringTimer = 0, ringFrame = 0;
  const place = () => { $('.ptr').style.transform = `translate(${x - 3}px,${y - 2}px)`; };
  const raise = () => { try { if (root.matches(':popover-open')) root.hidePopover(); root.showPopover(); } catch (_) {} };
  const start = () => {
    const style = document.createElement('style');
    style.textContent = CSS;
    document.head.append(style);
    document.documentElement.append(root);
    raise(); place();
    // A dialog opens above everything: go back on top of it.
    setInterval(() => { const n = document.querySelectorAll('dialog[open]').length; if (n !== dialogs) { dialogs = n; raise(); } }, 40);
  };
  // The browser's own tooltips cover what the pointer is showing: no title while the pointer is on it.
  let titled = null;
  addEventListener('mouseover', event => {
    if (titled) { titled[0].setAttribute('title', titled[1]); titled = null; }
    const e = event.target.closest && event.target.closest('[title]');
    if (e) { titled = [e, e.getAttribute('title')]; e.removeAttribute('title'); }
  }, true);
  if (document.body) start(); else addEventListener('DOMContentLoaded', start);
  window.Tut = {
    pointer(on) { $('.ptr').style.opacity = on ? 1 : 0; },
    at(nx, ny) { x = nx; y = ny; place(); },
    glide(nx, ny, ms) {
      const fx = x, fy = y, t0 = performance.now();
      const step = now => {
        const p = Math.min(1, (now - t0) / ms), e = p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
        x = fx + (nx - fx) * e; y = fy + (ny - fy) * e; place();
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    },
    tap() { const t = document.createElement('div'); t.className = 'tap'; t.style.left = x + 'px'; t.style.top = y + 'px';
      root.insertBefore(t, $('.ptr')); setTimeout(() => t.remove(), 700); },
    // Rings around elements (they follow them when the page moves) or around fixed boxes.
    rings(targets, ms) {
      clearTimeout(ringTimer); cancelAnimationFrame(ringFrame);
      const rings = [...root.querySelectorAll('.ring')];
      rings.forEach((r, i) => r.classList.toggle('on', !!targets[i]));
      if (!targets.length) return;
      const follow = () => {
        targets.forEach((t, i) => {
          if (t instanceof Element && !t.isConnected) return;
          const b = t instanceof Element ? t.getBoundingClientRect() : t;
          const left = Math.max(8, b.x), top = Math.max(8, b.y), right = Math.min(innerWidth - 8, b.x + b.width), low = Math.min(innerHeight - 8, b.y + b.height);
          Object.assign(rings[i].style, { left: left - 6 + 'px', top: top - 6 + 'px', width: right - left + 12 + 'px', height: low - top + 12 + 'px' });
        });
        ringFrame = requestAnimationFrame(follow);
      };
      follow();
      if (ms) ringTimer = setTimeout(() => { rings.forEach(r => r.classList.remove('on')); ringTimer = setTimeout(() => cancelAnimationFrame(ringFrame), 400); }, ms);
    },
    keys(names, ms) { const k = $('.key'); k.replaceChildren(...names.map(n => { const b = document.createElement('b'); b.textContent = n; return b; }));
      k.classList.add('on'); setTimeout(() => k.classList.remove('on'), ms); },
    card(over, title, lines, cut) {
      const c = $('.card'); c.classList.toggle('cut', !!cut);
      c.querySelector('.n').textContent = over; c.querySelector('h1').textContent = title;
      c.querySelector('ul').replaceChildren(...lines.map(l => { const i = document.createElement('li'); i.textContent = l; return i; }));
      c.classList.add('on'); this.pointer(false);
    },
    uncard() { $('.card').classList.remove('cut', 'on'); this.pointer(true); },
    // The projector's picture, for the panels that have no monitor of their own.
    wall(px, py, width, column) {
      const w = $('.wall'), img = w.querySelector('img');
      clearTimeout(this.timer);
      w.classList.toggle('on', !!width);
      if (width) w.classList.toggle('big', width > 500);
      const main = document.getElementById('main');           // room for it: the panel folds as in a narrower window
      if (main) { main.style.transition = 'padding .4s'; main.style.paddingRight = width && column ? width + 26 + 'px' : ''; }
      if (!width) return;
      Object.assign(w.style, { left: px + 'px', top: py + 'px', width: width + 'px' });
      const next = () => { const i = new Image(); const again = ms => { this.timer = setTimeout(next, ms); };
        i.onload = () => { img.src = i.src; again(50); }; i.onerror = () => again(300); i.src = '/preview.jpg?t=' + performance.now(); };
      next();
    },
    // A drawn building with the projector's picture falling on it: paint x (night + light), as on a real wall.
    house(px, py, width, height, matrix, paint) {
      const h = $('.house'), light = h.querySelector('.light');
      clearTimeout(this.houseTimer);
      h.classList.toggle('on', !!width);
      h.classList.toggle('small', width < 500);
      if (!width) return;
      Object.assign(h.style, { left: px + 'px', top: py + 'px', width: width + 'px', height: height + 'px' });
      light.style.transform = matrix;
      h.querySelector('.paint').src = paint;
      const next = () => { const i = new Image(); const again = ms => { this.houseTimer = setTimeout(next, ms); };
        i.onload = () => { light.src = i.src; again(50); }; i.onerror = () => again(300); i.src = '/preview.jpg?h=' + performance.now(); };
      next();
    },
    phone(path, left) {
      const p = $('.phone');
      if (path && left !== undefined) Object.assign(p.style, { left: left + 'px', right: 'auto' });
      if (path) { const f = document.createElement('iframe'); f.src = path; f.name = 'phone'; p.replaceChildren(f); } else setTimeout(() => p.replaceChildren(), 600);
      setTimeout(() => p.classList.toggle('on', !!path), path ? 900 : 0);
    },
    mark(on) { $('.mark').style.display = on ? 'block' : 'none'; return new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))); },
  };
})();
