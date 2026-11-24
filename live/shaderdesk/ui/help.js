/* In-desk help: a "?" button in the top bar opens a drawer that explains the current panel and every other one.
   Opens with the ? key or F1, closes with Escape. It is not a panel, so it also works in Live mode. */
(() => {
  const A = App;
  const E = A.el;

  const GENERAL = {
    id: 'general', title: 'Primeros pasos',
    summary: 'El desk mezcla dos decks de shaders (A y B) más capas, y lo envía a los proyectores. Todo se maneja desde el navegador, sin tocar la Pi.',
    items: [
      ['Barra superior', 'Muestra si el desk responde (punto de conexión), la posición del reloj del show, el botón Directo y el apagado general.'],
      ['● EN VIVO / ■ APAGADO', 'Apagado general (blackout): deja la proyección en negro sin parar nada. Pulsa otra vez para volver. Atajo: B.'],
      ['Directo', 'Bloquea los paneles de edición en esta pestaña para no romper nada durante el evento. Quedan Mesa, Escenas, XY Morph, Live Workspace, Clips, Macros y Event.'],
      ['Panel lateral', 'Cada botón abre un panel. En el móvil la barra de paneles pasa abajo y se desliza de lado.'],
      ['Guardar el trabajo', 'Los proyectos (Biblioteca → Proyectos) guardan escenas, enlaces, proyección y zonas. Guarda antes de cambiar de show.'],
      ['Deshacer', 'Ctrl+Z deshace y Ctrl+Mayús+Z rehace, hasta 30 pasos.'],
    ],
  };

  const TOPICS = [
    { id: 'guide', title: 'Guía',
      summary: 'Los pasos para crear un proyecto, de la primera escena al directo, con un glosario de términos.',
      items: [
        ['Vista básica', 'La barra lateral muestra solo los paneles básicos. «Ver todo», al final de la barra, enseña los paneles avanzados y, en Mesa, la barra Live/Staged, la grabación, la exportación, el tap tempo y los cues de zona; en Escenas y Biblioteca, los botones Stage/Take; en Entradas, el simulador. La elección se recuerda en este navegador.'],
        ['Valores', 'Los valores de 0 a 1 se muestran de 0 a 100. La rueda del ratón sobre un campo o deslizador lo mueve; con Mayús, en pasos finos.'],
      ] },
    { id: 'mesa', title: 'Mesa',
      summary: 'El puesto de mando: los controles del shader en pantalla, los decks, la mezcla y el transporte.',
      items: [
        ['Controles del shader', 'Cada shader publica sus propios parámetros, agrupados por bloques. Mueve un deslizador y el cambio se ve al instante en la salida.'],
        ['Decks A y B', 'Dos fuentes que se mezclan. El control de mezcla (mix) pasa de A a B; cada deck tiene sus parámetros.'],
        ['Transporte', 'Play, pausa y posición del show. Los enlaces y la línea de tiempo siguen este reloj.'],
        ['Asignar MIDI', 'Pulsa Asignar (learn) en un parámetro y mueve un mando del controlador: queda enlazado, con rango editable.'],
        ['Stage y Take', 'Stage prepara una escena en la vista previa sin tocar la salida. Take la pasa a programa con su fundido.'],
      ] },
    { id: 'scenes', title: 'Escenas',
      summary: 'Guarda la configuración visible como escena y lánzala con un botón.',
      items: [
        ['Guardar escena', 'Guarda shader, decks y parámetros, incluidos texto y capas de objeto o imagen.'],
        ['Fundido', 'Segundos hasta la nueva escena. Con 0 corta de golpe. El apagado general manda sobre cualquier fundido.'],
        ['Lista de cues', 'Añadir cue repite una escena; las flechas cambian el orden. Anterior y Siguiente recorren la lista, también en Directo.'],
        ['Stage y Take', 'Prepara una escena o un cue y cámbiala cuando quieras con Take. Borrar elimina la vista previa.'],
      ] },
    { id: 'workspace', title: 'Live Workspace',
      summary: 'Una sola pantalla para el evento: programa, vista previa, cues, clips, macros y rundown.',
      items: [
        ['Personalizar', 'Elige y ordena lo que muestra el workspace. Se guarda con el show.'],
        ['Úsalo en Directo', 'Es el panel pensado para operar durante el evento sin salir de pantalla.'],
      ] },
    { id: 'event', title: 'Event',
      summary: 'Guion del evento: notas por escena, cuentas atrás, marcador y rótulos.',
      items: [
        ['Rundown', 'Carga Event Rundown desde la Biblioteca y edita notas y cuentas atrás por cue.'],
        ['Repetir y saltar', 'Repetir relanza el cue actual. Saltar pasa por encima del siguiente.'],
        ['Enviar rótulo', 'Manda el texto escrito a programa como rótulo (lower third).'],
        ['Confidence', 'Ábrelo en una segunda pantalla para seguir el guion y el reloj en solo lectura.'],
      ] },
    { id: 'proj', title: 'Proyección',
      summary: 'Cómo sale la imagen por cada proyector: región, recorte, mezcla de bordes, geometría y zonas de contenido.',
      items: [
        ['Salida', 'Elige el proyector físico. Cada salida tiene región del canvas, recorte, gamma, brillo y mezcla de bordes.'],
        ['Geometría', 'Cuatro esquinas, keystone y malla de deformación para ajustar la imagen a la pared. Rejilla de proyección sirve para alinear.'],
        ['Zonas', 'Dibuja contornos sobre superficies (3 a 16 puntos) y dales contenido: color, degradado, pulso, contorno, región de la escena, máscara o shader. Arrastra los vértices para afinar; con Alt se mueven libres.'],
        ['Zona: contorno', 'Dibuja solo la línea del borde. Estilos: sólido, chase, draw, dashes, lightning, echo, sparkle y rainbow; ancho, halo, brillo y velocidad se ajustan en pixels del proyector.'],
        ['Zona: shader', 'Un shader del catálogo dentro de la zona. Máximo 4 distintos a la vez. Cuesta tiempo de render: mira el presupuesto en el manual (Zone budget).'],
        ['Zona: máscara', 'Mantiene a oscuras una ventana o hueco. Las máscaras tapan las zonas encendidas.'],
        ['Líneas de tiempo de zona', 'Cada zona puede tener actos con tiempos: fundidos, movimiento, dibujo, shader, imagen o clip MP4.'],
        ['Venues', 'Guarda la disposición de salidas con el nombre del local y recupérala allí.'],
      ] },
    { id: 'launchpad', title: 'Launchpad',
      summary: 'Configura un Novation Launchpad Mini: asigna una función a cada pad desde el navegador.',
      items: [
        ['Pads', 'Pulsa un pad en la rejilla (o en el aparato) y elige su función: Momentáneo (activo mientras lo mantienes), Alternar (conmuta), Paso (suma o resta), Fijar valor, Escena o Deslizador (agrupa de 2 a 16 pads).'],
        ['Guardar', 'Guardar conserva la disposición con el show; Revertir descarta los cambios.'],
        ['LEDs', 'En Dispositivos elige el puerto de salida (LEDs) para que los pads se iluminen. Todavía no se ha probado con un Launchpad real.'],
      ] },
    { id: 'song', title: 'Song',
      summary: 'Ensayo con una canción: forma de onda, marcadores y letras.',
      items: [
        ['Subir canción', 'Sube un audio y haz clic en la onda para moverte.'],
        ['Marcadores', 'Un marcador cambia a una escena guardada, muestra una línea de letra, o ambas, en un instante concreto.'],
        ['Usar el pulso más cercano', 'Ajusta el tiempo al pulso detectado más próximo.'],
      ] },
    { id: 'tempo', title: 'Tempo',
      summary: 'Reloj interno y osciladores para mover cosas a compás.',
      items: [
        ['Reloj', 'Actívalo, elige BPM manual o por audio y pulsa Aplicar tempo.'],
        ['Tap tempo', 'Marca el pulso con toques sin salir de Directo.'],
        ['Osciladores', 'Hasta cuatro (lfo.1 a lfo.4): seno, triángulo, rampa o aleatorio, con su duración en negras. Sirven como fuente en Entradas y Disparadores.'],
        ['Pulsos', 'clock.beat suena en cada negra y clock.bar al inicio de cada compás.'],
      ] },
    { id: 'arrangement', title: 'Arrangement',
      summary: 'Una regla musical con secciones, escenas, clips, letras y efectos colocados en compases.',
      items: [
        ['Compás', 'Fija el compás del show. Las posiciones musicales se convierten a segundos con el BPM manual guardado.'],
        ['Seguir transporte MIDI', 'Con MIDI Clock, el cabezal del show sigue a tu secuenciador.'],
      ] },
    { id: 'clips', title: 'Clips',
      summary: 'Hasta 16 pads para lanzar vídeos MP4 importados.',
      items: [
        ['Destino', 'Deck A o una capa de vídeo.'],
        ['Bucle', 'Entrada y salida del bucle y duración en compases (0 = velocidad nativa). Con Tempo activo, sigue al reloj.'],
        ['Lanzamiento', 'Reiniciar el bucle o entrar en la fase del reloj.'],
        ['Beat Repeat', 'Mantiene una ventana de 1/16, 1/8 o 1/4 mientras lo sujetes.'],
        ['Lanzamiento en tiempo', 'Inmediato, o en la siguiente corchea, negra, blanca, compás o frase. La cola muestra el destino y permite cancelar.'],
      ] },
    { id: 'morph', title: 'XY Morph',
      summary: 'Un pad XY que mezcla hasta cuatro looks, uno por esquina.',
      items: [
        ['Esquinas', 'Captura una escena guardada o el programa actual en cada esquina.'],
        ['Pad', 'Arrastra o usa las flechas para mezclar tono, intensidad, velocidad, estelas y fuerza de máscara.'],
        ['Soltar', 'Soltar o Esc devuelve esos controles al show.'],
        ['Beat', 'Aplica la última posición en el siguiente pulso (necesita el reloj de Tempo).'],
      ] },
    { id: 'macros', title: 'Macros',
      summary: 'Un deslizador que mueve varios controles a la vez.',
      items: [
        ['Rangos', 'Fija el valor inicial y final de cada control; se admiten rangos invertidos.'],
        ['Enlazar entrada', 'Enlaza un fader MIDI, banda de audio, fase del reloj o LFO a una macro o a un parámetro de capa.'],
      ] },
    { id: 'triggers', title: 'Disparadores',
      summary: 'Reglas «cuando pase X, haz Y».',
      items: [
        ['Fuente (cuándo)', 'Cualquier fuente de Entradas (MIDI, audio, OSC, GPIO, reloj) con una condición, por ejemplo cuando sube de cierto nivel.'],
        ['Acción (qué hace)', 'Fijar un parámetro, cambiar de shader, mostrar u ocultar un deck, cambiar un objeto o una imagen, lanzar una escena o poner un texto.'],
        ['En el siguiente pulso', 'Retrasa la acción hasta el siguiente pulso del reloj.'],
      ] },
    { id: 'timeline', title: 'Timeline',
      summary: 'Pistas con claves lineales o escalonadas, y grabación de movimientos.',
      items: [
        ['Duración', 'Fija la duración del show aquí; las zonas y los marcadores usan este reloj.'],
        ['⏺ Grabar', 'Con el show en marcha, pulsa Grabar, mueve deslizadores o mandos MIDI y pulsa Parar: cada parámetro tocado se convierte en una pista.'],
        ['Cuantizar', 'El selector junto a Grabar ajusta los tiempos a una rejilla.'],
      ] },
    { id: 'lib', title: 'Biblioteca',
      summary: 'Shaders, demos, presets de audio, proyectos y exportación.',
      items: [
        ['Shaders', 'Solo los medidos en la Pi (25 fps o más a la resolución del proyector). Cada tarjeta muestra miniatura, autor y licencia. Stage la prepara, Take la saca.'],
        ['Demos y Start a show', 'Shows de ejemplo listos para lanzar y recetas de inicio.'],
        ['Presets de audio', 'Reacciones al sonido ya cableadas: Aurora, Pulse 3D, Oscilloscope, Warp Drive y más. Cargar uno reemplaza el show abierto.'],
        ['Proyectos', 'Guardar y cargar proyectos completos. Aquí se guarda el trabajo.'],
        ['Exportar / importar show', 'Un show portátil con sus medios, para llevarlo a otra máquina.'],
      ] },
    { id: 'devices', title: 'Dispositivos',
      summary: 'Activa y configura MIDI, audio, OSC y GPIO desde la web.',
      items: [
        ['Fuentes', 'Activa las que uses. Se listan los puertos MIDI y las tarjetas de audio detectados.'],
        ['Ensayo', 'Fuentes simuladas para probar sin hardware.'],
        ['Aplicar y reiniciar', 'Guarda la configuración y reinicia el hub de entradas.'],
        ['Registro', 'Salida del hub, útil si algo no llega.'],
      ] },
    { id: 'inputs', title: 'Entradas',
      summary: 'Todas las fuentes vivas con su valor, y los enlaces de cada una a un parámetro.',
      items: [
        ['Valores en vivo', 'Cada fuente (MIDI, audio, OSC, GPIO, reloj, LFO) muestra cómo se mueve.'],
        ['Enlazar', 'Elige un parámetro, pulsa Asignar (learn) y mueve el controlador. El rango bajo-alto se edita.'],
        ['Bandas de audio', 'audio.b1 a b8 son ocho bandas por octava; sirven como fuente de cualquier enlace.'],
      ] },
    { id: 'layers', title: 'Layers',
      summary: 'Compón hasta seis fuentes de abajo arriba, cada una con opacidad, mezcla y efectos.',
      items: [
        ['Capas', 'Cámara o clip, partículas, texto 3D, objeto 3D, rejilla o sprite animado.'],
        ['Máscara', 'Una capa puede enmascarar con otra por debajo (alfa o luminancia). Una capa a opacidad 0 aún puede dar máscara.'],
        ['Vista previa y programa', 'Stage la prepara; Aplicar a programa la saca. Quita todas las capas para volver a los decks A y B.'],
      ] },
  ];

  const KEYS = {
    id: 'keys', title: 'Atajos de teclado',
    summary: 'Solo funcionan si no estás escribiendo en un campo.',
    items: [
      ['B', 'Apagado general (blackout).'],
      ['Espacio', 'Play o pausa.'],
      ['Alt + 1 … 9', 'Abre el panel que ocupa esa posición en la lista.'],
      ['Ctrl + Z', 'Deshacer.'],
      ['Ctrl + Mayús + Z', 'Rehacer.'],
      ['? o F1', 'Abre y cierra esta ayuda.'],
      ['Esc', 'Cierra la ayuda. En XY Morph también suelta el pad.'],
    ],
  };

  const byId = new Map(TOPICS.map(topic => [topic.id, topic]));
  const matches = (topic, query) => !query || [topic.title, topic.summary, ...topic.items.flat()]
    .some(text => text.toLowerCase().includes(query));

  A.addCSS(`
#help-btn{min-width:var(--touch);font-weight:700}
#help{position:fixed;top:0;right:0;bottom:0;width:min(420px,100vw);z-index:60;display:flex;flex-direction:column;
  background:var(--panel);border-left:1px solid var(--line);box-shadow:-8px 0 24px rgba(0,0,0,.45)}
#help header{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid var(--line);background:var(--bg2)}
#help header h2{margin:0;font-size:15px;flex:1}
#help .help-search{margin:10px 12px 0;padding:8px 10px;min-height:var(--touch);border-radius:var(--r-sm);
  border:1px solid var(--line);background:var(--bg);color:var(--text);font:inherit}
#help .help-body{flex:1;overflow-y:auto;padding:10px 12px 24px}
#help .help-here{margin:0 0 6px;color:var(--amber);font-size:11px;letter-spacing:1.2px;text-transform:uppercase}
#help details{border:1px solid var(--line-soft);border-radius:var(--r-sm);margin:0 0 8px;background:var(--panel2)}
#help summary{cursor:pointer;padding:9px 10px;font-weight:600;min-height:var(--touch);box-sizing:border-box}
#help details[open]{border-color:var(--line)}
#help .help-in{padding:0 10px 10px}
#help .help-sum{margin:0 0 8px;color:var(--dim);font-size:13px;line-height:1.45}
#help dl{margin:0}
#help dt{margin:8px 0 2px;font-size:13px;font-weight:600;color:var(--accent)}
#help dd{margin:0;font-size:13px;line-height:1.45}
#help .help-none{color:var(--dim);font-size:13px}
#help .help-here-box{border-color:var(--amber)}
@media(max-width:430px){#help{width:100vw;border-left:none}}
`);

  const button = E('button', { id: 'help-btn', class: 'btn', type: 'button', title: 'Ayuda (? o F1)',
    'aria-label': 'Ayuda', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', onclick: () => toggle() }, '?');
  const search = E('input', { class: 'help-search', type: 'search', placeholder: 'Buscar en la ayuda…',
    'aria-label': 'Buscar en la ayuda', oninput: () => fill() });
  const body = E('div', { class: 'help-body' });
  const heading = E('h2', { id: 'help-title' }, 'Ayuda');
  const closer = E('button', { class: 'btn sm', type: 'button', 'aria-label': 'Cerrar ayuda', onclick: () => close() }, '✕');
  const drawer = E('aside', { id: 'help', role: 'dialog', 'aria-labelledby': 'help-title', hidden: true },
    E('header', {}, heading, closer), search, body);

  const card = (topic, open, here) => E('details', { class: here ? 'help-here-box' : '', open },
    E('summary', {}, topic.title),
    E('div', { class: 'help-in' }, E('p', { class: 'help-sum' }, topic.summary),
      E('dl', {}, topic.items.map(([label, text]) => [E('dt', {}, label), E('dd', {}, text)]))));

  function fill() {
    const query = search.value.trim().toLowerCase();
    const current = byId.get(A.current);
    const live = A.live && A.live.active;
    const ordered = [GENERAL, ...TOPICS, KEYS];
    const kids = [];
    if (current && !query) {
      kids.push(E('p', { class: 'help-here' }, 'Este panel'), card(current, true, true),
        E('p', { class: 'help-here' }, 'Todo lo demás'));
    }
    for (const topic of ordered) {
      if (!query && topic === current) continue;
      if (matches(topic, query)) kids.push(card(topic, Boolean(query) || topic === (current ? null : GENERAL), false));
    }
    if (query && kids.length === 0) kids.push(E('p', { class: 'help-none' }, 'Nada coincide con «' + search.value + '».'));
    if (live && !query) kids.unshift(E('p', { class: 'help-sum' }, 'Estás en Directo: algunos paneles están bloqueados, pero su ayuda sigue aquí.'));
    body.replaceChildren(...kids);
    body.scrollTop = 0;
  }

  function open() {
    fill();
    drawer.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    search.focus();
  }
  function close() {
    if (drawer.hidden) return;
    drawer.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    button.focus();
  }
  function toggle() { drawer.hidden ? open() : close(); }

  // The drawer follows the panel in view.
  const select = A.select;
  A.select = id => { select(id); if (!drawer.hidden && !search.value.trim()) fill(); };

  document.addEventListener('keydown', event => {
    const typing = event.target.closest && event.target.closest('input, textarea, select, [contenteditable="true"]');
    if (event.key === 'Escape' && !drawer.hidden) {
      close();
      event.preventDefault();
      event.stopPropagation();
    } else if (!typing && !event.ctrlKey && !event.metaKey && !event.altKey && (event.key === '?' || event.key === 'F1')) {
      toggle();
      event.preventDefault();
    }
  }, true);

  const direct = document.getElementById('direct');
  direct.parentNode.insertBefore(button, direct);
  document.getElementById('app').append(drawer);
})();
