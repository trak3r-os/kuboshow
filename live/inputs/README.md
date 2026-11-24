# Shaderdesk external controls

The bridge turns MIDI, audio level or a push button into partial Shaderdesk updates. By default it sends the changes to `http://127.0.0.1:8090/api/control`. The bridge input is chosen at startup. To combine several sources, start one process per source. The text is set with `--text` and takes up to 64 characters.

| Source | Gesture or signal | Result |
| --- | --- | --- |
| MIDI, any channel | CC 1 | Hue, 0 to 1 |
| MIDI, any channel | CC 2 | Speed, 0 to 3 |
| MIDI, any channel | Note 60 with positive velocity | Shows the configured text |
| ALSA audio input | RMS of 100 ms blocks | Level uniform between 0 and 1. `--gain` sets the sensitivity |
| GPIO, BCM numbering | Press to ground | Shows the configured text |

From this folder, with Shaderdesk running, these are examples for each input. Replace the devices with yours. `amidi -l` and `arecord -L` help find the MIDI and PCM ports respectively.

```bash
python3 bridge.py --midi /dev/snd/midiC1D0 --text "ACT TWO"
python3 bridge.py --audio plughw:1,0 --gain 3
python3 bridge.py --gpio 17 --text "ENCORE"
```

The audio input needs `arecord` from the `alsa-utils` package. GPIO uses the optional `python3-gpiozero` package and a push button between GPIO17 and ground with the internal pull-up resistor. Audio is measured at 16 kHz mono. The bridge passes the level to the shader and discards the samples. To use the sound input of a USB capture device, select its **ALSA** device. Its video comes in through a separate path.

## Rehearsal without hardware

```bash
printf '%s\n' '{"midi":[176,1,127,2,64]}' '{"pcm":[16384,-16384]}' '{"gpio":true}' | python3 bridge.py --stdin --gain 1 --text "LIVE" --dry-run
```

Together they should show a hue of 1, a speed of about 1.51, a level of 0.5 and the text LIVE. To rehearse against the panel, replace `--dry-run` with `--endpoint http://127.0.0.1:8090/api/control`.
