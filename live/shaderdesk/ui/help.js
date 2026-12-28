/* In-desk help: a "?" button in the top bar opens a drawer that explains the current panel and every other one.
   Opens with the ? key or F1, closes with Escape. It is not a panel, so it also works in Live mode. */
(() => {
  const A = App;
  const E = A.el;

  const GENERAL = {
    id: 'general', title: 'Getting started',
    summary: 'Shaderdesk mixes visuals (shaders, video, text, 3D objects) and sends them to your projectors. You run everything from this browser; nothing needs to be touched on the Pi.',
    items: [
      ['Something on the wall now', 'Open Play (first button on the left) and tap a look, or press Autopilot and leave it running.'],
      ['Build your own show', 'Open Create event for a guided setup: event name, projector, zones and looks, then save.'],
      ['Project name and Save', 'The name of your show is in the top bar, next to Save. It says “Unsaved changes” when the show differs from the last save. Tap the name to open another show or to save under a new name. Launching scenes does not count as a change.'],
      ['Autosave', 'The desk keeps a copy of the session, with unsaved changes, and opens it again after a crash or a power cut. A notice says what came back; Save is still what writes your project.'],
      ['Search (Ctrl+K or /)', 'Jump to any panel, find a control by its name, or run an action such as Play, Blackout or Save.'],
      ['Left bar', 'Panels are grouped by job: Start, Build, Connect. “+ Advanced” adds more panels and extra controls inside the others. On a phone the bar sits at the bottom and slides sideways. The choice is remembered in this browser.'],
      ['Appearance', 'The palette button in the top bar (Style, at the end of the bottom bar on a phone) changes how the desk looks: nine styles, three densities, five fonts and three text sizes. Compact and Dense use smaller text and tighter rows, so more fits on the screen. Changes apply at once and are kept in this browser only; they never touch the show or the projection.'],
      ['Show time', 'The clock shows the position and the length of the show. The timeline, bindings and zone cues follow it.'],
      ['LIVE / BLACKOUT', 'Turns the whole projection black without stopping anything. Press again to go live. Shortcut: B.'],
      ['Freeze', 'Next to it: holds the current picture on every projector while you keep editing. Blackout still works. The output monitor and recordings show the held picture. It is never saved with a show.'],
      ['Health light', 'In the top bar: a tick and OK, a triangle and Check, or a cross and Problem. On a phone it shows only when something needs a look. Press it for the temperature, power supply, disk, memory, frame rate and inputs, with what to do. A message appears only when something other than the frame rate becomes a problem. It is absent when there is nothing to read.'],
      ['Perform', 'Locks the editing panels in this browser tab so nothing changes by accident during the event, also after a reload. Play, Desk, Scenes, XY Morph, Live Workspace, Clips, Macros and Event stay available.'],
      ['Running the show from a phone', 'On Play and Scenes, and on every panel in Perform, a bar at the bottom has Previous, a large GO that names the next cue, Auto, and Play or Pause when the show has a timeline. A second tap right after GO is ignored, so no cue is skipped.'],
      ['Who is changing the picture', 'When auto-cycle, the autopilot or the timeline is running, a strip at the bottom says which, with a button to stop it. “Held by scene” means a launched scene keeps the timeline from moving its controls: Resume animation lets go.'],
      ['Lost connection', 'If the desk stops answering, a red banner appears and the page keeps retrying by itself. Changes made while offline are not applied.'],
      ['Undo', 'Ctrl+Z undoes and Ctrl+Shift+Z redoes, up to 30 steps.'],
    ],
  };

  const TOPICS = [
    { id: 'play', title: 'Play',
      summary: 'Something spectacular on the wall in one tap: ready looks, effects you hold with a finger, colours that move with the music and an autopilot. It never changes your show.',
      items: [
        ['Looks', 'Pick a mood and tap a look: it fades in on every surface you have mapped. A dot marks the mood on the wall. “Your walls” appears when the show has zones: those looks draw around their outlines. A show with scenes opens on “My scenes”, in cue order.'],
        ['Autopilot', 'Changes the look by itself, with this page closed too. Choose how often and with which mood. Blackout and Freeze make it wait.'],
        ['Surprise me and Next look', 'Surprise me brings any look, with a turn of colour. Next look follows the row of the mood on the wall; on “My scenes” it is the next scene.'],
        ['Hold for effects', 'Flash, strobe, glitch and the rest last as long as your finger stays down. Several fingers combine them. Flash and Strobe stay below three flashes per second, the limit for photosensitive people.'],
        ['Moves with music', 'With sound coming into the desk, the bass drives light and speed and each beat splits the colours. Without a microphone, tap the beat a few times.'],
        ['Back to my show', 'Looks sit on top of the show without editing it. This button puts back what was on before the first one. Keep as a scene adds the look on the wall to your show.'],
        ['When switched on', 'The desk can carry on where it was, or start the autopilot. With no show to carry on with, it always starts the autopilot.'],
        ['On the phone', 'Use “Add to Home screen” in the menu of the browser to open the desk like an app.'],
        ['Keys', '1 to 8 the looks, A to K hold the effects, N next, R surprise, P autopilot, T tap the beat.'],
      ] },
    { id: 'guide', title: 'Guide',
      summary: 'The Create event checklist: name the event, check the projector, choose zones, pick looks, animate (optional), save and perform. Each step has a Next button; done steps fold into one line.',
      items: [
        ['The checklist', 'Steps complete by themselves when the show has what they need (a name, a scene, a saved project). “Looks right” and “no zones” are remembered in this browser; Reset checklist forgets them. In Perform mode the checklist is read-only.'],
        ['Looks', 'Search the shader thumbnails, tap one to put it on the output, then Save as scene. Each scene becomes a cue; use the arrows to set the running order.'],
        ['Basic view', 'The sidebar shows only the basic panels. “+ Advanced”, at the end of the bar, adds the advanced panels and the extra controls inside the basic ones: in Desk the Live/Staged cues, recording, export, render quality and tap tempo; in Scenes and Library the Stage buttons; in Projection colour calibration, the deformation mesh and venue profiles; in Devices and Inputs the less common options. The choice is remembered in this browser.'],
        ['Values', 'Values from 0 to 1 are displayed from 0 to 100. The mouse wheel over a field or slider moves it; with Shift, in fine steps.'],
      ] },
    { id: 'mesa', title: 'Desk',
      summary: 'The main control surface: play the show, pick a shader, and move the controls of the decks, the mix and the effects.',
      items: [
        ['Top strip', 'Playback (play, stop, loop), the Output monitor, Undo and Redo. In the full view it also has the Live / Staged cues and Tap tempo.'],
        ['Output monitor', 'Shows what the projector shows, on this screen, so you can work away from it. It is remembered in this browser. On wide screens it stays beside the controls; on a phone it stays pinned at the top while you scroll.'],
        ['Choose a shader', 'Press the Shader button and tap shaders: each one goes on the wall at once. Keep leaves it, Go back returns to what was there. Theme buttons and the search (try “snow” or “fire”) narrow the list; the star keeps a favorite.'],
        ['Effects', 'Tap a tile to put an effect on, tap it again to take it off. Under an active one: its strength and “To the beat”. All off removes them; All effects opens every slider.'],
        ['Pi estimate', 'How the current look should run on a Raspberry Pi 4: Smooth, Borderline or Too heavy, with what weighs most and what to remove first. Each scene has the same badge. It is an estimate from measured parts; “Speed unknown” means a shader was never measured.'],
        ['Sections', 'The sections for the sources your decks use are open; the others are collapsed with a note on when they apply. Open or close any section: the desk remembers your choice in this browser.'],
        ['Decks A and B', 'Two sources that are mixed. The Mix control passes from A to B; each source has its own section of controls.'],
        ['The ⋯ button', 'Every control has a ⋯ menu: link it to a MIDI knob or input, animate it over time, or reset it. A ⚡ chip shows what it is linked to; ▦ means a timeline track is moving it.'],
        ['Reset to default', 'Double-click a control name (or press and hold it on a touch screen) to put it back to its default value. If an oscillator or the sound was moving it, that stops too; Undo brings both back.'],
        ['Stage and Take', 'Stage prepares a scene in the preview without touching the output. Take passes it to the program with its fade.'],
        ['Output tools', 'At the bottom (full view): record or stream the output, export video, and the Performance settings if the output stutters.'],
      ] },
    { id: 'scenes', title: 'Scenes',
      summary: 'Save the look on the output as a scene, launch it with one tap, and put scenes in running order.',
      items: [
        ['Save this look', 'Saves what is on the output right now (shader, decks, sliders, text, object and image layers). The name is suggested; type your own if you like. Saving under an existing name replaces that scene.'],
        ['Fade', 'How long the output takes to change into the scene. Cut changes instantly; 1, 2 or 5 seconds blend. The general blackout overrides any fade.'],
        ['Transition', 'How that change looks: crossfade, dip to black, white flash, a wipe right or up, an iris, a glitch cut or a pixel dissolve. The picture that was on screen is held still while the new scene runs.'],
        ['Auto-cycle', 'Under Cue list: launches the next cue every so many seconds, or bars while the musical clock runs, and wraps around at the end. Launching a scene yourself restarts the interval; a look chosen on Play and blackout stop it, and it can be resumed. It keeps going if you close the browser.'],
        ['Scene cards', 'Launch brings the scene on screen. Edit lets you change its fade and transition (also for all scenes), rename it, overwrite it with what is on screen now, duplicate it, add it to the cue list or delete it.'],
        ['Cue list', 'The running order. Go launches the cue marked Next. Tap a cue to jump to it; drag the handle, use the arrows or tap the number to reorder; and × takes it off the list without deleting the scene. Go, Previous and Next also work in Perform; on a phone they are also in the bar at the bottom.'],
        ['Stage and Take', 'In the advanced view, Stage prepares a scene or cue in the preview and Take sends it to the output with its fade.'],
      ] },
    { id: 'workspace', title: 'Live Workspace',
      summary: 'A single screen for the event: program, preview, cues, clips, macros, and rundown.',
      items: [
        ['Customize', 'Choose and order what the workspace displays. It is saved with the show.'],
        ['Use it in Perform', 'It is the panel designed to operate during the event without leaving the screen.'],
      ] },
    { id: 'event', title: 'Event',
      summary: 'Event script: notes per Scene, countdowns, marker, and labels.',
      items: [
        ['Rundown', 'Load Event Rundown from the Library and edit notes and countdowns by cue.'],
        ['Repeat and skip', 'Repeat relaunches the current cue. Skip goes over the next one.'],
        ['Send label', 'Sends the written text to the program as a label (lower third).'],
        ['Confidence', 'Open it on a second screen to follow the script and the clock in read-only mode.'],
      ] },
    { id: 'proj', title: 'Projection',
      summary: 'How the image exits each projector (layout, geometry, colour), and the zones drawn over real surfaces.',
      items: [
        ['Output', 'Choose the physical projector. Each output has a canvas region, crop, gamma, brightness, and edge blending. Sections show a one-line summary when closed and have their own Reset.'],
        ['Geometry', 'Drag the four corners (or the keystone slider, or the deformation mesh) until the picture fits the wall. “Test” projects a grid to help with alignment.'],
        ['Zones in three steps', '1. Zones tab: under the canvas, pick a shape (Rectangle, Arch, Circle, Triangle, Star…) or draw your own by tapping points. 2. Drag its dots onto the surface (an arch, circle or star has a box to resize it) and choose what it shows. 3. Animate: tap a quick animation or build acts on the timeline.'],
        ['Video or picture on a zone', 'Press the Video or Image card: pick one, or Upload it from this device. It fills the zone for the whole show (a clip loops) and a 1 s show becomes 60 s. Change swaps it, Fit is Fill or Whole picture, another card removes it. In Animate, “Frame, then content” draws a frame first and then starts it.'],
        ['Zone content', 'Solid colour, Gradient, Pulse, Outline, Shader, Video, Image, Main picture (a region of the current scene) or Mask (stays dark). Drag a zone to move it; click the line (on a touch screen, press and hold it) to add a dot. With no dot chosen, the arrow keys move the whole zone. Undo, Duplicate and Delete are under the canvas. A shape with eight points or more has a corner handle to resize it; Edit points shows its dots.'],
        ['Zones: grid, corners and ripple', 'Split into grid cuts a four-point zone into tiles that follow its perspective (Repeat the picture in each, or Span it across them), touching or Gap (px) apart, and shows them dashed before you press. Weld corners moves joined corners together; hold Alt while dragging to move just one. Ripple across zones makes a pulse, an outline or the acts chase from one surface to the next.'],
        ['Zone: frame', 'Add frame puts an animated line around any surface, a mask included, whatever it shows. Choose its colour, look, distance from the edge and brightness. Frame several zones copies it to the ticked zones: Together, Alternate, Left to right or From the centre. Its times are set in Animate.'],
        ['Zone: morph', 'Morph the outline turns a zone into other shapes (circle, star, heart, arch… or the outline of another zone) and back, and makes it breathe, ripple, spin or shiver; it can follow the bass. Its content and its frame follow the new outline. Copy to all zones repeats it: together, or one after another.'],
        ['Living wall', 'In the row of shapes under the canvas. It fills the wall behind the other zones with a shader that knows where they are: rain runs around the windows, fire climbs out of them, ivy, cracks, bricks, stone relief… Draw the windows and doors first, or Find surfaces in a photo. It takes one of the four shader zones.'],
        ['Find surfaces', 'With an aligned reference photo, it traces the windows, doors and signs it can tell from the wall and adds a zone for each. Change Tolerance and try again if it misses some, and delete what you do not want. It works best with even light.'],
        ['Zone: outline', 'Pick a look from the gallery (Neon chase, Contour loop, Marching dashes, Lightning, Echo rings…), then set colour, width, speed and hold. More options has halo, glow and the rest.'],
        ['Zone: shader', 'A shader from the catalog inside the zone. Maximum 4 at a time, and each costs frame time: a warning appears when the set-up is likely too heavy for the Pi (see Zone budget in the manual).'],
        ['Animate', 'Quick animations (Fade in, Fade out, Show from A to B, Animated outline, Go dark, Cross-fade to next) add an act at the playhead. Drag an act bar to move it, drag its ends to change its length, or type exact times below.'],
        ['Venues', 'Save the Outputs layout with the venue name and retrieve it there.'],
      ] },
    { id: 'launchpad', title: 'Launchpad',
      summary: 'Plug a Novation Launchpad Mini in and play: looks, effects and autopilot are already on its pads. Without one, use the pads on this page.',
      items: [
        ['Plug and play', 'With MIDI controller on in Devices, the desk finds the Launchpad by itself, lights it up and shows it as connected at the top.'],
        ['The big pads', 'The first five rows are the looks of Party, Chill, Cosmos, Retro and Organic. Row six holds the effects: they last while you press. Row seven is the colour and row eight the speed.'],
        ['The round buttons', 'On top: more light, less light, surprise, next look, autopilot, music, tap the beat and freeze. On the right: the autopilot of the mood of that row, of all of them, the original colours, and blackout.'],
        ['Edit', 'Press Edit, then a pad here (or on the Launchpad), and choose what it does: a look, an effect, a scene, or any control (while held, on and off, step, fixed value, or a slider of 2 to 16 pads). Save keeps the map with the show. Reset to default map brings the ready-made one back.'],
        ['Not tried on a real one', 'The lights and pads follow the documentation from Novation, but have not been tested with the device itself yet.'],
      ] },
    { id: 'song', title: 'Song',
      summary: 'Rehearsal with a song: waveform, markers, and lyrics.',
      items: [
        ['Upload song', 'Upload an audio and click on the wave to move.'],
        ['Markers', 'A marker changes to a saved scene, shows a line of text, or both, at a specific moment.'],
        ['Use the nearest pulse', 'Adjust time to the nearest detected pulse.'],
      ] },
    { id: 'tempo', title: 'Tempo',
      summary: 'The show clock: how fast the beat is and where it comes from.',
      items: [
        ['Tap tempo', 'Tap the big button in time with the music. After a few taps the BPM is set and the clock starts by itself.'],
        ['Where the tempo comes from', 'Tap or type (manual), Listen (follows the sound), MIDI clock (follows a sequencer) or Ableton Link (follows other apps on the network). Pick one and press Apply tempo.'],
        ['Slow waves (LFO)', 'Up to four waves that move by themselves in time with the tempo (sine, triangle, ramp or random). Each shows up in Inputs as a source called Slow wave 1 to 4.'],
        ['Beat and bar', 'The beat pulse and the bar pulse are available as sources in Inputs and Triggers.'],
      ] },
    { id: 'arrangement', title: 'Arrangement',
      summary: 'A musical rule with sections, scenes, clips, lyrics, and effects placed in beats.',
      items: [
        ['Bar', 'Sets the show\'s tempo. Musical positions are converted to seconds with the saved manual BPM.'],
        ['Follow MIDI transport', 'With MIDI Clock, the show head follows your sequencer.'],
      ] },
    { id: 'clips', title: 'Clips',
      summary: 'Up to 16 pads to launch imported MP4 videos.',
      items: [
        ['Destination', 'Deck A or a video layer.'],
        ['Loop', 'Loop input and output and duration in beats (0 = native speed). With Tempo active, it follows the clock.'],
        ['Launch', 'Reset the loop or enter the clock phase.'],
        ['Beat Repeat', 'Maintains a window of 1/16, 1/8, or 1/4 while you hold it.'],
        ['Timed launch', 'Immediate, or at the next beat, half-note, measure, or phrase. The queue shows the destination and allows cancellation.'],
      ] },
    { id: 'morph', title: 'XY Morph',
      summary: 'An XY pad that mixes up to four looks, one per corner.',
      items: [
        ['Corners', 'Capture a saved scene or the current program in each corner.'],
        ['Pad', 'Drag or use the arrows to mix hue, intensity, speed, trails, and mask strength.'],
        ['Release', 'Release or Esc returns those controls to the show.'],
        ['Beat', 'Apply the last position at the next pulse (requires the Tempo clock).'],
      ] },
    { id: 'macros', title: 'Macros',
      summary: 'A slider that moves several controls at once.',
      items: [
        ['Ranges', 'Sets the initial and final value of each control; inverted ranges are allowed.'],
        ['Link input', 'Link a MIDI fader, audio band, clock phase, or LFO to a macro or a layer parameter.'],
      ] },
    { id: 'triggers', title: 'Triggers',
      summary: 'Rules that read like a sentence: when something happens, do something.',
      items: [
        ['When', 'Choose a source (a knob, the bass, the beat...), then when it counts: goes up past a level, is above, drops below, is below, or pulses every N times. \u201cIs above\u201d keeps firing while the level stays high, so add a wait in More options.'],
        ['Do', 'Launch a scene, switch blackout, set a control, change the shader, show or hide a deck, change the object or image, or show a text.'],
        ['Test', 'Sends a made-up signal on the source so you can see the rule fire without any equipment. The Fired counter goes up.'],
        ['More options', 'Ignore repeats for a few seconds, undo the action after a while, or wait for the next beat before firing.'],
      ] },
    { id: 'timeline', title: 'Timeline',
      summary: 'Make controls change by themselves over time: pick a style, see the curve, apply.',
      items: [
        ['+ Animation', 'Pick a control, a style (fade, pulse, wave, steps, blink...), the values, when it starts and how long it lasts, and press Apply. The show is extended if it is too short. One Undo takes it back.'],
        ['Animate… on a track', 'Applies a new style to that control. You can replace the whole animation or only the stretch you choose.'],
        ['Continuous', 'The second tab of the dialog makes a control swing with the tempo clock all the time, without using the timeline.'],
        ['Show length', 'Set the length of the show in seconds, or press 30 s, 1 min, 3 min or the song length. Zones and markers use this clock.'],
        ['Editing keys', 'Double-click a lane to add a key, drag a key to move it, right-click or Del deletes it, Shift+click switches smooth/step. On a phone press ✎ Edit keys, then tap to add and drag to move; a selected key can be deleted from the bar below.'],
        ['⏺ Record', 'With the show running, press Record, move sliders or MIDI knobs, and press Stop: each touched parameter becomes a track.'],
        ['Quantize', 'The selector next to Record adjusts the times to a grid.'],
      ] },
    { id: 'lib', title: 'Library',
      summary: 'Start a show, save projects, browse shaders, try demos and audio presets, and upload clips.',
      items: [
        ['Start a show', 'Ready-made shows with scenes and a cue list. Load replaces the open show; you are asked first if it has changes not saved as a project.'],
        ['Projects', 'Save the whole show under a name and load it later. This is where your work is kept. The header Save button does the same.'],
        ['Shaders', 'Search, filter by cost and keep favorites (the star) at the top. Tap a card to put the shader on screen. Cost says how hard it works the Raspberry Pi: Low runs smoothly, High may drop frames. The advanced view adds Deck A and Deck B buttons.'],
        ['Import shader', 'Paste Shadertoy, GLSL or ISF code, or choose a .glsl/.frag/.fs/.txt file, and give it a title. The desk compiles it and reports errors with the line of your code. Delete removes an import.'],
        ['Not measured', 'No frame rate has been measured for it on the Pi, so try it before the show. Measured only (on by default) hides such shaders from the built-in set; your imports are always listed.'],
        ['Demos and audio presets', 'Example shows and ready-made sound reactions. Loading one replaces the open show (an audio preset keeps your projector setup). Stage, in the advanced view, prepares it in the preview first.'],
        ['Clips', 'Upload an MP4 from this device (up to 512 MB), tap a clip in the gallery, then Play clip or Mix clip with shader. Video rundowns import a whole planned show.'],
        ['Find a clip', 'Search by title, collection or file name, or choose a collection. The selected clip shows its author and licence.'],
        ['Loop mode', 'Loop, Ping-pong (forward then backward, short loops only) or Crossfade loop (the end dissolves into the start).'],
        ['Export / import show', 'A show as a file, to take it to another machine. Importing replaces the open show.'],
        ['Logos and fonts', 'Upload an SVG logo (filled paths, text converted to paths) or a TTF or OTF font that you have the right to use. A logo can be a mask (flat, front view), a 3D object, or outline zones on an output; a font is used by the 3D text.'],
      ] },
    { id: 'devices', title: 'Devices',
      summary: 'Switch on what you plug in, and see whether it is really sending data.',
      items: [
        ['Switches', 'Each card has one switch. Flipping it saves and restarts the input hub by itself; the card then says Receiving data, or No signal if nothing arrives.'],
        ['No signal', 'For Sound it means the capture is on but nothing comes in: check the cable, the volume and the device chosen in the card.'],
        ['More options', 'Ports, universes and I\u00b2C addresses live under More options (+ Advanced). Changes there wait for Apply and restart.'],
        ['Rehearsal', 'Makes up sound and knob movement so you can try links and rules with no hardware.'],
        ['Show the address', 'The button in Connection puts the QR and the addresses on the projector for 30 seconds so the crew can open the desk.'],
      ] },
    { id: 'camera', title: 'Camera',
      summary: 'Put people on the wall: choose a camera, cut them out of the room, and tap a camera look.',
      items: [
        ['Which camera', 'A USB camera, one plugged into the HDMI capture stick, or a drawn practice figure that needs no camera. Plugging one in shows here by itself. No camera lets go of it.'],
        ['Live picture', 'Picture is what the camera sees, Cut-out is what is kept of it, Movement shows where something moves.'],
        ['Green cloth', 'Hang a cloth of one plain colour behind the people and press Find the cloth, or tap the cloth in the picture. Then move How much is cut until only the people are left.'],
        ['Without a cloth', 'Press the learn button and get everybody out of the picture until it is done. Learn it again if the camera is bumped or the lights change. Hold the light stops the camera from changing its exposure by itself.'],
        ['Put me over', 'Shows you on top of what is already on the wall. Take me off puts it back as it was.'],
        ['Camera looks', 'Effects made for the camera. Tap one; the sliders under them change your size and place in them.'],
        ['In the inputs', 'How much moves, and where, can move any control: link it in Inputs.'],
      ] },
    { id: 'amiga', title: 'Amiga',
      summary: 'Play an Amiga that runs DemoConfig: its effects, its controls and its scrolling text.',
      items: [
        ['Connect', 'Start DemoConfig on the Amiga and type its address. The desk keeps trying by itself: if the Amiga freezes or is switched off, the show goes on and the last effect you asked for plays when it is back.'],
        ['Controls', 'Move them by hand, or link them to the sound, the beat or a knob. A link works in every effect that has a control with that name.'],
        ['Text', 'What the scrollers write, up to 127 letters. The Amiga has no emoji or other symbols outside western European alphabets.'],
        ['With each scene', 'Choose the effect or the text that comes with a scene, or press Use what is on to keep everything as it is now. Triggers can play an effect, too.'],
        ['Its picture in the show', 'Plug the HDMI of the Amiga into a USB capture device on this Pi: it becomes the video captura0. The picture in this panel is only a still.'],
        ['What it cannot do', 'It does not start or close DemoConfig, nor run other programs on the Amiga.'],
      ] },
    { id: 'inputs', title: 'Inputs',
      summary: 'A source (a knob, the sound, the beat, a slow wave) moves a control.',
      items: [
        ['Quick links', 'One tap links Bass to Level, Beat to Pulse, Treble to Hue and more. Tap again to remove. Knobs 1-4 asks you to move four MIDI knobs in turn.'],
        ['Learn', 'Choose the control, press Learn and move a knob or make a sound: the first thing that moves is linked. It stops by itself after 20 seconds.'],
        ['Active links', 'Each link shows its source and the resulting value live. Set where the control starts and ends (in percent), invert it, or smooth it. Fine tune is in + Advanced.'],
        ['Live sources', 'Everything that is sending a signal now, grouped by family. Link to... opens a list of controls with search.'],
        ['No hardware?', 'Simulate one: pick a source, drag the slider, and it appears as if it were real.'],
      ] },
    { id: 'layers', title: 'Layers',
      summary: 'Compose up to six sources from bottom to top, each with opacity, mix, and effects.',
      items: [
        ['Layers', 'Camera or clip, particles, 3D text, 3D object, grid, or animated sprite.'],
        ['Mask', 'A layer can mask with another below it (alpha or luminance). A layer at 0 opacity can still give a mask.'],
        ['Preview and program', 'Stage prepares it; Apply to program takes it. Remove all layers to return to decks A and B.'],
      ] },
  ];

  const KEYS = {
    id: 'keys', title: 'Keyboard shortcuts',
    summary: 'Single keys only work while you are not typing in a field.',
    items: [
      ['Ctrl + K  or  /', 'Search: jump to a panel or a control, or run an action.'],
      ['B', 'Blackout on or off.'],
      ['Space', 'Play or pause (not while a button has the focus).'],
      ['PageDown / PageUp, arrows', 'Next or previous cue on Play, Scenes and in Perform (presentation clickers).'],
      ['Alt + 1 … 9', 'Open the 1st to 9th panel of the left bar, counting from the top.'],
      ['Ctrl + Z', 'Undo.'],
      ['Ctrl + Shift + Z', 'Redo.'],
      ['? or F1', 'Open or close this help.'],
      ['Esc', 'Close a dialog, the search or this help. In XY Morph it releases the pad.'],
      ['Delete / Backspace', 'Timeline: delete the selected key.'],
      ['Arrow keys', 'Projection: move the selected corner, mesh point or zone vertex, or the whole zone when no dot is chosen (Shift = 10 times more). XY Morph: move the pad.'],
      ['[ and ]', 'Zone editor: select the previous or next vertex; Esc goes back to the whole zone. Enter finishes a zone you are drawing.'],
    ],
  };

  const byId = new Map([...TOPICS, GENERAL, KEYS].map(topic => [topic.id, topic]));
  const matches = (topic, query) => !query || [topic.title, topic.summary, ...topic.items.flat()]
    .some(text => text.toLowerCase().includes(query));

  A.addCSS(`
#help-btn{min-width:var(--touch);font-weight:700}
#help{position:fixed;top:0;right:0;bottom:0;width:min(420px,100vw);z-index:60;display:flex;flex-direction:column;
  background:var(--panel);border-left:1px solid var(--line);box-shadow:-8px 0 24px var(--shade)}
#help header{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid var(--line);background:var(--bg2)}
#help header h2{margin:0;font-size:var(--t15);flex:1}
#help .help-search{margin:10px 12px 0;padding:8px 10px;min-height:var(--touch);border-radius:var(--r-sm);
  border:1px solid var(--line);background:var(--bg);color:var(--text);font:inherit}
#help .help-body{flex:1;overflow-y:auto;padding:10px 12px 24px}
#help .help-here{margin:0 0 6px;color:var(--amber);font-size:var(--t11);letter-spacing:1.2px;text-transform:uppercase}
#help details{border:1px solid var(--line-soft);border-radius:var(--r-sm);margin:0 0 8px;background:var(--panel2)}
#help summary{cursor:pointer;padding:9px 10px;font-weight:600;min-height:var(--touch);box-sizing:border-box}
#help details[open]{border-color:var(--line)}
#help .help-in{padding:0 10px 10px}
#help .help-sum{margin:0 0 8px;color:var(--dim);font-size:var(--t13);line-height:1.45}
#help dl{margin:0}
#help dt{margin:8px 0 2px;font-size:var(--t13);font-weight:600;color:var(--accent)}
#help dd{margin:0;font-size:var(--t13);line-height:1.45}
#help .help-none{color:var(--dim);font-size:var(--t13)}
#help .help-here-box{border-color:var(--amber)}
@media(max-width:430px){#help{width:100vw;border-left:none}}
`);

  const button = E('button', { id: 'help-btn', class: 'btn', type: 'button', title: 'Help (? or F1)',
    'aria-label': 'Help', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', onclick: () => toggle() }, '?');
  const search = E('input', { class: 'help-search', type: 'search', placeholder: 'Search in the help…',
    'aria-label': 'Search in the help', oninput: () => fill() });
  const body = E('div', { class: 'help-body' });
  const heading = E('h2', { id: 'help-title' }, 'Help');
  const closer = E('button', { class: 'btn sm', type: 'button', 'aria-label': 'Close help', onclick: () => close() }, '✕');
  const drawer = E('aside', { id: 'help', role: 'dialog', 'aria-labelledby': 'help-title', hidden: true },
    E('header', {}, heading, closer), search, body);

  const card = (topic, open, here) => E('details', { class: here ? 'help-here-box' : '', open },
    E('summary', {}, topic.title),
    E('div', { class: 'help-in' }, E('p', { class: 'help-sum' }, topic.summary),
      E('dl', {}, topic.items.map(([label, text]) => [E('dt', {}, label), E('dd', {}, text)]))));

  let pinned = null;     // a topic opened on purpose (App.help.open('keys')) instead of the one for the current panel
  function fill() {
    const query = search.value.trim().toLowerCase();
    const current = byId.get(pinned || A.current);
    const live = A.live && A.live.active;
    const ordered = [GENERAL, ...TOPICS, KEYS];
    const kids = [];
    if (current && !query) {
      kids.push(E('p', { class: 'help-here' }, pinned ? 'Help topic' : 'This panel'), card(current, true, true),
        E('p', { class: 'help-here' }, 'Everything else'));
    }
    for (const topic of ordered) {
      if (!query && topic === current) continue;
      if (matches(topic, query)) kids.push(card(topic, Boolean(query) || topic === (current ? null : GENERAL), false));
    }
    if (query && kids.length === 0) kids.push(E('p', { class: 'help-none' }, 'Nothing matches “' + search.value + '”.'));
    if (live && !query) kids.unshift(E('p', { class: 'help-sum' }, 'You are in Perform: some panels are locked, but their help is still here.'));
    body.replaceChildren(...kids);
    body.scrollTop = 0;
  }

  function open(topic) {
    pinned = typeof topic === 'string' && byId.has(topic) ? topic : null;
    search.value = '';
    fill();
    drawer.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    search.focus();
  }
  function close() {
    if (drawer.hidden) return;
    drawer.hidden = true;
    pinned = null;
    button.setAttribute('aria-expanded', 'false');
    button.focus();
  }
  function toggle() { drawer.hidden ? open() : close(); }
  A.help = { open, close, toggle, get isOpen() { return !drawer.hidden; } };

  // The drawer follows the panel in view.
  const select = A.select;
  A.select = id => { select(id); pinned = null; if (!drawer.hidden && !search.value.trim()) fill(); };

  document.addEventListener('keydown', event => {
    const typing = event.target.closest && event.target.closest('input, textarea, select, [contenteditable="true"]');
    if (document.querySelector('dialog[open]')) return;      // a dialog (search, confirm...) owns Esc and the keys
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
