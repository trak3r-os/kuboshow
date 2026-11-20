# Capturadora USB en la escaleta

Conecta la salida HDMI de la fuente a una capturadora compatible con USB Video Class y enchufa la capturadora a la Pi. La salida micro-HDMI de la Pi alimenta el proyector.

1. Identifica en la Pi el nodo de captura y los modos que anuncia. El paquete `v4l-utils` proporciona estos comandos.
   ```sh
   v4l2-ctl --list-devices
   v4l2-ctl --device=/dev/video0 --list-formats-ext
   ```
2. En la mesa crea un cue y elige **Capturadora USB**. Indica el número del nodo, por ejemplo `0` para `/dev/video0`. Guarda el proyecto.
3. Activa **Blackout**, selecciona el cue y pulsa **GO**. Desactiva el blackout para mostrar la entrada. **Detener** libera el dispositivo.

El reproductor solicita vídeo MJPEG a 640 × 480 y 25 fps. Comprueba ese modo en la lista de formatos del dispositivo, el permiso de acceso para el usuario de la mesa y que ninguna otra aplicación tenga la cámara abierta. La captura actual es de imagen. Para sincronizar sonido usa la ruta de audio del evento.

La misma salida y el mismo proceso mpv sirven el clip, la escena o la capturadora activa. Un fotograma RGB de captura ocuparía unos 900 KiB. El consumo total incluye las colas del controlador, los fotogramas decodificados y la composición en la GPU. Durante un ensayo con la capturadora real, mide memoria con `free -h` y `ps -C mpv -o pid,rss,cmd`, y comprueba también la latencia desde la fuente hasta el proyector. [Entrada V4L2 de FFmpeg](https://ffmpeg.org/ffmpeg-devices.html#video4linux2_002c-v4l2)


## Capturadora como vídeo de la mesa unificada

La Mesa unificada trata la capturadora como un vídeo más, con el nombre `captura<N>` (por ejemplo `captura0` para `/dev/video0`). Se detecta sola al arrancar por sysfs y aparece en las listas de vídeo.

- Deck A o B en modo **live**: parámetro `video = captura0`.
- Canal de un shader: `ch0 = video:captura0` (también `ch1`..`ch3`), para pasar la entrada por cualquier efecto.

Requiere ffmpeg, pide MJPEG 640 × 480 a 25 fps y, si el dispositivo se desconecta, reintenta cada 2 s sin tirar el show. Medido en la Pi 4 con una MS2109: unos 24 fps decodificados, 6,6 ms por fotograma con el deck live y 9,9 ms con un shader que usa la captura como canal, frente a un presupuesto de 40 ms. El audio de la capturadora llega como tarjeta ALSA independiente; no se mezcla con el vídeo.
