# Controles externos de Shaderdesk

El puente traduce MIDI, nivel de audio o un pulsador a actualizaciones parciales de Shaderdesk. Por defecto envía los cambios a `http://127.0.0.1:8090/api/control`. La entrada del puente se elige al arrancar. Para combinar varias fuentes, arranca un proceso por fuente. El texto se configura con `--text` y admite hasta 64 caracteres.

| Fuente | Gesto o señal | Resultado |
| --- | --- | --- |
| MIDI, cualquier canal | CC 1 | Tono, de 0 a 1 |
| MIDI, cualquier canal | CC 2 | Velocidad, de 0 a 3 |
| MIDI, cualquier canal | Nota 60 con velocidad positiva | Muestra el texto configurado |
| Entrada de audio ALSA | RMS de bloques de 100 ms | Uniforme de nivel entre 0 y 1. `--gain` ajusta la sensibilidad |
| GPIO, numeración BCM | Pulsación a masa | Muestra el texto configurado |

Desde esta carpeta y con Shaderdesk iniciado, estos son ejemplos para cada entrada. Sustituye los dispositivos por los tuyos. `amidi -l` y `arecord -L` ayudan a identificar los puertos MIDI y PCM respectivamente.

```bash
python3 bridge.py --midi /dev/snd/midiC1D0 --text "SEGUNDO ACTO"
python3 bridge.py --audio plughw:1,0 --gain 3
python3 bridge.py --gpio 17 --text "BIS"
```

La entrada de audio necesita `arecord` del paquete `alsa-utils`. GPIO utiliza el paquete opcional `python3-gpiozero` y un pulsador entre GPIO17 y masa con resistencia interna de pull-up. El audio se mide a 16 kHz en mono. El puente entrega el nivel al shader y descarta las muestras. Para utilizar la entrada de sonido de una capturadora USB, selecciona su dispositivo **ALSA**. Su vídeo entra por una ruta independiente.

## Ensayo sin periféricos

```bash
printf '%s\n' '{"midi":[176,1,127,2,64]}' '{"pcm":[16384,-16384]}' '{"gpio":true}' | python3 bridge.py --stdin --gain 1 --text "DIRECTO" --dry-run
```

En conjunto deben aparecer un tono de 1, una velocidad aproximada de 1,51, un nivel de 0,5 y el texto DIRECTO. Para ensayar contra el panel sustituye `--dry-run` por `--endpoint http://127.0.0.1:8090/api/control`.
