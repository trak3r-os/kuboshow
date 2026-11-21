# KuboShow Live: manual

Manual de uso y de instalación. La presentación del proyecto está en el [README](../README.md). Los comandos se ejecutan desde la carpeta `live/`.

Mesa web para preparar un evento y lanzar vídeo o escenas generadas en una Raspberry Pi 4 de 1 GB. El proyector se conecta por HDMI a la Pi. El operador puede cerrar el navegador o cambiar de móvil mientras continúa la reproducción.

## Arranque en la Raspberry Pi

Copia la carpeta `live/` a la Pi. Arranca Raspberry Pi OS Lite con KMS habilitado y el proyector encendido. Desde una sesión local en la consola de la Pi, con acceso al dispositivo DRM, ejecuta lo siguiente dentro de `live/`.

```bash
sudo apt install --no-install-recommends python3 mpv
python3 server.py --mode drm --host 0.0.0.0 --data "$HOME/kuboshow-data"
```

Abre `http://IP-DE-LA-PI:8080` en el portátil o móvil del operador. Puedes consultar la dirección con `hostname -I` en la Pi. La mesa da control de la sesión a los equipos de esa red, así que utiliza la LAN de producción. El destino por defecto es **una salida a 1280 × 720**. Para elegir el proyector, consulta los nombres que muestra `mpv --drm-connector=help` y añade, por ejemplo, `--connector HDMI-A-1` al comando de arranque.

## Primera pasada

1. Abre **Demo**, selecciona la cuadrícula y pulsa **GO**. Comprueba el centro, los bordes y los colores en el proyector.
2. Ajusta el encuadre del proyecto. Guarda los cambios y vuelve a pulsar **GO** para aplicarlos.
3. Lanza el túnel o las olas. Cada escena tiene tono y velocidad propios.
4. Para usar material del evento, sube un MP4, añade un cue de tipo vídeo, elige el archivo y guarda el proyecto. Como punto de partida para el ensayo, usa H.264 de 8 bits en 4:2:0 a 720p y 25 fps.
5. **Anterior** y **Siguiente** recorren en bucle la escaleta que estaba guardada al pulsar **GO**. Puedes preparar otra escaleta durante el pase. **Blackout** oscurece la imagen y silencia el sonido, incluso si cambias de cue. Desactívalo para recuperar el cue actual. **Detener** deja la salida en negro.

Los proyectos se guardan en JSON y los MP4 en la subcarpeta `media/` del directorio elegido con `--data`. Para trasladar un evento, copia ese directorio completo con el servidor detenido.

## Del proyecto original a la Pi

| Referencia revisada | Decisión para esta versión |
| --- | --- |
| `ShowDriverData`, `ClipData` y `Timeline` | Una lista ordenada de hasta 64 cues por proyecto. El operador decide cuándo avanzar y la edición se mantiene separada de la escaleta en emisión. |
| `MediaManagerData` y `entradas libav` | Biblioteca local de MP4. Un único proceso mpv reproduce el clip activo en bucle y gestiona su sonido. |
| `PatternData`, `IWarpingEditor` y `ScreenOMData` | Carta de ajuste y encuadre por proyecto para una salida física. El original también incluía deformación NURBS, mezcla de bordes y gestión de pantallas. Shader Desk los sustituye por una homografía exacta de cuatro esquinas, un keystone global y una malla de deformación Catmull-Rom (no NURBS); ver *Geometría de proyección* más abajo. |
| Referencia de arquitectura de otro proyecto del autor | Control desde otro equipo y salida nativa independiente. El viaje por un túnel y el paisaje de olas se calculan en tiempo real mediante shaders. |

Los archivos citados en la tabla pertenecen al KuboShow original y no están en este repositorio. El formato de esta versión es propio. La importación de proyectos antiguos, las pistas simultáneas, el genlock y la sincronización de varios proyectores quedan fuera de esta edición.

## Presupuesto y ensayo

La mesa sirve HTML, CSS y JavaScript locales. La Pi ejecuta Python y mpv. Las escenas parten de un lienzo de 640 × 360 a 25 fps y la GPU escala la imagen hasta la salida. Los MP4 se escriben en bloques de 64 KiB con un máximo de 512 MiB por archivo. El tiempo de ejecución es independiente de los modelos de lenguaje.

Para probar con pantalla en un escritorio Linux con mpv instalado, ejecuta desde `live/` lo siguiente.

```bash
python3 server.py --mode window --data /tmp/kuboshow-ensayo
```

Abre `http://127.0.0.1:8080`. Para ensayar únicamente la mesa y el transporte, cambia a `--mode headless`.

