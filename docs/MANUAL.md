# KuboShow Live: manual

Usage and installation manual. The project presentation is in the [README](../README.md). Commands are run from the `live/` folder.

Web-based desk for preparing an event and launching video or generated scenes on a Raspberry Pi 4 with 1 GB. The projector connects via HDMI to the Pi. The operator can close the browser or switch devices while playback continues.

Prefer to watch? The [video tutorial](../README.md#video-tutorial) goes through every panel in eleven short chapters.

## Quick start: your first show in five steps

With the Pi on and the projector connected, open the selector at `http://PI-IP:8079` and press **Open the desk** (or go straight to `http://PI-IP:8090`). The desk opens on **Play**, for a picture in one tap (see the next section). To build your own show, open **Create event**, a checklist that follows the steps below. A step ticks itself off when the show has what it needs, and the next one opens (the looks step stays open so you can add more scenes; press its **Next: …** button when you are done). Each open step has a **Next: …** button (**Skip to: …** while it is not done), finished steps fold into a one-line summary, and **?** opens help at any time. If the projector is off, the desk still works in preparation mode: see *Starting without a projector* below.

1. **Name the event.** Type a name and press **Start new event**. To keep what is already on screen and only change the name, press **Rename current show**. If the show already has content, **Start new event** asks for a second tap (**Tap again to clear the current show**).
2. **Check the projector.** Press **▦ Show test pattern** and look at the wall: the grid should reach every edge and the squares should look square. If it does, press **It fills the screen: looks right**. If not, press **It does not: fix corners in Projection** and drag the four corners until it fits (see *Projection geometry*).
3. **Choose where to project.** Press **Project on the whole screen, no zones** to use the whole picture. To light only some surfaces (a door, a window, a cube), press **Draw zones**; if the venue was mapped before, press **Apply "name"** next to its saved mapping.
4. **Choose looks.** Search the thumbnails, tap one to put it on the output, type a scene name and a fade, and press **Save as scene**. Every scene becomes a cue in the running order. Repeat for each look you want.
5. **Save and perform.** Type a project name and press **Save project**, then **Start Perform mode**. Perform locks the editing panels so nothing changes by accident; the **● LIVE** button (or the **B** key) blacks the output out at once.

Between steps 4 and 5 there is an optional step, **Animate over time (optional)**: press **Animate a control…** to make a colour drift or a level swell, or **Skip, no animation**. The choices "looks right", "no zones" and "skip" are remembered in this browser; **Reset checklist** forgets them. In Perform mode the checklist is read-only. Every step has a finer-grained panel in the left bar if you need more control, described in the sections below.

![Create event: the first steps done and the grid of looks open](img/create-event.png)

## Play: a picture on the wall in one tap

**Play** is the page the desk opens on. Nothing has to be built first, and nothing you do here changes your show.

- **Looks.** Pick a mood (Party, Chill, Cosmos, Retro, Organic) and tap one of its eight looks. It fades in on every surface you have mapped; masks and frames stay. If the show has zones, **Your walls** adds eight looks that draw around their outlines. A show with scenes opens on **My scenes**: its scenes in cue order, and **Next scene** (on a phone, **GO** in the bar at the bottom). A scene that misses a clip, picture or shader says which file, here and on **Scenes**.
- **Autopilot.** The desk changes the look by itself, also with the browser closed. Below you choose how often and with which mood. Blackout and Freeze make it wait. Launching a scene, opening a project or picking a shader stops it.
- **Hold for effects.** Eight effects that last while you press them, several at once if you like. A held effect lets go by itself after 15 seconds, in case the phone goes away. Flash and Strobe stay below three flashes per second.
- **Moves with music.** With sound in the hub (**Devices → Audio**) the bass drives light and speed and the beat splits the colours. Without a microphone, **Tap the beat** does the same at your tempo.
- **Back to my show** returns to what was on before the first look. **Keep as a scene** adds the look on the wall, with your colour and speed, to the show.
- **When switched on, the desk** *carries on where it was* or *starts the autopilot*. Started by `rig.py` (the installed service) with no show to carry on with, it starts the autopilot, so powering the Pi and the projector is enough to have a picture. By hand, add `--autoplay` to `desk.py`.
- **On the phone**, "Add to Home screen" in the browser menu opens the desk like an app.

Keys: **1**–**8** looks, **A S D F G H J K** hold the effects, **N** next, **R** surprise, **P** autopilot, **T** tap.

![Play: the picture on the wall, the autopilot, the looks of a mood and the effects](img/play.png)

The 40 looks of the five moods use shaders measured at 29 fps or more on a Pi 4 at 800x600. Over HTTP: `GET /api/play` lists looks, moods and effects, and `POST /api/play` takes the commands described at the top of `live/shaderdesk/instant.py`, for example `{"action": "look", "id": "cosmos_3"}`.

## Touch the wall: paint with light from a phone

Tap **Touch the wall** on the picture in Play, or open `http://<desk>:<port>/touch` on a phone (with operator access on, the same token as the rest of the desk). The dark pad has the shape of the picture: up to eight fingers, from several phones at once, each phone in its own colour (tap the dot to change it). **Clear** wipes what is painted, for everybody. A phone on its side gets a bigger pad.

The row of looks below the pad answers to touch and goes on the wall with one tap (**Undo** puts back what was there):

- **Light Paint**: strokes of coloured light that glow, drift upwards and are gone in about 8 s.
- **Splash**: ripples and wakes on a lit pool.
- **Sparkler**: sparks fly from the finger.
- **Ripple rings**, **Whirls**, **Spiral**: patterns that follow the first finger.

After 20 s without a finger, a "ghost" draws slow curves in Light Paint, Splash and Sparkler, so the scene also works on its own. When the picture on the wall does not answer to touch, or a game or a creatures' world hides it, the page says so and offers one that does.

Any other shader that reads the mouse (`iMouse`, about 90 in the library) answers too, also in a scene, a layer or a zone of your own show. Touching is live only: it is not an edit, not saved, and nothing changes until somebody touches.

**Where a finger lands.** The pad is the whole output picture. A zone shows the whole picture (or the zone's own shader) stretched into its shape, so the mark appears at the same relative place inside each zone, not at the same place of the wall. Without zones it lands where you point, also with output margins (keystone and mesh corrections are ignored).

**For shader writers.** `iMouse` has Shadertoy's meaning and follows the finger that has been down longest. For all of them, declare `uniform vec4 iTouch[8];` (x, y in pixels from the bottom left, pressure 0..1, hue of that phone) and, for unbroken strokes, `uniform vec2 iTouchFrom[8];` (where each was on the frame before). Buffers of a shader that uses `iTouch` are emptied by **Clear**.

Over HTTP: `POST /api/touch {"who": "ab12", "hue": 0.9, "points": [{"id": 0, "x": 0.5, "y": 0.5, "down": true}]}` with x, y from 0 to 1 from the top left, about 20 times a second while a finger is down (a silent finger is released after 1 s); `{"clear": true}` wipes. `GET /api/touch` says whether the wall answers. On a Pi 4 at 800x600 the three new shaders run at 30 fps with three phones painting; with ten phones at once Light Paint falls to 20-26.

## Games on the wall

The building is the screen and phones are the controllers, after Project Blinkenlights (Berlin, 2001). On **Play**, in **Games on the wall**, choose a game and press **Start game**. **Stop game** brings back exactly what was on the wall; Blackout, launching a scene or a look, or picking another effect does the same. Freeze pauses the game. The games never change your show, and the autopilot and auto-cycle wait while one is on. Games and [creatures](#creatures-the-audience-draws-what-is-on-the-wall) take turns: starting one stops the other, and the drawings are kept for the next time.

- **The windows are your projection zones.** Every zone that is switched on and is not a mask is a window of the game; masks stay dark. A zone around other zones (the whole wall) is left out, and one that reaches to the bottom of the picture (a door) is only scenery. With fewer than three windows the game draws a building of its own.
- **Window Breaker.** Each window takes one to three hits, fewer the more windows there are; it cracks and goes dark. When all are dark the building lights up again and the next level is faster. Up to six paddles, one per colour; more phones share them. Five balls; from four colours there are two balls at once.
- **Building Pong.** Left against right. A team's paddle is where its phones are on average, so a crowd plays together. First to seven. A side without players is played by the desk, so one person can play alone.
- **Whack the Window.** A window lights in a team's colour and the first phone of that team to tap gets it. A tap with nothing lit locks that phone for a moment. Rounds of 45 seconds.
- **Joining.** With nobody playing, the game plays itself and shows a QR code and the address of `/game`; it goes back to that 30 seconds after the last player leaves. Phones must be on the same Wi-Fi as the desk. They tap **Play** once and get a colour; the page is in Spanish or English by the phone's language and takes its place back after the phone has slept. Up to 24 phones.
- **Who may play.** With [operator access](#operator-access-on-the-lan) switched on, a phone needs the operator token like any other page that changes something.

Over HTTP the operator uses `POST /api/game/control` with `{"action": "start", "game": "breaker" | "pong" | "whack"}`, `{"action": "stop"}` or `{"action": "speed", "speed": "slow" | "normal" | "fast"}`. Phones only use `/api/game/join`, `/api/game/input` and `/api/game/leave`. On a Pi 4 at 800x600 the games run at 60 fps, also with 20 phones.

## Creatures: the audience draws what is on the wall

Guests open `/draw` on their phones (the wall shows the address and a QR code now and then), pick a fish, butterfly, bird, jellyfish, monster, rocket or a blank page, paint it with a finger, stick on eyes and a mouth, and press **Send it to the wall**. There it swims, flaps, pulses or hops, and the phone gets a **Make it jump** button. The phone page speaks Spanish or English, following the phone.

On **Play**, the **Drawings** card runs it:

- **Start with** Aquarium, Night sky, Jungle or **Over the wall** (the creatures on top of whatever is being shown). Seven creatures of our own keep the wall company while nobody draws, and leave as guests arrive.
- A new drawing waits on the card with its picture: **Show** or **No**. **Show drawings at once** skips the question; leave it off with an audience you do not know.
- **Clear the wall** takes every drawing away (**Undo** in the notice brings them back). **Keep these drawings** saves them on the desk; otherwise a restart forgets them. Nothing about who drew them is stored.
- **Stop the creatures** gives back exactly what was on the wall. Launching a scene or a look, opening a project or picking a shader also stops a world (**Over the wall** stays). Blackout hides the creatures until it is lifted.

The creatures see the zones of the show: they swim round windows and rest on them, and masked parts stay dark. A phone can send one drawing every 15 seconds and have three on the wall; the wall holds 32. A guest is on the same network as the desk and, as with everything else here, is only kept out of the other pages by operator access (below). With it enabled, `/draw` asks for the access code, and that code also opens the desk: give it only to people you would let operate.

On a Pi 4 at 800x600 the worlds run at 30 fps or more, also with 32 drawings; over the wall it depends on the scene underneath (20 fps with 32 drawings over a heavy one). The first time each world is started the picture stands still for up to 1.3 s.

## Booting on the Raspberry Pi

Copy the `live/` folder to the Pi. Boot Raspberry Pi OS Lite with KMS enabled and the projector on. From a local session on the Pi's console, with access to the DRM device, run the following inside `live/`.

```bash
sudo apt install --no-install-recommends python3 mpv
python3 server.py --mode drm --host 0.0.0.0 --data "$HOME/kuboshow-data"
```

Open `http://PI-IP:8080` on the operator's laptop or mobile. You can check the address with `hostname -I` on the Pi. The desk grants control of the session to devices on that network, so use the production LAN. The default output is **a 1280 × 720 resolution**. To select the projector, check the names shown by `mpv --drm-connector=help` and add, for example, `--connector HDMI-A-1` to the boot command.

## First pass

1. Open **Demo**, select the grid and press **GO**. Check the center, edges, and colors on the projector.
2. Adjust the framing of the project. Save the changes and press **GO** again to apply them.
3. Launch the tunnel or the waves. Each scene has its own tone and speed.
4. To use event material, upload an MP4, add a video-type cue, select the file, and save the project. As a starting point for rehearsal, use H.264 8-bit 4:2:0 at 720p and 25 fps.
5. **Previous** and **Next** cycle through the running order saved when pressing **GO**. You can prepare another running order during the pass. **Blackout** darkens the image and silences the sound, even if you switch cues. Disable it to restore the current cue. **Stop** leaves the output in black.

Projects are saved as JSON, and MP4s are stored in the `media/` subfolder of the directory chosen with `--data`. To transfer an event, copy that entire directory with the server stopped.

## From the original project to the Pi

| Reviewed reference | Decision for this version |
| --- | --- |
| `ShowDriverData`, `ClipData` and `Timeline` | An ordered list of up to 64 cues per project. The operator decides when to advance, and editing remains separate from the live running order. |
| `MediaManagerData` and `entradas libav` | Local MP4 library. A single mpv process plays the active clip in a loop and manages its audio. |
| `PatternData`, `IWarpingEditor` and `ScreenOMData` | Project-specific framing and adjustment card for a physical output. The original also included NURBS deformation, edge blending, and screen management. Shader Desk replaces these with an exact four-corner homography, a global keystone, and a Catmull-Rom deformation mesh (not NURBS); see *Projection Geometry* below. |
| Reference to another project's architecture by the author | Control from another device and native output. The tunnel journey and wave landscape are calculated in real-time using shaders. |

The files mentioned in the table belong to the original KuboShow and are not in this repository. This version's format is proprietary. Importing old projects, simultaneous tracks, genlock, and synchronization of multiple projectors are outside this edition.

## Budget and rehearsal

The desk serves local HTML, CSS, and JavaScript. The Pi runs Python and mpv. Scenes start from a 640 × 360 canvas at 25 fps, and the GPU scales the image to the output. MP4s are written in 64 KiB chunks with a maximum of 512 MiB per file. Runtime is independent of language models.

To test with a screen on a Linux desktop with mpv installed, run the following from `live/`.

```bash
python3 server.py --mode window --data /tmp/kuboshow-ensayo
```

Open `http://127.0.0.1:8080`. To rehearse only the desk and transport, switch to `--mode headless`.

**Pending room test.** With the event's Pi and projector, launch the framing card, a representative MP4, and the two scenes. Check the decoder indication during the clip, HDMI audio, smoothness, blackout, and framing. To observe memory pressure during the pass, use `free -h`, `vmstat 1`, and `ps -C mpv,python3 -o pid,rss,comm`. The controller requests acceleration, and the effective decoder depends on the codec and the installed build. [mpv manual](https://mpv.io/manual/stable/#options-hwdec)

In a 1280 × 720 development rehearsal with Linux x86-64, Xvfb, and mpv 0.37, a memory sample summed **177 MiB** for the server and mpv during the tunnel and **255 MiB** during an H.264 25 fps MP4. PSS distributes shared pages between processes. These figures correspond to those two processes on that device and exclude the rest of the system and the Pi's GPU reserves.

From `live/`, `python3 -m unittest -v` checks the chunked upload, running order transport, and trapezoidal correction range.

## Clips and running orders in the unified Desk

In **Library → Clips and video rundowns**, add a video without changing the live output.

1. Paste a public, direct HTTPS link into **MP4 URL** and press **Import URL**, or choose a **Local file** and press **Upload MP4**. Both accept up to 512 MiB per file. The desk needs internet access only during the download. Wait for the new clip to be selected.
2. Tap a clip in the gallery to select it (see *Browsing clips* below). Keep **Loop clip** on for continuous playback. Turn it off to hold the last frame after one pass. Under **Trim clip**, set start and end as percentages of the file. For example, 25 to 75 plays the middle half. Regions shorter than 0.1 seconds are ignored.
3. Choose **Play clip** for video on deck B at 100% or **Mix clip with shader** for a 50% blend with the shader on deck A. Both start playback at normal speed and leave blackout unchanged. Press **Play clip** again to restart. The Desk panel also has a **Loop clip** switch.

The URL importer saves a local MP4 in the media library. It accepts public HTTPS destinations on port 443 and follows up to three redirects. Video web pages, login prompts, private network addresses and live playlists are unsupported. Use a direct file link or upload the MP4. Duplicate downloads receive numbered names. Only the local filename is stored in the show. The performance pads and zone timelines retain their own timing controls.

To import a running order, choose it under **Video rundown** and press **Import rundown**. Importation preserves order, names, tone, and speed. Translate Tunnel to Neon, Waves to Mercury Tide, and Calibration to Grid. HDMI capture inputs are omitted and available in the classic profile. The Desk uses the opened project's calibration.

The selector shares the `media/` directory between both interfaces. To open the Desk separately with the same library, add `--video-data DIRECTORY` to `desk.py`.

**Loop mode.** With **Loop clip** on, **Loop** jumps from the end back to the start. **Ping-pong** runs forward and then backward without repeating the end frames. **Crossfade loop** dissolves the last moments into the first ones; **Dissolve** sets how long, from 0.1 to 1.5 seconds and never more than half of the loop, and each pass is that much shorter than the clip. Both work on a trimmed region, and the Desk panel has the same controls (**Loop mode**, **Loop dissolve**). Ping-pong keeps the decoded frames in memory, 24 MiB per clip and 48 MiB in all: about 6.8 seconds of a 16:9 clip at 25 fps. A longer region, or a third clip that does not fit, plays as a normal loop and the Desk says why next to the deck status. Crossfade loop needs the Python package `numpy`; without it the clip plays as Loop, also with a notice. Clip pads follow the beat clock and always loop normally, as do clips on projection zones.

**Browsing clips.** The gallery shows a poster and a title for each clip, loads more as you scroll, searches the title, collection and file name, and filters by collection. The selected clip shows its collection, pack, author, licence and source link. **Browse clips** under Projection > Media and the **Clip** button of a video act open the same gallery. A clip with no poster or metadata shows its file name.

**Clip packs.** To describe clips copied to the desk, add `<data>/media/packs/<pack>.json` and, for thumbnails, `<data>/media/posters/<clip name without .mp4>.jpg` (up to 1 MiB each, no symbolic links):

```json
{"name": "My studies", "author": "Ann", "license": "MIT", "url": "https://example.org",
 "clips": {"gs_water_01_waves.mp4": {"title": "Waves", "collection": "Water", "url": "https://example.org/waves"}}}
```

Every field except `clips` is optional. A file that is not valid JSON of this shape is ignored, with a line in the desk log. Changes are picked up the next time the list is loaded.

## Operator access on the LAN

Operator access is off by default: anyone who reaches the desk can edit and project. To turn it on, create an empty `.operator-auth` file in the data directory (for example `touch ~/kuboshow-data/.operator-auth`) and restart the service, or start it with `--token-file`. The application then creates `.operator-token` with 0600 permissions in the data directory. With the selector, both interfaces share the same token. **Access** opens a 12-hour operator session. Guests can check the status. Write requests require a session or `Authorization: Bearer <token>` header. Access attempts and operator actions are logged without request content.

`--token-file` allows specifying a credentials file. To display a QR from a trusted terminal, use the optional `tools/pairing_qr.py` tool with the mobile-accessible URL and the token file. This tool uses the `qrcode` package.

## Finding the desk: connection banner and hotspot

For the first 90 seconds after the desk starts, the output shows a panel in the bottom-left corner with the addresses that open it, for example `Cable http://192.168.1.106:8090` and `Wi-Fi http://192.168.2.229:8090`. Open one of them on the phone or laptop. The panel lists the hotspot address first, then the cable, then Wi-Fi, and skips loopback, link-local and virtual interfaces (Docker, bridges, veth). It is drawn on the first physical output only, after every capture, so it never appears in recordings, the preview image or the feedback history.

- When Avahi is running (it is on Raspberry Pi OS) and the hostname is a plain name, the panel adds a `Name` line such as `http://kshow.local:8090`. It works on phones and laptops that support mDNS and is the address to remember.
- If the optional `qrcode` package is installed (`pip install qrcode`), a QR code for the first address appears at the right of the panel, sized to about a quarter of the screen height so a phone can scan it from a few metres. It encodes only that address, never the `.local` name and never the operator token. Without the package the panel is text only.
- `--banner SECONDS` sets how long it stays after start. `--banner 0` keeps it hidden until switched on.
- **Devices → Connection** lists the same addresses ("Open this desk from a phone or laptop"). **Show the address on the projector for 30 s** puts the panel on the output so the crew can read it; **Hide now** takes it off at once. The 30 seconds is a timer in the browser, so it only hides by itself while that tab stays open. The underlying call is `POST /api/banner {"visible": true}`. Use it before a show to check which address the Pi has.

### Hotspot for venues without a network

`live/deploy/hotspot.sh` creates a NetworkManager access point on `wlan0`. While it is up the Pi answers on `10.42.0.1`, so the desk is `http://10.42.0.1:8090` and the banner shows that address first.

```bash
sudo live/deploy/hotspot.sh --ssid KuboShow     # asks for the password (8 to 63 characters)
sudo nmcli connection up kuboshow-hotspot       # optional: start it now
sudo live/deploy/hotspot.sh --remove            # delete it
```

The connection has a low autoconnect priority, so on boot the Pi joins a known Wi-Fi if one is in range and falls back to the hotspot when none is. One radio cannot be a client and an access point at once: while the hotspot is up the Pi has no Wi-Fi internet, and a cable still works. The password is stored by NetworkManager, not in the repository; it can also come from `KUBOSHOW_HOTSPOT_PASSWORD`. The script has not been run on the Pi yet.

### Tuning the Pi for shows

`live/deploy/optimize.sh` prepares a headless Raspberry Pi to run only the desk:

```bash
sudo live/deploy/optimize.sh --dry-run   # list the steps without changing anything
sudo live/deploy/optimize.sh             # apply, then reboot once
sudo live/deploy/optimize.sh --undo      # put everything back
```

It sets the CPU governor to `performance` at every boot, turns off Wi-Fi power saving, disables the apt, man-db and e2scrub timers and udisks2, disables cloud-init after first boot, and masks `NetworkManager-wait-online` (about 6 s of boot). It leaves Bluetooth (for BLE-MIDI), Avahi, NetworkManager, SSH and the kuboshow service alone. It is safe to run twice. It has been dry-run on the Pi but not applied yet, so its effect on frame rate and boot time is not measured.

## Live and Keyboard Mode

![Perform mode with the editing panels locked, cues and tap tempo at hand](img/perform.png)

**Perform** (top bar) locks the editing panels in that tab, also after a reload. Desk, Scenes, XY Morph, Live Workspace, Clips, Macros and Event stay available, so you keep the deck controls, mixer, color and transport. The master blackout stays visible in the top bar: it reads **● LIVE** with "Press to black out" while the output is live, and **■ BLACKOUT** with "Press to go live" while it is dark. Blackout stops nothing, it only blacks out the output.

**From a phone**, a bar stays at the bottom of **Play** and **Scenes** as soon as there is a cue list, and of every available panel in Perform (above the left bar; with the phone lying down, beside it): **‹** (previous cue), a large **GO ›** that names the next cue, **Auto** on or off with the last interval used, and **Play** / **Pause** when the show has something that moves over time. It runs the same cues as **Scenes**, so both always agree. A second tap while a cue is on its way, or within 0.3 s, is ignored so that a double tap does not skip a cue. At the end of the list the button reads **End of the list**; with a musical launch grid it reads **Queued** until the bar arrives.

**Who is changing the picture.** When something changes it by itself, a strip at the bottom of every page says so, with one button: **Auto · next in 12 s** (Stop), **Autopilot** (Stop), **Timeline 3:30** (Pause), or **Held by scene X** (Resume animation) when a launched scene keeps the timeline from moving its controls; play, stop and seek let go of it too. A look chosen by hand, or blackout, stops auto-cycle and the strip offers **Resume**.

**Clickers.** PageDown, → or ↓ launch the next cue and PageUp, ← or ↑ the previous one, on **Play**, **Scenes** and in Perform, except while typing or on a control that uses the arrows.

While performing, ordinary notices disappear after about two seconds and do not catch taps; error messages stay until dismissed. On a narrow top bar, **Freeze** is a snowflake, outlined in amber while the picture is held.

**Freeze** (next to blackout, and **Freeze output** in the Desk's Global section) holds the current picture on every projector while you keep editing: change shaders, sliders, zones or launch scenes, and nothing moves on the wall until you press it again. The staged preview keeps running. The output monitor and recordings show what the projectors show, the held picture (sound keeps recording). Blackout still works while frozen, and the held picture returns when you release it. If you freeze during a blackout, the first picture after it is the one held. Releasing the freeze cuts to the live output; if a scene is still fading in, the fade starts from the held picture. Like any control, Freeze output can be linked to a pad or input from its **⋯** menu (a note holds the picture while pressed; a Launchpad *Toggle* pad or a trigger can switch it). It is a live switch: it is never saved in a show, and loading a show turns it off.

| Key | What it does |
| --- | --- |
| **B** | Blackout on or off. |
| **Space** | Play or pause (not while a button has the focus). |
| **Alt + 1 … 9** | Open the 1st to 9th panel of the left bar, counting from the top. |
| **Ctrl + K** or **/** | Open the search (see *Built-in help*). |
| **Ctrl + Z**, **Ctrl + Shift + Z** | Undo and redo. The history keeps 30 steps, groups fader movements, and keeps the master blackout as it is when undoing. |
| **?** or **F1** | Open or close the help drawer. |
| **Esc** | Close a dialog, the search or the help. In XY Morph it releases the pad. |
| **Delete** / **Backspace** | Timeline: delete the selected key. |
| **Arrow keys** | Projection: move the selected corner, mesh point or zone vertex, or the whole zone when no vertex is selected (**Shift**: ten times more). XY Morph: move the pad. |
| **[** and **]** | Zone editor: select the previous or next vertex; **Esc** goes back to the whole zone. **Enter** finishes a zone you are drawing. |

Single keys only work while you are not typing in a field.

## Built-in help

The **?** button in the top bar (or the **?** / **F1** key) opens a help drawer on the right. It lists what every panel does, with the panel you are on first, plus the keyboard shortcuts. The drawer follows you as you switch panels, has a search box to filter topics, and closes with **Esc** or the **?** button. In Perform mode it also notes which panels are locked. The text lives in `ui/help.js`.

The desk opens on **Play**. **Create event** is the checklist described in the quick start above. Its page also has a **Glossary** of the terms used in the desk (project, scene, cue, zone, act, binding…). Its text lives in `ui/panel_guide.js`.

### Top bar, search and the left bar

- **Project name and Save.** The top bar shows the project name with a **Save** button. The line under the name says "New show", "Not saved yet", "Unsaved changes" or "All changes saved". Tap the name to open another saved show (it asks first when this one has unsaved changes, and lands on **Play**) or to **Save as**. Launching scenes and moving through a show never count as changes; moving a control afterwards does. A show that is still untitled asks for a name the first time you save. **Library → Projects** and the last step of **Create event** save the same project. Blackout is not part of a project, so it never counts as an unsaved change.
- **Autosave.** The desk also keeps a copy of the session on its own disk, see [Autosave and recovery](#autosave-and-recovery). It is a safety net and does not replace **Save**.
- **Search.** Press **Ctrl + K**, **/**, or the **Search** button. Type to jump to any panel, to find a Desk control by name (the Desk opens its section, scrolls to the control and flashes it), to launch a scene, to open a project, or to run an action such as Play, Blackout, Save, Perform, Help and Keyboard shortcuts.

![Search palette open with a query](img/search.png)

- **Left bar.** Panels are grouped by job: **Start** (Play, Create event), **Build** (Desk, Scenes, Projection, Timeline, Library) and **Connect** (Launchpad, Inputs, Devices, Amiga). **+ Advanced (N)** at the end of the bar adds two groups, **Live** (Live Workspace, Clips, XY Morph, Macros, Event) and **Advanced** (Layers, Song, Tempo, Arrangement, Triggers), and the extra controls inside the basic panels. **− Hide advanced** goes back. The browser remembers the choice. On a phone the bar sits at the bottom and slides sideways.
- **What the advanced view adds inside the basic panels.** Desk: the Live/Staged cue bar, tap tempo, zone cues, **Output tools** (record or stream, export video, performance), and the Channels, Color, Margin, Crop and Projection sections. Scenes and Library: the **Stage** buttons (Library shader cards also get **Deck A** and **Deck B**). Inputs: **Fine tune** on each link and the Sound bands. Devices: the GPIO, Art-Net, sACN and analog-knob cards and each card's **More options**. Projection: Mapping templates, Color calibration, Deformation mesh and Venue profiles, plus **Cues and output monitor** in the zone Animate tab.
- **Health light.** Next to the connection dot: a tick and **OK**, a triangle and **Check**, or a cross and **Problem** (on narrower screens only the shape, and on a phone only when something needs a look). Press it for every reading with its value and what to do; **Esc** closes it. The desk samples every 5 seconds: processor temperature (check from 70 °C, problem from 80 °C), under-voltage and throttling (now: problem, or check for the soft temperature limit; earlier since boot: check), free disk space, including a recording folder on another filesystem (check under 1 GB, problem under 200 MB), free memory (check under 120 MB, problem under 60 MB), frame rate against 25 fps (check when it stays under 22.5, problem under 15), and the inputs: problem if they are switched on but the hub is not running, check if Sound is on and no sound data has arrived for 10 seconds. A quiet MIDI controller is normal and is not reported. A message pops up only when a reading becomes a problem, at most once every 3 minutes per reading. Readings the machine does not have (a PC without a temperature sensor) are left out.
- **Appearance.** The palette button next to **?** changes the style, density and font of the desk, see [Appearance](#appearance-styles-density-and-fonts).
- **Connection.** If the desk stops answering, a red banner, "Lost connection to the desk — retrying…", appears with a **Retry now** button. It clears by itself when the desk is back.

### Appearance: styles, density and fonts

The palette button in the top bar opens **Appearance**. On a phone it is **Style**, at the end of the bottom bar. Every change shows at once behind the drawer. The choice is kept in that browser, so the phone and the computer can look different. It is not part of the show and never changes the projection.

![Appearance drawer open over the Desk](img/appearance.png)

- **Style.** *Midnight* is the original look. *Graphite* is neutral and flat, *Console* has the raised buttons of a mixing desk, *Neon* is violet and pink with glow, *Glass* has translucent panels, *Terminal* is green phosphor with square corners, *Night* is dim red so your eyes stay used to the dark (it also dims pictures and the output monitor on screen, without changing their colours), *Contrast* is black and white with yellow, and *Daylight* is a light style for setting up by day.
- **Density.** *Comfortable* is the original size. *Compact* and *Dense* reduce the text, the height of the controls and the space between them, so the Desk fits more columns. On a touch screen the controls stay taller than with a mouse.
- **Font.** *Automatic* uses the font of the style. *Condensed* and *Technical* have narrow letters. The fonts are served by the desk, so they work without internet.
- **Text size.** *Small*, *Normal* and *Large* combine with the density.

**Original look** goes back to the defaults. **Search** also finds them: type `neon`, `compact` or `condensed`.

To add a style, copy a block of tokens in `ui/themes.css`, add its id to `STYLES` in `ui/appearance_logic.js`, and run `node --test live/shaderdesk/ui/test/appearance_logic.test.js`, which checks that no token is missing and that the text has enough contrast. In panel code, use the tokens (`var(--accent)`, `var(--t12)`, `var(--touch)`, `var(--sp)`) instead of fixed colours and sizes, and `App.ink('accent')` in a canvas.

Values that range from 0 to 1 appear from 0 to 100 in the browser; the API and saved shows keep 0 to 1. With the pointer over a number field or slider, the mouse wheel moves it one step, and Shift with the wheel moves it a tenth of a step.

## Text and logo on screen

**Text** and **Logo**, on the Desk and on Play, open one card with the live picture. They lie on top of everything that is playing, zones included, without making any zone.

- **Text:** write up to 200 characters, on several lines, and press **Show on the wall**. Drag it on the picture to place it. Choose a look (Bold, Caption bar, Poster, Elegant, Neon, Pixel), a colour and a size. **Run across like a ticker** makes it run from right to left at the speed you set.
- **Logo:** upload a PNG or SVG (JPEG and WebP work too) or tap one you uploaded before. It appears in the top right corner; drag it and set its size. The browser turns an SVG into a PNG before sending it.
- **Show and hide** fade in about a third of a second, and **Hide text** / **Hide logo** appear next to the buttons for one-tap use. **Blackout** hides both; **Freeze** holds the picture underneath while text and logo can still be changed.
- **Shows and scenes:** both are saved with the show. A scene saved while the show has a text or logo also keeps it, shown or hidden, so two scenes and **Next** bring it in and take it out: write it, save a scene with it hidden, show it, save another. Scenes saved before there was a text or logo leave it as it is.

The staged preview does not draw them. Emoji are not drawn.

## Scenes and Cues

Set up a look on the Desk, then open **Scenes** and press **Save this look**. It stores what is on the output right now as a scene: the shader, the decks, their parameters and the text and object/image layers. The name is suggested (**Scene name**), and **Fade into it** sets the seconds until the new scene, with the presets Cut, 1 s, 2 s and 5 s or any value from 0 to 15 in **Fade (s)**. A zero value cuts immediately. Blackout has priority over any fade.

**Transition** chooses how the fade looks: **Crossfade** (default), **Dip to black**, **White flash**, **Wipe right**, **Wipe up**, **Iris**, **Glitch cut** or **Pixel dissolve**. It lasts as long as the fade, so a fade of 0 is a plain cut. When a scene is launched, the picture going out is composed once and held still, and the incoming scene runs live underneath, so the Pi never renders two scenes per frame. Zones, masks, corner and mesh correction and edge blending apply to both (the flash and the glitch only light the mapped surfaces). Wipes and the iris run across the whole canvas, so two projectors share one sweep. Launching again during a transition starts from the mix that was on screen. Saving under an existing name asks before replacing that scene. The scene is added to the cue list unless you untick **Also add to the cue list**. On a Pi 4 every style adds under 2 ms per frame, plus one slower frame when it starts (19 to 34 ms at 640 × 360, 40 to 54 ms at 800 × 600, offscreen).

![Scenes: scene cards with thumbnails and a cue list marked Live and Next](img/scenes.png)

Each scene card has a **Launch** button and an **Edit** menu:

- **Rename**: renames the scene and keeps everything that points at it (cues, triggers, Launchpad pads, event notes and song markers).
- **Update from screen**: overwrites the scene with what is on the output now.
- **Fade and transition**: changes how the scene comes in without launching it, for this scene or for all; the notice has **Undo**.
- **Duplicate**: makes a copy (named "… copy") right after the original, also in the cue list.
- **Add to cue list**: adds the scene to the end of the list again, to repeat it.
- **Delete**: removes the scene.

The **Cue list** is the running order. The cue that is live and the next one are marked, and **Go** launches the next one. **Previous** and **Next** step through the list from Scenes, from the Live Workspace and, in the advanced view, from the Desk. Tap a cue to jump to it, drag its handle (the list scrolls at its edges), use the arrows or tap its number to move it to another place, and press **×** to take it off the list without deleting the scene. **Go**, **Previous** and **Next** also work in Perform mode. Save the project (**Save** in the top bar) to keep the scenes and their list. To trigger a cue from MIDI or audio, choose the "launch a scene" action in **Triggers**.

**Auto-cycle** (above the list) keeps launching the next cue and wraps around at the end, each scene with its own fade and transition. Set the interval in seconds (1 to 3600) or in bars (1 to 256). Bars are counted on the musical clock: while it is not running the cycle waits and says so. Launching a scene yourself (a card, a cue, Go, a pad, a trigger) restarts the interval. A look chosen on **Play** and blackout stop it (it can be resumed), and so does loading a show. It runs on the desk, so it carries on if you close the browser. The setting is not saved with the show. Over the API: `POST /api/scene` with `{"action": "auto", "on": true, "unit": "seconds", "interval": 20}`; the state reports it under `scene.auto`. `save` accepts `"transition"`: `crossfade`, `dip`, `flash`, `wipe-right`, `wipe-up`, `iris`, `glitch` or `dissolve`.

The same actions are available over the API: `POST /api/scene` accepts the actions `rename` and `duplicate` with `{"name": ..., "new_name": ...}`, and `fade` with `{"scenes": {name: {"fade": 2, "transition": "iris"}}}`, alongside the existing ones. `POST /api/transport` with `{"action": "resume"}` lets go of a held timeline.

In the advanced view, use **Stage next** in the Desk or **Stage** next to a saved scene or cue to prepare it. The Desk shows a low-resolution image of the staged cue alongside the live output monitor. The **Staged** status shows its name and fade. Press **Take** to start the fade or **Clear staged cue** to discard the preview. The preview uses the clean canvas and keeps its own render buffers.

### Get the show ready

A Pi 4 freezes the picture for a few seconds (up to 25 for the heaviest shaders) the first time it uses a shader program after the desk starts. Before the audience arrives, press **Get the show ready** at the top of **Scenes** (it is also on the last step of **Create event**). The desk goes through every scene in cue order, then the rest, plus the looks that timed events bring in. It draws them off screen: the wall keeps the picture it had, and no cue is sent to the Amiga, MIDI, DMX, relays or triggers. When it ends, the scene, values, position, playing state, Auto-cycle and blackout are as they were.

The desk runs it, so the phone may go to sleep. **Stop** ends it at any time. So does anything you do by hand on the desk, a Launchpad or a MIDI, OSC or GPIO controller; audio and sensors are ignored while it runs, and the timeline and Auto-cycle wait. While it runs the wall holds still.

Afterwards each scene card (and each scene on **Play**) shows a picture of that scene, and **Before the show** lists what needs a look, each line linking to its scene: missing or unreadable clips, pictures and shaders, inputs that are off, shader errors and scenes that ran below 25 frames per second. The pictures are kept in the data folder, not in the project, and are also taken after a normal launch while the monitor is on. A scene that has changed loses its picture until it is drawn again. The programs are gone after a restart of the desk; the card then says so, and nothing starts by itself. A clip in a scene starts again after the walk.

Over the API: `POST /api/prepare` with `{"action": "start"}`, `"stop"` or `"dismiss"`; `GET /api/prepare` returns the last report, and the state has the progress under `prepare`.

## XY Morph and Layers

![XY Morph pad with four corner looks](img/morph.png)

Open **XY Morph** to capture up to four looks. Choose a saved scene or capture the current program into a corner. Drag on the pad or use its arrow keys to blend hue, intensity, speed, trails and shader mask strength. Use **Release** or **Esc** to return those controls to the show. Select **Beat** and enable the clock in **Tempo** to apply the latest pad position on the next beat. Saving the project keeps the four captures and the pad settings.

![Layers panel with two layers and the draft controls](img/layers.png)

Open **Layers** to compose up to six sources from bottom to top. Each layer has its own opacity, blend mode, effects and source controls. Select **Camera / video clip** for a live input or enter the filename of an imported clip. **Particles** reacts to incoming audio bands. For an alpha or luminance mask, choose a layer below the current one. An enabled layer at zero opacity can still supply a mask.

**Stage preview** opens the draft in the Desk for **Take**. **Apply to program** updates the active saved scene or the show's default composition. Save the program as a scene to reuse a composition after Take. The scene keeps its layer stack and participates in cue fades, recording, offline export and projection mapping. Remove all layers and apply to switch back to the A/B decks.

## Camera: people on the wall

Plug in a webcam, or a camera into the HDMI capture stick, and whoever stands in front of it is on the wall: cut out from a green cloth, on fire, made of letters, or as a giant behind the windows. The **Camera** panel is in **Connect**.

![Eighteen of the camera looks, drawn with the practice figure](img/camera-looks.jpg)

**Which camera.** A USB webcam works as soon as it is plugged in; there is nothing to install or restart. An HDMI camera goes into the USB capture stick, the same one that takes the Amiga: unplug one, plug in the other, and whatever arrives is the picture. **Automatic** takes a webcam first and the HDMI input if there is none. **No camera** lets go of it. The **Practice figure** is a drawn dancer, to rehearse without a camera. If the camera is unplugged, the picture fades out, the show goes on, and it comes back by itself.

**Cut people out.** There are two ways, and the switch **Cut-out** over the live picture shows the result over a chequered ground:

- **Green cloth.** Hang a green or blue cloth, press **Find the cloth** or tap it in the picture. What films call chroma key. Light the cloth evenly, keep a metre between it and the person, and do not wear its colour. **Remove the green glow** takes the reflection of the cloth off skin and hair.
- **Without a cloth.** Everybody leaves the picture, the desk learns the empty background after a countdown, and from then on whatever is different is a person. The camera must not move, so the background is forgotten if you turn, mirror, crop or change the shape of the picture. Tick **Hold the light** first: a camera that corrects its exposure changes the whole room. Clothes or skin of the same colour as the wall behind them come out with holes; a cloth is always cleaner.

**On the wall.** Tap one of the camera looks, here or in the **Camera** tab of Play, which only appears while there is a camera. **Put me over what is on the wall** keeps the show and puts the cut-out person on top; **Take me off** returns to what there was. **Size**, **Left – right** and **Down – up** place the person in both, so the camera can also be a small window in a corner. Two videos cannot play at once, so a clip has to leave the wall before you can go over it.

| Looks | |
|---|---|
| Cut out | Hologram, Clones, Aura, Silhouette, Invisible, Sticker, Shadow, Disintegrate, Spotlight, Backdrop (sunset, space, sea or disco), Plain |
| Drawn | Comic, Pop Art, Sketch, Oil, Mosaic, Bricks, Neon, Engraving, ASCII, Low Poly |
| Machines | Amiga, 8 Bit, Rutt-Etra, Matrix, TV Wall, CCTV, VHS, Thermal, LED Wall, Glitch, X-Ray |
| Movement | Fire, Sparks, Snow, Letters, Water, Paint, Slit Scan, RGB Delay, Echo, Kaleidoscope, Tunnel, Funhouse |
| With the house | Windows, Touch the House, Giant: they use the zones of the show |

They are ordinary shaders: four knobs, Hue, music, zones, scenes, bindings. Without a cut-out they treat the whole picture, so they also work on the Amiga or on any other HDMI source.

**Movement as an input.** `camera.motion` (how much moves), `camera.x` and `camera.y` (where) can drive any control, like a MIDI knob.

**For shader authors.** Write `//! iChannel0 = camera` and call `camera(uv)`: colour, and the cut-out in alpha. `camera:flow`, `camera:past` and `camera:plate` add the movement, the last two and a half seconds and the empty background. The functions are described at the top of `live/shaderdesk/camera_glsl.py`. `python3 live/shaderdesk/tools/glcamera.py cam_mine --out sheets` draws yours with the practice figure and guesses its cost on a Pi 4.

The settings of each camera are kept on the desk (`<data>/camera.json`) and not in the show. The learnt background is saved as a PNG next to that file. Nothing else of the camera is stored by itself, but what is on the wall is in the recordings you make and in the small pictures of the scenes. When [operator access](#operator-access-on-the-lan) is on, only the operator sees the live picture in the browser.

Status: tested on a PC with the practice figure and with real footage of a green cloth played as if it were a camera (`KUBOSHOW_CAMERA_FILE=video.mp4`), and on a Raspberry Pi 4 with an HDMI capture stick that was showing a computer. It has **not** been tried yet with a real camera, neither a USB webcam nor one in the stick.

Speed on that Pi 4, on a projector at 800 × 600 with the cut-out on: 31 of the 47 looks run at 26 to 30 fps. The other 16 (Backdrop, Bricks, CCTV, Clones, Comic, Glitch, Invisible, Letters, Low Poly, Mosaic, Oil, Pop Art, Rutt-Etra, Sketch, Spotlight and Touch the House) run at 20 fps, and at 30 when the quality is lowered to 0.67. The practice figure is slower than a camera, because the Pi has to draw it.

## Amiga

The **Amiga** panel (**Connect**) plays an Amiga, real or emulated, that runs **DemoConfig**, a program with live demoscene effects and a small server on port 6800. Control goes over the network; the picture goes over a cable.

**Connect.** Start DemoConfig on the Amiga, type its address (its own IP, not the one of the Raspberry Pi that emulates it) and tick **Connected**. The address is saved in `<data>/amiga.json` and the desk connects by itself the next time. If `DemoConfig.cfg` has a `token`, type it as the password.

**Play it.** Choose an effect, move its controls, change the speed, pause it, or let it change by itself every few seconds. **Text** is what the scrollers write: up to 127 letters of the western European alphabets.

**Link a control.** Choose a source (sound, beat, MIDI knob, slow wave) next to a control and set where it starts and ends. The link works in every effect that has a control with that name, and at most ten moves per second are sent. Links are saved with the show.

**With each scene.** Each scene can bring an effect and a text; **Use what is on** keeps the effect, controls, speed and text as they are on the Amiga at that moment. They are sent when the scene is launched, also by the auto-cycle, a trigger or a Launchpad pad. A trigger can play an effect directly, too.

**Its picture in the show.** Plug the HDMI output of the Amiga into a USB capture device on the Pi: it becomes the video `captura0` (see `live/CAPTURA.md`), and also the [camera](#camera-people-on-the-wall), so every camera look works on its picture. The picture in the panel is only a still.

**If the Amiga freezes or goes away** the show goes on. The panel says so, the desk keeps trying, and the last effect you asked for plays when the Amiga is back. Knob moves made meanwhile are forgotten.

The panel does not start or close DemoConfig, nor run other programs on the Amiga. Other tools can use `GET /api/amiga` and `POST /api/amiga` with `{"action":"cue","effect":"plasma","text":"HELLO","speed":100,"params":{"zoom":5}}`, `pause`, `resume`, `next` or `previous`. To rehearse without an Amiga, run `python3 live/shaderdesk/tools/fake_amiga.py` and connect to `127.0.0.1`.

Status: tested with that simulated Amiga, the unit tests and Chromium. On 2026-12-24 it was also tried from a PC with DemoConfig on an emulated A4000 (Pi4000): text, controls, speed, pause, picture, a control linked to a simulated sound and two scene launches. From the Raspberry Pi of the show, over Wi-Fi, effects, text and picture were tried too (an effect is on in about half a second). On 2026-12-27 its picture was tried through an MS2109 capture stick, at about 30 fps on the wall. Changing effects over the network crashed that Amiga several times, so rehearse the show with yours. It has **not** been tried with a real MIDI controller or sound moving its controls.

To run games and demos instead of DemoConfig effects, and to let the audience write on the Amiga's screen, see [`shows/`](../shows/README.md#a-real-amiga-on-the-wall).

## Launchpad pads

![Launchpad panel: the default map with a look playing](img/launchpad.png)

Switch on **MIDI controller** in **Devices** and plug a Novation Launchpad Mini into the Pi. There is nothing else to set up: the desk finds it (also when it is unplugged and plugged in again), lights it up, and its pads play the looks and effects of **Play**. The **Launchpad** panel shows the same pads; without a Launchpad you can press them there, also from a phone.

| Pads | What they do |
|---|---|
| Rows 1 to 5 | The eight looks of Party, Chill, Cosmos, Retro and Organic. The one that is on pulses (on the older Mini it is just brighter) |
| Row 6 | The eight effects, while the pad is held |
| Row 7 | Hue, in eight steps |
| Row 8 | Speed, from 0.25x to 2x |
| Top buttons | Level up, level down, surprise, next look, autopilot, music, tap tempo, freeze |
| Right buttons | Autopilot of the mood on that row (five), autopilot of every mood, original colours, blackout |

A show without its own map uses this one. Other MIDI controllers never set it off, so a keyboard or a knob box can be connected at the same time.

**Your own map.** Press **Edit**, choose the model, click a pad on the grid (or press it on the device) and pick its function:

- **Play**: a look, an effect while it is held, next, surprise, autopilot, music or tap.
- **Momentary**: the parameter takes its *On* value while the pad is held and its *Off* value on release.
- **Toggle**: each press flips the parameter between *On* and *Off*. Booleans such as blackout work without any values.
- **Step**: each press adds a signed amount (the *Delta*) to a number, clamped to its range.
- **Set value**: each press sets the parameter to a fixed value.
- **Scene**: each press launches a saved scene. Create the scene first in **Scenes**, since the desk rejects an unknown scene name.
- **Slider**: choose **Slider** on a pad, then click the other cells of the group (2 to 16 pads). Pressing a pad sets the parameter to its position along the group, from minimum to maximum.

Each pad has a colour and a short label. The pad LEDs light in that colour while a toggle is on, a set value is current, a scene is playing, or inside the filled part of a slider. A show holds up to 80 pads and 8 sliders. **Save** stores the map with the show, **Revert** drops the edits, and **Reset to default map** goes back to the ready-made map.

The pads arrive as the sources `midi.note.CH.N` and `midi.cc.CH.N`, so a pad you do not configure still works as a normal MIDI source for links and triggers.

**Lights.** With **Pad lights (output)** on **Automatic** (**Devices → MIDI controller → More options**, advanced view) the hub picks the port of the Launchpad that takes the lights. **Off** leaves the lights alone, and a fixed port also sends the values of linked parameters back to another controller. It is saved as `midi.out` in `hub.json` (empty is automatic). On the Mini MK3, the Launchpad X and the Pro MK3 the hub switches the device to Programmer mode (pad notes 11 to 88, round buttons on CC 91 to 98 and 19 to 89) and back when it stops. The older Mini uses its own note layout (`16·row + column`) and colour numbers. The Launchpad MK2 and the first Launchpad Pro are not supported.

**Knob controllers.** The MIDI card in **Devices** has a button for the nanoKONTROL2 and one for the APC mini mk2 that link their knobs and faders, with their factory settings, to colour, speed, level, the four knobs of the shader and the mix. For any other controller use **Learn** in **Inputs**.

Status: tested with simulated devices, the unit tests and Chromium. It has **not** been tried on a real Launchpad or knob controller yet: the port names, colours and Programmer mode come from Novation's manuals. If something differs on your unit, tell us the model and the output of `aseqdump -l` and `amidi -l`.

The pure grid logic is covered by `node --test live/shaderdesk/ui/test/launchpad_logic.test.js`, and the pad map, detection and lights by `test_launchpad.py`, `test_launchpad_play.py`, `test_launchpad_glue.py` and `test_pad_link.py`.

## Tempo and Oscillators

**Tempo** is in the **Advanced** group of the left bar (press **+ Advanced**). The quickest way to set the clock is the big **Tap tempo** button: tap in time with the music, four or five taps are enough, and the clock starts by itself. The **Tap tempo** button in the Desk (advanced view) does the same without leaving Live. To choose where the tempo comes from, pick one source under **Where the tempo comes from**: **Tap or type** (the manual BPM), **Listen** (the tempo heard in the sound, which needs **Sound** switched on in Devices), **MIDI clock** or **Ableton Link**. Then set **Enable clock** and **Manual BPM** and press **Apply tempo**; the panel says "Unapplied changes: press Apply tempo." until you do. With the audio source, the clock recovers the manual BPM after two seconds without data.

`clock.beat` emits a pulse on each quarter note and `clock.bar` at the start of each measure. Under **Slow waves (LFO)**, configure up to four oscillators (`lfo.1` to `lfo.4`, shown in Inputs as "Slow wave 1" to "Slow wave 4"): choose Off, Sine, Triangle, Ramp or Random for each and its **Beats per cycle** (0.125 to 64 quarter notes), then press **Apply slow waves**. You can choose them as any source in Inputs and Triggers. In a trigger, **More options → Fire → On the next beat** delays the action until the next clock pulse.

### MIDI Clock and phrase modulation

Switch on **MIDI controller** in **Devices**, then choose **MIDI clock** under **Where the tempo comes from** in **Tempo** and press **Apply tempo**. If several devices send clocks, choose the sender under **MIDI controller → More options → Input device** in Devices (advanced view). The Tempo panel shows the sender, measured BPM, bar, beat and running status.

**Start** returns the effects clock to the beginning. **Stop** holds the current modulation values. **Continue** resumes from that position. A Song Position Pointer moves the phase to the sender's playhead without emitting beats for the skipped area. If the cable or clock disappears, effects hold their last position. KuboShow's uploaded song and cue transport remain under their own controls.

In **Inputs**, bind `clock.phase.1`, `clock.phase.2`, `clock.phase.4`, `clock.phase.8` or `clock.phase.16` to an effect. Each value ramps from 0 to 1 across that many bars in the show's meter and restarts at the phrase boundary. For example, bind `clock.phase.8` to **Feedback** for a buildup that repeats every eight bars. `clock.bpm` maps 40–240 BPM to 0–1, and `clock.running` is a 0/1 gate. LFOs also follow the chosen clock and accept cycles up to 64 quarter notes.

## Musical performance tools

- **Clips** holds up to 16 pads for imported MP4s. Pick Deck A or a video layer as the destination, set loop in and out, and enter a length in bars. Zero plays at native speed. With Tempo enabled, musical loops follow the clock as the BPM changes. A launch can restart the loop or join the current clock phase. Beat Repeat holds a 1/16-, 1/8-, or 1/4-note window until released.
- **Launch timing** applies to the scene buttons, Take, clip pads, and effect launches. Choose immediate, the next eighth, quarter or half note, the next bar, or the next 2-, 4-, 8-, or 16-bar phrase. The queue shows the target position and provides cancellation. A transport seek recalculates pending targets from the new position.
- **Macros** connects a single slider to multiple visual controls. Set the range at each end, including reversed ranges. Use **Bind input** to link a MIDI fader, audio band, clock phase or LFO to a macro or a layer parameter. Macros and binding definitions save with the show.
- **Arrangement** places named sections, scenes, clip launches, lyrics and effect values on one musical ruler. Set the meter for the show. Enable **Follow MIDI transport** with MIDI Clock to drive the playhead from the sequencer. The saved manual BPM is the reference for converting musical positions to seconds on the song timeline.
- **Live Workspace** combines Program and Preview, the cue list, clip pads, macros, the event rundown and access to XY Morph. Use **Customize workspace** to choose and order what the show displays. Open the workspace from Live mode during the event.

## Song rehearsals and events

Open **Song**, upload a track, and use the waveform to seek. Add a timed marker to switch to a saved scene, show a line of lyrics, or both. **Use nearest beat** snaps the time field to a detected candidate. Save the show to keep its track reference and markers. Recording controller moves during playback also captures manual cue takes as song markers. The Desk keeps the uploaded source audio in its song library.

Load **Event Rundown** from the Library. The **Event** panel edits scene notes, countdowns, and scores. Repeat relaunches the current cue. Skip jumps over the upcoming cue when there is another cue to take. **Send lower third** shows the entered text in a bar at the bottom of the picture (the text of [Text and logo on screen](#text-and-logo-on-screen)); the notice can undo it. Open **Confidence** on a second screen to follow the rundown and timer with read-only access.

![Song panel with the waveform, markers and the marker form](img/song.png)

![Event panel with the run of show, notes, timers, score and lower third](img/event.png)

In the advanced view, open **Export video** under **Output tools** in the Desk and choose **Recording**, **Render show**, or **Seamless loop**. Choose landscape or vertical framing and 25 or 30 fps. Start and duration are in seconds. Show rendering supports a clean canvas or the mapped first output. When using the current show's song, you can keep the recording audio as a second track. Download becomes available when the export finishes.

In the advanced view, **Projection → Venue profiles** saves the current output layout under a venue name (type the name and press **Save**) and recalls it later (choose it and press **Load**). Recall applies the saved output geometry and color controls to the show.

For a setup you want to reuse across shows, open **Projection → Mapping templates** (advanced view), type a name, and select **Save mapping** (the button reads **Update mapping** when the name already exists). The template holds per-projector crop, blend, color calibration, warp, and named contours. Open another show, choose the template under **Select mapping**, and press **Apply mapping**. The **Create event** checklist offers the same saved mappings as **Apply "name"** buttons in its zones step; there the template's surfaces arrive switched on (a full-picture background goes under the zones the show already has), so a saved facade lights the wall at once. The projector number and the zone name determine where each contour goes. Existing zones keep their acts and content. From the Projection panel, template-only surfaces start disabled, so a template from another projector cannot paint over a show that is ready: open **Projection → Zones**, select the surface and tick **Enabled** (or use the eye button in the zone list) to enable and fill them when ready. Template-only masks keep their saved enabled state. The usual show undo restores the layout before applying a template.

The new Library recipes have playable samples. Use **Load** to put it on program, or, in the advanced view, **Stage** to inspect the recipe in Preview first and **Take** to send it out. In **Flow Ribbons** or **Diffusion Garden**, choose a texture or video for iChannel1 and raise **Mask strength** to use it.

## Offline renders and portable shows

From `live/shaderdesk`, render a saved show with FFmpeg and Mesa installed.

```sh
python tools/render_show.py SHOW.json output.mp4 --frames 240 --fps 30 --clean --song track.wav
```

Use `--orientation vertical` for portrait video and `--data DIR` to resolve managed clips. Omit `--clean` and choose `--output-index` to render a calibrated output. `--verify-loop` compares the first frame with the frame after the requested interval. It writes the requested frames when the ends match within the render tolerance. The loop period depends on the scene and its speed control.

Build and check a portable package from the original data directory (clips, song, and uploaded pictures, logos and fonts). Restore into a new directory and open the restored show with that directory as its media library.

```sh
python tools/show_package.py build SHOW.json show.zip --data DATA --notes setup.md
python tools/show_package.py verify show.zip
python tools/show_package.py restore show.zip RESTORED
```

## Link and timecode

In **Tempo**, choose **Ableton Link** under **Where the tempo comes from**, tick **Enable clock** and press **Apply tempo**. Feed it from the native Ableton Link C library using `python link_bridge.py --url http://127.0.0.1:8090 --lib /path/to/libabl_link.so`. Set `KUBOSHOW_OPERATOR_TOKEN` in the bridge environment when operator access is enabled. The Tempo panel shows the lock state and the clock uses the saved manual BPM when Link drops out. Build the optional library from the Ableton Link project under its terms. [Ableton Link source](https://github.com/Ableton/link)

Open the **Timecode** section of Tempo (advanced view), tick **Timecode active**, set **Offset timecode (s)** and press **Apply timecode**. `python timecode_bridge.py --url http://127.0.0.1:8090 --port 9100` receives OSC on localhost. An operator can also send `seconds` and `running` to `/api/timecode`. The timeline continues running if samples stop during playback and seeks again when it reacquires timecode.

## Motion installations

Load the **Motion Installation** demo, select the live camera, and enable the installation in **Event**. Preserve a camera deck in each automated cue so the installer can see an audience return. `camera.motion` can also be mapped like other inputs.

The saved show's `installation` settings define startup, idle, motion, and lost-signal scenes, enter and exit thresholds, and delay times. An optional local schedule uses weekday numbers from Monday `0` to Sunday `6` and time strings such as `22:00` and `02:00`. An overnight window starts on the selected weekday. Launch the Desk with `--project NAME` or set `KUBOSHOW_SHOW` to load a saved show on startup.

## Performance and Benchmark

The Desk shows fps and the average interval between frames. **Performance** (advanced view, under **Output tools**) allows setting internal resolution, MSAA, and text depth, or enabling auto-adjust. At a 25 fps target, the auto mode drops a level after two windows of 25 intervals below 23 fps. It rises after four windows with at least 24.5 fps; if the rise fails immediately (the shader only meets at lower resolution), the wait for the next attempt doubles up to 16 times the initial and is forgotten after a stable period. The output keeps its resolution. Changing scale or MSAA recreates the decks. Text depth changes extrusion.

```bash
python live/shaderdesk/desk.py --bench 60 --mode 640x360
```

`--bench` creates an EGL pbuffer, warms up each case, and measures the requested frames, including GPU wait times. It prints average, P95, and fps without opening server or hub. It includes the sample video if a decoder is available. On llvmpipe with two threads and 20 frames per case, Neon averaged 72.6 fps, Neon + Object 35.6 fps, Object + Text 29.7 fps, and `truchet_trip` 11.3 fps.

**Pi estimate.** The Desk shows one line, and each scene and the staged cue a badge, with how the look should run on a Raspberry Pi 4 at the desk's output size: **Smooth** (30 fps), **Borderline** (20–30 fps) or **Too heavy**, with the frame-rate range on a 60 Hz screen, the dearest parts and what to remove first. It adds up measured costs of the output pass, the decks or layers, the effects and the zones; it is an estimate (expect about ±30%, more for effects, sprites, layers and video that were never timed on their own), not a measurement of this computer, and it never blocks a launch. A shader without a measurement for this output size reads **Speed unknown**. Zone costs were measured at 800 × 600 and are scaled by pixels at other sizes.

Measured memory, temperature and fps on the 1 GB Pi, and how to repeat the soak test with `tools/pisoak.py`, are in [PI_1GB.md](PI_1GB.md).

## Library Thumbnails

The Library shows a Desk capture and the license of each shader. To regenerate the 320 × 180 JPEG with the virtual environment active:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/make_thumbnails.py
```

## Audio Presets

![Inputs: quick links and active links with live meters](img/inputs.png)

![Devices: sound, MIDI, OSC and gamepad cards with signal status](img/devices.png)

In **Devices**, switch on **Sound** and pick the **Sound device** (**Automatic (USB interface)** picks a USB interface by itself). Flipping the switch saves the setting and restarts the input hub by itself, and the card shows **Receiving data** when sound arrives or **No signal** when it does not. To test without a connected source, switch on **Rehearsal**. In **Library → Audio presets**, press **Load** on **Aurora** (light bands), **3D pulse** (shape expanding to the beat), **Oscilloscope** (Lissajous trace), **Warp Drive** (starfield speed from the bass band), **Twister Bands** (twist, spin and width from three octave bands), **Bob Pulse** (bobs swelling on the beat), or **Spectrum Bands** (eight bars, one per octave band, with onset flashes). **Pulsar Ridges** and **Pulsar Wormhole** draw the recent spectrum itself (see *Pulsar shaders*). Warp Drive, Twister Bands, Bob Pulse and Spectrum Bands bind the octave bands `audio.b1`…`audio.b8` (40 Hz to 10 kHz, one octave each, auto-gained and smoothed), which you can also link to any control in **Inputs** (the **Sound bands** group is listed in the advanced view). Their onset envelopes are `audio.o1`…`audio.o8`. Shaders can also read the live values directly, with no binding, as the uniforms `iBand1`…`iBand8` and `iOnset1`…`iOnset8` (0 to 1, back to 0 after a second without audio); `spectrum_bands` is an example. The hub sends all sources in one batched `POST /api/input` with `{"events": [...]}` (up to 64 per request) and falls back to single events on an older desk. The reaction starts upon receiving a signal, with the timeline stopped or running.

Loading a preset replaces the open show and keeps the projection and performance settings. If the open show has changes that are not saved as a project, the Library says what would be replaced and asks first, so save it first (**Save** in the top bar). Adjust the preset's ranges in **Inputs** and save the result as a project. When restoring that project, launch its cue in **Scenes** to load its shader.

## Original Demos

![The 22 demos rendered on the Pi](img/demos.png)

In the Library, **Opening Spectrum**, **Tide and Crystal**, **Copper Weave**, and **Nocturnal Zenith** start with the first cue and switch between three scenes at the internal clock rate. They include an object layer, 3D text, and image. The MIDI note 36, channel 1, pad takes to the text cue on the next pulse.

The seven new backgrounds measured between 8.81 and 13.69 ms median in llvmpipe with two threads, at 640 × 360 and with 18 frames per shader. The new models are **Double Ring** (1152 triangles) and **Bipyramid** (12). **Enamel** and **Obsidian** are calculated in the object shader. The MIT-licensed content is accompanied by [its license](../live/shaderdesk/shaders/LICENSE-MIT-CONTENIDO.txt).

### Generative Studies

Load **Generative studies** in the Library's **Demos** section, then launch a cue in **Scenes**. The demo sets internal resolution to 67%, which renders the decks at 858 × 482 for a 720p output. The shaders expose four controls. You can link them to MIDI, audio, OSC, or an LFO.

| Cue | What you see | Controls 1–4 |
|---|---|---|
| Magnetic Etching | Copper and teal contours with moving dashes that follow a changing field | Density, deformation, line width, tracers |
| Diffusion Garden | Gray–Scott reaction–diffusion that grows and reorganizes over successive frames | Pattern, growth, pigment, palette |
| Screen Print | The garden with darker edges and a fixed five-level print pattern | The same shader controls, plus Ink Edges and Screen Print under **Post-processing** |

Magnetic Etching draws on the techniques described in [The Path Chosen](https://www.reddit.com/r/creativecoding/comments/df1b7a/) and [Domain warp as mask and background](https://www.reddit.com/r/generative/comments/17bcka3/). Diffusion Garden draws on the [interactive Gray–Scott study](https://www.reddit.com/r/generative/comments/1tvqf7f/grayscott_reactiondiffusion/) and [Pearson's model](https://arxiv.org/abs/patt-sol/9304003).

In an offscreen 720p rehearsal on a Pi 4 with the HDMI service running, median frame times ranged from 47 to 59 ms across the three cues. The separate 25 fps HDMI Library qualification is pending.

## Post-processing

![The first sixteen effects on the same scene](img/effects.png)

**Post-processing** contains thirty-two effects. The original sixteen, in the picture: bloom, aberration, kaleidoscope, pixelate, feedback, feedback warp, slit scan, vignette, grain, Ink Edges, Screen Print, stipple, crosshatch, duotone, thermal and pixel sort. The knobs can be linked and are saved in scenes. At zero, the original output pass is used. The trail keeps a texture of the previous frame, and the master blackout clears it.

**Ink Edges** traces luminance edges in the deck mix and leaves flat areas untouched. **Screen Print** dithers each color channel to five levels at full strength. The dot grid is anchored to canvas texels. Both work with shader, image, and video decks.

The sixteen newer ones:

| Effect | What it does |
|---|---|
| Mirror, Swirl, Ripple, Fluted Glass | Bend the picture before it is sampled |
| Glitch, VHS Tape, CRT Screen, LED Wall | Broken signal, tape, tube and coarse LED looks |
| Neon Edges, Blueprint, Hologram | Keep the outlines and redraw them |
| Posterize, One Bit, Night Vision, Solarize | Reduce or remap the colors |
| Strobe | Flashes at a fixed 2.5 per second. The rate is not adjustable, to stay under the three flashes per second usually advised for photosensitive people |

On a Pi 4, GPU time in an offscreen 640 × 360 test was 6.4 ms with no effect and 6.5 to 9.4 ms with one of the new ones (Neon Edges costs the most). All thirty-two at once took 45.7 ms, over the 40 ms budget.

The table below covers the seven original effects. Each entry is the median of 32 frames with a test shader at 640 × 360 in llvmpipe with two threads and GPU wait.

| Setting | ms per frame |
|---|---:|
| Off | 5.38 |
| Glow | 9.73 |
| Chromatic aberration | 8.44 |
| Kaleidoscope | 9.07 |
| Pixelation | 5.91 |
| Trail | 6.74 |
| Vignette | 5.94 |
| Grain | 5.86 |
| All seven | 14.43 |

**Surprise me**, on the Desk next to the history buttons, sets random knobs, hue and at most one effect on the current shader. It leaves alone the controls that an input or a track moves, never picks Strobe, and one Undo brings the old look back.

## Pulsar shaders

Eight shaders keep a short history of the live spectrum and draw it as a line landscape: `pulsr_ridges`, `pulsr_skyline`, `pulsr_retrosun`, `pulsr_wormhole`, `pulsr_hallway`, `pulsr_planet`, `pulsr_radar` and `pulsr_galaxy`. They read `iBand1`…`iBand8` directly, so they need the sound input but no binding. Knob 4 picks one of six palettes. The **Pulsar Night** demo runs through all of them. `make_pulsr.py` writes the files; edit it rather than the shaders. They are based on [pulsr](https://github.com/1337raspberry/pulsr) (MIT, see `shaders/LICENSE-PULSR.txt`).

GPU time on a Pi 4 in an offscreen test, in milliseconds. It is not an HDMI measurement:

| Shader | 640 × 360 | 800 × 600 |
|---|---:|---:|
| radar | 11.4 | 34.2 |
| galaxy | 12.5 | 36.1 |
| ridges | 29.4 | 43.2 |
| skyline | 29.6 | 43.7 |
| hallway | 30.8 | 46.1 |
| retrosun | 31.1 | 46.7 |
| wormhole | 31.3 | 47.0 |
| planet | 31.9 | 48.1 |

At 800 × 600 six of the eight pass the 40 ms budget, so use automatic quality or a lower scale.

## Baking heavy shaders into clips

Some shaders are far too heavy for a Pi but loop perfectly. Two tools turn them into MP4 clips on a PC with a GPU:

```bash
python3 -I live/shaderdesk/tools/import_glsl_studies.py GLSL_STUDIES_CHECKOUT OUT --full
python live/shaderdesk/tools/render_loop_clips.py OUT CLIPS --size 640x360
```

The first converts [glsl-studies](https://github.com/gokayfem/glsl-studies) (MIT) to the Desk's shader format. The second renders one loop per shader with a poster and a report (`report.jsonl`) that lists motion and the jump at the seam. Upload the MP4s from the Library.

`make_clip_pack.py` then gathers the good clips, their posters and a pack file with title, collection and source link, in the layout of the Desk's `media` folder. It leaves out clips that are dark, still or jump at the seam, and says which.

The smallest studies took 36 to 229 ms per frame on a Pi 4 at 640 × 360 even with antialiasing removed, which is why most are clips. The five lightest are in the Library as live shaders (`gs_*`): 36 to 46 ms at 640 × 360, so they need a lower scale to hold 25 fps. Knob 1 opens the subject, knob 2 moves the camera close, knob 3 changes the light and knob 4 shifts the hue.

## Output Monitor on PC

With the Shaderbang virtual environment active and from the repository root:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/desk.py --mesa --mode 640x360 --refresh 25
```

Open the Desk and press **Output monitor** in the top strip to see the updated JPEG of the selected output. The `--mesa` mode creates an off-screen EGL output and allows rehearsing without HDMI. The monitor starts off; the browser remembers if you leave it on, so it comes back on after a reload. On wide screens it stays beside the controls, and on a phone it stays pinned at the top. When activated, it reduces one out of every five frames to a maximum of 320 × 180 and encodes the JPEG in the background. `GET /preview.jpg` returns the latest available capture.

On llvmpipe with two threads and 75 frames per batch at 640 × 360: median of 12.97 ms off and 13.94 ms on. The 15 reads had a median of 7.30 ms and a P95 of 11.62 ms. With the monitor off, zero reads and zero capture FBOs were verified. Mobile playback in Chromium showed the live signal and blackout.

## Shaderbang, MIDI, sound and HDMI capture

The **Video** profile groups the running order scenes, MP4s and the USB HDMI capture. The **Shader Desk** profile (see the next section) renders shaders directly over DRM/KMS and is the VJ desk. Both need exclusive physical output. On the Pi, Linux Lite is used and the browser opens on the operator's station.

To install Shaderbang from the tested revision, run from `live/` on a Pi with Python 3.11 or higher:

```bash
sudo apt install git gcc pkg-config python3-dev python3-venv libdrm-dev libgbm-dev libegl-dev libgles-dev libevdev2
python3 -m venv "$HOME/kuboshow-shader"
"$HOME/kuboshow-shader/bin/pip" install PyOpenGL Pillow 'git+https://github.com/astefanutti/shaderbang.git@22db88a5e54a3a7788ff56f26504a234de35d18d'
```

To start this profile only, stop the video desk and run `"$HOME/kuboshow-shader/bin/python" shaderdesk/desk.py --host 0.0.0.0 --port 8090 --mode 1280x720`. The panel is at `http://PI-IP:8090`. Use `--shader ruta.glsl` to load another single-pass fragment with the `mainImage` function. The included example uses the panel controls. Shaders can declare passes and channels with `//!` directives (see *Textures, buffers and video as channel*). [Shaderbang](https://github.com/astefanutti/shaderbang)

- **Input HDMI.** Connect the HDMI source to the capture device and the capture device to the Pi's USB. The Pi's micro-HDMI output goes to the projector. The capture cue requests MJPEG at 640 × 480 and 25 fps. [Configure the capture device](../live/CAPTURA.md)
- **USB MIDI.** The bridge accepts CC1 for tone, CC2 for speed and note 60 to trigger a text. [Connect MIDI](../live/inputs/README.md)
- **USB audio interface.** Select its ALSA input to modulate a shader with the music's RMS level. The bridge also supports a GPIO button and allows rehearsing messages from the console. [Audio and GPIO](../live/inputs/README.md)

### Record the projection with audio

Install `ffmpeg` on the machine running Shader Desk. Switch on **Sound** in **Devices**, then, in the advanced view, open **Record / stream** under **Output tools** on the Desk. Choose **Record to file**, **Stream over UDP**, or both. **Include input audio** uses the same input as the audio-reactive controls. Start at 360p and use 720p if the show has enough rendering headroom.

The result is H.264 video at 25 fps with optional AAC audio. The audio hub captures mono PCM at 22.05 kHz. Capture uses the selected projector output or the first output in dual-HDMI mode. It includes the projection geometry, fades, effects and blackout. If the renderer produces fewer than 25 fps, the encoder repeats the latest available frame. **Auto** uses the Pi 4's V4L2 hardware encoder on BCM2711 systems and `libx264` on other systems. [Encoding with FFmpeg and V4L2](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010033-WP-1-H.264%20encoding%20performance%20on%20Raspberry%20Pi%205_series%20computers.pdf)

In a short Pi 4 EGL rehearsal at 640 × 360 with Aurora, render time rose from 27.0 ms to 35.4 ms at the 95th percentile with capture enabled. The recording contained 25 fps H.264 video and the synthetic AAC audio, with zero audio underruns. A separate 720p25 hardware encoder test sent synthetic video and audio over UDP from the Pi to another computer on the LAN.

#### Save to another computer over Samba

Mount the SMB share on the Pi, for example at `/mnt/kuboshow`. Create `recordings` inside the share and grant the account running Shader Desk write access. Start `desk.py` or `rig.py` with `--recording-dir /mnt/kuboshow/recordings`. A systemd service can set `Environment=KUBOSHOW_RECORDING_DIR=/mnt/kuboshow/recordings` in a service drop-in. The mounting system handles credentials. A custom path must already exist. With the default settings the desk creates `recordings` under its data directory. [Linux SMB/CIFS mounts](https://docs.kernel.org/6.6/admin-guide/cifs/usage.html)

The generated `.ts` file appears in the share during recording. To make an MP4 after stopping, run `ffmpeg -i recording.ts -c copy recording.mp4` on either machine.

#### Watch or record the UDP stream from another computer

Enter the receiving computer's IP address and UDP port, for example `5000`, then open the stream on that computer using FFplay or VLC. In VLC, open network address `udp://@:5000`. To save the stream on the receiver, run the FFmpeg command instead. Run one receiver per port and allow inbound UDP on that port on the local network. [FFmpeg UDP input and output](https://ffmpeg.org/ffmpeg-protocols.html#udp)

```bash
ffplay 'udp://0.0.0.0:5000?fifo_size=8192&overrun_nonfatal=1'
ffmpeg -i 'udp://0.0.0.0:5000?fifo_size=8192&overrun_nonfatal=1' -c copy received.ts
```

The Timeline recorder captures control movements. You can also capture the physical HDMI signal and mixer feed on a separate computer with OBS. [Video sources in OBS](https://obsproject.com/kb/video-capture-sources), [Audio sources in OBS](https://obsproject.com/kb/audio-sources)

#### Check the Pi 4 encoder with synthetic inputs

The Pi 4's H.264 encoder is rated up to 1080p30. This command tests the encoder at 720p30 with synthetic video and audio. [Raspberry Pi 4 specifications](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/specifications/)

```bash
ffmpeg -filter_threads 1 \
  -f lavfi -i testsrc2=size=1280x720:rate=30 \
  -f lavfi -i sine=frequency=440:sample_rate=48000 \
  -t 3 -map 0:v:0 -map 1:a:0 \
  -c:v h264_v4l2m2m -pix_fmt yuv420p -b:v 4M -c:a aac -b:a 160k -f mpegts test.ts
```

### Event selector

With the dependencies of both profiles installed, run from `live/`:

```bash
python3 rig.py --host 0.0.0.0 --data "$HOME/kuboshow-data" --shader-python "$HOME/kuboshow-shader/bin/python"
```

Open `http://PI-IP:8079`. The page says in plain words what the desk is doing (starting, running on the projector, running without one, or being restarted) and has an **Open the desk** link. The selector starts in the Unified Desk. When switching profiles, it stops the previous process, starts the next one and offers a link to its desk. The switch interrupts the image, so it's best done between passes. The saved running order remains on disk. With `--headless`, you can rehearse the switching and joysticks from a computer without occupying its screen.

Development testing included switching between profiles, desk operation in Chromium, Shaderbang renderer compilation, OpenGL ES fragment rendering, text changes, blackout and HTTP control with simulated MIDI, PCM and GPIO. The Pi's total memory, dropped frames and latency with the three event USB devices remain to be measured.

### Autosave and recovery

About two seconds after something changes, the desk writes the whole session to `<data>/recovery/session.json`: the show with its unsaved edits, the shader, the scene and cue on air, auto-cycle, and whether it was playing. While it plays, the position is refreshed every 30 seconds. The project files are never touched: only **Save** writes them.

After a crash, a power cut or a normal restart, the desk opens that session again, on the scene that was on air. Blackout and freeze are not restored, and neither is the undo history. A notice at the top of the page says what came back and from when:

- **Keep it** closes the notice. Saving or opening a project closes it too.
- **Open the saved version** (or **Start an empty show**, when the show was never saved) drops the changes that were not saved. **Undo** brings them back.

If the desk was told to open another project (`--project` or `KUBOSHOW_SHOW`), that project wins and the session is offered in the notice instead. The same happens when the desk goes down three times in a row within 20 seconds of restoring, so a show that crashes it cannot keep it from starting. If the copy cannot be written, for example because the disk is full, the notice says **Autosave is not working**.

`desk.py --no-recovery` turns all of this off. `POST /api/recovery` takes `{"action": ...}` with `keep`, `discard`, `restore-offer` or `drop-offer`, and `recovery` in `GET /api/state` has `savedAt`, `unsaved`, `error`, `restored` and `offer`.

### Starting without a projector

The projector does not have to be on when the Pi boots. If the rig finds no projector (switched off, an HDMI converter that is not detected, a venue not yet set up), it still starts the desk, in *preparation mode*: the desk renders off-screen (`--mesa`), the web page works normally, and a notice at the top of the page says **No projector detected** and that nothing is being projected. A short reason may follow, such as "The projector output could not be opened." The **✕** on the notice hides it for the rest of the browser session. Use this time to build the show: nothing you do reaches a wall until the desk moves onto the projector.

- **Connect or switch on the projector.** The rig watches the HDMI connectors. Once a projector has stayed connected for a few seconds, the rig restarts the desk on it by itself, the autosave puts the session back with its unsaved changes, and the page reconnects.
- **If the autosave is off or failing and you have unsaved changes**, the rig does not move on its own, because a restart drops anything not saved. The notice then says that a projector was detected. Save the project (**Save** in the top bar), then press **Switch to the projector** in the notice. If something is still unsaved the button asks once more (**Switch anyway (unsaved changes are lost)**). The rig page at `http://PI-IP:8079` has the same action as **Start it on the projector now**.
- **If the desk cannot use the projector** (the output cannot be opened, or the desk stops within seconds of starting on it), the rig falls back to preparation mode with the reason, and tries the projector again after a cooldown of one minute that doubles up to ten minutes.
- **If the desk stops**, the rig restarts it by itself, waiting longer after repeated failures (up to 30 seconds), and the desk puts its last session back. Without an autosaved session it reloads the last saved project the rig saw open (it checks every 30 seconds). The rig page says what happened and when it will try again.

Technical fields:

- `desk.py --no-screen-reason TEXT` records why the desk has no projector. It requires `--mesa`, and the rig passes it when it starts the desk without a screen. Without it, the page shows no notice, so a desk you start by hand with `--mesa` or `--headless` for rehearsal stays quiet.
- `GET /api/state` on the desk has `display` (`"screen"` for DRM/HDMI output, `"none"` for off-screen or headless) and `displayReason` (the text, at most 200 characters, or `null`). The notice shows only when `display` is `"none"` and `displayReason` is set.
- `GET /status` on the rig (port 8079, readable from the desk page) returns `active`, `alive`, `pid`, `phase` (`stopped`, `starting`, `running` or `waiting`), `display`, `screenDetected`, `headless`, `reason`, `lastError`, `retrying`, `nextRetryIn` (seconds), `needsRestart` (a projector is available and the desk is not on it), `switchBlocked` (`"unsaved"`, `"unknown"` or `null`) and `restarts`. `POST /shader` on the rig restarts the desk and tries the projector.

## Shader Desk: Desk VJ

![Animate dialog: Wave style with a preview of the curve](img/animate.png)

![Timeline with three animated tracks](img/timeline.png)

Desk for live projection: GLSL shaders, timeline, links from any source to any parameter, and up to four projectors with edge blending. Lives in `live/shaderdesk/`.

```bash
python3 shaderdesk/desk.py --host 0.0.0.0 --port 8090 --data "$HOME/kuboshow-data/shows"   # on the Pi, see installation above
python3 shaderdesk/desk.py --headless --port 8090                                          # desk and API only, no GPU
```

The interface (`http://PI-IP:8090`) opens on **Play** and groups its panels in the left bar as **Start**, **Build** and **Connect**; **+ Advanced** adds **Live** and **Advanced** (see *Built-in help*). The main ones: **Desk**: the shader picker, transport, output monitor, history, and every control of the decks, mix and effects. **Scenes**: save looks and run them as a cue list. **Projection**: virtual canvas with one region per projector, crop, blend, gamma, brightness, draggable corners with exact homography, keystone, deformation mesh, and zones. **Timeline**: animations and recorded movements as tracks with linear or step keys (see below). **Library**: start a show, projects, shaders, demos, audio presets, clips. **Inputs**: live sources and linking. **Devices**: switches MIDI, sound, OSC and more on from the web. **Triggers**: rules by event.

- **Choose a shader.** The **Shader** button at the top of the Desk, **Choose shader** on a surface, **Living wall** and an act's **change…** open the same chooser, with the picture of the wall always in view. Tap a shader and it is on the wall at once; the chooser stays open. **Keep** leaves it there; **Go back** returns to what was there when you opened it (the notice after **Keep** offers it too). Theme buttons (**Christmas & snow**, **Fire**, **Water**, **Space**, **Calm**, **Nature**, **Tunnels**, **Party**, **Retro**), **★ Favorites**, **Recent** and **With knobs** narrow the list, and the search also knows the theme words, so "snow" or "fire" finds shaders whose names say neither. The themes come from names and catalogue notes: the catalogue has no drawn Christmas scenes, only snow-like, starry and warm-light looks. Shaders that show almost nothing in their thumbnail come last, **Heavy** marks the ones that can slow the Pi, and the last search is remembered. The chooser says when the tap will not be seen (blackout, a frozen output, surfaces with their own content) and offers to show the shader on deck A if no deck has one. The list is kept in `ui/shader_tags.js`, written by `tools/make_shader_tags.py`.
- **Effects (Desk).** Twelve tiles put an effect on with one tap and take it off with another: Glow, Glitch, Kaleido, Mirror, Swirl, Trails, Pixels, Heat, Neon, LED wall, Ripple and Strobe. Under an active one are its **strength** (remembered for next time) and **To the beat**, which makes it jump on every beat with one of the four slow waves; **Tap the beat** sets the tempo. **All off** removes every effect (with **Undo**), and **All effects** opens the full list of thirty-two sliders under **Post-processing**. Effects work on the main picture only, not on surfaces with their own content; Glow and Glitch are marked **Heavy** because they cost the most on the Pi.
- **Desk sections and controls.** The Desk groups its controls in sections. The sections for the sources your decks use (shader, image, 3D object, text…) are open, and the others are collapsed with a note on when they apply ("Used when a deck is set to…"). Open or close any section by pressing its title; the browser remembers your choice. Every control has a **⋯** menu: **Link to a knob or input…** (then move a MIDI knob or fader), **Animate…**, and **Reset to default**, which also stops whatever was moving the control by itself (a slow wave, the clock or the sound; one **Undo** brings both back). A chip says in words what drives a control (**⚡ Moving by itself**, **⚡ On the beat**, **⚡ Follows the sound: Bass**, **⚡ Linked to** a controller) and its **✕** stops it. While layers draw the picture, the deck selectors are off and point to **Layers** or **Scenes**, and **▦ Animated by the timeline** means a timeline track moves it. Double-click a control's name, or press and hold it on a touch screen, to reset it to its default.
- **Library.** **Start a show** and **Demos** load a ready-made show and **Audio presets** a sound reaction; each replaces the open show. The Library says what would be replaced and asks only if the show has changes that are not saved as a project, so save first under **Projects** (name, **Save project**; **Load** on a listed project). **Shaders**: search, filter by cost (**Low** runs smoothly on the Pi, **High** can drop frames), **★ Favorites**, **With knobs** and **Commercial use**; star a shader to keep it first, and tap a card to put it on screen (the one on screen reads **On screen**). The advanced view adds **Deck A** and **Deck B** buttons to each card. **Clips and video rundowns** uploads MP4s (see *Clips and running orders in the unified Desk*). **Export / import show** downloads the show as a file or imports one (importing replaces the open show).

- **Unmeasured shaders.** The Library normally lists only shaders with a frame rate measured on the Pi for the current output mode. A `shaders/unmeasured.json` file (`{"shaders": {id: {"sha256": …, "gpu_ms": number or null, "note": …}}}`) can name further shaders of that folder; they appear only when **Measured only** (on by default) is switched off, marked **Not measured on the Pi** and, if known, with the time of one frame in a GPU test at 640 × 360. A shader that the measurement report mentions is never taken from this file, so a shader that failed the measurement stays out. The two-projector Library does not list them.

- **Import your own shader.** In **Library → Shaders**, press **Import shader**, paste the code or choose a `.glsl`, `.frag`, `.fs` or `.txt` file (at most 128 KB), give it a title and, if you wish, author and licence. Three forms are accepted: **Shadertoy** (`mainImage`, one pass, no `iChannel` input without a supplied texture); a **standalone GLSL ES / WebGL fragment** with `void main()` that reads time and resolution from uniforms such as `u_time`, `u_resolution`, `iTime` or `iResolution` and writes `gl_FragColor` or one `out`; and **ISF** (the `/*{ … }*/` header) with inputs of type float, long, bool, color and point2D. The first four numeric ISF inputs (float, or long without a list of values) become **Knob 1–4**: knob 0 gives the input's MIN, 1 its MAX and the centre (0.5, where knobs start) its DEFAULT; if the DEFAULT is MIN or MAX itself, the knob runs straight from MIN to MAX and the centre is halfway. The result of the import lists each knob's range. The other inputs stay at their DEFAULT. Images, audio inputs and multi-pass shaders are refused. The desk compiles the shader before saving it and reports errors with the line number of what you pasted; the compile can make the output hitch for a moment, so import before the show. With `--headless` there is no renderer and the shader is saved without compiling. Imports are stored in `user_shaders/` in the desk data directory, their ids start with `user_`, and they can be used wherever a shader can: the Desk, scenes, zones, layers, triggers and the agent API. They have no thumbnail and no measured frame rate. Replacing one asks first; **Delete** removes it, and scenes or zones that used it will not find it. A portable show package does not include them: copy `user_shaders/` to the other machine.
- **Link and learn (Inputs).** **Live sources** lists every source that is sending, with its value as it moves. Three ways to link one to a control: tap a **Quick link** (Bass → Level, Beat → Pulse, Treble → Hue, Mids → Glow, Slow wave → Speed; tap it again to remove it); or choose the control under **Learn**, press **⚡ Learn** and move a knob or make a sound, and the first thing that moves gets linked (if nothing moves, Learn stops by itself after 20 seconds); or press **Link to…** on a live source and pick the control from a searchable list. **Knobs 1–4 → Learn** asks you to move four MIDI knobs one after the other. **Active links** show each link's source and the resulting value live. Set where the control starts and ends (in percent), press **⇅ Invert** to swap the ends, choose a **Smoothing** preset (Off, Fade out, Light, Medium, Heavy), and, in the advanced view, open **Fine tune** (Ignore below, Rise time, Fall time, Curve). With no hardware, open **No hardware? Simulate one**, pick a source and drag the slider: it appears in Live sources as if it were real, so you can try links and rules without a controller. Normalized sources are `midi.cc.CHANNEL.N`, `midi.note.CHANNEL.N`, `midi.pitch.CHANNEL`, `audio.{rms,level,bass,mid,high,beat,bpm}`, `osc.<path>`, and `gpio.N`.
- **Devices (hub.py).** `hub.py` translates hardware to those sources and `desk.py` manages it: in the **Devices** panel each input is a card with one switch: **Sound**, **MIDI controller**, **Phone or tablet (OSC)**, **Gamepad**, **Rehearsal** (simulated sources, no hardware) and, in the advanced view, **Buttons on the Pi (GPIO)**, **Lighting desk (Art-Net)**, **Lighting desk (sACN / E1.31)** and **Analog knobs (ADS1115)**. Flipping a switch saves the configuration to `<data>/hub/hub.json` and restarts the hub by itself. A badge on each card says **Off**, **Receiving data** (with the number of signals), **No signal: nothing is coming in** (Sound) or **On, waiting for the first signal** (the others). Detected MIDI ports and audio cards are listed in the cards; **Look for devices again** rescans. The UDP port, DMX universes, GPIO pins, I²C addresses and the MIDI ports are under **More options** (advanced view) and wait for **Apply and restart**, which saves and relaunches the hub. The hub status at the top has **Start**, **Restart** and **Stop** and a log. It starts with the desk if something is active and stops with it. The flags `--midi [PORT] --audio [DEVICE] --osc PORT --gpio N,N --simulate` of `desk.py` and `rig.py` (which forwards them) seed and save that configuration; without flags, it sends the saved one. You can still launch it manually: `python3 shaderdesk/hub.py --url http://127.0.0.1:8090 --midi --audio --osc 9000 --gpio 17,27`.
- **Animate a control (Timeline).** Press **+ Animation** (or **Add an animation…** on an empty timeline, **Animate…** on a track, or **Animate…** in a Desk control's **⋯** menu; the menu entry reads **Edit animation…** when the control already has one). In **Animate a control**, pick the control (the list is searchable), a **Style** (Fade in, Fade out, Ramp, Pulse, Wave, Sawtooth, Bounce, Steps, Random, Blink, Step through or Hold, depending on the control), the **Values**, and **When** it happens: **Starts at** and **Lasts**, plus Repeats, Levels or Changes when the style uses them. The **Preview** shows the result as a curve (grey dashes: what is there now; teal: the new animation), and **Try it on the output** plays it without saving. If the show is too short, tick **Make the show … long so it all fits** and it is extended. If the control already has an animation, choose **Replace only this stretch (keep the rest)** or **Replace the whole animation of this control**. **Apply** saves the animation as a single history step, so one **Undo** reverts all of it. The second tab, **Continuous (no timeline)**, makes a number control swing with the tempo clock for as long as the show runs: choose **Shape** (Sine, Triangle, Ramp or Random), **Speed** (every beat, or every N beats), **Low** and **High**, and press **Start moving**. It takes one of the four slow waves (`lfo.1` to `lfo.4`), switches the tempo clock on if it is off, replaces any input already linked to that control, and is saved with the show without adding anything to the timeline.
- **Show length and keys (Timeline).** Type the length under **Show length (s)** or press **30 s**, **1 min**, **3 min** or the song length. Shortening the show removes the keys after the new end; **Undo** brings them back. With a mouse, double-click a lane to add a key, drag a key to move it, right-click or press **Delete** to remove it, **Shift**+click to switch it between smooth and step, **Ctrl**+wheel to zoom, and click the ruler to move the playhead. On a phone or tablet, tap a lane to move the playhead; press **✎ Edit keys**, then tap a lane to add a key and drag a key to move it. The bar under the timeline deletes the selected key or switches it between smooth and step. **−**, **+**, **Fit** and the slider zoom and scroll.
- **Record controller movements (Timeline).** With the timeline running (play), press **⏺ Record**, move sliders or linked MIDI/OSC controllers, and press **⏹ Stop recording**: each touched parameter becomes a track with simplified keys (those that linear interpolation reproduces with an error less than 0.005 and never exceeds 256 keys per track are discarded; non-numeric values, like enumerated and booleans, are saved as steps). If you record over an existing track, only the recorded segment is replaced, and the rest is preserved. The selector next to the button quantizes times to a grid (1/16, 1/8, 1/4 (beat), 1/2, or Bar) according to the musical clock's BPM; without an active clock or with «No grid», real times are preserved. The recording is discarded if canceled with `POST /api/record {"action":"cancel"}`, and it can be undone with the history. If the loop wraps during recording, samples before the wrap are discarded, and the recorded segment goes to the end. API: `POST /api/record` with `{"action":"start","params":["hue"]}` (`params` optional), `{"action":"stop","grid":1}`, or `{"action":"cancel"}`; the state returns `recording`. There are no markers, region loop, copy/paste keys, or smoothing yet.
- **Simulated MIDI (no controller).** `python3 live/shaderdesk/tools/midi_sim.py --port 14:0 --demo` injects faders (CC1/7 and CC1/1), channel 10 pads (notes 36-38), and pitch bend into `Midi Through` with `aplaymidi`; also `--cc CHANNEL:CC:VALUE` and `--note CHANNEL:NOTE:VEL`, and `--list` shows write ports. With `hub.py --midi 14:0` (or the *Devices* panel with that port), it arrives by the same path as a real UA-25. `test_midi_sim.py` checks it end-to-end and skips if no ALSA.
- **MIDI and OSC feedback (hub.py manually).** With `--midi-out AMIDI_PORT` (the port comes from `amidi -l`, e.g., `hw:1,0,0`), the value of each parameter linked to a `midi.cc`, `midi.note`, or `midi.pitch` source goes back to the controller: it lights its LED or moves its motorized fader when the parameter changes from the interface, a scene, or an LFO. With `--osc-out HOST:PORT`, it emits a UDP message `/kuboshow/<parameter>` (float 0..1; `.` becomes `/`, e.g., `/kuboshow/outputs/0/opacity`) for each parameter linked to a MIDI or OSC source. The hub reads the state every 0.1 s and only sends changes; what the controller itself just sent is not returned, so a motorized fader doesn't loop. To activate a note LED, link the parameter (boolean or enumerated) to `midi.note.CH.N`: 1 = note on, 0 = note off. This mode is not yet in the *Devices* panel or `hub.json`: it's launched manually.
- **Multi-projector.** Each output has region, crop, blend ramp, gamma, brightness, corners, mesh, and keystone. **Distribute in row** and **Auto-overlap** calculate regions and ramps. `desk.py --output N` selects an output and `--dual-drm` uses outputs 0 and 1 with a Pi's two HDMIs.

### Two projectors on the same Pi

With free DRM outputs and both HDMIs connected, use the Desk's environment and SDL2 with KMSDRM support (`libsdl2-2.0-0` on Raspberry Pi OS).

```bash
~/kuboshow-shader/bin/python live/shaderdesk/desk.py --dual-drm --mode 1280x720 \
  --device /dev/dri/by-path/platform-gpu-card --host 0.0.0.0 \
  --data "$HOME/kuboshow-data/shows" --video-data "$HOME/kuboshow-data"
```

Both projectors must announce the same mode and frequency. In a new project, the Desk opens two regions in a row with a 10% blend. Adjust each projector in **Projection**. The web monitor shows output 0.

The scene is drawn once. In the initial 720p profile, the canvas renders at 1216 × 360. Each projector applies its geometry and blend to 858 × 482 and scales the result to 1280 × 720. `--projection-scale 1` increases the resolution of the projection passes. The dual Library presents shaders with a 95th percentile of up to 35 ms in the two EGL outputs test, with the initial scale, 9 × 9 mesh, and blend. The measurement covers the render and scaling on the Pi. It remains to check the simultaneous presentation with two physical projectors.

### Projection parameters
- **Demos** in `demos/`: `apertura`, `audio_reactivo`, `midi_live`, and `dos_proyectores`. `make_demos.py`, `make_textures.py`, and `make_models.py` regenerate demos, textures, and OBJ objects from `assets/`.

### Links per output

In **Inputs**, choose the parameter with the name of its output under **Learn** and press **⚡ Learn** before moving the MIDI fader or OSC source. For a slow wave (LFO), set it up under **Slow waves (LFO)** in **Tempo**, then press **Link to…** on its **Slow wave N** row in **Live sources** and pick the output parameter. The range extremes (in percent) can be edited, or swapped with **⇅ Invert**, in **Active links**. Save the project to preserve the link and the output's starting adjustment.

The API uses paths like `outputs.1.brightness` for the second output's brightness, `outputs.0.blend.l` for the first output's left blend, and `outputs.0.corners.2.1` for the bottom-right corner's vertical displacement. It also supports the components of `region`, `crop`, `blend`, and the scales `gamma`, `blendGamma`, and `blendPower`. If a combination exceeds the limits of a region or crop axis, the saved adjustment of that axis is used.

### Projection geometry

The shader calculates the crop, inverse mesh, inverse homography (with keystone added to the corners), limits, and blend mask. Then it samples the region and decks, composes the title, adjusts gamma, black level, and brightness, and applies the trail or keystone.

Global margins `left/right/top/bottom` are measured within each output's crop. In the remaining space, `cropStart` and `cropEnd` (0 to 1, left to right) bound the window. The content fits that window, and the edges are black. If the end is equal or before the start, the output is black.

![Six geometry configurations over the same grid](img/projection-geometry.png)

1. **Corners (exact homography).** `corners` stores four displacements `[dx, dy]` (TL, TR, BR, BL) in normalized crop coordinates, each between −0.3 and 0.3. With them, the projective homography from the unit square to the quadrilateral is calculated (Heckbert), and the shader applies its inverse, so that lines remain straight over a tilted wall. If the quadrilateral is not convex (crossed corners), it is ignored, and the identity is used; the panel draws it in red with «⚠ crossed corners».
2. **Keystone.** The global parameter `keystone` (−0.6 to 0.6) moves the top (positive) or bottom (negative) corners horizontally and is added to `corners` before calculating the homography. It can be linked to a controller like any other parameter. When dragging a corner, the panel subtracts the keystone displacement, so the saved `corners` is only your adjustment.
3. **Deformation mesh.** `warp` is `{"cols": C, "rows": R, "points": [[dx, dy], …]}` with C and R from 3 to 9 and the points in row order (`j*cols+i`); each displacement is limited to ±0.5. The displacement is interpolated with a Catmull-Rom bicubic spline (tau 0.5, neighbors bounded at the edges) and acts in screen space after the homography, so the grid is regular even if the quadrilateral is a trapezoid. The inverse of the deformation (two fixed-point iterations, `u = s − D(u)`) is not calculated per pixel: it is baked into an RG16F texture of 64×36 (`warplut.py`, a mini GPU pass) only when the nodes change, and the output shader makes a single bilinear read. The LUT error is less than 0.5 px with displacements up to ≈ 0.10; with larger values, it grows (you can increase `WARP_LUT_W/H` in `proyeccion.py`). Baking costs ≈ 1 ms on the Pi 4. It is only active if any node is not zero; if not, it is compiled and the variant without mesh is used. Removing it is sending `{"warp": null}`.

**In the Projection panel:**

- Corners, keystone and mesh shape the whole picture of an output **without zones**. Once an output has zones they are not applied to it, and the panel says so there; line the zones up with **Move all zones**.

- Under **Corners and keystone**, press **◢ Corners** or **⌗ Mesh** to choose what to drag (**⌗ Mesh** is available once a mesh exists). The deformed contour and the homography guide (discontinuous) are drawn over the canvas. The **Keystone** slider and the eight corner fields sit below. **▦ Test** projects a grid on the selected output to align it.
- In **Deformation mesh** (advanced view), **＋ Create mesh** generates a neutral 5×4 mesh; change columns and rows (3 to 9), and the shape is resampled. **≈ Smooth** reduces noise between nodes, **↺ Neutral** sets all nodes to zero, and **✕ Remove mesh** deletes `warp`. Each section has its own **↺ Reset** (in **Corners and keystone** it resets the corners and the keystone) and a one-line summary when it is closed.
- Click the canvas to give it focus and move the selected handle or node with the **arrows** (1 px of 640 × 360; with **Shift**, 10 px).
- **Copy to → N** (in **Deformation mesh**) duplicates the current output's corners and mesh to another output.

**Check without hardware.** `tools/glwarplut.py warplut` checks the LUT against `proyeccion.warp_inverso` (< 0.5 px) and that it doesn't leave GL state. `tools/glproyeccion.py [DIR_PNG]` (with `LIBGL_ALWAYS_SOFTWARE=1`) renders the test grid in Desk and checks the identity, homography, keystone, mesh, blend mask, and GL errors; a 30° wall and a 30° wall with cylinder are within a few pixels of content. With `DIR_PNG`, it saves the captures and the `proy_hoja.png` sheet of the previous figure. The numerical logic (homography, spline, inversion) is in `proyeccion.py` and tested without GPU in `test_proyeccion.py` and `test_proyeccion_show.py`.

![Projection panel in mesh mode](img/projection-mesh.png)

### Projection zones

![Zones tab: three zones with the content cards](img/projection-zones.png)

1. Select the physical output in **Projection** and open the **Zones** tab (next to **Projector layout**). Use **Project grid** to see the alignment pattern on that projector.
2. The canvas is at the top and the shapes sit in one row under it (it scrolls sideways on a phone): **Rectangle**, **Arch**, **Circle**, **Triangle**, **Rounded**, **Hexagon**, **Star** or **Full screen**, or **Draw zone** to tap 3 to 16 points along the surface; **Draw mask** starts a cutout to keep a window or opening dark. While drawing, **Remove last point** (or Ctrl+Z) takes back a point and nothing else; select **Close contour** or tap the first point again. Drag the white dots onto the surface and drag the zone, from inside or from its line, to move it. To add a dot, click the line with a mouse, or press and hold it for half a second on a touch screen until the ring closes; a plain tap changes nothing (**Outline points** also has **Insert vertex** and **Remove vertex**). The middle of a zone always moves it, and on a small zone the dots are easiest to grab from just outside. On a touch screen a tap on another zone only selects it, a quick swipe up or down scrolls the page, and two fingers zoom and move the view without touching any zone. With no dot chosen the arrow keys move the whole zone by one projector pixel (Shift ten, Alt a quarter), stopping at the edges of the picture. A shape with eight points or more (**Arch**, **Circle**, **Rounded**, **Star**, or a traced one) shows a box instead of dots: drag its round corner handle to make it wider or taller, and press **Edit points** to work on the dots (**Done with points** goes back; a contour you have just drawn keeps its dots). With a dot chosen they move that dot, and **Esc** goes back to the whole zone. Nearby vertices snap together to align two surfaces along an edge. Hold Alt to move freely.
3. Right under the canvas are **Undo** and **Redo**, **Duplicate**, **Delete** and **What it shows**, which jumps to the content of the selected zone. **Delete** acts at once and its notice has an **Undo** button, as do **Split into grid** and **Remove frames**. On a keyboard, **Delete** removes the selected dot, or the zone when no dot is chosen, and **Ctrl+D** duplicates it. Further down (beside the canvas on a wide screen) are the list of zones and the selected one's **Name**, **Enabled**, **↑ Earlier** and **↓ Later** (the order matters because masks cover the zones under them). Under **What it shows**, choose the content: **Solid colour**, **Gradient**, **Pulse**, **Outline**, **Shader** (a **Shader** from the catalogue), **Video**, **Image**, **Main picture** (a region of the current scene) or **Mask**. Masks cover lit zones and the space outside all zones stays dark. **Brightness** sets the level, and Pulse also has its own period and phase. To fill the others the same way, press **Use this on all windows** (or doors, signs and so on, taken from the names) or **Use this on all zones**: content, colours, brightness, edge fade and any clip or picture are copied, while shapes, names and frames stay; masks and a full-picture background are left alone. One **Undo** takes it back, and the notice says which zones kept what they had because of the four-shader or four-video limit, or because they have a timeline of their own.
4. Set the show duration in **Timeline**, or in the **Animate** tab. Use the playhead to pick a time and press **Add keyframe at playhead** under **Brightness keyframes**. **Fade** interpolates to the next keyframe and **Hold** keeps the level until the next keyframe. Brightness 0 turns a zone off. To change what a zone shows over time, see *Zone timelines*.

**Move all** (next to **What it shows**) is for a projector that got bumped: it opens the pad of the phone page and moves every zone together, with **Turn**, **Smaller**, **Bigger**, small or big steps, or **One corner** to pull a single corner. A full-picture background stays where it is, morph shapes go with their zones, and each press is one **Undo** step (keep it pressed to move further). A move that would squash a zone against the edge is refused.

Zone vertices use coordinates within the physical projector image. The output crop, blend, and color controls still apply. Each contour supplies its own geometry in zone mode. A convex four-point contour uses perspective mapping and other contours clip the scene in their bounding box. Use **Which part of the picture** (Left, Top, Width, Height) to place different parts of the same scene (or of the same shader frame) on adjacent surfaces.

A **Shader** zone renders the shader you picked with **Choose shader** (the shader chooser, see *Choose a shader*) into its own frame and crops it with the zone's source region. The colour field does not apply. At most 4 zones of a projector can run a shader, even when they all run the same one (each is drawn at the size of its zone, so only zones of exactly the same size can share a render pass). With two projectors there are 4 render passes between them: zones beyond that stay dark unless their shader and size match another. Each pass costs frame time, so mind the budget below: a note appears under the zone list when the set-up is likely too heavy for the Pi. Shader zones follow the same blackout as every other zone and ignore the layers.

**Video and Image.** Press the card to pick a clip from the gallery or a picture from the grid, or to **Upload** one from the phone or laptop (MP4 up to 512 MiB; PNG, JPEG or WebP up to 25 MB; a JPEG up to 40 megapixels, PNG and WebP up to 16). The uploaded file is used at once. The zone shows it from the start to the end of the show, over black, and a clip shorter than the show loops. The row under the cards names it, with **Change** and **Fit**: **Fill** covers the zone and crops what is left over, **Whole picture** shows all of it. If you have given the clip its own times in **Animate**, **Change** keeps them. A card replaces whatever the zone showed; if the zone has timeline acts you are asked first. Pick another card to go back. In a show shorter than 10 s where nothing is timed yet, the first clip or picture also makes the show 60 s long (longer for a longer clip) with loop on; one **Undo** takes back both. When you change the show length in **Animate**, **Timeline** or **Create event**, clips and pictures that fill the show follow it.

Uploaded pictures are turned upright, reduced to at most 1920 px and saved on the desk (transparency is kept). They also appear in the **Media** shelf, in act contents and in the image and channel controls of the decks, and travel in portable show packages. Delete them with **Delete** in the picture grid; zones that showed one go dark. The desk keeps up to 96.

#### Map a venue from a photo

1. Open **Projection → Zones** on the output you want to align. Press **Project border** to temporarily replace that output with a numbered border. Photograph the whole border and its surroundings. Press **End border** to restore the picture. The chart respects crop and blackout. An uncropped output makes all four corners visible.
2. Drop a JPEG, PNG or WebP on the canvas or click **Reference photo** (up to 20 MB). Tap the outer corners of the border clockwise, starting at the top left. Use **Undo point** to correct a tap and **Align photo** to remove perspective. **Use full photo** fits the entire image to the projector aspect ratio. Four corners work best for a flat surface. Check depth changes against the real projector.
3. Choose **Auto trace** or **Trace mask**, then tap a surface of fairly uniform colour. The tool follows the outside of the connected area, simplifying it to at most 16 vertices. **Accept contour** sends the shape to the show. Cancel and try a lower tolerance if the selection leaks across an edge, or a higher tolerance if it misses part of the surface. Trace holes separately as masks. For complex lighting, draw by hand with **Snap to edges** enabled.
4. Use **Expand** for a larger canvas. Zoom up to 8× with the buttons or the wheel over the focused canvas. Pan with the middle button or turn on **Pan** for touch. Tap the percentage to fit. Arrow keys move the selected dot, or the whole zone when no dot is selected, by one output pixel, Shift for ten or Alt for a quarter pixel. Without output dimensions the step assumes 640 × 360.

The photo stays in memory in the current tab. Switching outputs, removing the photo or reloading clears it. Only accepted contours and show settings go into the project. Removing the photo keeps the zones. The canvas uses static shader thumbnails for placement. Check animation and perspective on the monitor or projector.

**Find surfaces** does step 3 for the whole photo: it looks for the areas that stand out from the wall (windows, doors, signs), traces each one and adds them as zones in one **Undo** step, skipping surfaces that already have a zone. It uses the same **Tolerance**. Even light works best; delete what you do not want and trace the rest by hand.

#### Set up a facade from your phone

For projecting on a building without drawing anything by hand. It takes about two minutes, one person, standing in the street.

**What you need:** the projector switched on and pointed at the building, the desk running, and a phone on the same network. On the phone open `http://PI-IP:8090/facade`, or follow **Set up a facade from your phone** in **Create event** or **Projection → Zones**. With operator access on, the phone asks for the token once. It works best after dark, or at least out of direct light. The page uses the first output, and each step says what the wall is showing.

1. **Light the wall.** Press the button. The projector turns the whole picture white with a square mark near each corner. If the desk is blacked out, the page says so and offers **Turn it on**.
2. **Take the photo.** Stand where all four marks fit, hold the phone level and take one picture (or use one from the gallery). Standing a little to one side is fine. The photo is straightened to what the projector sees and never leaves the phone.
3. **Check the shapes.** Windows, doors, round windows and signs are found and coloured by kind. The marks are off by now. Tap a shape to say what it is or to **Delete** it; tap a window that is missing to add it (**Put a box there** if its edge is not clear). Up to 14 shapes.
4. **Choose a look.** Tap a card: it is fitted to your shapes and put on the wall at once, and changes by itself every 20 seconds. Try as many as you like. A look replaces the scenes and cues of the open show; **Undo** brings them back.
5. **Line it up.** Look at the building and move the picture until it sits on the real windows: arrows, **Turn**, **Smaller** and **Bigger**, in **Small steps** or **Big steps**, or **One corner** to pull a single corner. Keep a button pressed to move further; **Undo** takes back the whole press. Then give the facade a name and press **Save this facade**. It is saved as a mapping template: another day, press **Apply "name"** in **Create event → Choose where to project**.

**Back** goes one step back without losing the others, and the bars at the top jump to any step already done. Trying another look keeps the lining up; a new photo starts it afresh. The page also keeps its place if the phone reloads it after the camera.

**If the marks are not found:**

- Step back until all four fit in the photo, with a little wall around them.
- Keep street lamps, headlights and lit windows out of the picture, and hold the phone level and still.
- Check that the projector is focused and that the marks fall on wall, not on glass or into the sky.
- Or press **Tap the corners by hand** and drag the four dots onto the middle of the marks; a magnifier shows what is under your finger.

#### Living wall

**Living wall**, in the row of shapes, fills the picture behind the other zones with a shader that knows where they are. Draw the windows, doors and signs first (or use **Find surfaces**), then choose one of the twelve:

| Shader | What happens on the wall |
| --- | --- |
| Facade Relief | Stone with deep openings; a lamp travels over it and the edges throw long shadows. |
| Facade Rain | Water parts over each opening, follows its sides and drips from it. |
| Facade Fire | Flames climb out of the openings and lick up the wall. |
| Facade Growth | Glowing ivy creeps out of every contour and withdraws again. |
| Facade Cracks | The wall breaks around the openings and shines with molten light. |
| Facade Bricks | A wave pushes the bricks out one after another, with light behind them. |
| Facade Ripples | Rings of light leave the openings and cross. |
| Facade Circuit | Traces and pulses that gather at the openings. |
| Facade Topography | Contour lines flow out over the wall. |
| Facade Swarm | Glowing ink rides a wind that streams around the openings. |
| Facade Blueprint | A laser sweeps the wall and leaves an architect's drawing. |
| Facade Echo | Every opening sends neon copies of its outline outwards. |

The insides of the zones stay dark, so what you put in them shows on top. They follow **Hue** (50 keeps the designed colours), their four controls and the bass. They also work as the base shader of a scene: the main picture sees every zone, and with no zones it shows a sample facade. A facade shader on a single zone with nothing over it follows that zone's own outline from the inside.

On the Pi 4 they take 3 to 20 ms per frame (offscreen, 640 × 360; the output pass comes on top). They have not been measured on a projector yet, so the Library lists them as **Not measured**. If an outline morphs at the same time, add 5 to 15 ms.

To write your own, declare `//! iChannel0 = contours` and use `contourDistance(uv)` (picture heights, negative inside a zone), `contourEdge(uv)` (position along the contour 0 to 1, a number per zone, contour length), `contourNormal(uv)` and `hueShift(color)`.

Try **Library → Demos → Living Facade**: twelve scenes with **GO** cues over four windows, a door and a rose window that turns into a star, a flower and a heart. The Pi 4 draws its scenes at 28 to 38 frames per second (offscreen, 800 × 600). If your own facade is slower, bring frames back to the edge (offset 0) with a small halo first, then stop the morph.

![The twelve scenes of Living Facade rendered on Mesa](img/living-facade.jpg)

#### Morph an outline

Select a zone and press **Morph the outline**. The zone visits up to six other shapes and comes back to its own. Add them from the library (circle, star, diamond, triangle, hexagon, flower, heart, cross, bolt, arch) or take the **Outline of another zone**. **Full tour** is the time for the whole round, **Rest in each shape** how long it stays in each, **Change** how it moves (Smooth, Elastic, Snap, Even) and **Path** whether it goes round or there and back. On a four-point zone the shapes follow its perspective.

**Motion** moves the outline as well, with or without other shapes: it can breathe, ripple, wobble, spin, swing or shiver. **Follow the bass** makes it stronger with the sound. **Surprise me** picks a combination.

The content stays still behind the new outline, and frames, outline looks and living walls follow it. **Same morph on every zone** copies it to the others: together, from left to right or from the centre. The dots you drag are always the zone's own outline; the canvas shows the other shapes as faint lines. The morph follows the show playhead, so a paused show stands still.

#### Build a look across surfaces

- **Media** below the canvas searches the shader, image and MP4 libraries (**Browse clips** opens the clip gallery). Drag a card onto a surface or drop it in empty space to create a rectangular zone. On touchscreens tap a card to target the selected zone. A shader changes the base look. A picture or clip fills the whole show, like the **Image** and **Video** cards; on a zone that already has other acts it instead adds an act from the next free slot at or after the playhead to the next act or show end. Adjust timing and fit in **Animate**. When nothing matches, the shelf offers to upload a clip or a picture.
- **Rounded panel** and **Hexagon** are editable polygons. **Edge fade** softens a fill inward to black over 0–64 projector pixels. Leave it at zero for hard edges and the fastest rectangle path. Masks stay black. Animated outlines and frames use their own stroke and halo.
- For two or more enabled **Main picture** zones, **Span** calculates source regions across their combined bounds, preserving gaps. Repeat after changing the layout.
- **Split into grid** (under the selected zone) replaces a convex four-point zone with 2 × 2, 3 × 2, 4 × 2, 3 × 3, 4 × 4 or your own **Columns** × **Rows** of tiles (1 × N and N × 1 included) that follow its perspective, so a slanted wall gives tiles that shrink with distance. The tiles touch unless you set **Gap (px)**, in projector pixels, for separate windows: the outer edges stay on the original contour and the gaps open only between tiles, the same width across and down, measured on the average width and height of the zone and following its perspective. A gap that would leave a tile thinner than 4 px is refused. While the section is open the canvas shows the tiles as thin dashed lines, for **Columns** × **Rows** or for the preset under the pointer. Vertex 1 counts as the top left of the picture, so columns and rows follow the zone's own orientation. **Repeat** shows the whole picture in every tile. **Span** gives each tile the part of the zone's source region that lies under it, so one picture continues across them and behind the gaps; it applies to **Main picture** and **Shader** zones (gradients, acts and edge fade always apply to each tile). Tiles of a shader zone render the shader at their own size: equal tiles match exactly at a lower resolution, but tiles made unequal by perspective can show a seam. The split is one **Undo** step. A grid that would pass 16 zones, 4 shader zones or 4 simultaneous MP4 acts is refused.
- **Weld corners** (under the canvas, on by default and remembered in this browser) keeps surfaces joined: dragging or nudging a corner also moves the corners of other zones on this output that sit on it, so no gap of light opens. Hold Alt while dragging to move only the grabbed corner (with the arrow keys Alt is still the quarter-pixel step). A move that would fold any of the joined zones is ignored.
- **Ripple across zones** makes the animation chase from surface to surface, over the enabled lit zones that pulse, show an outline or have acts (two or more). Choose **List order**, **Left to right** or **From the centre** and a **Delay (s)** per step. Pulse zones take the period of the first one and get stepped phases; Outline zones take the speed of the first one and step their **Start offset**; each zone's acts move together, with the frame times of that zone, so their first starts are stepped. Zones at the same position light together. Apply it again after changing the layout or order.
- **Frames** are animated lines around a surface, on top of what it shows: any zone can have one, a mask included, and it does not use up a zone. See *Frames* below.
- Try **Library → Demos → Prism Hall**. Switch between Silk, Embers and Mercury in **Scenes**. Five panels share one scene, a highlight follows the centre and a wave travels through four floor lights.

![Prism Hall rendered on Mesa at 640 × 360](img/prism-hall.png)

##### Frames

Select a zone and press **Add frame** under its content settings. You get a neon line on the contour (just outside it for a mask), in a colour that shows against what the zone paints. Then change:

- **Frame color**, and the look, from the same gallery as Outline zones.
- **Distance from edge (px)**: positive moves the line outwards, negative inwards, up to 64 projector pixels.
- **Brightness** of the frame. It does not follow the zone's brightness, keyframes or acts, but hiding the zone hides its frame.

**Remove frame** takes it away. Changing the zone's content keeps the frame, and **Duplicate** and **Split into grid** copy it, so splitting a framed wall gives a framed window grid. Frames are drawn over every zone and mask and only add light. The editor canvas shows each one as a line at its distance, and the zone list marks framed zones.

**Frame several zones** copies the selected zone's frame (or the default one if it has none) to the ticked zones. All visible zones are ticked at first; **All** and **None** change that. **Light up** sets how they follow each other: **Together**, **Alternate** (every other one, from left to right, half a loop late), **Left to right** or **From the centre**, the last two with a **Delay (s)** per step. Zones at the same position light together. Press **Apply to N zones**: it is one **Undo** step. A steady line does not move, so for the last three it becomes **Breathing**. A frame that is only lit at certain times moves those times instead of its animation, and is refused if it would end after the show. **Remove frames** takes the frames off the ticked zones. The times themselves are set in **Animate**.

**Zone budget on the Pi.** Measured on DRM at 800 × 600, the whole frame has to fit in 40 ms to hold 25 fps. A deck alone takes 15 ms, and these are the totals with zones added:

| Zones | Frame (ms) |
| --- | --- |
| 1 shader, small zone | 13 to 26 (cheap to heavy shader) |
| 1 shader, full-size zone | 26 (cheap) to 39 (heavy) |
| 2 shaders, cheap and mid | 24 |
| 3 shaders | 31 |
| 1 large outline, solid | 38 |
| 1 large outline, lightning or echo with halo 40 | 47 to 49, over budget |
| 4 mixed outlines | 35 |
| 2 shaders and 4 outlines | 43, over budget |

A shader zone costs in proportion to its size and the weight of its shader, so a small zone is cheap and a heavy shader over the whole image is not. Outlines and frames cost by the length of the line and its thickness (width plus halo), so a long line with a wide halo is the dear one; **Echo rings** are the exception and cost by the size of the zone. The outline rows of the table are from before lines were drawn this way: they are a ceiling, and the table below shows how much less a line takes now. Use up to three shader zones with light shaders, keep long lines solid or chase, and give lightning and echo a small halo. Over budget, the frame rate drops instead of failing.

Lines before and now, on the same Pi 4 with `tools/bench_strokes.py` (December 2026, offscreen at 800 × 600 with the desk running, median of 70 frames). Offscreen times are longer than on the projector, so compare the two columns with each other, not with the table above:

| Zones | Before (ms) | Now (ms) |
| --- | --- | --- |
| 1 large outline, solid | 45 | 4 |
| 2 large outlines, neon chase | 79 | 20 |
| 4 mixed outlines | 50 | 20 |
| 1 large outline, echo | 46 | 34 |
| 1 large outline, lightning with halo 40 | 56 | 38 |
| Full-size colour zone with a neon frame | 64 | 32 |

An output whose zones have no acts and no edge fade uses a lighter program: a full-picture zone takes about 6 ms less per frame, and a zone that is not an upright rectangle is drawn as triangles instead of testing its outline in every pixel (offscreen test on the Pi). The table was measured before that.

An **Outline** zone draws only the contour line, in the zone colour, and the look animates it along the perimeter. Frames use the same looks. Pick a look from the gallery, then set the colour, **Line width (px)**, **Speed (loops/s)** and, for the two drawing looks, **Hold lit**. Everything else is under **More options**, together with an **Outline style** list that offers the same styles by name. All distances are in projector pixels, so the line keeps its thickness at any resolution.

| Look in the gallery | What it does |
| --- | --- |
| Steady line | Steady line with a soft glow (style Solid). |
| Breathing | The whole line fades up and down once per loop. **Motion depth** sets how dark it gets (style Breathing). |
| Neon chase | A comet runs around the contour (style Chase). **Length** sets the tail. |
| Draw and erase | The contour is drawn from its first vertex with a bright pen tip, stays lit for **Hold lit**, then is wiped away. |
| Contour loop | Same pen, but never erased: it draws the closed figure over the rest of the loop, keeps it lit for **Hold lit**, then restarts with a bare line. Use it to loop the contour effect. |
| Marching dashes | **Count** dashes travel along the line. **Length** is the dash duty. |
| Lightning | The line jitters like an electric arc. **Line width** and **Halo** set how far it strays. |
| Echo rings | Rings leave the contour and travel inwards. **Halo** is the ring spacing and **Count** the number of rings. |
| Sparkle | Random sparks flare along the line. **Count** sets how many. |
| Rainbow | The colour cycles around the perimeter and ignores the zone colour. **Count** sets how many loops. |

**Line width** is the half thickness. Under **More options**, **Halo** and **Halo glow** add a soft glow around the line, and **Motion depth** 0 turns the animation into a steady line. **Speed** is in loops per second and a negative value runs backwards. **Hold lit** (draw and contour loop) is the share of each loop, 0 to 90, that the finished figure stays lit. At 1 loop per second and a Hold lit of 30, the contour is drawn in 0.7 s and held for 0.3 s. **Start offset** shifts the animation, so two contours can run out of step.

A new outline starts as **Neon chase**; pick another card to change the look (the colour stays the zone's own). Motion follows the show playhead. For a look change during a show, choose **Outline** as the content of an act and set its own colour and look. Each act starts its motion clock at its start time.

Load **Neon stage** from **Library → Demos** for an 18-second sequence with three cube faces and a floor. It traces the outlines, runs chasing pulses, then switches to marching dashes while the floor shows **Light Cycle Arena Grid**. The demo includes three GO cues and direct crossfades on the cube faces and floor.

For a ready-made 12-second sequence, load **Facade Mapping** from **Library → Demos** and press **Play** in **Zones**. The gable pulses, the wall fades, the door outline comes on partway through, and the two window masks stay dark.

### Rehearse a single zone

In **Projection → Zones**, select a zone and press **Project zone chart**. That projector shows the selected contour and numbered vertices against black. Vertex **1** is amber and the arrow identifies the first edge, the reference for an outline's phase and direction. The other projectors continue their usual output.

Use **Previous zone**, **Next zone**, or select another zone in the list to change the chart. You can drag the vertices while the chart is on. Select **Finish zone chart** to restore the show. Starting playback, launching a GO cue, or entering Perform mode also clears the chart. The chart is temporary and respects blackout.

### Zone timelines

Open **Projection → Zones → Animate** (the tab next to **Shape & content**) to schedule what each zone displays. Every lit zone has its own lane. All lanes share the show's playhead and follow its pause, seek, and loop controls. Set **Show duration (s)** and **Loop show** at the top; if the show is only a few seconds long, the tab offers **Make the show 60 s**. A clip or picture that fills the whole show keeps filling it when you change the duration here or in **Timeline**.

1. The quickest way to start is **Quick animations**: **Fade in**, **Fade out**, **Show from A to B**, **Animated outline**, **Go dark** and **Cross-fade to next** each add an act at the playhead (**Cross-fade to next** adds one right after the selected act). On a clip or picture that fills the whole show, **Fade in** and **Fade out** fade it at the start and at the end of the show. To build your own, select a zone, move the playhead to the desired time and choose **Add act** (it adds a 4 second act). Drag an act bar to move it and its ends to resize it, or type exact times in **Start (s)** and **End (s)**, with **Fade in (s)** and **Fade out (s)**. Act bars select the editor; **Go to act start** seeks to the selected act and **Move to playhead** moves it there. **Duplicate act** and **Remove act** are beside them.
2. Under **Act content**, choose a built-in animation, a shader (**Shader · change…** opens the shader chooser), a library image (yours included), or an MP4 uploaded from the **Video** card or **Library → Clips and video rundowns**. **Refresh media** (advanced view) updates the lists. MP4 acts use video only and support **Media offset (s)** and **Media speed**. There can be up to four simultaneous MP4 acts per projector.
3. Under **Movement over the act**, add motion keys to an image, clip, shader, or illustrated animation with **Add motion key at playhead**. Use X and Y to position it inside the zone, and keyframe its scale, rotation, and opacity. Key times are relative to the start of the act. **Linear**, **Ease in/out**, and **Hold** control the motion between keys.
4. In the advanced view, **Cues and output monitor** holds the **Output monitor** (press **Enable output monitor** to check the first projector's image) and the projection cues described below. Adjust the physical outlines under **Shape & content**, then save the project with **Save** in the top bar.

During gaps and regular fades, the underlying zone content shows through. The contour, zone brightness keys, masks, and projector color calibration apply to all its acts.

#### Frame, then content

Under **Quick animations**, **Frame, then content** builds a whole reveal from the playhead on the selected zone: the frame (an animated line around the zone) draws itself for 2 s, the zone stays black for half a second more, its content fades up over 1.5 s, and at the end the content fades to black while the frame is erased. It takes 12 s, or less (scaled in proportion, never under 3 s) when there is not that much free time. A zone without a frame gets a steady line with a soft glow, in a colour that shows over what the zone displays; an existing frame keeps its look. A mask only gets the frame. On a zone filled by a **Video** or **Image** card the clip or picture starts when the frame has been drawn and plays on to the end of the free time, normally the end of the show, instead of stopping after 12 s.

The dark parts are ordinary black acts, so you can edit them. On a zone that had no acts, the zone also stays dark before and after the sequence; if it already had acts, only the free time is used and they are left alone. Press the button again at a later time to repeat the reveal (up to 16 frame times). A later sequence only cuts into the black acts the button made, and only while they still have their original names (**Dark, then reveal**, **Fade to dark**, **Dark between frames**).

Tick **Every zone, one after another** to apply the same sequence to every enabled zone, from left to right, **Delay (s)** apart; zones at about the same horizontal position start together. It is a single undo step. If it does not fit in the show, the tab offers to make the show longer: press that, then **Frame, then content** again.

#### Frame lane

A zone with a frame has a second bar row, in the frame's colour, under its acts (a mask shows only this row). **Always lit** means the frame has no times. Otherwise there is one bar per time, with a rising wedge for the draw-in and a falling one for the erase. Tap a bar to edit **Start (s)**, **End (s)**, **Draw in (s)** and **Erase (s)**, or use **Go to start**, **Move to playhead**, **Duplicate** and **Remove**. Drag a bar to move it, or its ends to change its length; a shorter bar shortens its draw-in and erase with it. **Add frame time** adds one at the playhead and **Always lit** removes them all. The show cannot be made shorter than its last act or frame time.

#### Crossfade between acts

Place the two acts end to start on the same lane (or select the first act and press **Cross-fade to next**). Select the incoming act, choose **Crossfade from [previous act]** under **Start transition**, and set the crossfade duration. The striped start of the act bar shows the dissolve. Both acts keep playing through the transition. It replaces the fade-in of the incoming act and the fade-out of the outgoing act at that boundary. A crossfade between MP4s uses two of the four video slots while both clips play.

#### Run projection cues

Line up the acts you want to launch together at the same show time. In the advanced view, open **Cues and output monitor**, move the playhead there and select **Add cue at playhead**. Name the cue and use **Edit cue list** to adjust its time when needed. Save the project to retain the cue list.

Choose an **Armed projection cue** and press **GO** in **Cues and output monitor** or on the **Desk** (advanced view), including in Perform mode. GO starts the shared playhead at the armed cue across every projector and arms the next cue. **Hold for next GO** is on by default. It pauses the playhead just before the next cue, or the show end after the last cue. Turn it off for continuous playback. Pressing the regular **Play** button resumes playback without the current hold.

GO is disabled while the show follows MIDI clock or is locked to external timecode. In either case the external transport controls the shared playhead.

Load **Christmas Eve** from **Library → Demos** for a 36-second show with three editable lanes. Santa crosses the roof from 6 to 23 seconds, the children sleep under breathing quilts and a flickering lantern, and snow falls over the city's Christmas square. Edit the outlines to fit the building and use the same act timings.

### Color calibration

First, set up the geometry and blend edges. In **Projection** (advanced view), select an output, open **Color calibration** and press **Calibrate color**. The projector shows the Black card; the **Calibration card** list switches between **No card**, **Black**, **Gray** and **RGB**.

1. With **Black**, adjust **Black R/G/B** to match a single-projector zone with the zone where both projectors' blacks sum. `blackLevel` values go from 0 to 0.25 and lift the digital level out of the blend bands.
2. With **Gray**, use **Brightness** (in the **Color** section) to match whites and **Gamma R/G/B** to adjust mid-tones. Each channel multiplies the output's `gamma` exponent by its `gammaRGB` factor (from 0.5 to 2.5).
3. With **RGB**, check the three channels with their ramps. Press **Finish calibration** to return to the show, then save the project.

The ramps share canvas coordinates to compare extremes and blend. The chart follows the crop and geometry and respects blackout.

### Included shaders

`shaders/` contains eighteen `mainImage` format shaders that compile in OpenGL ES 3.0 and are chosen from the Library. Nine are from Shadertoy and nine are original with MIT license. `eco_cromatico` shows buffers with feedback and `refraccion_circuitos` shows textures as a channel. Each file preserves its authorship: Danguafer (*creation by silexars*), xoihazard, Shane (two), iq, kithy, Flyguy, fb39ca4, and BigWIngs. Shadertoy publishes them under CC BY-NC-SA 3.0, so **their use is non-commercial**, and derivative works must keep the license. The renderer relies on [shaderbang](https://github.com/astefanutti/shaderbang), licensed under MIT (`shaders/LICENSE.shaderbang`).

### Decks A/B, textures, 3D objects, and 3D text

- **Decks.** *Deck A* and *Deck B* each choose a source: `neon` (the active shader), `texture` (image or video), `object` (3D object), `text` (3D text), `grid` (procedural grid in perspective), and `live` (a USB capture; draws a discrete marker when there is none), and `sprite` (an animated alpha sprite sheet). `mix` goes from 0 (only A) to 1 (only B), and `blend` chooses `normal`, `add`, `screen`, `multiply`, or one of the alpha blends described in [Masks, sprites and keying](#masks-sprites-and-keying). All are normal parameters, so they can be linked to MIDI or audio and automated in the *Timeline*.
- **Image and video.** The parameters `image`, `video`, and `fit` (`cover` or `contain`) come from what's in `assets/` at startup. Images are reduced to 1024 px max and saved in a 64 MB cache; video is decoded in a separate thread (PyAV or `ffmpeg`).
- **Textures, buffers, and video as a channel.** A shader declares its passes and channels with directives `//!`, for example `//! pass A` and `//! iChannel0 = buffer:A filter=linear edge=clamp`, or `//! iChannel0 = texture:circuitos filter=mipmap edge=repeat`. A buffer can read itself to make feedback. The parameters `ch0` to `ch3` replace the final pass's channels (`auto` leaves what the shader declares). Examples: `eco_cromatico.glsl` and `refraccion_circuitos.glsl`. A USB HDMI capture appears as video `captura0` (`captura1`, etc.): use it in a *live* deck (`video = captura0`) or as a channel (`ch0 = video:captura0`). It needs ffmpeg; see `live/CAPTURA.md`. For a webcam, or to cut people out, use `camera` instead ([Camera](#camera-people-on-the-wall)).
- **3D object.** `model` chooses between `beveled_cube`, `icosphere`, `prism`, `supershape`, `terrain`, `torus`, and `trefoil_knot` (the OBJs from `assets/models/`, regenerable with `make_models.py`) and `material` between `weave`, `cobre`, `cian`, `holograma`, and `cromo`. Also: X/Y/Z rotation, `scale`, `posX`/`posY`, `spin` (auto-rotation), `pulse` (scale hit with exponential decay, meant to be linked to `audio.beat`), and `luz` (azimuth).
- **3D text.** With a deck in `text`, the title (`text`, up to 24 characters) is drawn extruded, with `depth` from 0.02 to 1.0 and the same object controls. It is only scaled to fit the screen, at 4:3 as well as 16:9, and the mesh is recalculated only when the text or depth changes. With **Auto rotation** at 0 it turns back until it faces the front. While a deck is `text`, the plain title in the corner is hidden to avoid duplication. The field on the Desk counts the letters and says when the wall will cut them. **Title X**, **Title Y** and **Title scale** move and resize the plain corner title (a larger scale enlarges its small letters, so it looks softer; for big text use the **Text** button).
- **Triggers.** The **Triggers** panel (Advanced group) holds up to 64 rules. Press **+ New rule**, or, when there are no rules yet, tap one of the example rules and change it to taste. A rule reads like a sentence: **When** [a source] [goes up past, is above, drops below, is below, or pulses, every N] → [an action]. In API terms the conditions are `rise`, `above`, `fall`, `below` (a threshold of 0 to 1) and `every` N rises. The actions are: launch a scene, switch blackout on or off, set a control to a value (`set`), change the shader, show or hide deck A or B, change the 3D object, change the image, or show a text. **Test** fires the rule with a made-up signal, so you can check it with no equipment. "Is above" keeps firing while the level stays high, so add a wait. Under **More options**, **Ignore repeats for** sets a minimum wait (`cooldown`), **Undo after (0 = keep)** reverses the action after that time (`duration`), both from 0 to 60 s, and **Fire** chooses **Right away** or **On the next beat**.

### Your own logos and fonts

**Library → Logos and fonts** takes an SVG logo (up to 1 MB) or a TTF/OTF font (up to 5 MB). Upload only logos and fonts you have the right to use. They are converted once and stored in `<data>/brand/`; the uploaded font file is not kept. Up to 32 of each. Uploading the same name again replaces it, after asking.

- **Logo.** Only filled vector shapes are used: paths, rectangles, circles, ellipses and polygons, with groups and transforms. Convert text and strokes to paths first. Text, images, `<use>`, filters, clipping and colours are ignored, and the card lists what was left out. Files that declare entities in their `DOCTYPE` are refused (some Illustrator exports do: save as plain SVG). Curves are simplified to about 500 points.
- **Use as mask** puts the logo on deck B, flat and facing front, with blend `mask`, so deck A shows only inside it. **Use as 3D object** puts it on deck B, turning, over deck A. It is one more `model` (`logo_<name>`): with `spin` at 0 it faces the front.
- **Add as zone outlines** adds one `outline` zone per outer contour to the chosen output, largest first, up to the 16-zone limit, each reduced to 16 points. Holes are left out. An output with zones shows the picture only inside them; Ctrl+Z undoes the addition.
- **Font.** It appears under `font` as `user_<name>` for the 3D text. It needs basic Latin letters, and font upload needs fontTools on the desk (`pip install fonttools`).

A show that names a logo or font this desk does not have still loads: the default model or typeface is drawn and the Desk shows an error. Show packages (`tools/show_package.py`) include the logos and fonts a show uses.

### Masks, sprites and keying

**Alpha blends.** Besides `normal`, `add`, `screen`, and `multiply`, the `blend` parameter accepts:

- `over`: deck B is composited over deck A using B's own alpha (sprites, keyed video, keyed images).
- `mask`: B's alpha cuts out deck A, so A only shows where B is opaque.
- `maskluma`: B's brightness cuts out A, so it works with any shader or video as a mask.

Every deck outputs straight (non-premultiplied) colour plus alpha, and the alpha blends weight by that alpha. A deck with no alpha (a plain shader or image) is opaque, so `over` with it simply covers A.

**Sprites.** The `sprite` deck plays a looping sprite sheet from `assets/sprites/`. The `sprite` parameter picks the sheet. 38 ship with the project: DJs, a drummer, a saxophonist, a referee, a trophy lift, a phone-waving crowd, footballers, a goalkeeper, a skater, a presenter and a meeting table, dancers, a guitarist, a singer, a robot, and looping effects (flame, lightning, confetti, rings, a disco ball, a vinyl record…). Set `blend = over` to place one on top of the other deck, or `blend = mask` to use it as a moving mask. The sprite parameters control playback (`loop`, `pingpong`, or `hold`), speed, scale, offset, horizontal flip, and frame blending.

To add your own, write `sprite_gens/<id>.py` and run `python3 make_sprites.py --only <id>`. A generator defines `TITLE`, `TAGS`, `CELL` (64 to 512 px), `FRAMES` (4 to 64), `FPS`, and `draw(t)`, which returns a `CELL × CELL` RGBA Pillow image for `t` in `[0, 1)`. `draw(0)` and `draw(1)` must match so the loop is seamless. The script validates the frames, packs them into a grid of at most 2048 px per side, and writes `<id>.png` plus a `<id>.json` sidecar. `make_sprites.py --check` validates without writing.

**Video loops and cue points.** These parameters apply to `live` decks that play a video. Positions are fractions of the clip's duration, from 0 to 1.

| Parameter | Effect |
|---|---|
| `vin`, `vout` | Loop region. Playback loops between the two points. The default 0 to 1 loops the whole file. |
| `vpos` | Jump to this position whenever the value changes. |
| `vrestart` | Jump back to `vin` on each rising edge. |
| `vhold` | Freeze on the current frame. |
| `vmode`, `vfade` | Loop mode (`loop`, `pingpong`, `crossfade`) and dissolve seconds (see *Clips and running orders*). |

Because they are normal parameters, link them to a MIDI fader, or use a trigger with the `set` action. For example, a trigger on `midi.note.1.36` with `set vpos 0.5` makes that pad a hot cue at the middle of the clip. Jumps are rate-limited to one every 0.12 s, and a jump that arrives sooner is deferred, not lost. A live capture cannot be repositioned.

**Keying.** Images, videos, and USB captures (`live` decks) can be keyed, so they carry alpha and work with `over` and `mask`:

- `key`: `off` (opaque, the default), `chroma`, or `luma`.
- `key_hue`: the colour to remove in chroma mode (0.333 is green, 0.667 is blue).
- `key_tol`, `key_soft`: how far from the key colour (or brightness) is removed, and how soft the edge is.
- `key_spill`: how much of the key colour is removed from the remaining edge pixels.
- `key_invert`: keep the keyed area instead of removing it.

Chroma distance is measured in the Cb/Cr plane, so brightness changes in the backdrop do not matter much. Luma mode keys on brightness, which suits white or black backdrops.

**Effects on a capture.** A USB capture is also available to any shader as a channel (`//! iChannel0 = video:captura0`), so shaders can process the live image. To use the capture as a mask, set the deck to `live`, enable `key`, and use `blend = mask` or `over`. [Capture setup](../live/CAPTURA.md)

**Demoscene shaders.** The Library includes 34 classic demoscene effects: `kefrens_bars`, `shadebobs`, `voxel_landscape`, `mode7_floor`, `sine_dot_wave`, `dot_sphere`, `lens_blob`, `bump_plasma`, `flag_wave`, `water_ripples`, `equalizer_bars`, `voronoi_cells`, `sine_scroller_wobble`, `infinite_zoom_tunnel`, `starfield_3d`, `fire_demoscene`, `juliaset_morph`, `twisting_cube_ribbon`, `checker_rotozoom_tunnel`, `metaball_lava`, `copper_bars`, `plasma_cycle`, `rubber_cube`, `glenz_vector`, `dot_tunnel`, `moire_circles`, `vector_star`, `tunnel_rings`, `rotozoomer`, `twister`, `starfield_warp`, `bump_light`, `raycaster_corridor`, and `shadebob_cross`. Each is original, MIT licensed, and exposes four knobs (`mando1..4`) whose labels are declared in the shader header with `// Mando: N = label`.

### Automatic startup (systemd)

To have the Pi start the selector without a terminal, after creating the Shaderbang environment:

```bash
bash live/deploy/install.sh                       # initial shader profile; --start video, --mode WxH, --data DIR, --venv DIR
journalctl -u kuboshow -f                          # logs
bash live/deploy/install.sh --uninstall           # removes the service
```

Installs and enables `kuboshow.service` (uses `sudo` internally), adds the user to the `video`, `render`, `audio`, `input`, and `gpio` groups if needed, and leaves the selector at `http://IP:8079`. If it adds groups, reboot the Pi once. `--mode WxH` (default 1280x720, for example `--mode 800x600`) sets the projector resolution in the unit; `rig.py` passes it to the desk. A running service keeps its old command line, so after changing the unit run `sudo systemctl daemon-reload && sudo systemctl restart kuboshow` and check that `/proc/$(systemctl show -p MainPID --value kuboshow)/cmdline` ends with the new `--mode`. Stop any desk started by hand first, because it holds the DRM output and port 8090. If the projector is off when the Pi boots, the service still starts and the desk comes up in preparation mode (see *Starting without a projector*); a desk started by hand with `desk.py` and no projector still fails with "no connected connector". Everything else (profile, devices, running orders) is managed from the web.

### Tests and state

```bash
cd live/shaderdesk && python3 -m unittest -q test_show     # model, transport, links, outputs
cd live/shaderdesk && python3 -m unittest -q test_hubctl   # hub management and device detection
cd live/shaderdesk && python3 -m unittest -q test_recovery # autosave, recovery after a crash, start rules
cd live/shaderdesk && python3 -m unittest -q test_display  # display state: display and displayReason in /api/state
cd live && python3 -m unittest -q test_live
cd live && python3 -m unittest -q test_rig                    # rig: supervision, projector detection, restarts, /status
node --test live/shaderdesk/ui/test/*.test.js                # pure UI logic: wizard, animation presets, desk, shader ranking, zones, scenes, library, inputs, shell, display status, Launchpad, styles
python3 live/shaderdesk/tools/glcheck.py live/shaderdesk/shaders/creation_by_silexars.glsl   # compiles renderer and shader in OpenGL ES (Mesa)
python3 live/shaderdesk/tools/glrender.py                                     # measures the blend sum with a uniform shader
cd live/shaderdesk && python3 tools/gldecks.py --solo b,c,d,e                 # decks A/B and mix
cd live/shaderdesk && python3 tools/globject.py && python3 tools/glchannels.py && python3 tools/gltext.py   # 3D object, channels, and 3D text
cd live/shaderdesk && LIBGL_ALWAYS_SOFTWARE=1 python3 tools/glproyeccion.py     # homography, keystone, and deformation mesh
cd live/shaderdesk && python3 tools/glgame.py                                   # wall games: windows on their zones, Stop and Blackout
cd live/shaderdesk && python3 -m unittest discover -q                         # all tests without GPU
```

`python3 live/shaderdesk/tools/browsercheck.py` drives the full desk in headless Chromium (it needs Playwright): the Create event checklist, the header and search, the shader picker, the Desk sections and ⋯ menu, the animation dialog, the Tempo, Inputs, Devices and Triggers panels, zone presets, the Library and the no-projector notice, besides the existing panel checks. GitHub Actions runs the Python tests and checks all `.js` in the panel with `node --check` in a GPU-less job. Another job runs the pixel battery with Mesa and the interactions in Chromium. You can repeat the battery with `bash live/shaderdesk/tools/test_gpu.sh python` from the virtual environment. [GitHub Actions workflow](../.github/workflows/mesa.yml)

Verified in development: the tests, the full desk in Chromium (panels and mobile), the compilation of the eighteen shaders, and the render of crop, blend, homography, keystone, deformation mesh, decks, textures, buffers, 3D object, and 3D text over OpenGL ES 3.2 (Mesa), and the selector startup with the simulated hub.

To repeat the test with the Shaderbang revision mentioned above and real PyOpenGL on a PC with Mesa, run these commands from the repository root with the virtual environment active:

```bash
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/glreal.py
LIBGL_ALWAYS_SOFTWARE=1 python live/shaderdesk/tools/glreal.py --desktop
```

The test opens an EGL pbuffer and runs Shaderbang's real callbacks over a framebuffer. It checks four compositions and blackout at 640 × 360 by pixels. Shaderbang can select desktop OpenGL. In OpenGL ES, the PyOpenGL GLES3 module is used, which avoids desktop-only texture transfer options.

On this PC, the x86_64 Shaderbang 0.1.0 wheel failed to import due to the `xcb_lease` symbol. Compiling the pinned revision with `CFLAGS=-DXCB_LEASE=0` resolved the load. The pbuffer is created separately because Shaderbang's `surfaceless` mode still needs DRM.

**Pending or limited:**

- DRM/KMS output from an HDMI was tested at 1280 × 720 and 60 Hz on the Pi 4. Heavy shaders may drop below 25 fps. The Library shows the active profile's result. [Catalog measurement](../README.md#shaders-and-licenses).
- Decks, textures, buffers, video, 3D objects, and 3D text work in the renderer and were checked in Mesa with pixel tests, but their cost on the Pi 4 has not been measured: several passes, the 3D object's MSAA, a CPU-decoded video, or a long text may drop below 25 fps. The V4L2 capture as video or channel was measured on the Pi 4 with an MS2109: around 24 fps and 7 to 10 ms per frame.
- On Chromium mobile, the deck change, model, and channel, title editing, depth by keyboard, trigger creation, and Live mode were checked.
- 3D text supports DejaVu Sans Bold and Serif Bold via the **Font** selector. Both fonts support ASCII, Latin-1, and `€`. Any other character is shown as a space.
- The pixel grid of different projectors is not corrected.
- Meshes with large node displacements (≥ 0.15) exceed the 0.5 px error of the 64×36 LUT against the exact inverse (you can increase `WARP_LUT_W/H`). The mesh has not been measured in real DRM/KMS or with two projectors.
- The black and gradient continuity with two physical projectors remains to be checked in a room.
- MIDI (`aseqdump`, `amidi`) and audio (`arecord`) have not been tested with real hardware (MIDI was tested end-to-end with the simulator and `Midi Through`, without the controller's electronics); MIDI feedback was only tested with simulated outputs and OSC end-to-end over UDP locally.
- `peer.py` (Pi sync) is not connected to `desk.py`.
- The installed selector on the Pi responds on port 8079. Shader Desk keeps Shaderbang's input open during DRM render when the process starts with `/dev/null` as input, as happens in systemd.

