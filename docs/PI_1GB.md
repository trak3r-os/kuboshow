# KuboShow on the 1 GB Raspberry Pi 4

What was measured on a real Raspberry Pi 4 with 905 MB of usable RAM, the way it was measured, and what has not been tested. All numbers below come from `live/shaderdesk/tools/pisoak.py` running on the Pi next to the desk.

## Method

The desk ran as the `kuboshow` service would start it: HDMI/DRM output at 1280 × 720, operator token enabled, hub started by the desk, no camera, simulated inputs. `pisoak.py` is standard library only, so it needs nothing installed on the Pi. It drives the desk through its own HTTP API, then samples the desk and hub RSS, system `MemAvailable`, SoC temperature, the firmware throttle flags and the desk's own fps and frame time.

```bash
python3 live/shaderdesk/tools/pisoak.py --url http://127.0.0.1:8090 \
    --token-file ~/kuboshow-data/.operator-token --minutes 30 --json soak.json
```

Phases, in order:

1. Each of the 22 demos, 2 s each.
2. Each of the 16 post-processing effects at 0.8, over the Neon and Object decks.
3. The control surfaces: Layers (three layers, staged and applied), XY Morph (four captured corners and 20 moves), the staged preview, and scene save, stage and take.
4. A timed loop of 30 minutes picking random demos, effects and mixes.

The exit status is 1 if a request fails, the desk disappears or `MemAvailable` falls under `--min-available` (80 MB by default), so the command also works as a pass/fail check after an update.

## Results

| Measure | Result |
| --- | --- |
| Desk RSS | 156 MB at the start of the run, 160 MB at the end, 160 MB maximum. No growth trend over 30 minutes. A fresh restart sits at about 115 MB and settles near 155 MB after the demos and effects have been compiled once. |
| Hub RSS | 27 MB, still alive at the end. |
| System memory | Minimum `MemAvailable` 507 MB of 905 MB. At the end: 338 MB used, 567 MB available. |
| Temperature | 47 to 52 °C. Throttle flags `0x0` (no under-voltage, no frequency cap) in every sample. |
| API errors | None across 22 demos, 16 effects, layers, XY Morph and scenes. |
| Unit tests on the Pi | 833 tests, OK, 19 skipped (GPU and numpy-dependent ones), 62 s, measured before the Launchpad, banner and QR work. The PC suite is now 915 tests, OK, 15 skipped; the Pi has run only the new banner and network test modules since. |

### Frame rate at 1280 × 720

The fps value is the desk's smoothed window sampled shortly after each switch, so it is noisy and lags the change. Treat it as an order of magnitude, not a benchmark.

- Most demos and effects hold the 25 fps target or sit slightly above it (27 to 30 fps and more in the light ones).
- Heavy ones fall under it: Cénit nocturno about 19 fps, Espectro de apertura about 16, Dos proyectores about 16, the effects `ink_edges` about 11, `aberration` about 13 and `bloom` about 14.
- The random loop, which mixes any demo with any effect, mostly ran between 10 and 27 fps.

For heavy content, run the output at 640 × 360 (`--mode 640x360`) or set **Performance** to automatic, which lowers the internal resolution and MSAA to hold 25 fps. The memory results above do not depend on the resolution in a way that matters here: the 1 GB limit was never close.

## Tuning

`live/deploy/optimize.sh` (CPU governor `performance`, Wi-Fi power saving off, unused services off) was applied to the Pi and the same `pisoak.py` pass (`--minutes 0 --settle 4`) repeated with the governor active. The Pi was not rebooted before this run, so boot time is not re-measured (24 s of userspace before).

| Step | `ondemand` | `performance` |
| --- | --- | --- |
| Dos proyectores | 16.7 fps | 20.0 |
| Audio reactivo | 16.1 | 20.0 |
| `aberration` | 15.0 | 20.0 |
| `feedback_warp` | 15.0 | 20.0 |
| `slit_scan` | 15.0 | 20.0 |
| `pixelate`, `vignette` | 20.0 | 30.0 |
| `bloom` | 11.9 | 12.0 |
| `ink_edges` | 12.1 | 10.0 |
| Cénit nocturno, Espectro de apertura | 20.0 | 20.0 |
| Maximum temperature | 50.6 °C | 51.1 °C |
| Minimum `MemAvailable` | 578 MB | 575 MB |

The desk reports fps in coarse steps (10, 12, 15, 20, 30), so a single step is within the noise of one sample; the pattern across many steps (most heavy ones up one notch, none clearly down) is the useful signal. Throttle flags stayed `0x0`. `bloom` and `ink_edges` remain the slowest effects.

### Frame rate at 800 × 600

With the 800 × 600 projector the desk runs with `--mode 800x600` (about 0.52 of the pixels of 1280 × 720). Same `pisoak.py` pass, governor `performance`, desk fps as above (coarse steps, order of magnitude only):

| Step | 1280 × 720 | 800 × 600 |
| --- | --- | --- |
| Heavy demos (Cénit nocturno, Espectro de apertura, Dos proyectores) | 20 fps | 37.5 |
| `aberration` | 20 | 34 |
| `pixel_sort` | not measured | 25 |
| `bloom`, `ink_edges` | 12 and 10 | 18.8 |

`bloom` and `ink_edges` still sit under the 25 fps target. The service installed on the Pi has no `--mode` yet: to boot at 800 × 600 run `bash ~/kuboshow/live/deploy/install.sh --venv "$HOME/kuboshow-shader" --mode 800x600`. Boot time after the reboot is still not measured.

## Not tested

These need hardware or conditions this run did not have:

- A real audio signal (bands, onsets, beat detection), MIDI notes and clock from a real device, a gamepad, Art-Net, sACN and the ADS1115 knobs.
- Two physical projectors with `--dual-drm`.
- The connection banner and its QR on a real HDMI display, scanned with a real phone; the hotspot script; a Launchpad Mini; a real recording with the banner showing on the output.
- A camera: the demos that read it (Glitch Chain, History Remix, Live Camera Remix, Print Lab) show their checker fallback without one, so their camera cost is not in these numbers.
- Link or timecode peers.
- A night-long run. The soak is 30 minutes plus the three phases, which shows no memory trend, not that none appears after eight hours.