**Prueba de sala pendiente.** Con la Pi y el proyector del evento, lanza la carta, un MP4 representativo y las dos escenas. Comprueba la indicación de decodificador durante el clip, el audio por HDMI, la fluidez, el blackout y el encuadre. Para observar la presión de memoria durante el pase, utiliza `free -h`, `vmstat 1` y `ps -C mpv,python3 -o pid,rss,comm`. El controlador solicita aceleración, y el decodificador efectivo depende del códec y de la compilación instalada. [Manual de mpv](https://mpv.io/manual/stable/#options-hwdec)

En un ensayo de desarrollo a 1280 × 720 con Linux x86-64, Xvfb y mpv 0.37, una muestra de memoria PSS sumó **177 MiB** para el servidor y mpv durante el túnel y **255 MiB** durante un MP4 H.264 a 25 fps. PSS reparte las páginas compartidas entre los procesos. Estas cifras corresponden a esos dos procesos en ese equipo y excluyen el resto del sistema y las reservas de la GPU de la Pi.

Desde `live/`, `python3 -m unittest -v` comprueba la subida por bloques, el transporte de la escaleta y el rango de la corrección trapezoidal.

## Clips y escaletas en la Mesa unificada

En **Biblioteca de vídeo** puedes subir un MP4, elegir **Mezclar clip con shader** o importar una escaleta existente. El clip queda en el deck B y responde a la mezcla, el título y los cues de la Mesa. La importación conserva el orden, los nombres, el tono y la velocidad. Traduce Túnel a Neón, Olas a Marea de Mercurio y Calibración a Rejilla. Las entradas de captura HDMI se omiten y quedan disponibles en el perfil clásico. La Mesa usa la calibración del proyecto abierto.

El selector comparte el directorio \`media/\` entre ambas interfaces. Para abrir la Mesa por separado con esa misma biblioteca, añade \`--video-data DIRECTORIO\` a \`desk.py\`.

## Acceso de operador en la LAN

Al escuchar en la LAN, la aplicación crea \`.operator-token\` con permisos 0600 en el directorio de datos. Con el selector, las dos interfaces comparten el mismo token. **Acceso** abre una sesión de operador de 12 horas. Los invitados pueden consultar el estado. Las solicitudes de escritura piden sesión o cabecera \`Authorization: Bearer <token>\`. Los intentos de acceso y las acciones de operador se registran sin el contenido de las peticiones.

\`--token-file\` permite indicar un fichero de credenciales. Para mostrar un QR desde un terminal de confianza, usa la herramienta opcional \`tools/pairing_qr.py\` con la URL accesible desde el móvil y el fichero del token. Esta herramienta usa el paquete \`qrcode\`.

## Modo Directo y teclado

**Directo** bloquea los paneles de edición en esa pestaña y conserva los controles de decks, mezcla, color y transporte. El apagado general sigue visible encima de los paneles y también apaga la carta de ajuste. Pulsa **B** para apagar o recuperar la imagen, **Espacio** para reproducir o pausar y **Alt + 1–9** para cambiar de panel. **Ctrl + Z** deshace una edición y **Ctrl + Mayús + Z** la rehace. El historial conserva 30 pasos, agrupa los movimientos de un fader y mantiene el apagado general al deshacer.

## Escenas y cues

Guarda la configuración visible desde **Escenas**. Cada escena conserva el shader, los decks y sus parámetros, incluidos el texto y las capas de objeto e imagen. El **Fundido** indica los segundos hasta la escena nueva. El valor cero corta de inmediato. El blackout tiene prioridad sobre cualquier fundido.

Lanza las escenas con sus pads o con **Anterior** y **Siguiente**, disponibles también en la Mesa y en Directo. Usa **Añadir cue** para repetir una escena y las flechas para cambiar el orden. Guarda el proyecto en la Biblioteca para conservar las escenas y su lista. Para disparar un cue desde MIDI o audio, selecciona la acción **Lanzar escena** en Disparadores.

## Tempo y osciladores

En **Tempo** activa el reloj interno, elige BPM **Manual** o **Audio** y pulsa **Aplicar tempo**. Mantén el ritmo con **Tap tempo** en la Mesa para ajustar el BPM sin salir de Directo. Con la fuente de audio, el reloj recupera el BPM manual tras dos segundos sin datos.

`clock.beat` emite un pulso en cada tiempo y `clock.bar` cada cuatro. Configura hasta cuatro osciladores (`lfo.1` a `lfo.4`) con seno, triángulo, rampa o aleatorio mantenido y su duración en pulsos. Puedes elegirlos como cualquier fuente en Entradas y Disparadores. **Al siguiente pulso** retrasa una acción hasta el próximo pulso del reloj interno.

## Rendimiento y benchmark

La Mesa muestra fps y el intervalo medio entre fotogramas. **Rendimiento** permite fijar resolución interna, MSAA y profundidad del texto, o activar el ajuste automático. A 25 fps objetivo, el modo automático baja un nivel tras dos ventanas de 25 intervalos por debajo de 23 fps. Sube tras cuatro ventanas con al menos 24,5 fps; si la subida falla enseguida (el shader solo cumple a menor resolución), la espera para el siguiente intento se duplica hasta 16 veces la inicial y se olvida tras un rato estable. La salida conserva su resolución. Cambiar de escala o de MSAA recrea los decks. La profundidad del texto cambia la extrusión.

```bash
python live/shaderdesk/desk.py --bench 60 --mode 640x360
```

`--bench` crea un pbuffer EGL, calienta cada caso y mide los fotogramas solicitados, incluidos los tiempos de espera de la GPU. Imprime media, P95 y fps sin abrir servidor ni hub. Incluye el vídeo de muestra si hay un decodificador disponible. En llvmpipe con dos hilos y 20 fotogramas por caso, Neón promedió 72,6 fps, Neón + Objeto 35,6 fps, Objeto + Texto 29,7 fps y `truchet_trip` 11,3 fps.

## Miniaturas de la Biblioteca

La Biblioteca muestra una captura de Mesa y la licencia de cada shader. Para volver a generar los JPEG de 320 × 180 con el entorno virtual activo:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/make_thumbnails.py
```

## Presets de audio

En **Dispositivos**, activa **Audio**, selecciona la entrada ALSA y pulsa **Aplicar y reiniciar**. Para probar sin una fuente conectada, activa **Ensayo**. En **Biblioteca → Presets de audio** elige **Aurora** (bandas de luz), **Pulso 3D** (forma que se expande al compás) u **Osciloscopio** (trazo Lissajous). La reacción empieza al recibir señal, con el timeline parado o en marcha.

Cargar un preset sustituye el show abierto y conserva la configuración de proyección y rendimiento. Ajusta sus rangos en **Entradas** y guarda el resultado como proyecto desde la Biblioteca. Al recuperar ese proyecto, lanza su cue en **Escenas** para cargar su shader.

## Demos originales

En la Biblioteca, **Espectro de apertura**, **Marea y cristal**, **Trama de cobre** y **Cenit nocturno** arrancan con el primer cue y cambian entre tres escenas al ritmo del reloj interno. Incluyen una capa de objeto, texto 3D e imagen. El pad MIDI de nota 36, canal 1, lleva al cue de texto en el pulso siguiente.

Los siete fondos nuevos midieron entre 8,81 y 13,69 ms de mediana en llvmpipe con dos hilos, a 640 × 360 y con 18 fotogramas por shader. Los modelos nuevos son **Doble anillo** (1152 triángulos) y **Bipirámide** (12). **Esmalte** y **Obsidiana** se calculan en el shader del objeto. El contenido con cabecera MIT se acompaña de [su licencia](../live/shaderdesk/shaders/LICENSE-MIT-CONTENIDO.txt).

## Posproceso

**Posproceso** contiene resplandor, aberración cromática, caleidoscopio, pixelado, estela, viñeta y grano. Los siete mandos se pueden enlazar y se guardan en escenas. A cero se usa la pasada de salida original. La estela conserva una textura del fotograma anterior y el apagado general la borra.

Medianas de 32 fotogramas con un shader de prueba a 640 × 360 en llvmpipe con dos hilos y espera de GPU:

| Ajuste | ms por fotograma |
|---|---:|
| Apagados | 5,38 |
| Resplandor | 9,73 |
| Aberración cromática | 8,44 |
| Caleidoscopio | 9,07 |
| Pixelado | 5,91 |
| Estela | 6,74 |
| Viñeta | 5,94 |
| Grano | 5,86 |
| Todos | 14,43 |

## Monitor de salida en el PC

Con el entorno virtual de Shaderbang activo y desde la raíz del repositorio:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/desk.py --mesa --mode 640x360 --refresh 25
```

Abre la Mesa y pulsa **Monitor de salida** para ver el JPEG actualizado de la salida seleccionada. El modo `--mesa` crea una salida EGL fuera de pantalla y permite ensayar sin HDMI. El monitor arranca apagado. Al activarlo, reduce un fotograma de cada cinco a un máximo de 320 × 180 y codifica el JPEG en segundo plano. `GET /preview.jpg` devuelve la última captura disponible.

En llvmpipe con dos hilos y 75 fotogramas por lote a 640 × 360: mediana de 12,97 ms apagado y 13,94 ms encendido. Las 15 lecturas tuvieron una mediana de 7,30 ms y un P95 de 11,62 ms. Con el monitor apagado se verificaron cero lecturas y cero FBO de captura. La reproducción en Chromium móvil mostró la señal real y el blackout.

## Shaderbang, MIDI, sonido y captura HDMI

El perfil **Vídeo** reúne las escenas de la escaleta, los MP4 y la capturadora HDMI por USB. El perfil **Shader Desk** (véase la sección siguiente) renderiza shaders directamente sobre DRM/KMS y es la mesa VJ. Ambos necesitan la salida física en exclusiva. En la Pi se usa Linux Lite y el navegador se abre en el puesto del operador.

Para instalar Shaderbang desde la revisión probada, ejecuta desde `live/` en una Pi con Python 3.11 o superior:

```bash
sudo apt install git gcc pkg-config python3-dev python3-venv libdrm-dev libgbm-dev libegl-dev libgles-dev libevdev2
python3 -m venv "$HOME/kuboshow-shader"
"$HOME/kuboshow-shader/bin/pip" install PyOpenGL Pillow 'git+https://github.com/astefanutti/shaderbang.git@22db88a5e54a3a7788ff56f26504a234de35d18d'
```

Para arrancar únicamente este perfil, detén la mesa de vídeo y ejecuta `"$HOME/kuboshow-shader/bin/python" shaderdesk/desk.py --host 0.0.0.0 --port 8090 --mode 1280x720`. El panel está en `http://IP-DE-LA-PI:8090`. Usa `--shader ruta.glsl` para cargar otro fragmento de un solo pase con la función `mainImage`. El ejemplo incluido utiliza los controles del panel. Los shaders pueden declarar pasadas y canales con directivas `//!` (ver *Texturas, buffers y vídeo como canal*). [Shaderbang](https://github.com/astefanutti/shaderbang)

- **HDMI de entrada.** Conecta la fuente HDMI a la capturadora y la capturadora al USB de la Pi. La salida micro-HDMI de la Pi va al proyector. El cue de captura solicita MJPEG a 640 × 480 y 25 fps. [Configurar la capturadora](../live/CAPTURA.md)
- **USB MIDI.** El puente acepta CC1 para tono, CC2 para velocidad y nota 60 para disparar un texto. [Conectar MIDI](../live/inputs/README.md)
- **Interfaz de audio USB.** Selecciona su entrada ALSA para modular un shader con el nivel RMS de la música. El puente admite también un pulsador GPIO y permite ensayar los mensajes desde la consola. [Audio y GPIO](../live/inputs/README.md)

### Grabar la proyección con audio

Para grabar el HDMI que recibe el proyector, usa una capturadora con paso HDMI o un divisor HDMI y envía una copia a la capturadora del ordenador de grabación. Si la música entra por una interfaz USB de la Pi, envía también una copia de la mezcla desde el mezclador al ordenador de grabación. En OBS añade la capturadora como fuente de vídeo y la mezcla como fuente de audio de la misma escena. Así se graban ambas señales en un archivo mientras la Pi proyecta. La grabación del Timeline guarda movimientos de mandos. [Fuentes de vídeo en OBS](https://obsproject.com/kb/video-capture-sources), [Fuentes de audio en OBS](https://obsproject.com/kb/audio-sources)

La Pi 4 tiene un codificador H.264 por hardware con un máximo nominal de 1080p30. Este comando comprueba el codificador de FFmpeg a 720p30 y deja un archivo de prueba con vídeo y audio sintéticos. En la Pi del proyecto funcionó con MPEG-TS. [Especificaciones de Raspberry Pi 4](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/specifications/), [Codificación con FFmpeg y V4L2](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010033-WP-1-H.264%20encoding%20performance%20on%20Raspberry%20Pi%205_series%20computers.pdf)

```bash
ffmpeg -filter_threads 1 \
  -f lavfi -i testsrc2=size=1280x720:rate=30 \
  -f lavfi -i sine=frequency=440:sample_rate=48000 \
  -t 3 -map 0:v:0 -map 1:a:0 \
  -c:v h264_v4l2m2m -pix_fmt yuv420p -b:v 4M -c:a aac -b:a 160k -f mpegts prueba.ts
```

### Selector para el evento

Con las dependencias de los dos perfiles instaladas, ejecuta desde `live/`:

```bash
python3 rig.py --host 0.0.0.0 --data "$HOME/kuboshow-data" --shader-python "$HOME/kuboshow-shader/bin/python"
```

Abre `http://IP-DE-LA-PI:8079`. El selector arranca en la Mesa unificada. Al cambiar de perfil detiene el proceso anterior, inicia el siguiente y ofrece el enlace a su mesa. El cambio interrumpe la imagen, de modo que conviene hacerlo entre pases. La escaleta guardada permanece en disco. Con `--headless` puedes ensayar la conmutación y los mandos desde un ordenador sin ocupar su pantalla.

La verificación de desarrollo incluyó ida y vuelta entre perfiles, operación de la mesa en Chromium, compilación del renderizador de Shaderbang, render de un fragmento con OpenGL ES, cambios de texto, blackout y control HTTP con MIDI, PCM y GPIO simulados. Quedan por medir en la Pi la memoria total, los fotogramas perdidos y la latencia con los tres dispositivos USB del evento.

## Shader Desk: mesa VJ

Mesa para proyección en vivo: shaders GLSL, línea de tiempo, enlaces de cualquier fuente externa a cualquier parámetro y hasta cuatro proyectores con solape de bordes. Vive en `live/shaderdesk/`.

```bash
python3 shaderdesk/desk.py --host 0.0.0.0 --port 8090 --data "$HOME/kuboshow-data/shows"   # en la Pi, ver instalación arriba
python3 shaderdesk/desk.py --headless --port 8090                                          # solo mesa y API, sin GPU
```

La interfaz (`http://IP:8090`) tiene siete paneles. **Mesa**: parámetros, transporte, blackout y proyectos. **Proyección**: lienzo virtual con una región por proyector, recorte, solape, gamma, brillo y esquinas arrastrables con homografía exacta, keystone y malla de deformación. **Entradas**: fuentes en vivo y aprendizaje. **Dispositivos**: activa y configura MIDI, audio, OSC y GPIO desde la web. **Disparadores**: reglas por evento. **Timeline**: pistas con claves lineales o escalón y grabación de movimientos (ver más abajo). **Biblioteca**: shaders y demos.

- **Enlazar y aprender.** Cada fuente aparece con su valor al moverse. Elige un parámetro, pulsa *Aprender*, mueve un mando y queda enlazado, con rango bajo-alto editable. Las fuentes normalizadas son `midi.cc.CANAL.N`, `midi.note.CANAL.N`, `midi.pitch.CANAL`, `audio.{rms,level,bass,mid,high,beat,bpm}`, `osc.<ruta>` y `gpio.N`.
- **Dispositivos (hub.py).** `hub.py` traduce el hardware a esas fuentes y lo gestiona `desk.py`: en el panel *Dispositivos* se activan MIDI, audio, OSC (puerto UDP), GPIO (pines BCM) y el modo *Ensayo* (fuentes simuladas, sin hardware), se listan los puertos MIDI y tarjetas de audio detectados y *Aplicar y reiniciar* guarda la configuración en `<datos>/hub/hub.json` y relanza el hub. Se arranca con la mesa si hay algo activo y se detiene con ella. Los flags `--midi [PUERTO] --audio [DISPOSITIVO] --osc PUERTO --gpio N,N --simulate` de `desk.py` y de `rig.py` (que los reenvía) siembran y guardan esa configuración; sin flags manda lo guardado. Sigue pudiendo lanzarse a mano: `python3 shaderdesk/hub.py --url http://127.0.0.1:8090 --midi --audio --osc 9000 --gpio 17,27`.
- **Grabar movimientos de mandos (Timeline).** Con el timeline en marcha (play), pulsa **⏺ Grabar**, mueve deslizadores o mandos MIDI/OSC enlazados y pulsa **⏹ Parar grabación**: cada parámetro tocado se convierte en una pista con claves simplificadas (se descartan las que la interpolación lineal reproduce con error menor de 0,005 y nunca pasa de 256 claves por pista; los valores no numéricos, como enumerados y booleanos, se guardan como escalones). Si grabas sobre una pista que ya existe, solo se sustituye el tramo grabado y se respeta el resto. El selector junto al botón cuantiza los tiempos a una rejilla (1/16, 1/8, pulso, 1/2 o compás) según el BPM del reloj musical; sin reloj activo o con «Sin rejilla» se conservan los tiempos reales. La grabación se descarta si se cancela con `POST /api/record {"action":"cancel"}`, y se puede deshacer con el historial. Si el bucle da la vuelta durante la grabación, se descartan las muestras anteriores a la vuelta y el tramo grabado llega hasta el final. API: `POST /api/record` con `{"action":"start","params":["hue"]}` (`params` opcional), `{"action":"stop","grid":1}` o `{"action":"cancel"}`; el estado devuelve `recording`. Todavía no hay marcadores, bucle de región, copiar/pegar claves ni suavizado.
- **MIDI simulado (sin controlador).** `python3 live/shaderdesk/tools/midi_sim.py --puerto 14:0 --demo` inyecta faders (CC1/7 y CC1/1), pads del canal 10 (notas 36-38) y pitch bend en `Midi Through` con `aplaymidi`; también `--cc CANAL:CC:VALOR` y `--nota CANAL:NOTA:VEL`, y `--lista` muestra los puertos de escritura. Con `hub.py --midi 14:0` (o el panel *Dispositivos* con ese puerto) llega por la misma ruta que un UA-25 real. `test_midi_sim.py` lo comprueba de extremo a extremo y se salta si no hay ALSA.
- **Retroalimentación MIDI y OSC (hub.py a mano).** Con `--midi-out PUERTO_AMIDI` (el puerto sale de `amidi -l`, p. ej. `hw:1,0,0`) el valor de cada parámetro enlazado a una fuente `midi.cc`, `midi.note` o `midi.pitch` vuelve al controlador: enciende su LED o mueve su fader motorizado cuando el parámetro cambia desde la interfaz, una escena o un LFO. Con `--osc-out HOST:PUERTO` se emite por UDP un mensaje `/kuboshow/<parámetro>` (flotante 0..1; `.` pasa a `/`, p. ej. `/kuboshow/outputs/0/opacity`) por cada parámetro enlazado a una fuente MIDI u OSC. El hub consulta `/api/state` cada 0,1 s y solo envía los cambios; lo que el propio controlador acaba de mandar no se le devuelve, para que un fader motorizado no entre en bucle. Para activar un LED de nota, enlaza el parámetro (booleano o enumerado) a `midi.note.CH.N`: 1 = nota encendida, 0 = nota apagada. Este modo todavía no está en el panel *Dispositivos* ni en `hub.json`: se lanza a mano.
- **Multiproyector.** Cada salida tiene región, recorte, rampa de solape, gamma, brillo, esquinas, malla y carta de ajuste. *Repartir en fila* y *Auto-solape* calculan regiones y rampas. `desk.py --output N` selecciona una salida y `--dual-drm` usa las salidas 0 y 1 con los dos HDMI de una Pi.

### Dos proyectores en la misma Pi

Con las salidas DRM libres y los dos HDMI conectados, usa el entorno de la Mesa y SDL2 con soporte KMSDRM (`libsdl2-2.0-0` en Raspberry Pi OS).

```bash
~/kuboshow-shader/bin/python live/shaderdesk/desk.py --dual-drm --mode 1280x720 \
  --device /dev/dri/by-path/platform-gpu-card --host 0.0.0.0 \
  --data "$HOME/kuboshow-data/shows" --video-data "$HOME/kuboshow-data"
```

Los dos proyectores deben anunciar el mismo modo y frecuencia. En un proyecto nuevo, la Mesa abre dos regiones en fila con un 10 % de solape. Ajusta cada proyector en **Proyección**. El monitor web muestra la salida 0.

La escena se dibuja una vez. En el perfil inicial a 720p, el lienzo se renderiza a 1216 × 360. Cada proyector aplica su geometría y solape a 858 × 482 y amplía el resultado a 1280 × 720. `--projection-scale 1` aumenta la resolución de las pasadas de proyección. La Biblioteca dual presenta shaders con un percentil 95 de hasta 35 ms en la prueba de dos salidas EGL, con la escala inicial, malla 9 × 9 y solape. La medición cubre el render y el escalado en la Pi. Queda por comprobar la presentación simultánea con dos proyectores físicos.

### Parámetros de proyección
- **Demos** en `demos/`: `apertura`, `audio_reactivo`, `midi_live` y `dos_proyectores`. `make_demos.py`, `make_textures.py` y `make_models.py` regeneran demos, texturas y objetos OBJ de `assets/`.

### Enlaces por salida

En **Entradas**, elige el parámetro con el nombre de su salida y pulsa **Aprender** antes de mover el fader MIDI o la fuente OSC. Para un LFO, actívalo en **Tempo** y pulsa **Enlazar** en su tarjeta de **Entradas**. Los extremos del rango pueden editarse o invertirse. Guarda el proyecto para conservar el enlace y el ajuste de partida de la salida.

La API usa rutas como `outputs.1.brightness` para el brillo de la segunda salida, `outputs.0.blend.l` para el solape izquierdo de la primera y `outputs.0.corners.2.1` para el desplazamiento vertical de la esquina inferior derecha. También admite los componentes de `region`, `crop`, `blend` y las escalas `gamma`, `blendGamma` y `blendPower`. Si una combinación excede los límites de un eje de región o recorte, se usa el ajuste guardado de ese eje.

### Geometría de proyección

El shader calcula el recorte, la malla inversa, la homografía inversa (con el keystone sumado a las esquinas), los límites y la máscara de solape. A continuación muestrea la región y los decks, compone el título, ajusta gamma, nivel de negro y brillo, y aplica la estela o la carta de ajuste.

Los márgenes globales `left/right/top/bottom` se miden dentro del recorte de cada salida. En el espacio restante, `cropStart` y `cropEnd` (0 a 1, de izquierda a derecha) acotan la ventana horizontal. El contenido se ajusta a esa ventana y los bordes quedan negros. Si el fin es igual o anterior al inicio, la salida queda negra.

![Seis configuraciones de geometría sobre la misma rejilla](img/proyeccion-geometria.png)

1. **Esquinas (homografía exacta).** `corners` guarda cuatro desplazamientos `[dx, dy]` (TL, TR, BR, BL) en coordenadas normalizadas del recorte, cada uno entre −0,3 y 0,3. Con ellas se calcula la homografía proyectiva del cuadrado unidad al cuadrilátero (Heckbert) y el shader aplica su inversa, de modo que las rectas siguen siendo rectas sobre una pared inclinada. Si el cuadrilátero no es convexo (esquinas cruzadas) se ignora y se usa la identidad; el panel lo dibuja en rojo con «⚠ esquinas cruzadas».
2. **Keystone.** El parámetro global `keystone` (−0,6 a 0,6) mueve las esquinas superiores (positivo) o inferiores (negativo) en horizontal y se suma a `corners` antes de calcular la homografía. Se puede enlazar a un mando como cualquier otro parámetro. Al arrastrar una esquina el panel descuenta el desplazamiento del keystone, de modo que lo guardado en `corners` es solo tu ajuste.
3. **Malla de deformación.** `warp` es `{"cols": C, "rows": R, "points": [[dx, dy], …]}` con C y R de 3 a 9 y los puntos en orden de filas (`j*cols+i`); cada desplazamiento está limitado a ±0,5. El desplazamiento se interpola con un spline bicúbico Catmull-Rom (tau 0,5, vecinos acotados en los bordes) y se actúa en el espacio de pantalla tras la homografía, así que la rejilla es regular aunque el cuadrilátero sea un trapecio. La inversa de la deformación (dos iteraciones de punto fijo, `u = s − D(u)`) no se calcula por píxel: se hornea en una textura RG16F de 64×36 (`warplut.py`, una mini pasada de GPU) solo cuando cambian los nodos, y el shader de salida hace una sola lectura bilineal. El error de la LUT es menor de 0,5 px con desplazamientos de hasta ≈ 0,10; con valores mayores crece (se puede subir `WARP_LUT_W/H` en `proyeccion.py`). Hornear cuesta ≈ 1 ms en la Pi 4. Solo está activa si algún nodo no es cero; si no, se compila y usa la variante sin malla. Quitarla es enviar `{"warp": null}`.

**En el panel Proyección:**

- Pulsa **◢ Esquinas** o **⌗ Malla** para elegir qué se arrastra. El contorno deformado y la guía de la homografía (discontinua) se dibujan sobre el lienzo.
- **＋ Crear malla** genera una malla neutra de 5×4; cambia columnas y filas (3 a 9) y la forma se remuestrea. **≈ Suavizar** reduce el ruido entre nodos, **↺ Neutra** pone todos los nodos a cero y **✕ Quitar malla** elimina `warp`. **↺ Esquinas** devuelve las esquinas a cero.
- Haz clic en el lienzo para darle el foco y mueve el asa o nodo seleccionado con las **flechas** (1 px de 640 × 360; con **Mayús**, 10 px).
- **Copiar a → N** duplica la geometría de la salida actual (esquinas y malla) en otra salida.

**Comprobación sin hardware.** `tools/glwarplut.py warplut` comprueba la LUT contra `proyeccion.warp_inverso` (< 0,5 px) y que no deja estado GL. `tools/glproyeccion.py [DIR_PNG]` (con `LIBGL_ALWAYS_SOFTWARE=1`) renderiza en Mesa la rejilla de prueba y comprueba por píxeles la identidad, la homografía, el keystone, la malla, la máscara de solape y los errores de GL; una pared a 30° y una pared a 30° con cilindro quedan con un error máximo de unos 2 px de contenido. Con `DIR_PNG` guarda las capturas y la hoja `proy_hoja.png` de la figura anterior. La lógica numérica (homografía, spline, inversión) está en `proyeccion.py` y se prueba sin GPU en `test_proyeccion.py` y `test_proyeccion_show.py`.

![Panel Proyección en modo malla](img/proyeccion-malla.png)

### Calibración de color

Configura primero la geometría y los bordes de solape. En **Proyección**, selecciona una salida y abre **Calibrar color**.

1. En **Negro**, ajusta **Negro R/G/B** hasta igualar las zonas de un solo proyector con la zona donde se suman los negros de ambos. Los valores de `blackLevel` van de 0 a 0,25 y levantan el nivel digital fuera de las bandas de solape.
2. En **Grises**, usa **Brillo** para igualar blancos y **Gamma R/G/B** para ajustar los tonos medios. Cada canal multiplica el exponente `gamma` de la salida por su factor de `gammaRGB` (de 0,5 a 2,5).
3. En **RGB**, comprueba los tres canales con sus rampas. Pulsa **Finalizar calibración** para volver al show y guarda el proyecto.

Las rampas comparten coordenadas del lienzo para poder comparar los extremos y el solape. La carta sigue el recorte y la geometría, y respeta el blackout.

### Shaders incluidos

`shaders/` contiene dieciocho shaders en formato `mainImage` que compilan en OpenGL ES 3.0 y se eligen desde la Biblioteca. Nueve son de Shadertoy y nueve son propios con licencia MIT. `eco_cromatico` muestra buffers con realimentación y `refraccion_circuitos` muestra texturas como canal. Cada archivo conserva su autoría: Danguafer (*creation by silexars*), xoihazard, Shane (dos), iq, kithy, Flyguy, fb39ca4 y BigWIngs. Shadertoy los publica con licencia CC BY-NC-SA 3.0, de modo que **su uso es no comercial** y las obras derivadas deben mantener la licencia. El renderizador se apoya en [shaderbang](https://github.com/astefanutti/shaderbang), con licencia MIT (`shaders/LICENSE.shaderbang`).

### Decks A/B, texturas, objetos y texto 3D

- **Decks.** *Deck A* y *Deck B* eligen cada uno una fuente: `neon` (el shader activo), `texture` (imagen o vídeo), `object` (objeto 3D), `text` (texto 3D), `grid` (rejilla procedural en perspectiva) y `live` (reservado para vídeo en vivo, aún sin fuente: dibuja un marcador discreto). `mix` va de 0 (solo A) a 1 (solo B) y `blend` elige `normal`, `add`, `screen` o `multiply`. Todos son parámetros normales, así que se pueden enlazar a MIDI o audio y automatizar en el *Timeline*.
- **Imagen y vídeo.** Los parámetros `image`, `video` y `fit` (`cover` o `contain`) salen de lo que haya en `assets/` al arrancar. Las imágenes se reducen a 1024 px como máximo y se guardan en una caché de 64 MB; el vídeo se decodifica en un hilo aparte (PyAV o `ffmpeg`).
- **Texturas, buffers y vídeo como canal.** Un shader declara con directivas `//!` sus pasadas y canales, por ejemplo `//! pasada A` y `//! iChannel0 = buffer:A filtro=lineal borde=sujeto`, o `//! iChannel0 = textura:circuitos filtro=mipmap borde=repetir`. Un buffer puede leerse a sí mismo para hacer realimentación. Los parámetros `ch0` a `ch3` sustituyen los canales de la pasada final (`auto` deja lo que declara el shader). Ejemplos: `eco_cromatico.glsl` y `refraccion_circuitos.glsl`. Una capturadora HDMI USB aparece como el vídeo `captura0` (`captura1`, etc.): úsala en un deck *live* (`video = captura0`) o como canal (`ch0 = video:captura0`). Se detecta al arrancar y necesita ffmpeg; ver `live/CAPTURA.md`.
- **Objeto 3D.** `model` elige entre `beveled_cube`, `icosphere`, `prism`, `supershape`, `terrain`, `torus` y `trefoil_knot` (los OBJ de `assets/models/`, regenerables con `make_models.py`) y `material` entre `weave`, `cobre`, `cian`, `holograma` y `cromo`. Además: rotación X/Y/Z, `scale`, `posX`/`posY`, `spin` (giro automático), `pulse` (golpe de escala con caída exponencial, pensado para enlazarlo a `audio.beat`) y `luz` (acimut).
- **Texto 3D.** Con un deck en `text` el título (`text`, hasta 24 caracteres) se dibuja extruido, con `depth` de 0,02 a 1,0 y los mismos controles de objeto. Se reduce solo para que quepa en pantalla y la malla se recalcula únicamente al cambiar el texto o la profundidad. Mientras un deck sea `text` se oculta el título plano de la esquina para no duplicarlo.
- **Disparadores.** El panel *Disparadores* crea hasta 64 reglas con una fuente, una condición (`rise`, `fall`, `above` o `below` respecto a un umbral de 0 a 1, o `every` N subidas) y una acción: poner un parámetro (`set`), cambiar de shader, mostrar u ocultar el deck A o el B, elegir objeto, imagen o texto. Cada regla admite `cooldown` y `duration` (la acción se revierte pasado ese tiempo), ambos de 0 a 60 s.

### Arranque automático (systemd)

Para que la Pi arranque el selector sin terminal, tras crear el entorno de Shaderbang:

```bash
bash live/deploy/install.sh                       # perfil inicial shader; --start video, --data DIR, --venv DIR
journalctl -u kuboshow -f                          # registros
bash live/deploy/install.sh --uninstall           # quita el servicio
```

Instala y habilita `kuboshow.service` (usa `sudo` internamente), añade el usuario a los grupos `video`, `render`, `audio`, `input` y `gpio` si hacen falta y deja el selector en `http://IP:8079`. Si añade grupos, reinicia la Pi una vez. Todo lo demás (perfil, dispositivos, escaletas) se gestiona desde la web.

### Pruebas y estado

```bash
cd live/shaderdesk && python3 -m unittest -q test_show     # modelo, transporte, enlaces, salidas
cd live/shaderdesk && python3 -m unittest -q test_hubctl   # gestión del hub y detección de dispositivos
cd live && python3 -m unittest -q test_live
python3 live/shaderdesk/tools/glcheck.py live/shaderdesk/shaders/creation_by_silexars.glsl   # compila renderizador y shader en OpenGL ES (Mesa)
python3 live/shaderdesk/tools/glrender.py                                     # mide la suma del solape con un shader uniforme
cd live/shaderdesk && python3 tools/gldecks.py --solo b,c,d,e                 # decks A/B y mezcla
cd live/shaderdesk && python3 tools/globject.py && python3 tools/glchannels.py && python3 tools/gltext.py   # objeto 3D, canales y texto 3D
cd live/shaderdesk && LIBGL_ALWAYS_SOFTWARE=1 python3 tools/glproyeccion.py     # homografía, keystone y malla de deformación
cd live/shaderdesk && python3 -m unittest discover -q                         # todas las pruebas sin GPU
```

GitHub Actions ejecuta las pruebas Python y comprueba todos los `.js` del panel con `node --check` en un job sin GPU. Otro job ejecuta la batería de píxeles con Mesa y las interacciones en Chromium. Puedes repetir la batería con `bash live/shaderdesk/tools/test_gpu.sh python` desde el entorno virtual. [Workflow de GitHub Actions](../.github/workflows/mesa.yml)

Verificado en desarrollo: las pruebas, la mesa completa en Chromium (paneles y móvil), la compilación de los dieciocho shaders y el render de recorte, solape, homografía, keystone, malla de deformación, decks, texturas, buffers, objeto 3D y texto 3D sobre OpenGL ES 3.2 (Mesa), y el arranque del selector con el hub simulado.

Para repetir la prueba con la revisión de Shaderbang indicada arriba y PyOpenGL real en un PC con Mesa, ejecuta estos comandos desde la raíz del repositorio con el entorno virtual activo:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/glreal.py
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/glreal.py --desktop
```

La prueba abre un pbuffer EGL y ejecuta los callbacks reales de Shaderbang sobre un framebuffer. Verifica por píxeles cuatro composiciones y el blackout a 640 × 360. Shaderbang puede seleccionar OpenGL de escritorio. En OpenGL ES se usa el módulo GLES3 de PyOpenGL, que evita las opciones de transferencia de texturas exclusivas de escritorio.

En este PC, la rueda x86_64 de Shaderbang 0.1.0 falló al importar por el símbolo `xcb_lease`. Compilar la revisión fijada en el manual con `CFLAGS=-DXCB_LEASE=0` resolvió la carga. El pbuffer se crea por separado porque el modo `surfaceless` de Shaderbang sigue necesitando DRM.

**Pendiente o limitado:**

- La salida DRM/KMS de un HDMI se probó a 1280 × 720 y 60 Hz en la Pi 4. Los shaders pesados pueden quedar por debajo de 25 fps. La Biblioteca muestra el resultado del perfil activo. [Medición del catálogo](../README.md#shaders-y-licencias).
- Decks, texturas, buffers, vídeo, objetos 3D y texto 3D funcionan en el renderizador y se comprobaron en Mesa con pruebas de píxeles, pero no se ha medido su coste en la Pi 4: varias pasadas, el MSAA del objeto 3D, un vídeo decodificado por CPU o un texto largo pueden bajar de 25 fps. La capturadora V4L2 como vídeo o canal sí se midió en la Pi 4 con una MS2109: unos 24 fps y de 7 a 10 ms por fotograma.
- En Chromium móvil se comprobó el cambio de decks, modelo y canal, la edición del título, la profundidad por teclado, la creación de un disparador y el modo Directo.
- El texto 3D admite DejaVu Sans Bold y Serif Bold mediante el selector **Tipografía**. Ambas fuentes admiten ASCII, Latin-1 y `€`. Cualquier otro carácter se muestra como espacio.
- No se corrige la rejilla de píxeles de proyectores distintos.
- Mallas con desplazamientos de nodo muy grandes (≥ 0,15) superan los 0,5 px de error de la LUT de 64×36 respecto a la inversa exacta (se puede subir `WARP_LUT_W/H`). La malla no se ha medido en DRM/KMS real ni con dos proyectores.
- La continuidad del negro y del degradado con dos proyectores físicos queda pendiente de comprobar en sala.
- MIDI (`aseqdump`, `amidi`) y audio (`arecord`) no se han probado con hardware real (el MIDI sí de extremo a extremo con el simulador y `Midi Through`, sin la electrónica del controlador); la retroalimentación MIDI se ha probado solo con salidas simuladas y la OSC de extremo a extremo por UDP en local.
- `peer.py` (sincronía entre Pis) no está conectado a `desk.py`.
- El selector instalado en la Pi responde en el puerto 8079. Shader Desk mantiene abierta la entrada de Shaderbang durante el render DRM cuando el proceso arranca con `/dev/null` como entrada, como sucede en systemd.
