<div align="center">

<h1 align="center">
  <img src="docs/img/kuboshow-logo.svg" alt="KuboShow Live" width="680">
</h1>

**Live VJ desk and multi-projector video mapping on a 1 GB Raspberry Pi 4**
<br>
<sub>GLSL shaders, MIDI, audio, OSC and GPIO</sub>

<br>

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Raspberry Pi 4](https://img.shields.io/badge/Raspberry%20Pi-4%20·%201%20GB-C51A4A?logo=raspberrypi&logoColor=white)
![OpenGL ES](https://img.shields.io/badge/OpenGL%20ES-3.0-5586A4?logo=opengl&logoColor=white)
![Output](https://img.shields.io/badge/output-DRM%2FKMS%20%C2%B7%20HDMI-2ee6c5)
![Inputs](https://img.shields.io/badge/inputs-MIDI%20%C2%B7%20audio%20%C2%B7%20OSC%20%C2%B7%20GPIO-ff3d9a)
![Multi-projector](https://img.shields.io/badge/multi--projector-crop%20%C2%B7%20blend%20%C2%B7%20homography%20%C2%B7%20mesh-8a5cf6)
![systemd](https://img.shields.io/badge/startup-systemd-30D475?logo=linux&logoColor=white)
[![Original code: GPL-3.0](https://img.shields.io/badge/own%20code-GPL--3.0-blue)](LICENSE)
[![Shaders and assets: individual licenses](https://img.shields.io/badge/shaders%20%26%20assets-individual%20licenses-EF9421)](#shaders-and-licenses)
![Status](https://img.shields.io/badge/status-in%20development-yellow)

<br>

**[Page](https://o3chords.com/kuboshow/)** · **[Video tutorial](https://trak3r-os.github.io/kuboshow/)** · **[Quick start](#quick-start)** · **[Manual](docs/MANUAL.md)**

<a href="https://o3chords.com/kuboshow/#film"><img src="docs/img/video.jpg" alt="The KuboShow film: a house front lit by projected pictures" width="880"></a>

</div>

---

## What it is

KuboShow Live is a VJ desk controlled from a phone. The **unified desk** mixes GLSL shaders, 3D objects, 3D text, MP4 clips and scenes on the same OpenGL ES output. It imports existing running orders (setlists) from the Library and organizes their scenes into cues. The classic running order is still available in the selector for HDMI capture and for installations that use mpv.

Shader Desk can record the generated projection with its live audio input to a local or mounted SMB folder and send the same feed over UDP. [Recording and streaming](docs/MANUAL.md#record-the-projection-with-audio)

The audience can take part with their phones and nothing to install: painting with light, playing games on the windows of the building or drawing creatures that come alive on the wall. See [The audience takes part](#the-audience-takes-part).

Beyond live VJing it runs song rehearsals with a timeline, staged cues (Preview and Take), event operation with a guest confidence display, unattended installations, offline renders and portable show packages. See [Features](#features).

Optional operator access on the LAN protects editing and projection control.

The full usage and installation guide is in the [manual](docs/MANUAL.md).

## Video tutorial

<p align="center"><a href="https://trak3r-os.github.io/kuboshow/"><img src="docs/img/tutorial/watch.jpg" alt="Watch it all: the whole desk in 22 minutes" width="880"></a></p>

Or go straight to a chapter:

<table>
  <tr>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#1"><img src="docs/img/tutorial/01.jpg" alt="A tour of the desk"></a><br><b>1. A tour of the desk</b><br>2:35 · The bars, search, help, health, appearance and the desk on a phone.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#2"><img src="docs/img/tutorial/02.jpg" alt="Play: a picture in one tap"></a><br><b>2. Play: a picture in one tap</b><br>1:45 · Looks, moods, held effects, autopilot and moving with the music.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#3"><img src="docs/img/tutorial/03.jpg" alt="Create event: your first show"></a><br><b>3. Create event: your first show</b><br>1:39 · A checklist from an empty desk to a saved show.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#4"><img src="docs/img/tutorial/04.jpg" alt="The Desk: building a look"></a><br><b>4. The Desk: building a look</b><br>2:07 · Shader, effects, decks and mix, text, logos and controls.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#5"><img src="docs/img/tutorial/05.jpg" alt="Scenes, cues and the show itself"></a><br><b>5. Scenes, cues and the show itself</b><br>1:34 · Fades, transitions, Go and getting the show ready.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#6"><img src="docs/img/tutorial/06.jpg" alt="Projection: fitting the wall"></a><br><b>6. Projection: fitting the wall</b><br>2:20 · Corners, zones over windows and doors, frames and acts in time.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#7"><img src="docs/img/tutorial/07.jpg" alt="A building, from your phone"></a><br><b>7. A building, from your phone</b><br>1:49 · One photo finds the windows; ready looks and living walls.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#8"><img src="docs/img/tutorial/08.jpg" alt="Movement: time, sound and rules"></a><br><b>8. Movement: time, sound and rules</b><br>2:31 · Animate, the timeline, sound, MIDI, OSC, tempo and triggers.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#9"><img src="docs/img/tutorial/09.jpg" alt="The Library: your content"></a><br><b>9. The Library: your content</b><br>1:36 · Clips, logos, projects, shaders, export and recording.</td>
  </tr>
  <tr>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#10"><img src="docs/img/tutorial/10.jpg" alt="Advanced: tools for bigger shows"></a><br><b>10. Advanced: tools for bigger shows</b><br>2:07 · Layers, XY Morph, Launchpad, Song, Event, Macros and Amiga.</td>
    <td width="33%" valign="top"><a href="https://trak3r-os.github.io/kuboshow/#11"><img src="docs/img/tutorial/11.jpg" alt="The audience takes part"></a><br><b>11. The audience takes part</b><br>1:50 · Painting, games and drawings from the guests' phones.</td>
  </tr>
</table>

Recorded from the real interface by [a script](live/shaderdesk/tools/tutorial), with simulated inputs and a drawn building. The files are in [docs/video](docs/video).

## Screenshots

> All screenshots are real: the output was rendered with Mesa EGL via `--mesa` and the panels were captured with Chromium on a desk with a small "Saturday gala" show loaded and simulated inputs. `python3 live/shaderdesk/tools/docshots.py --out docs/img` regenerates them.

<p align="center"><img src="docs/img/desk.png" alt="KuboShow Live desk: playback, shader, live output monitor, links and sections" width="880"><br><b>The desk.</b> Playback, the shader, the live output, the links and the sections of the show.</p>

<p align="center"><img src="docs/img/play.png" alt="Play: the picture on the wall, the autopilot, the looks of a mood and the effects" width="880"><br><b>Play.</b> Tap a look, hold an effect, or press Autopilot and leave it running.</p>

<table>
  <tr>
    <td width="50%"><img src="docs/img/create-event.png" alt="Create event: a checklist with the first steps done and the grid of looks open"><br><b>Create event.</b> A checklist takes you from an empty show to a saved project: name it, check the projector, choose where to project, tap a look thumbnail, animate, save.</td>
    <td width="50%"><img src="docs/img/animate.png" alt="Animate dialog on a control with the Wave style and a preview"><br><b>Animate.</b> Pick any control, choose a style (fade, pulse, wave, steps...), set low and high values and see the curve before pressing Apply.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/projection-zones.png" alt="Projection zones: a shader zone, an outline zone and a gradient zone with the content cards"><br><b>Projection zones.</b> Add zones from ready shapes, drag the corners onto the real surfaces and choose what each one shows: colour, gradient, outline, shader, part of the picture or a mask. The Animate tab adds quick animations.</td>
    <td width="50%"><img src="docs/img/projection.png" alt="Projection: two projectors on one canvas, blended, with corner, region, crop and blend sections"><br><b>Projector layout.</b> A virtual canvas with one region per projector; corners and keystone, crop, edge blend and colour live in collapsible sections.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/scenes.png" alt="Scenes: scene cards with thumbnails and a cue list marked Live and Next"><br><b>Scenes and cues.</b> Save the current look as a scene with a fade, launch any card, or press <i>Go</i> to run the cue list; the live and next cues are marked.</td>
    <td width="50%"><img src="docs/img/inputs.png" alt="Inputs: quick links and active links with live meters"><br><b>Inputs.</b> One tap links a source to a control (Bass to Level, Beat to Pulse...), or use <i>Learn</i> and move a knob. Each active link shows its source and result meters.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/devices.png" alt="Devices: sound, MIDI, OSC and gamepad cards with signal status"><br><b>Devices.</b> Switch on what you plug in; each card says whether it is really sending data (<i>Receiving data</i>, <i>No signal</i>, <i>Waiting for the first signal</i>).</td>
    <td width="50%"><img src="docs/img/library.png" alt="Library: project list and shader grid with cost filters"><br><b>Library.</b> Saved projects, ready-made shows and a searchable shader grid with cost, favourites, knobs and commercial-use filters.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/search.png" alt="Search palette open with a query"><br><b>Search.</b> <i>Ctrl K</i> finds any control, panel or action by name and runs it with Enter.</td>
    <td width="50%"><img src="docs/img/perform.png" alt="Perform mode: editing panels locked, cues and tap tempo at hand"><br><b>Perform.</b> Locks editing during the event and keeps decks, mix, colour, <i>Tap tempo</i> and the cue buttons at hand.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/timeline.png" alt="Timeline with three animated tracks"><br><b>Timeline.</b> Animated controls become tracks with keyframes you can drag, or record by moving a control while the show plays.</td>
    <td width="50%"><img src="docs/img/desk-phone.png" alt="The desk on a phone" width="240"><br><b>On a phone.</b> The same desk, with a bottom bar instead of the side rail, is the usual controller during an event.</td>
  </tr>
</table>

The <b>+ Advanced</b> button in the rail adds the panels for finer control:

<table>
  <tr>
    <td width="50%"><img src="docs/img/layers.png" alt="Layers panel: two layers with blend, opacity and per-layer parameters"><br><b>Layers.</b> A stack of shader, particle and other sources with blend, opacity and masks. Edit a draft, <i>Stage preview</i> it, then apply it to the program.</td>
    <td width="50%"><img src="docs/img/morph.png" alt="XY Morph panel: four corner looks and a pad"><br><b>XY Morph.</b> Capture up to four looks in the corners and blend between them by dragging the pad, with the keyboard or from a controller.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/launchpad.png" alt="Launchpad panel: the default map with a look playing"><br><b>Launchpad.</b> Plug a Launchpad Mini in: looks, effects and autopilot are already on its pads. Or play it on screen.</td>
    <td width="50%"><img src="docs/img/song.png" alt="Song panel with a waveform and markers"><br><b>Song.</b> Upload a track, place markers that switch scene during playback and rehearse the show against the song.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/img/event.png" alt="Event panel with current and next cue, notes, timers and score"><br><b>Event.</b> Current and next cue, per-scene notes and timers, score, lower third and the guest confidence display.</td>
    <td width="50%"></td>
  </tr>
</table>

### The audience takes part

<p align="center"><img src="docs/img/audience.jpg" alt="Six pictures of the wall: strokes of light, windows to break, an aquarium with drawn creatures, a pool with ripples, coloured windows to tap and a jungle" width="920"></p>

Guests open a page on their phones, on the same Wi-Fi as the desk; the games and the creatures show its address and a QR code on the wall.

| Page | What happens on the wall |
|---|---|
| `/touch` | **Touch the wall.** Fingers paint with light, water or sparks, each phone in its own colour. About 90 other shaders of the library also answer. [More](docs/MANUAL.md#touch-the-wall-paint-with-light-from-a-phone) |
| `/game` | **Games on the wall.** Window Breaker, Building Pong and Whack the Window, for up to 24 phones, played on the outlines you mapped. [More](docs/MANUAL.md#games-on-the-wall) |
| `/draw` | **Creatures.** Paint a fish, a bird or a monster and send it to an aquarium, a night sky, a jungle or over the show. The operator approves each drawing. [More](docs/MANUAL.md#creatures-the-audience-draws-what-is-on-the-wall) |

They are started from **Play** and never change the show: stopping them brings back what was on. On a Pi 4 at 800 × 600 the touch looks run at 30 fps with three phones, the games at 60 with twenty and the creatures' worlds at 30 or more with 32 drawings. Those phones were simulated.

### What goes out to the projector

Original demos, rendered as-is by the Shader Desk (640 × 360, Mesa EGL):

<p align="center">
  <img src="docs/img/demos.png" alt="The 22 demos, one tile each: Apertura, Audio reactivo, Cénit nocturno, Diffusion Regimes, Dos proyectores, Event Rundown, Flow Ribbons, Generative Studies, Kinetic Type, Marea y cristal, MIDI en directo, Moiré Gratings, Motion Installation, Song Visualizer, Terrain Loops, Trama de cobre, Truchet Connections and more" width="920">
</p>

The first sixteen of the thirty-two post-processing effects applied to the same scene (the feedback and slit-scan effects only show their full character in motion). Each effect compiles its GLSL variant on demand, and at zero the original output pass is used:

<p align="center">
  <img src="docs/img/effects.png" alt="No effect plus the sixteen post-processing effects on the same scene: bloom, aberration, kaleidoscope, pixelate, feedback, feedback warp, slit scan, vignette, grain, ink edges, screen print, stipple, crosshatch, duotone, thermal and pixel sort" width="920">
</p>

## Features

- **Shadertoy shaders** in `mainImage` format, compiled for OpenGL ES 3.0 and selectable from the Library. With `//!` directives a shader declares multi-pass buffers (including feedback) and `iChannel0..3` channels backed by a texture, video or buffer.
- **Decks A and B** with a mix control (`mix`) and a blend mode (normal, add, screen, multiply, plus the alpha blends `over`, `mask` and `maskluma`). Each deck is a source: shader (`neon`), image or video (`texture`), live capture (`live`), animated sprite (`sprite`), 3D object (`object`) or 3D text (`text`).
- **Animated masks and sprites.** 38 looping alpha sprite sheets (DJs, footballers, a presenter, dancers, neon effects…) written by an LLM as small Pillow scripts in `live/shaderdesk/sprite_gens/` and baked by `make_sprites.py`. Play one in the `sprite` deck, composite it with `over`, or use it as a moving `mask` over the other deck.
- **Video loops, cue points and key.** Videos and captures take an in/out loop region (`vin`, `vout`), a jump position (`vpos`), a restart pulse (`vrestart`) and a freeze (`vhold`), so a MIDI note or CC can trigger a hot cue with a `set vpos 0.5` rule. Images, videos and USB captures can also be chroma-keyed or luma-keyed (`key`, `key_*`), which gives them alpha for the `over` and `mask` blends.
- **Demoscene shaders.** 34 classic effects (Kefrens bars, shadebobs, voxel landscape, Mode-7 floor, dot sphere, twister, rotozoomer, hyperspace starfield, bump mapping, raycaster corridor, metaballs, copper bars, glenz vectors, dot tunnel…), each with four `mando1..4` knobs.
- **3D object layer.** 46 OBJ models (torus, knots, supershape, terrain, Platonic solids, DNA, Möbius strip, lattice tower, the public-domain Spot the cow, Bob, Blub, the oloid, an abstract city… and 18 CC0 scans from Poly Haven: busts, statues, vases, a candelabra, a microscope…) with 16 materials: CC0 photographic textures, chrome, hologram, obsidian, **wireframe** (edges with hidden lines) and **X-ray** (full structure). Auto-rotation, pulse and lighting.
- **Extruded 3D text** from the title (up to 24 characters) with adjustable depth, automatically fitted to the screen. Twelve typefaces, including several demoscene and arcade styles (OFL).
- **Event triggers.** Rules that, on a condition over any source (edge, threshold or every N pulses), change a parameter, the shader, the image, the object or the text.
- **Launchpad Mini, plug and play.** Looks, held effects, colour, speed and autopilot come mapped, with the lights following. An 8×8 grid editor in the frontend turns each pad into a momentary or toggle switch, a ± step, a set-value button, a scene launcher, or part of a slider made from a row of pads. The pad LEDs mirror the state (Mini MK3 and older Mini). [Configure it](docs/MANUAL.md#launchpad-pads)
- **Finding the desk.** The output shows the desk's addresses in a corner panel after boot (and on demand from Devices), and `live/deploy/hotspot.sh` sets up a Wi-Fi hotspot at `10.42.0.1` for venues without a network. The panel also shows the `kshow.local` name and, with the optional `qrcode` package, a QR code; `live/deploy/optimize.sh` tunes the Pi for shows. [Connection banner and hotspot](docs/MANUAL.md#finding-the-desk-connection-banner-and-hotspot)
- **Links and quick links.** One tap links a source to a control (Bass to Level, Beat to Pulse...), or press Learn and move a knob. Any source can be linked to any numeric parameter, with an editable low-high range.
- **Set up a facade from a phone.** `/facade` lights four marks on the building, finds windows, doors and signs in one photo and fits a ready look to them, in about two minutes. [How it works](docs/MANUAL.md#set-up-a-facade-from-your-phone)
- **Living walls.** Twelve shaders that know where the mapped openings are: rain that parts over the windows, fire that climbs out of them, ivy, bricks, cracks... [The list](docs/MANUAL.md#living-wall)
- **Get the show ready.** One button goes through every scene before the audience arrives, so that nothing freezes the first time, and lists missing files, inputs that are off and slow scenes. [More](docs/MANUAL.md#get-the-show-ready)
- **Text and logo on top.** A line, a ticker or a logo over whatever is playing, placed with a finger and saved with the scene. [More](docs/MANUAL.md#text-and-logo-on-screen)
- **Camera.** A webcam, or a camera into the HDMI capture stick, puts people on the wall: cut out from a green cloth or from the learnt background of the room, in 47 looks from hologram and fire to letters that rest on their shoulders. [More](docs/MANUAL.md#camera-people-on-the-wall)
- **Amiga.** The Amiga panel plays the live effects of DemoConfig on a real or emulated Amiga and links its controls to the music. [More](docs/MANUAL.md#amiga)
- **Play.** The first page: 40 ready looks in five moods, eight more that follow your mapped outlines, effects you hold with a finger, reaction to music and an autopilot that can start by itself when the Pi is switched on. It never edits the show.
- **Create event checklist.** A guided checklist (name, check the projector, choose where to project, pick looks, animate, save) from an empty show to a saved project; the other panels stay in the rail, and **+ Advanced** adds the rest.
- **Animate any control.** The Animate dialog turns a control into a timeline track with a style (fade, pulse, wave, steps, random...), a preview and a continuous option. **Ctrl K** searches controls, panels and actions.
- **Nine interface styles.** The Appearance drawer changes the style, density, font and text size of the desk in each browser, from a compact condensed layout to a light one for daytime set-up.
- **Audio presets.** Aurora, 3D pulse, Oscilloscope, Warp Drive, Twister Bands, Bob Pulse, Spectrum Bands, Pulsar Ridges and Pulsar Wormhole react to live audio from the Library. [Set up the input](docs/MANUAL.md#audio-presets)
- **Timeline.** Tracks with linear or step keyframes; controller moves can be recorded to tracks with optional BPM quantization.
- **Scenes and cues.** Save the visible configuration as a scene, with a fade, and organize a cue list triggered by pads, buttons, MIDI or audio. Demos start with their first cue.
- **Perform mode.** Locks the editing panels during the event. The master blackout, transport and deck controls stay at hand, with keyboard shortcuts and 30 undo and redo steps.
- **Musical clock.** Manual BPM, audio-detected BPM or *Tap tempo*; `clock.beat` and `clock.bar` pulses, four oscillators (`lfo.1` to `lfo.4`) and actions quantized to "next beat".
- **Post-processing.** Thirty-two effects (glow, chromatic aberration, kaleidoscope, pixelate, trail, vignette, grain, Ink Edges, Screen Print, Stipple, Crosshatch, Duotone, Thermal, Pixel Sort, Feedback Warp, Slit Scan, Mirror, Swirl, Ripple, Fluted Glass, Glitch, VHS Tape, CRT Screen, LED Wall, Neon Edges, Blueprint, Posterize, One Bit, Night Vision, Solarize, Hologram and Strobe) that can be linked to any source. The history effects (trail, Feedback Warp, Slit Scan) clear on blackout. Each GLSL variant compiles on demand with an LRU cache to protect the Pi's memory.
- **Adaptive performance.** The desk measures fps and, in automatic mode, lowers or raises the internal resolution and MSAA with hysteresis to hold 25 fps. It includes a server-less benchmark (`--bench`).
- **MP4 clips and running orders.** Upload an MP4 or paste a direct HTTPS link in Library. Play it once, loop a trimmed section or mix it with a shader. Imported files stay on the desk for offline playback. You can also import running orders from the video profile.
- **Preview and Take.** Stage a saved cue on a low-resolution offscreen preview, watch Preview and Live side by side and send it out with *Take*. On a Pi 4 at 640 × 360 the median frame time stayed at about 33 ms live, previewing and previewing while recording (p95 34 to 60 ms).
- **Templates and recipe demos.** Song Visualizer, Live Camera Remix, Event Rundown and Motion Installation, with motion previews, favorites and license filters in the Library. Recipe demos: Diffusion Regimes, Flow Ribbons, Glitch Chain, History Remix, Kinetic Type, Moiré Gratings, Print Lab, Pulsar Night, Terrain Loops and Truchet Connections, with the new `flow_ribbons`, `moire_gratings`, `terrain_loops` and `truchet_connections` shaders.
- **Visual source mapping.** Each link can shape its source with a threshold, attack, release and response curve, and a cue can override the show-wide bindings. Diffusion Garden accepts seed pulses.
- **Song timeline.** Upload a track, play it, place markers that switch scene and lyric during playback, and record takes. [Song rehearsals](docs/MANUAL.md#song-rehearsals-and-events)
- **Recording and export queue.** Record to TS, render a show offline, export a verified loop or a 720 × 1280 vertical cut, with the original and live audio as separate streams. [Offline renders](docs/MANUAL.md#offline-renders-and-portable-shows)
- **Event operation.** Current and next cue, notes, timers, scores, lower thirds, preflight checks, a fallback look and a guest *confidence* display (`/confidence.html`).
- **Venue profiles and portable shows.** Save the output setup per venue and pack a show with its assets into one package (`tools/show_package.py`) to move it to another Pi.
- **External sync.** An Ableton Link bridge and timecode input (LTC/MTC bridge) drive the musical clock and cues. [Link and timecode](docs/MANUAL.md#link-and-timecode)
- **Installations.** Motion and idle scenes, scheduled startup and a fallback look on signal loss, with camera motion as a source. [Motion installations](docs/MANUAL.md#motion-installations)
- **Operator access on the LAN (optional).** Off by default, so anyone on the network can edit. To turn it on, create an empty `<data>/.operator-auth` file (e.g. `touch ~/kuboshow-data/.operator-auth`) and restart the service: you get a token, a 12-hour operator session and an access log, and guests can only read the status.
- **Multi-projector.** Up to four outputs with region, crop, blend ramp, gamma and brightness. Each output's geometry uses an **exact four-corner homography**, a global **keystone** and a **warp mesh** from 3×3 to 9×9 points (Catmull-Rom spline) for curved surfaces. Edit by dragging or with the arrow keys (1 px, Shift = 10 px) and copy the result to other outputs. The overlap of two projectors adds up to unity over a uniform region.
- **Two HDMI outputs on one Pi.** `--dual-drm` shares the scene render and applies warp and blend per output. In the GPU test on the Pi 4, with two 9 × 9 meshes and scaling to 720p, `neon` and `cintas_de_luz` took about 26 ms per frame. The test with two physical projectors is pending. [Startup and settings](docs/MANUAL.md#two-projectors-on-the-same-pi).
- **Live output adjustments.** Link an output's region, crop, blend, corners, gamma or brightness to a MIDI fader, an OSC source or an LFO. The global margins and the horizontal crop interval act on each projector's window. The Projection panel guides black-level and RGB gamma adjustment with black, gray and color charts.
- **Devices from the web.** MIDI, ALSA audio (auto-picks a USB interface), OSC over UDP, gamepad, Art-Net, sACN, ADS1115 knobs and GPIO buttons, with a *Rehearsal* mode to test without hardware. A fresh Pi starts with MIDI, audio, OSC and gamepad already listening; everything is changed from the Devices panel, no keyboard needed.
- **Profile selector** on port 8079 to switch between the video running order and the Shader Desk without a terminal.
- **Starts without a projector.** If the projector is off or not detected at boot, the desk still comes up in preparation mode so the show can be built, and moves onto the projector when it appears. [Starting without a projector](docs/MANUAL.md#starting-without-a-projector)
- **Automatic startup** with a systemd service.
- **Budget designed for the Pi:** 640 × 360 at 25 fps as the target.

## Architecture

<p align="center">
  <img src="docs/img/arquitectura.svg" alt="Architecture: operator, selector, profiles, device hub and output" width="880">
</p>

The selector (`rig.py`) launches one of the two profiles. The Shader Desk (`desk.py`) hosts the device hub and receives the normalized sources from it over HTTP. Output goes through DRM/KMS straight to HDMI, with no desktop.

## Repository layout

```
live/
├── rig.py              profile selector (:8079)
├── server.py           Video profile: running order, MP4, HDMI capture (:8080)
├── stage.py, visuals.py, inputs/, web/   scenes and web desk of the Video profile
├── shaderdesk/         Shader Desk profile (:8090)
│   ├── desk.py         desk server and API
│   ├── renderer.py, output_gl.py, post_gl.py   OpenGL ES renderer (shaderbang + PyOpenGL), output pass and post-processing
│   ├── decks_gl.py, scene_gl.py, effects.py, quality.py   GPU decks and scene, effects and adaptive quality
│   ├── proyeccion.py   four-corner homography, keystone and warp mesh
│   ├── model.py, show.py   parameters, links, timeline and projectors
│   ├── decks.py, decks_texture.py, decks_object.py, decks_text.py   A/B decks, image and video, 3D objects and text
│   ├── texto3d.py, make_font.py   3D text triangulation and font
│   ├── catalog.py, triggers.py    asset catalog and //! directives, triggers
│   ├── instant.py, show_instant.py   Play: looks, held effects and autopilot
│   ├── touch.py, game_*.py, creatures*.py   what the phones of the audience do on the wall
│   ├── facade_kits.py, contour_field.py   ready looks for facades, shaders that see the outlines
│   ├── prepare.py, amiga.py   Get the show ready, link to an Amiga
│   ├── hub.py, hubctl.py   MIDI, audio, OSC and GPIO (and their MIDI/OSC feedback), and web management
│   ├── feedback.py         MIDI/OSC encoding and change detection for the hub feedback
│   ├── recorder.py         controller recording: simplification, quantization and merging into tracks
│   ├── binding_response.py threshold, attack, release and curve for linked sources
│   ├── stage_preview.py, stage_preview_gl.py   staged cue preview (Preview and Take)
│   ├── song_library.py, song_analysis.py, song_timeline.py   song upload, analysis and markers
│   ├── export_jobs.py, render_export.py   recording and export queue, offline render
│   ├── event_settings.py, venue_profiles.py, portable_show.py   event operation, venues, show packages
│   ├── link_bridge.py, timecode.py, timecode_bridge.py   Ableton Link and timecode sync
│   ├── installation.py, camera_motion.py   unattended installations and camera motion
│   ├── confidence.html     guest confidence display
│   ├── ui/             interface panels
│   ├── shaders/        607 shaders (cited Shadertoy ones, imported batches under CC BY-NC-SA and KuboShow originals)
│   ├── demos/, assets/ demos, textures, video, OBJ objects and the 3D text font
│   └── tools/          glcheck, glrender, gldecks, globject, glchannels, gltext and glproyeccion (checks on Mesa); tutorial/ records the videos
└── deploy/             installer and systemd service template
shows/                  complete shows for events, demos and a real Amiga, with their build scripts
```

## Quick start

### Rehearsal on a PC, without GPU or hardware

```bash
cd live
python3 shaderdesk/desk.py --headless --port 8090 --simulate
# open http://127.0.0.1:8090
```

`--headless` starts the desk and its API without rendering. With `--simulate`, simulated MIDI and audio sources appear so you can test the links.

### Installation on the Raspberry Pi

Copy the `live/` folder to the Pi (Raspberry Pi OS Lite with KMS enabled, Python 3.11 or later) and, from inside `live/`:

```bash
sudo apt install git gcc pkg-config python3-dev python3-venv libdrm-dev libgbm-dev libegl-dev libgles-dev libevdev2 mpv alsa-utils
python3 -m venv "$HOME/kuboshow-shader"
"$HOME/kuboshow-shader/bin/pip" install PyOpenGL Pillow 'git+https://github.com/astefanutti/shaderbang.git@22db88a5e54a3a7788ff56f26504a234de35d18d'

bash deploy/install.sh --venv "$HOME/kuboshow-shader"   # initial profile: shader; --start video for the running order; --mode 800x600 for the 800 x 600 projector
journalctl -u kuboshow -f                               # logs
```

`mpv` is for the video running order and `alsa-utils` for MIDI (`aseqdump`) and audio (`arecord`). The installer creates and enables `kuboshow.service`, adds the user to the `video`, `render`, `audio`, `input` and `gpio` groups, and leaves the selector at `http://PI-IP:8079`. If it adds groups, reboot the Pi once. The output resolution (`--mode`, default 1280x720) is written into the unit, so after changing it re-run the installer and then `sudo systemctl daemon-reload && sudo systemctl restart kuboshow`; check with `tr '\0' ' ' < /proc/$(systemctl show -p MainPID --value kuboshow)/cmdline`. From there, profile, devices and running orders are managed on the web.

## Ready-made shows

[`shows/`](shows/README.md) holds the shows made for a real wall: a Christmas megademo, DJ sets, a speaker, a children's show, a facade, a full-screen demo and one that explains how it all works. It also has **Amiga Live**: a real Amiga that plays games and demos for hours, leads the scenes of the desk and shows on its own screen what the guests write on their phones.

<p align="center"><img src="docs/img/amiga-live.jpg" alt="Amiga Live: a guest's message in giant letters, in a Shell window, two Amiga screens at once and the page of the guests" width="920"></p>

## Linkable sources

| Source | What it is |
|---|---|
| `midi.cc.CHANNEL.N` | MIDI knob or fader (control change) |
| `midi.note.CHANNEL.N` | MIDI note or pad |
| `midi.pitch.CHANNEL` | Pitch wheel |
| `audio.rms`, `audio.level` | Signal level |
| `audio.bass`, `audio.mid`, `audio.high` | Energy per band |
| `audio.b1` … `audio.b8` | Eight octave bands, 40 Hz to 10 kHz, auto-gained and smoothed |
| `audio.o1` … `audio.o8` | Onset envelope of each octave band (jumps to 1 on a hit, then decays) |
| `audio.beat`, `audio.bpm` | Detected beat and tempo |
| `osc.<path>` | OSC messages over UDP |
| `gpio.N` | Button on BCM pin N |
| `pad.a.N`, `pad.b.N` | Gamepad axis N (0–15) or button N (0–31), USB or Bluetooth (`hub.py --joystick`) |
| `dmx.N` | Channel N (1–512) of an Art-Net or sACN universe (`hub.py --artnet U` / `--sacn U`) |
| `adc.N` | Knob or fader N (0–3) wired to an ADS1115 over I2C (`hub.py --adc`) |

### More ways to control parameters from a Pi

| Controller | How it connects | Notes |
|---|---|---|
| BLE MIDI controller (Bluetooth) | Pair with `bluetoothctl`; BlueZ exposes it as an ALSA MIDI port, then run `hub.py --midi` | Needs a BlueZ build with MIDI support (or BlueALSA built with `--enable-midi`); check `aconnect -l` |
| USB MIDI knobs, pads, faders | Plug in, `hub.py --midi` | A Raspberry Pi Pico running CircuitPython or an Arduino with USB MIDI turns any pot or encoder into this |
| Bluetooth or USB gamepad | Pair with `bluetoothctl`, then `hub.py --joystick` | Uses the kernel joystick API (`/dev/input/js*`), no extra packages; reconnects by itself |
| Phone or tablet apps (TouchOSC, Sensors2OSC, GyrOSC) | OSC over Wi-Fi to `hub.py --osc 9000` | Motion sensors arrive as `osc.accelerometer.x` and similar; browsers block motion sensors on plain HTTP, so use an OSC app |
| Lighting desk, QLC+, Resolume, Chamsys | Art-Net or sACN to `hub.py --artnet 0` / `--sacn 1` | One universe per hub flag; only changed channels are sent |
| Potentiometers and faders wired to the Pi | ADS1115 on I2C, `hub.py --adc` | Enable I2C in `raspi-config`; the ADS1115 sits at address 0x48 (`--adc 1:0x49` for others). Not yet tested on real hardware |

### Control from an AI agent (MCP)

`live/shaderdesk/mcp_server.py` is an MCP server over stdio, with no dependencies beyond Python 3. It drives the desk through its HTTP API, so it can run on any machine that reaches the desk. It gives an agent tools to read the show status, search shaders, set parameters, run the transport and scenes, edit projection zones (mode, shader, level, outline style), inject MIDI, audio or OSC values, and call any other `/api/` route. To add it to Claude Code:

```
claude mcp add kuboshow -- python3 /path/to/live/shaderdesk/mcp_server.py --url http://kshow.local:8090
```

When operator access is on, pass `--token-file <data>/.operator-token` or set `KUBOSHOW_OPERATOR_TOKEN`.

The desk also serves the same tools itself, with nothing to install on the agent's side:

| Endpoint | Use |
|---|---|
| `GET /api/agent` | Tool catalog with JSON Schemas, in MCP form and as OpenAI function-calling `tools` |
| `POST /api/agent/<tool>` | Run one tool; the JSON body holds its arguments (`{}` or empty for none). Returns `{"result": ...}`, or `{"error": ...}` with 400, 404 or 500 |
| `POST /mcp` | MCP over HTTP (JSON-RPC, JSON replies, no event stream): `claude mcp add --transport http kuboshow http://kshow.local:8090/mcp` |

For example, `curl -X POST http://kshow.local:8090/api/agent/update_zone -d '{"zone": "Door", "patch": {"outline": {"style": "trace", "hold": 0.3}}}'`. With operator access on, send `Authorization: Bearer <token>`. Cross-site browser requests are refused.

## Shaders and licenses

The Library lists the shaders that sustained at least **25 fps** on a Raspberry Pi 4, with DRM/KMS on `HDMI-A-1`, measured at **1280 × 720 and 60 Hz** (525 shaders). A desk started with `--mode 800x600` uses its own log, [`drm_800x600.json`](live/shaderdesk/shaders/drm_800x600.json), which adds the 30 shaders that only reach 25 fps at that smaller size (555 in total). The measurement uses 100 % internal resolution, manual quality and a single deck with default parameters and no caption. After warm-up, the meter checks two consecutive windows of 18 frame intervals. The card shows the lower of the two windows. The second deck, post-processing and projection settings can change the frame rate.

The [`drm_720p60.json`](live/shaderdesk/shaders/drm_720p60.json) log stores the result and the fingerprint of each approved source. Pre-existing shaders that fell outside the Library are kept so saved projects and demos still open. To repeat the measurement with the DRM output free, run this on the Pi:

```bash
~/kuboshow-shader/bin/python live/shaderdesk/tools/medir_drm_lote.py \
  live/shaderdesk/shaders /tmp/kuboshow-drm.jsonl \
  --device /dev/dri/by-path/platform-gpu-card   # add --mode 800x600 for the 800 × 600 projector
```

See the two Library lists: [One HDMI at 25 fps or more](docs/mediciones/shaders-un-hdmi.csv) · [Two projectors, GPU budget](docs/mediciones/shaders-dos-proyectores-gpu.csv).

The new import keeps the title, author, original link and license in each `.glsl`. It comes from the [Shaders21k archive](https://github.com/mbaradad/shaders21k), [Shadereval-inputs](https://huggingface.co/datasets/Vipitis/Shadereval-inputs) and the collections by [Reinder Nijhoff](https://github.com/reindernijhoff/shadertoy) and [Chromaney](https://github.com/Chromaney/ShaderToys). Shaders under CC BY-NC-SA licenses are for non-commercial use only. [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

The previous batch of 190 shaders, from `seanmemery/shader_dataset`, keeps its origin header and its four controls (`mando1..4`).

A second batch of 60 shaders, also from `seanmemery/shader_dataset`, follows the same rules: origin header, four controls (`mando1..4`), CC BY-NC-SA 3.0 (the Shadertoy default) and private research use only. They were selected from 43,482 candidates, compile under Mesa and cost at most about 14 ms at 640x360 (and 30 ms at 800x600) on the Raspberry Pi 4 (V3D), measured with `tools/medir_lote.py`. At 1280x720 on DRM, 51 of the 60 hold 25 fps and are in the Library (525 shaders in total). The other 9 (`fractal_kaleidoscope`, `hyperbolic_poincare`, `led_matrix_circles`, `palette_kaleido_lace`, `random_circle_blobs`, `refractive_rays`, `submarine_underwater`, `turbulent_marble_swirl`, `turing_color_cells`) stay out of the Library but run if you load them by name.

KuboShow's original shaders are GPL-3.0-only unless they already carry a separately declared license; existing license notices remain in effect. `eco_cromatico` uses feedback buffers and `refraccion_circuitos` shows textures as a channel. The original backgrounds are used in demos with tempo and cues.

Open **Library → Demos → Generative studies** for Magnetic Etching, Diffusion Garden and a cue that applies Ink Edges and Screen Print. [Controls and inspiration](docs/MANUAL.md#generative-studies).

The renderer builds on [shaderbang](https://github.com/astefanutti/shaderbang), MIT licensed. The 3D text offers twelve typefaces; each keeps its license text (DejaVu, SIL OFL…) in `live/shaderdesk/assets/fonts/`. The project generates nineteen of the 3D models (`make_models.py`, MIT); nine come from Keenan Crane's repository and eighteen from Poly Haven, decimated to about 5000 triangles (all CC0; credits in `live/shaderdesk/assets/models/CREDITOS.txt`). The project generates the ten neon emblems in `assets/` (helm, anchor, lighthouse, compass rose, projector, retro sun…) with `live/shaderdesk/make_emblemas.py` (MIT), and they serve as deck images or shader channels. The material textures come from [Poly Haven](https://polyhaven.com) (CC0); their attribution is in `live/shaderdesk/assets/TEXTURAS-CC0.txt`.

### License scope

KuboShow Live's own code is licensed under the **GNU General Public License, version 3 (GPL-3.0-only)**; see [LICENSE](LICENSE). Files already carrying a separate explicit license retain that license.

Third-party contributions, dependencies, imported shaders, fonts, textures, models, and media retain their respective original licenses and attribution requirements. The GPL notice for KuboShow Live does not relicense third-party material, remove existing restrictions, or grant rights to material without a declared license. In particular, do not use CC BY-NC-SA shaders commercially; select assets whose individual licenses permit your intended use. Keep the corresponding copyright, attribution, and license notices when redistributing them.

### Projection geometry

**Zone timelines** schedule independent acts on each contour. The **Christmas Eve** demo combines Santa's sleigh, a bedroom, and a snowy city in a 36-second show. Acts support timed fades, motion keys, built-in artwork, catalogue shaders, images, and MP4 clips. [Create and edit zone acts](docs/MANUAL.md#zone-timelines)

Save named mapping templates, rehearse each contour with a numbered projector chart, and switch content with direct crossfades. **Neon stage** includes a cube, floor, and three synchronized GO cues for a live run-through. [Projection setup and rehearsal](docs/MANUAL.md#rehearse-a-single-zone)

**Photo mapping.** Project a numbered frame, align a local reference photo and trace surfaces or masks by colour. Fine-tune edges at 8× zoom and place library media on the canvas. Try **Prism Hall** for a scene across five panels with a moving outline and staggered pulses. [Map a venue from a photo](docs/MANUAL.md#map-a-venue-from-a-photo)

**Projection → Zones** maps multiple closed contours on one projector. Trace a wall, a triangular roof, or an irregular door in the browser, then assign built-in colors and effects, a region of the live scene, or a dark mask. Time each zone with brightness keyframes on the show playhead. Load **Facade Mapping** from **Library → Demos** to see an example. [Zone setup and animation](docs/MANUAL.md#projection-zones)

![Projection geometry: uncorrected, four corners, keystone, mesh, wall at 30° and wall at 30° with a cylinder](docs/img/projection-geometry.png)

The same test grid rendered with Mesa in six configurations. The bottom row corrects a 30° wall and a 30° wall with a cylindrical column; the maximum error measured against the ideal grid is about 2 content pixels at 640 × 360 (`tools/glproyeccion.py`).

![Projection panel in mesh mode](docs/img/projection-mesh.png)

## Status and roadmap

Project in development. What has been verified and what has not:

**Verified in development (PC with Mesa):** 1493 unit tests without a GPU, 328 tests of the UI logic, the `tools/test_gpu.sh` suite (compilation, crop, blend, decks, channels, object, text, scenes, post-processing, quality, clips and projection), the full desk in Chromium (all panels and the mobile view), rendering of crop, blend, four-corner homography, keystone and warp mesh (pixel tests against a 30° wall and a cylinder), of the A/B decks, of textures and buffers as channels, of the 3D object and of the 3D text on OpenGL ES 3.2, and startup of the selector with the simulated hub.

**Verified on the Raspberry Pi 4:**

- DRM/KMS output over HDMI at 1280 × 720 and 60 Hz. The Library only lists shaders that held 25 fps there: 442 measured, the rest kept so saved projects still open.
- The `kuboshow` systemd service starts the selector, the desk and the device hub on boot. The hub starts by itself with MIDI, ALSA audio (it picks the USB interface, not the HDMI capture card), OSC on port 9000 and the gamepad, and keeps that setup in `hub.json`.
- Staged preview at 640 × 360, offscreen, with the HDMI service running: median frame time 33.3 ms live, 32.9 ms previewing and 33.9 ms previewing while recording; p95 33.5, 36.2 and 60.2 ms. *Take* completed during recording. This covers one light shader and one output.
- Audio capture from the USB interface delivers samples. The warp mesh LUT costs about +0.5 to 0.9 ms over the output shader (neon with a 9 × 9 mesh: 8.2 ms against 18.0 ms for the per-point inverse); with node offsets up to about 0.10 the LUT error is under 0.5 px.

- A 30-minute soak at 1280 × 720 with all 22 demos, sixteen effects, Layers, XY Morph and scenes: desk RSS 156 to 160 MB with no growth, at least 507 MB of the 905 MB free, 47 to 52 °C, no throttling, no API errors, and the 833 unit tests pass on the Pi. Several heavy demos and effects fall under 25 fps at 720p. See [docs/PI_1GB.md](docs/PI_1GB.md).

- Phones of the audience, at 800 × 600 and simulated: Light Paint at 30 fps with three phones and 20 to 26 with ten; the games at 60 with twenty; the creatures' worlds at 30 or more with 32 drawings, and 20 when they fly over a heavy scene. The first time a world is started the picture stands still for up to 1.3 s.
- A whole night (12 hours) of scenes changed by a real Amiga through a USB capture stick, at 33 fps in every hour and 210 MB of memory. An earlier version had dropped to 20 fps after eight hours; the cause was not found. The Amiga ran 605 programs in 10 h 45 min. It ended when a demo damaged the memory of the Amiga; that is corrected. See [`shows/`](shows/README.md#tested).

**Pending or limited:**

- **A real audience.** The pages for guests and the photo of `/facade` have not been used with real phones on a real building.
- **Guests and the desk.** With operator access off, which is the default, a guest who follows the QR code can also open the desk itself. With it on, `/draw`, `/game` and `/touch` ask for the operator's code. There is no "guests only" mode yet.
- **Scene changes** can hold the picture for about 0.3 s.
- **Real signals.** The audio interface has only been captured in silence, so the octave bands, onsets, beat detection and the audio presets have not been heard with music on the Pi. MIDI notes and CCs, the gamepad, Art-Net, sACN and the ADS1115 knobs have not been tested with real devices. MIDI feedback (`--midi-out`) has only been tested with simulated outputs and OSC feedback (`--osc-out`) over local UDP.
- **Two projectors.** `--dual-drm` is measured on the GPU only (about 26 ms per frame with two 9 × 9 meshes at 720p). The test with two physical projectors, optical continuity of the blend and the black-level and RGB ramps are still to be done; those ramps were checked with pixels on Mesa.
- **Cost of heavy content on the Pi.** Several passes, MSAA, long 3D text, the 3D object layer, history effects (trail, Feedback Warp, Slit Scan) and multi-pass buffers can drop below 25 fps; only a few have been measured. Live video input (HDMI or V4L2) as a channel is documented but not implemented.
- **Panels.** The deck, object, trigger, channel, Devices, Event, Song and Scenes panels have been reviewed with Chromium screenshots and unit tests, not with long interactive use on a phone during a real event.
- **New event features.** Song timeline, export queue, offline render, portable show packages, the Ableton Link and timecode bridges, installation mode and the guest confidence display are covered by unit tests; the bridges and installation fallback have not been exercised against real Link peers, timecode sources or a real signal loss.
- **Several Pis.** Synchronization between Pis (`peer.py`) is written but not connected to the desk.
- **Security.** Operator access is off by default, so anyone on the network can edit and project. When it is turned on it protects editing and projection control with a token and a 12-hour session, but traffic is plain HTTP and guests can still read the status. Use it on an isolated event network.

<!-- o3chords: the nine notes -->
## One note of a chord

Every project at [o3chords.com](https://o3chords.com/) is a note, and three notes make a chord. KuboShow is the G of G major.

| Chord | | | |
|---|---|---|---|
| **C major** | **C** · [o3Chords](https://o3chords.com/)<br>a chord instrument you build | **E** · [rpi-audio](https://o3chords.com/rpi-audio/)<br>a USB audio box on a Raspberry Pi 5 | **G** · [zero-synth](https://o3chords.com/zero-synth/)<br>a synth on a Raspberry Pi Zero |
| **F major** | **F** · [track3r-os](https://o3chords.com/track3r-os/)<br>firmware for the Polyend Tracker | **A** · [o3-303](https://o3chords.com/o3-303/)<br>the Tracker as an acid bass machine | **C** · [o3-voc03er](https://o3chords.com/o3-voc03er/)<br>the Tracker as a vocoder |
| **G major** | **B** · [o3-sdk](https://o3chords.com/o3-sdk/)<br>the kit to write your own | **D** · [ScratchTJ](https://o3chords.com/scratchtj/)<br>a scratch deck you can print | **G** · **KuboShow**<br>live visuals and projection mapping |

## Credits

- KuboShow, the original video-mapping tool that gives the project its name.
- [shaderbang](https://github.com/astefanutti/shaderbang) (MIT), the base of the renderer.
- The authors of the [Shadertoy](https://www.shadertoy.com/) shaders cited above.

---

<div align="center">
<sub>Made for live projection on modest hardware.</sub>
</div>
