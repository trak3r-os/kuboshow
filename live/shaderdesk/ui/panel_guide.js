/* panel_guide.js — first panel: how a project is built, step by step, plus a glossary. Text in Spanish like the UI. */
(() => {
  const E = App.el;

  const STEPS = [
    { title: 'Empieza un show', panels: ['lib'],
      text: 'En Biblioteca, carga una plantilla de «Start a show» o una demo, o sigue con el show que ya está en pantalla. Cargar sustituye el show actual, así que guarda antes lo que quieras conservar (paso 7).' },
    { title: 'Elige el look', panels: ['mesa', 'lib'],
      text: 'En Mesa eliges el shader del deck A (y del B si quieres mezclar dos) y lo ajustas: tono, velocidad, nivel y los mandos 1 a 4. Mix pasa de A a B. Busca más shaders en Biblioteca → Shaders. Doble clic en un control vuelve a su valor por defecto.' },
    { title: 'Guarda escenas', panels: ['scenes'],
      text: 'Cuando un look te guste, pulsa «Guardar escena» en Escenas: guarda shader, decks y controles, con un fundido de entrada. Añade cues para ordenar el show; Anterior y Siguiente los recorren durante el directo.' },
    { title: 'Ajusta la proyección', panels: ['proj'],
      text: 'En Proyección eliges la salida y encajas la imagen en la pared con las esquinas, el keystone y la rejilla. En Zones dibujas contornos sobre superficies (puertas, ventanas, cubos) y les das contenido: color, degradado, pulso, contorno animado, una región de la escena, un shader propio o una máscara que deja ese hueco a oscuras.' },
    { title: 'Anímalo en el tiempo', panels: ['timeline', 'proj'],
      text: 'En Timeline fijas la duración del show y pones fotogramas clave a los controles. En Proyección → Zones → Zone timelines programas actos por zona (shader, imagen, clip o contorno). Play arranca el reloj del show: los fotogramas clave, los actos y los contornos animados lo siguen.' },
    { title: 'Conecta mandos y audio', panels: ['devices', 'inputs'],
      text: 'En Dispositivos activas MIDI, audio u OSC. Para enlazar un mando, pulsa «Asignar» junto a un control de Mesa y mueve el mando. En Entradas ves todas las fuentes en vivo y ajustas el rango de cada enlace. Los shaders también leen las bandas de audio sin enlazar nada.' },
    { title: 'Guarda el proyecto', panels: ['lib'],
      text: 'En Biblioteca → Proyectos escribe un nombre y pulsa Guardar. Para volver a él, púlsalo en la lista. Lo que no guardes se pierde al reiniciar la Pi.' },
    { title: 'Actúa', panels: ['scenes', 'mesa'],
      text: 'Durante el evento pulsa «Directo»: bloquea la edición y deja solo lo necesario para operar. «● EN VIVO» apaga la salida al momento (blackout) y otra pulsación la recupera. El botón «?» explica el panel en el que estás.' },
  ];

  const TERMS = [
    ['Proyecto', 'El show completo guardado con nombre: escenas, cues, enlaces, línea de tiempo, salidas y zonas.'],
    ['Show y reloj', 'El show tiene una duración y un reloj (playhead) que avanza con Play. Lo que está animado en el tiempo lo sigue.'],
    ['Shader', 'Un programa que dibuja la imagen en la GPU. Hay cientos en Biblioteca, con su coste (bajo, medio, alto).'],
    ['Deck A y B', 'Dos fuentes de imagen (shader, imagen, objeto 3D, texto, vídeo…). Mix las mezcla.'],
    ['Control', 'Un valor que se puede mover: tono, velocidad, nivel, mando 1 a 4… Los que van de 0 a 1 se muestran de 0 a 100.'],
    ['Escena', 'Una foto del look: shader, decks y controles, con su fundido.'],
    ['Cue', 'Un paso de la lista del show que lanza una escena. Se recorren con Anterior y Siguiente.'],
    ['Stage y Take', 'Stage prepara una escena en la vista previa sin tocar la salida; Take la manda a la salida.'],
    ['Salida', 'Un proyector físico, con su región del canvas, geometría, color y mezcla de bordes.'],
    ['Zona', 'Un contorno de 3 a 16 puntos dibujado sobre una superficie real, con su propio contenido.'],
    ['Contorno (outline)', 'Zona que solo dibuja su borde, animado: chase, draw, contour loop, dashes…'],
    ['Máscara', 'Zona que deja oscuro un hueco y tapa lo que haya debajo.'],
    ['Acto', 'Un tramo de tiempo en la línea de una zona, con su contenido y movimiento.'],
    ['Fotograma clave', 'Un valor fijado en un instante del show; entre dos claves el valor se interpola.'],
    ['Fuente', 'Una señal en vivo: un mando MIDI, una banda de audio, un mensaje OSC, un LFO…'],
    ['Enlace (binding)', 'Une una fuente a un control con un rango: al mover el mando se mueve el control.'],
    ['Blackout', 'Salida en negro sin parar nada. Botón «● EN VIVO» o tecla B.'],
    ['Directo', 'Modo que bloquea la edición en esta pestaña para no romper nada durante el evento.'],
  ];

  App.addCSS(`
.p-guide{max-width:880px}
.p-guide h1{font-size:20px;margin:0 0 6px}
.p-guide .gd-lead{color:var(--dim);line-height:1.5;margin:0 0 18px}
.p-guide ol{list-style:none;padding:0;margin:0 0 24px;counter-reset:step}
.p-guide li{counter-increment:step;display:grid;grid-template-columns:36px minmax(0,1fr);gap:4px 12px;
  padding:12px;margin:0 0 10px;border:1px solid var(--line-soft);border-radius:var(--r-sm);background:var(--panel2)}
.p-guide li::before{content:counter(step);grid-row:span 3;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;
  background:var(--accent);color:var(--bg);font-weight:700}
.p-guide li h2{margin:4px 0 0;font-size:15px}
.p-guide li p{margin:0;line-height:1.5}
.p-guide .gd-go{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.p-guide .gd-tips{border-left:3px solid var(--amber);padding:8px 12px;margin:0 0 24px;background:var(--panel2);line-height:1.5}
.p-guide dl{display:grid;grid-template-columns:minmax(120px,190px) minmax(0,1fr);gap:8px 16px;margin:0}
.p-guide dt{font-weight:600;color:var(--accent)}
.p-guide dd{margin:0;line-height:1.45}
@media(max-width:560px){.p-guide dl{grid-template-columns:1fr}.p-guide dd{margin-bottom:6px}}
`);

  const go = id => {
    const panel = App.panels.find(p => p.id === id);
    return panel && E('button', { class: 'btn sm', type: 'button', onclick: () => App.select(id) }, 'Ir a ' + panel.title);
  };

  App.panel({
    id: 'guide', title: 'Guía', order: 1,
    init(root) {
      root.append(
        E('h1', {}, 'Cómo se crea un proyecto'),
        E('p', { class: 'gd-lead' }, 'Un proyecto es tu show guardado con nombre. Se monta en este orden; cada paso tiene un botón que te lleva al panel. La barra lateral muestra solo los paneles básicos: «Ver todo», al final de la barra, enseña los paneles avanzados (Launchpad, macros, disparadores, capas…) y otros controles para operar: en Mesa, la barra Live/Staged, la grabación, la exportación de vídeo, el tap tempo y los cues de zona; en Escenas y Biblioteca, los botones Stage/Take; en Entradas, el simulador de fuentes.'),
        E('ol', {}, STEPS.map(step => E('li', {},
          E('h2', {}, step.title), E('p', {}, step.text), E('div', { class: 'gd-go', 'data-panels': step.panels.join(' ') })))),
        E('div', { class: 'gd-tips' },
          E('strong', {}, 'Para mover valores: '),
          'los valores de 0 a 1 se muestran de 0 a 100. Con el ratón encima de un campo o deslizador, la rueda lo mueve un paso y Mayús + rueda, un paso fino. Ctrl+Z deshace.'),
        E('h1', {}, 'Glosario'),
        E('dl', {}, TERMS.map(([term, text]) => [E('dt', {}, term), E('dd', {}, text)])));
    },
    render() {
      // Panels register in any order, so the "go to" buttons are filled once all of them exist.
      for (const box of this.root.querySelectorAll('.gd-go:empty')) box.append(...box.dataset.panels.split(' ').map(go).filter(Boolean));
    },
  });
})();
