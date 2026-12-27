// The viewport and local backplate affect only the operator's canvas.
'use strict';
const ZoneCanvas = (() => {
  const button = (text, label, fn) => App.el('button', {class: 'btn sm', type: 'button', 'aria-label': label,
    title: label, onclick: fn}, text);

  // `onPinch` is told when a second finger lands, so that the editor drops whatever the first one had begun.
  function createViewport(canvas, redraw, isEditing, onPinch) {
    let scale = 1, left = 0, top = 0, panMode = false, pointerId = null, startX, startY;
    const minus = button('−', 'Zoom out', () => zoomAt(.5));
    const fit = button('100%', 'Reset zoom', reset);
    const plus = button('+', 'Zoom in', () => zoomAt(2));
    const pan = button('Pan', 'Pan mode', () => { panMode = !panMode; resize(); });
    const bar = App.el('div', {class: 'pz-actions pm-view'}, minus, fit, plus, pan);
    function resize() {
      left = Math.min(0, Math.max((1 - scale) * canvas.clientWidth, left));
      top = Math.min(0, Math.max((1 - scale) * canvas.clientHeight, top));
      if (scale === 1) panMode = false;
      fit.textContent = Math.round(scale * 100) + '%';
      minus.disabled = pan.disabled = scale === 1;
      plus.disabled = scale === 8;
      pan.setAttribute('aria-pressed', String(panMode));
      pan.classList.toggle('on', panMode);
      canvas.style.cursor = panMode ? 'grab' : 'crosshair';
      canvas.style.touchAction = panMode ? 'none' : '';       // else a swipe up or down scrolls the page
      redraw();
    }
    function reset() { scale = 1; left = top = 0; pointerId = null; resize(); }
    function point(e) {
      const rect = canvas.getBoundingClientRect();
      return [App.clamp((e.clientX - rect.left - left) / (rect.width * scale), 0, 1),
              App.clamp((e.clientY - rect.top - top) / (rect.height * scale), 0, 1)];
    }
    function zoomAt(factor, x = canvas.clientWidth / 2, y = canvas.clientHeight / 2) {
      if (isEditing() || pointerId !== null) return;
      const next = App.clamp(scale * factor, 1, 8);
      left = x - (x - left) * next / scale;
      top = y - (y - top) * next / scale;
      scale = next;
      resize();
      canvas.focus({preventScroll: true});
    }
    canvas.addEventListener('wheel', e => {
      if (isEditing() || !canvas.matches(':focus') || e.ctrlKey) return;
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      zoomAt(e.deltaY > 0 ? 1/1.2 : 1.2, e.clientX - rect.left, e.clientY - rect.top);
    }, {passive: false});
    // Two fingers zoom and move the view, and never edit it.
    const fingers = new Map();
    let pinch = null;
    const spot = e => { const rect = canvas.getBoundingClientRect(); return [e.clientX - rect.left, e.clientY - rect.top]; };
    function pair() {
      const [a, b] = [...fingers.values()];
      return {span: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2};
    }
    canvas.addEventListener('pointerdown', e => {
      if (e.pointerType !== 'touch') return;
      if (e.isPrimary) { fingers.clear(); pinch = null; }
      fingers.set(e.pointerId, spot(e));
      if (fingers.size < 2) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (fingers.size > 2) return;
      onPinch?.();
      pointerId = null;
      pinch = {...pair(), scale, left, top};
    }, true);
    canvas.addEventListener('pointermove', e => {
      if (!fingers.has(e.pointerId)) return;
      fingers.set(e.pointerId, spot(e));
      if (!pinch) return;
      e.stopImmediatePropagation();
      if (fingers.size < 2) return;
      const now = pair();
      scale = App.clamp(pinch.scale * now.span / pinch.span, 1, 8);
      left = now.x - (pinch.x - pinch.left) * scale / pinch.scale;
      top = now.y - (pinch.y - pinch.top) * scale / pinch.scale;
      resize();
    }, true);
    for (const event of ['pointerup', 'pointercancel']) {
      canvas.addEventListener(event, e => { if (fingers.delete(e.pointerId) && pinch) e.stopImmediatePropagation(); }, true);
    }
    canvas.addEventListener('touchstart', e => { if (e.touches.length > 1) e.preventDefault(); }, {passive: false});
    canvas.addEventListener('touchmove', e => { if (e.touches.length > 1) e.preventDefault(); }, {passive: false});
    canvas.addEventListener('pointerdown', e => {
      if (isEditing() || !e.isPrimary || (e.button !== 1 && !(panMode && e.button === 0))) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      pointerId = e.pointerId;
      startX = e.clientX - left;
      startY = e.clientY - top;
      canvas.setPointerCapture(pointerId);
    }, true);
    canvas.addEventListener('pointermove', e => {
      if (pointerId !== e.pointerId) return;
      e.stopImmediatePropagation();
      left = e.clientX - startX;
      top = e.clientY - startY;
      resize();
    }, true);
    for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      canvas.addEventListener(event, e => { if (pointerId === e.pointerId) pointerId = null; }, true);
    }
    return {bar, point, resize, reset, edit() { panMode = false; resize(); }, get scale() { return scale; },
      get left() { return left; }, get top() { return top; }};
  }

  async function alignPhoto(file, aspect) {
    if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size > 20 * 1024 * 1024) {
      throw new Error('Choose a JPEG, PNG or WebP up to 20 MB.');
    }
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1600 / Math.max(bitmap.width, bitmap.height), 1);
    const w = Math.max(1, Math.round(bitmap.width * scale)), h = Math.max(1, Math.round(bitmap.height * scale));
    const canvas = App.el('canvas', {width: w, height: h, 'aria-label': 'Photo alignment'});
    const ctx = canvas.getContext('2d', {alpha: false});
    try { ctx.drawImage(bitmap, 0, 0, w, h); } finally { bitmap.close(); }
    const src = ctx.getImageData(0, 0, w, h);
    const corners = [], names = ['top left', 'top right', 'bottom right', 'bottom left'];
    const status = App.el('div', {class: 'pm-status', role: 'status'});
    const undo = button('Undo point', 'Undo point', () => { corners.pop(); draw(); });
    const cancel = button('Cancel', 'Cancel', () => dlg.close());
    const full = button('Use full photo', 'Use full photo', () => commit([[0,0],[1,0],[1,1],[0,1]]));
    const align = button('Align photo', 'Align photo', () => commit(corners));
    align.classList.add('pri');
    const dlg = App.el('dialog', {class: 'dlg pz-dlg pm-align', 'aria-label': 'Align reference photo'},
      App.el('h3', {}, 'Align reference photo'),
      App.el('p', {}, 'Tap the outer corners of the projected border clockwise, starting near 1. For a photo already cropped to the frame, use the full photo.'),
      canvas, status, App.el('div', {class: 'pz-dlg-actions'}, cancel, undo, full, align));
    let result = null;
    function draw() {
      ctx.putImageData(src, 0, 0);
      const n = corners.length;
      status.textContent = n === 4 ? 'Check the outline and align the photo.' : (n+1) + ' / 4 · Tap the ' + names[n] + ' corner';
      undo.disabled = !n;
      align.disabled = n !== 4;
      const unit = w / canvas.getBoundingClientRect().width;
      ctx.strokeStyle = '#66ffe0';
      ctx.lineWidth = 2 * unit;
      ctx.beginPath();
      for (const [x,y] of corners) ctx.lineTo(x*w, y*h);
      if (n === 4) { ctx.closePath(); ctx.fillStyle = '#33ffdd22'; ctx.fill(); }
      ctx.stroke();
      corners.forEach(([x,y], i) => {
        ctx.fillStyle = '#0b1521';
        ctx.beginPath();
        ctx.arc(x*w, y*h, 10 * unit, 0, Math.PI*2);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#fff';
        ctx.font = 'bold ' + 12 * unit + 'px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(i+1), x*w, y*h);
      });
    }
    function commit(quad) {
      const tw = Math.max(1, Math.round(1280 * Math.min(aspect, 1)));
      const th = Math.max(1, Math.round(1280 / Math.max(aspect, 1)));
      try {
        result = new ImageData(PhotoMap.rectifyPhoto(src, quad, tw, th), tw, th);
        dlg.close();
      } catch {
        status.textContent = 'Invalid frame. Undo points and trace clockwise from the top left.';
      }
    }
    canvas.onclick = e => {
      if (corners.length >= 4) return;
      const rect = canvas.getBoundingClientRect();
      corners.push([(e.clientX - rect.left) / rect.width, (e.clientY - rect.top) / rect.height]);
      draw();
    };
    document.body.append(dlg);
    dlg.showModal();
    draw();
    return new Promise(resolve => {
      dlg.onclose = () => { dlg.remove(); resolve(result); };
    });
  }

  function createPhoto(canvas, viewport, paint, trace, getAspect, addAll) {
    let image = null, layer = null, edges = null, pending = 0;
    const file = App.el('input', {type: 'file', accept: 'image/jpeg,image/png,image/webp', hidden: true,
      onchange: () => { if (file.files.length) load(file.files[0]); file.value = ''; }});
    const choose = button('Reference photo', 'Reference photo', () => file.click());
    const clear = button('Remove photo', 'Remove photo', reset);
    const snap = App.el('input', {type: 'checkbox', checked: true});
    const alpha = App.el('input', {type: 'range', min: 0, max: 100, value: 80, oninput: paint});
    const tolerance = App.el('input', {type: 'range', min: 0, max: 100, value: 28,
      oninput: () => { value.textContent = tolerance.value; }});
    const value = App.el('output', {}, tolerance.value);
    const wand = button('Auto trace', 'Auto trace', () => trace('color'));
    const find = button('Find surfaces', 'Find surfaces', () => {
      find.disabled = true;                                  // it takes a moment: let the button show it
      setTimeout(() => {
        try { addAll(PhotoMap.findRegions(image, +tolerance.value)); } finally { find.disabled = false; }
      }, 30);
    });
    find.title = 'Find windows, doors and signs in the photo';
    const mask = button('Trace mask', 'Trace mask', () => trace('mask'));
    const options = App.el('div', {class: 'pm-options', hidden: true},
      App.el('div', {class: 'pz-actions'}, find, wand, mask, App.el('label', {}, 'Tolerance ', tolerance, value)),
      App.el('div', {class: 'pz-actions'}, App.el('label', {}, snap, 'Snap to edges'),
        App.el('label', {}, 'Opacity ', alpha), clear));
    const bar = App.el('div', {class: 'pm-bar'}, App.el('div', {class: 'pz-actions'}, file, choose, viewport.bar),
      options, App.el('small', {}, 'Drop a photo to trace the venue. It stays in this tab and never appears on the projector.'));
    async function load(source) {
      if (choose.disabled) return;
      choose.disabled = true;
      const ticket = ++pending;
      try {
        const data = await alignPhoto(source, getAspect());
        if (!data || ticket !== pending) return;
        trace(null);
        image = data;
        layer = App.el('canvas', {width: image.width, height: image.height});
        layer.getContext('2d').putImageData(image, 0, 0);
        edges = null;
        options.hidden = false;
        viewport.reset();
      } catch (e) {
        App.toast(e.name === 'InvalidStateError' ? 'Cannot decode this image.' : e.message, 'bad');
      } finally { choose.disabled = false; }
    }
    function reset() {
      ++pending;
      image = layer = edges = null;
      options.hidden = true;
      trace(null);
      viewport.reset();
    }
    canvas.addEventListener('dragover', e => { if (e.dataTransfer.types.includes('Files')) e.preventDefault(); });
    canvas.addEventListener('drop', e => {
      e.preventDefault();
      if (e.dataTransfer.files.length) load(e.dataTransfer.files[0]);
    });
    return {bar, reset, get loaded() { return !!image; },
      paint(ctx, w, h) {
        if (!layer) return;
        ctx.globalAlpha = +alpha.value / 100;
        ctx.drawImage(layer, 0, 0, w, h);
        ctx.globalAlpha = 1;
      },
      snap(point, width) {
        if (!image || !snap.checked) return point;
        const {data, width:w, height:h} = image;
        edges ||= PhotoMap.PhotoEdges.build(data,w,h);
        const [x,y] = PhotoMap.PhotoEdges.snap(edges, point[0]*w, point[1]*h, Math.min(32, 9*w/width));
        return [x/w, y/h];
      },
      region([x,y]) {
        return image && PhotoMap.traceRegion(image, x*image.width, y*image.height, +tolerance.value);
      },
    };
  }
  function createMediaShelf(canvas, apply) {
    const d = App.el('details', {class: 'pz-details pm-media'}, [
      App.el('summary', {}, 'Media'),
      App.el('p', {class: 'pj-note'}, 'Drag onto a zone or empty space. Tap to use the selected zone. A picture or clip fills the whole show; ' +
        'on a zone with other acts it takes the next free time.'),
      App.el('input', {type: 'search', placeholder: 'Find media', 'aria-label': 'Find zone media', oninput: render}),
      App.el('select', {'aria-label': 'Zone media type', onchange: render}, [
        App.el('option', {value: ''}, 'All'),
        App.el('option', {value: 'shader'}, 'Shaders'),
        App.el('option', {value: 'image'}, 'Images'),
        App.el('option', {value: 'video'}, 'Clips')
      ]),
      button('Browse clips', 'Browse all clips', () => ZonePickers.clipGallery({
        onPick: (media, item) => apply({content: 'video', media, label: item?.title || media.replace('.mp4', '')}, null)})),
      App.el('div', {class: 'pm-shelf'})
    ]);
    let items = [], dragging = null;
    const shelf = d.querySelector('.pm-shelf');

    function render() {
      const q = d.querySelector('input').value.toLowerCase(), filter = d.querySelector('select').value;
      shelf.textContent = '';
      shelf.scrollLeft = 0;
      const filtered = items.filter(i =>
        (!filter || i.content === filter) &&
        `${i.label} ${i.media} ${i.keywords || ''}`.toLowerCase().includes(q)
      ).slice(0, 24);
      if (!filtered.length) {
        const kinds = ['video', 'image'].filter(kind => !filter || filter === kind);
        shelf.append(App.el('div', {class: 'pm-empty'}, 'No media found',
          ...kinds.map(kind => App.uploadButton(kind, uploaded => apply(uploaded, null)))));
      } else filtered.forEach(item => {
        const card = App.el('button', {
          class: 'pm-tile', title: item.label, type: 'button',
          draggable: true,
          onclick: () => apply(item, null),
          ondragstart: e => {
            e.dataTransfer.setData('application/x-zone-item', '');
            e.dataTransfer.setDragImage(card, 0, 0);
            dragging = item;
          },
          ondragend: () => { dragging = null; }
        }, [
          item.thumbnail ? App.el('img', {src: item.thumbnail, alt: '', loading: 'lazy', ondragstart: e => e.preventDefault()}) :
            App.el('span', {'aria-hidden': 'true'}, item.content === 'image' ? '▧' : '▶'),
          App.el('div', {}, item.label),
          App.el('div', {class: 'pm-type'}, item.content)
        ]);
        shelf.append(card);
      });
    }

    canvas.addEventListener('dragover', e => {
      if (dragging) e.preventDefault();
    });
    canvas.addEventListener('drop', e => {
      if (dragging) {
        e.preventDefault();
        apply(dragging, e);
        dragging = null;
      }
    });

    async function load() {
      if (!d.open) return;
      try {
        const [shaders, media] = await Promise.all([
          ZonePickers.shaders(),
          fetch('/api/zone-media').then(r => {
            if (!r.ok) throw new Error('Media unavailable');
            return r.json();
          })
        ]);
        items = [
          ...shaders.map(s => ({content: 'shader', media: s.id, label: s.title || s.id, thumbnail: s.thumbnail})),
          ...media.images.map(i => ({content: 'image', media: i, label: ZoneLogic.mediaLabel(i),
            thumbnail: `/media/thumbs/${encodeURIComponent(i)}.jpg`})),
          ...ClipGallery.items(media).map(c => ({content: 'video', media: c.name, label: c.title || c.name.replace('.mp4', ''),
            keywords: c.collection, thumbnail: c.poster}))
        ];
        render();
      } catch (err) {
        shelf.textContent = 'Could not load media. Close and reopen to retry.';
      }
    }
    d.addEventListener('toggle', load);
    App.on('media', load);                                   // something was uploaded or deleted

    return d;
  }
  return {createViewport, createPhoto, createMediaShelf};
})();
