<div align="center">

<h1 align="center">
  <img src="docs/img/kuboshow-logo.svg" alt="KuboShow Live" width="680">
</h1>

**Mesa VJ y proyección en directo sobre una Raspberry Pi 4 de 1 GB**
<br>
<sub>Live VJ desk and multi-projector video mapping for the Raspberry Pi 4 · shaders GLSL, MIDI, audio, OSC y GPIO</sub>

<br>

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Raspberry Pi 4](https://img.shields.io/badge/Raspberry%20Pi-4%20·%201%20GB-C51A4A?logo=raspberrypi&logoColor=white)
![OpenGL ES](https://img.shields.io/badge/OpenGL%20ES-3.0-5586A4?logo=opengl&logoColor=white)
![Salida](https://img.shields.io/badge/salida-DRM%2FKMS%20%C2%B7%20HDMI-2ee6c5)
![Entradas](https://img.shields.io/badge/entradas-MIDI%20%C2%B7%20audio%20%C2%B7%20OSC%20%C2%B7%20GPIO-ff3d9a)
![Multiproyector](https://img.shields.io/badge/multiproyector-recorte%20%C2%B7%20solape%20%C2%B7%20homograf%C3%ADa%20%C2%B7%20malla-8a5cf6)
![systemd](https://img.shields.io/badge/arranque-systemd-30D475?logo=linux&logoColor=white)
![Shaders](https://img.shields.io/badge/shaders-CC%20BY--NC--SA%203.0-EF9421?logo=creativecommons&logoColor=white)
![Estado](https://img.shields.io/badge/estado-en%20desarrollo-yellow)
![Idioma](https://img.shields.io/badge/idioma-espa%C3%B1ol-red)

<br>

<img src="docs/img/mesa.png" alt="Mesa de KuboShow Live: parámetros, transporte y blackout" width="880">

</div>

---

## Qué es

KuboShow Live es una mesa de VJ controlada desde el móvil. La **Mesa unificada** mezcla shaders GLSL, objetos 3D, texto 3D, clips MP4 y escenas en la misma salida OpenGL ES. Importa escaletas existentes desde la Biblioteca y organiza sus escenas en cues. La escaleta clásica sigue disponible en el selector para la captura HDMI y las instalaciones que usan mpv.

El acceso de operador en la LAN protege la edición y el control de la proyección.

La guía completa de uso e instalación está en el [manual](docs/MANUAL.md).

## Capturas

> Todas las capturas son reales: la salida se renderizó con Mesa EGL mediante `--mesa` y los paneles se fotografiaron con Chromium. Las de Entradas y Dispositivos usan fuentes simuladas.

<table>
  <tr>
    <td width="50%"><img src="docs/img/proyeccion.png" alt="Panel Proyección: lienzo virtual con una región por proyector"><br><b>Proyección.</b> Lienzo virtual con una región por proyector, recorte, solape, gamma, esquinas arrastrables, keystone y malla de deformación.</td>
    <td width="50%"><img src="docs/img/entradas.png" alt="Panel Entradas: fuentes en vivo y aprendizaje"><br><b>Entradas.</b> Cada fuente aparece con su valor en vivo. Elige un parámetro, pulsa <i>Aprender</i> y mueve un mando.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/dispositivos.png" alt="Panel Dispositivos: MIDI, audio, OSC y GPIO"><br><b>Dispositivos.</b> MIDI, audio, OSC y GPIO se activan y configuran desde la web, sin tocar la terminal.</td>
    <td width="50%"><img src="docs/img/biblioteca.png" alt="Panel Biblioteca: shaders y demos"><br><b>Biblioteca.</b> Dieciocho shaders con miniatura real y licencia visible. Ocho demos listas para lanzar.</td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%"><img src="docs/img/escenas.png" alt="Panel Escenas: pads de escena y lista de cues"><br><b>Escenas y cues.</b> Guarda la configuración visible como escena, con fundido, y encadénalas en una lista de cues que también se lanza por MIDI o por audio.</td>
    <td width="50%"><img src="docs/img/directo.png" alt="Modo Directo: paneles de edición bloqueados"><br><b>Modo Directo.</b> Bloquea la edición durante el evento y deja a mano decks, mezcla, color, transporte, <i>Tap tempo</i> y cues.</td>
  </tr>
</table>

<p align="center">
  <img src="docs/img/mesa-movil.png" alt="La mesa en un móvil" width="300"><br>
  <sub>La misma mesa en el móvil, que es el mando habitual durante el evento.</sub>
</p>

### Lo que sale por el proyector

Ocho demos originales, renderizadas tal cual por el Shader Desk (640 × 360, Mesa EGL):

<p align="center">
  <img src="docs/img/demos.png" alt="Ocho demos: Apertura, Audio reactivo, Cénit nocturno, Dos proyectores, Espectro de apertura, Marea y cristal, MIDI en directo y Trama de cobre" width="920">
</p>

Los siete efectos de posproceso sobre una misma escena congelada (el de *Estela* solo se aprecia con movimiento). Cada uno compila su variante GLSL bajo demanda y, a cero, se usa la pasada de salida original:

<p align="center">
  <img src="docs/img/efectos.png" alt="Sin efecto, resplandor, aberración cromática, caleidoscopio, pixelado, estela, viñeta y grano sobre la misma escena" width="920">
</p>

## Características

- **Shaders de Shadertoy** en formato `mainImage`, compilados para OpenGL ES 3.0 y elegibles desde la Biblioteca. Con directivas `//!` un shader declara pasadas con buffers (incluida la realimentación) y canales `iChannel0..3` de textura, vídeo o buffer.
- **Decks A y B** con mezcla (`mix`) y modo de mezclado (normal, add, screen, multiply). Cada deck es una fuente: shader (`neon`), imagen (`texture`), objeto 3D (`object`) o texto 3D (`text`).
- **Capa de objetos 3D.** 46 modelos OBJ (toro, nudos, supershape, terreno, sólidos platónicos, ADN, cinta de Möbius, torre reticular, de dominio público la vaca Spot, Bob, Blub, el oloide, una ciudad abstracta… y 18 escaneos CC0 de Poly Haven: bustos, estatuas, jarrones, un candelabro, un microscopio…) con 16 materiales: texturas fotográficas CC0, cromo, holograma, obsidiana, **alambre** (aristas con líneas ocultas) y **rayos X** (estructura completa). Giro automático, pulso y luz.
- **Texto 3D extruido** a partir del título (hasta 24 caracteres) con profundidad regulable, que se autoajusta a la pantalla. Doce tipografías, entre ellas varias de estilo demoscene y arcade (OFL).
- **Disparadores por evento.** Reglas que, ante una condición sobre cualquier fuente (flanco, umbral o cada N pulsos), cambian un parámetro, el shader, la imagen, el objeto o el texto.
- **Enlaces y aprendizaje.** Cualquier fuente se enlaza a cualquier parámetro numérico, con rango bajo-alto editable.
- **Timeline.** Pistas con claves lineales o de escalón; grabación de movimientos de mandos a pistas con cuantización opcional al BPM.
- **Escenas y cues.** Guarda la configuración visible como escena, con fundido, y organiza una lista de cues que se lanza con pads, botones, MIDI o audio. Las demos arrancan con el primer cue.
- **Modo Directo.** Bloquea los paneles de edición durante el evento. El apagado general, el transporte y los controles de decks siguen a mano, con atajos de teclado y 30 pasos de deshacer y rehacer.
- **Reloj musical.** BPM manual, por audio o con *Tap tempo*; pulsos `clock.beat` y `clock.bar`, cuatro osciladores (`lfo.1` a `lfo.4`) y acciones cuantizadas «al siguiente pulso».
- **Posproceso.** Siete efectos (resplandor, aberración cromática, caleidoscopio, pixelado, estela, viñeta y grano) enlazables a cualquier fuente. Cada variante GLSL se compila bajo demanda con una caché LRU para cuidar la memoria de la Pi.
- **Rendimiento adaptativo.** La Mesa mide los fps y, en modo automático, baja o sube la resolución interna y el MSAA con histéresis para mantener los 25 fps. Incluye un benchmark sin servidor (`--bench`).
- **Clips MP4 y escaletas.** Sube un clip, mézclalo con un shader o importa una escaleta del perfil de vídeo sin perder su orden ni sus ajustes.
- **Acceso de operador en la LAN.** Token, sesión de operador de 12 horas y registro de accesos. Los invitados solo consultan el estado.
- **Multiproyector.** Hasta cuatro salidas con región, recorte, rampa de solape, gamma y brillo. La geometría de cada salida usa una **homografía exacta de cuatro esquinas**, un **keystone** global y una **malla de deformación** de 3×3 a 9×9 puntos (spline Catmull-Rom) para superficies curvas. Se edita arrastrando o con las flechas del teclado (1 px, Mayús = 10 px) y se puede copiar a otras salidas. El solape de dos proyectores suma la unidad con una región uniforme.
- **Ajustes de salida en directo.** Enlaza región, recorte, solape, esquinas, gamma o brillo de una salida a un fader MIDI, una fuente OSC o un LFO. Los márgenes globales y el intervalo horizontal de recorte actúan sobre la ventana de cada proyector. El panel Proyección guía el ajuste de nivel de negro y gamma RGB con cartas de negro, grises y color.
- **Dispositivos desde la web.** MIDI, audio ALSA, OSC por UDP y pulsadores GPIO, con un modo *Ensayo* para probar sin hardware.
- **Selector de perfil** en el puerto 8079 para cambiar entre escaleta de vídeo y Shader Desk sin terminal.
- **Arranque automático** con un servicio systemd.
- **Presupuesto pensado para la Pi:** 640 × 360 a 25 fps como objetivo.

## Arquitectura

<p align="center">
  <img src="docs/img/arquitectura.svg" alt="Arquitectura: operador, selector, perfiles, hub de dispositivos y salida" width="880">
</p>

El selector (`rig.py`) lanza uno de los dos perfiles. El Shader Desk (`desk.py`) aloja el hub de dispositivos y recibe de él las fuentes normalizadas por HTTP. La salida va por DRM/KMS directamente a HDMI, sin escritorio.

## Estructura del repositorio

```
live/
├── rig.py              selector de perfil (:8079)
├── server.py           perfil Vídeo: escaleta, MP4, captura HDMI (:8080)
├── stage.py, visuals.py, inputs/, web/   escenas y mesa web del perfil Vídeo
├── shaderdesk/         perfil Shader Desk (:8090)
│   ├── desk.py         servidor de la mesa y API
│   ├── renderer.py, output_gl.py, post_gl.py   renderizador OpenGL ES (shaderbang + PyOpenGL), pasada de salida y posproceso
│   ├── decks_gl.py, scene_gl.py, effects.py, quality.py   decks y escena en GPU, efectos y calidad adaptativa
│   ├── proyeccion.py   homografía de cuatro esquinas, keystone y malla de deformación
│   ├── model.py, show.py   parámetros, enlaces, timeline y proyectores
│   ├── decks.py, decks_texture.py, decks_object.py, decks_text.py   decks A/B, imagen y vídeo, objetos y texto 3D
│   ├── texto3d.py, make_font.py   triangulación y fuente del texto 3D
│   ├── catalog.py, triggers.py    catálogo de activos y directivas //!, disparadores
│   ├── hub.py, hubctl.py   MIDI, audio, OSC y GPIO (y su retorno MIDI/OSC), y su gestión desde la web
│   ├── feedback.py         codificación MIDI/OSC y detección de cambios del retorno del hub
│   ├── recorder.py         grabación de mandos: simplificación, cuantización y fusión en pistas
│   ├── ui/             paneles de la interfaz
│   ├── shaders/        226 shaders (nueve de Shadertoy citados, 190 importados con licencia CC BY-NC-SA y 27 propios)
│   ├── demos/, assets/ demos, texturas, vídeo, objetos OBJ y fuente del texto 3D
│   └── tools/          glcheck, glrender, gldecks, globject, glchannels, gltext y glproyeccion (comprobación en Mesa)
└── deploy/             instalador y plantilla del servicio systemd
```

## Inicio rápido

### Ensayo en un PC, sin GPU ni hardware

```bash
cd live
python3 shaderdesk/desk.py --headless --port 8090 --simulate
# abre http://127.0.0.1:8090
```

El modo `--headless` levanta la mesa y su API sin renderizar. Con `--simulate` aparecen fuentes de MIDI y audio simuladas para probar los enlaces.

### Instalación en la Raspberry Pi

Copia la carpeta `live/` a la Pi (Raspberry Pi OS Lite con KMS habilitado, Python 3.11 o superior) y, desde dentro de `live/`:

```bash
sudo apt install git gcc pkg-config python3-dev python3-venv libdrm-dev libgbm-dev libegl-dev libgles-dev libevdev2 mpv alsa-utils
python3 -m venv "$HOME/kuboshow-shader"
"$HOME/kuboshow-shader/bin/pip" install PyOpenGL Pillow 'git+https://github.com/astefanutti/shaderbang.git@22db88a5e54a3a7788ff56f26504a234de35d18d'

bash deploy/install.sh --venv "$HOME/kuboshow-shader"   # perfil inicial shader; --start video para la escaleta
journalctl -u kuboshow -f                               # registros
```

`mpv` es para la escaleta de vídeo y `alsa-utils` para MIDI (`aseqdump`) y audio (`arecord`). El instalador crea y habilita `kuboshow.service`, añade el usuario a los grupos `video`, `render`, `audio`, `input` y `gpio` y deja el selector en `http://IP-DE-LA-PI:8079`. Si añade grupos, reinicia la Pi una vez. Desde ahí, perfil, dispositivos y escaletas se gestionan en la web.

## Fuentes que se pueden enlazar

| Fuente | Qué es |
|---|---|
| `midi.cc.CANAL.N` | Mando o fader MIDI (control change) |
| `midi.note.CANAL.N` | Nota o pad MIDI |
| `midi.pitch.CANAL` | Rueda de pitch |
| `audio.rms`, `audio.level` | Nivel de la señal |
| `audio.bass`, `audio.mid`, `audio.high` | Energía por bandas |
| `audio.beat`, `audio.bpm` | Pulso y tempo detectados |
| `osc.<ruta>` | Mensajes OSC por UDP |
| `gpio.N` | Pulsador en el pin BCM N |

## Shaders y licencias

El repositorio incluye nueve shaders de Shadertoy, cada uno con su autoría en la cabecera: Danguafer (*creation by silexars*), xoihazard, Shane (dos), iq, kithy, Flyguy, fb39ca4 y BigWIngs. Shadertoy los publica con licencia **CC BY-NC-SA 3.0**, así que **su uso es no comercial** y las obras derivadas deben conservar la licencia.

Además se importaron **190 shaders** más, procedentes del dataset público `seanmemery/shader_dataset` (Hugging Face; Shadertoy). Son de autoría original de la comunidad de Shadertoy y se publican por defecto con **CC BY-NC-SA 3.0**: el repositorio los incluye **solo para investigación privada y uso no comercial**, y cada cabecera `.glsl` conserva origen y licencia. Se eligieron los que compilan y cuestan menos de 8 ms por fotograma a 640×360 en una Raspberry Pi 4 (V3D), y todos exponen cuatro mandos (`mando1..4`) enlazables a LFO, MIDI, audio, GPIO u OSC. Si se quiere redistribuir el proyecto, hay que retirar `live/shaderdesk/shaders/` de ese lote o pedir permiso a cada autor.

Hay veinte shaders propios con licencia MIT. `eco_cromatico` usa buffers con realimentación y `refraccion_circuitos` muestra texturas como canal. Los siete fondos originales nuevos se usan en cuatro demos con tempo y cues.

El renderizador se apoya en [shaderbang](https://github.com/astefanutti/shaderbang), con licencia MIT. El texto 3D ofrece doce tipografías; cada una conserva su texto de licencia (DejaVu, SIL OFL…) en `live/shaderdesk/assets/fonts/`. Diecinueve modelos 3D los genera el proyecto (`make_models.py`, MIT) nueve proceden del repositorio de Keenan Crane y dieciocho de Poly Haven, decimados a unos 5000 triángulos (todos CC0; créditos en `live/shaderdesk/assets/models/CREDITOS.txt`). Los diez emblemas de neón de `assets/` (timón, ancla, faro, rosa de los vientos, proyector, sol retro…) los genera el proyecto con `live/shaderdesk/make_emblemas.py` (MIT) y sirven como imágenes de deck o canal de shader. Las texturas de material proceden de [Poly Haven](https://polyhaven.com) (CC0); su atribución está en `live/shaderdesk/assets/TEXTURAS-CC0.txt`.

Para el código propio de KuboShow Live todavía no hay una licencia declarada.

### Geometría de proyección

![Geometría de proyección: sin corrección, cuatro esquinas, keystone, malla, pared a 30° y pared a 30° con cilindro](docs/img/proyeccion-geometria.png)

Misma rejilla de prueba renderizada con Mesa en seis configuraciones. La fila inferior corrige una pared a 30° y una pared a 30° con una columna cilíndrica; el error máximo medido contra la rejilla ideal es de unos 2 px de contenido a 640 × 360 (`tools/glproyeccion.py`).

![Panel Proyección con la malla de deformación activa](docs/img/proyeccion-malla.png)

## Estado y hoja de ruta

Proyecto en desarrollo. Lo que está comprobado y lo que no:

**Comprobado en desarrollo (PC con Mesa):** 400 pruebas unitarias sin GPU, la batería `tools/test_gpu.sh` (compilación, recorte, solape, decks, canales, objeto, texto, escenas, posproceso, calidad, clips y proyección), la mesa completa en Chromium (todos los paneles y la vista móvil), la compilación de los dieciocho shaders, el render de recorte, solape, homografía de cuatro esquinas, keystone y malla de deformación (pruebas de píxeles contra una pared a 30° y un cilindro), de los decks A/B, de las texturas y buffers como canal, del objeto 3D y del texto 3D sobre OpenGL ES 3.2, y el arranque del selector con el hub simulado.

**Pendiente o limitado:**

- Medido en una Pi 4 (EGL sin pantalla, sin DRM/KMS ni monitor): 15 de los 18 shaders superan 60 fps a 640×360; `truchet_trip` da ≈ 20 fps, `menger_sponge_tunnel` ≈ 26 y `stripey_torus_interior` ≈ 35. El modo automático baja a 544×306 con MSAA 2 y mantiene ≈ 24,9 fps en `truchet_trip`, con retroceso exponencial para no oscilar. En 30 min con cambios de shader y de deck: ≈ 24,9 fps, memoria disponible estable (≈ 650 MB) y RSS del servidor ≈ 125 MB sin crecer. A 1280×720 solo los shaders ligeros mantienen 25 fps (`truchet_trip` ≈ 6 fps y ≈ 14 fps en el perfil más bajo del modo automático); los siete efectos a la vez bajan a ≈ 18 fps. Sigue sin probarse sobre DRM/KMS.
- MIDI (`aseqdump`, `amidi`) y audio (`arecord`) no se han probado con hardware real; la retroalimentación MIDI (`hub.py --midi-out`) se ha probado solo con salidas simuladas y la OSC (`--osc-out`) por UDP en local.
- El instalador systemd no se ha ejecutado y el acceso a DRM/KMS desde un servicio sin sesión gráfica está sin comprobar.
- Decks, texturas, buffers, objetos 3D y texto 3D se han probado en Mesa en un PC (imagen y pruebas de píxeles), pero no se ha medido su coste en la Pi 4: varias pasadas, el MSAA o un texto largo pueden bajar de 25 fps. La entrada de vídeo en vivo (HDMI o V4L2) como canal solo está documentada, no implementada.
- Los paneles de decks, objeto, disparadores y canales solo se han revisado con capturas de Chromium: no se ha probado su uso interactivo completo.
- La malla de deformación y la homografía se han comprobado en Mesa (píxeles y pruebas unitarias) y en Chromium (arrastre, teclado, copia entre salidas). En la Pi 4 (EGL sin pantalla, 640×360) la malla se hornea en una LUT de 64×36 y cuesta ≈ +0,5–0,9 ms sobre el shader de salida (neon con malla 9×9: 8,2 ms frente a los 18,0 ms de la inversa por punto fijo; `truchet_trip`: 50,5 frente a 60,7 ms); hornear la LUT al mover la malla cuesta ≈ 1,1 ms. Con desplazamientos de nodo de hasta ≈ 0,10 el error de la LUT es menor de 0,5 px. Sin malla se usa la variante ligera, idéntica en coste a la anterior.
- La compensación de nivel de negro y las rampas RGB se han comprobado con píxeles en Mesa. Queda medir la continuidad óptica con dos proyectores y el rendimiento en la Pi 4.
- La sincronía entre varias Pi está escrita pero sin conectar a la mesa.
- No hay autenticación: quien alcance el puerto de la mesa puede controlarla. Úsala en una red de evento aislada.

## Créditos

- KuboShow, el vídeo-mapping original que da nombre al proyecto.
- [shaderbang](https://github.com/astefanutti/shaderbang) (MIT), base del renderizador.
- Los autores de los shaders de [Shadertoy](https://www.shadertoy.com/) citados arriba.

---

<div align="center">
<sub>Hecho para proyectar en directo con poco hardware.</sub>
</div>
