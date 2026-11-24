/* In-desk help: a "?" button in the top bar opens a drawer that explains the current panel and every other one.
   Opens with the ? key or F1, closes with Escape. It is not a panel, so it also works in Live mode. */
(() => {
  const A = App;
  const E = A.el;

  const GENERAL = {
    id: 'general', title: 'Getting started',
    summary: 'The desk mixes two shader decks (A and B) plus layers, and sends it to the projectors. Everything is handled from the browser, without touching the Pi.',
    items: [
      ['Top bar', 'Shows if the desk responds (connection point), the position of the show clock, the Perform button and the general blackout.'],
      ['● LIVE / ■ BLACKOUT', 'General blackout: leaves the projection in black without stopping anything. Press again to return. Shortcut: B.'],
      ['Perform', 'Locks the edit panels in this tab to not break anything during the event. Desk, Scenes, XY Morph, Live Workspace, Clips, Macros and Event remain.'],
      ['Side panel', 'Each button opens a panel. On mobile, the panel bar moves down and slides sideways.'],
      ['Save the work', 'Projects (Library → Projects) save scenes, bindings, projection, and zones. Save before changing the show.'],
      ['Deshacer', 'Ctrl+Z undoes and Ctrl+Shift+Z redoes, up to 30 steps.'],
    ],
  };

  const TOPICS = [
    { id: 'guide', title: 'Guide',
      summary: 'Steps to create a project, from the first scene to Perform, with a glossary of terms.',
      items: [
        ['Basic view', 'The sidebar shows only the basic panels. “Show all”, at the end of the bar, shows the advanced panels and, in Desk, the Live/Staged bar, recording, export, tap tempo, and zone cues; in Scenes and Library, the Stage/Take buttons; in Inputs, the simulator. The choice is remembered in this browser.'],
        ['Values', 'Values from 0 to 1 are displayed from 0 to 100. The mouse wheel over a field or slider moves it; with Shift, in fine steps.'],
      ] },
    { id: 'mesa', title: 'Desk',
      summary: 'The control station: the shader controls on screen, the decks, the mix, and the transport.',
      items: [
        ['Shader controls', 'Each shader publishes its own parameters, grouped by blocks. Move a slider and the change is seen instantly on the output.'],
        ['Decks A and B', 'Two sources that are mixed. The mix control (mix) passes from A to B; each deck has its parameters.'],
        ['Transport', 'Play, pause and position of the show. Bindings and the timeline follow this clock.'],
        ['Assign MIDI', 'Press Assign (learn) on a parameter and move a controller knob: it becomes linked, with editable range.'],
        ['Stage and Take', 'Stage prepares a scene in the preview without touching the output. Take passes it to the program with its fade.'],
      ] },
    { id: 'scenes', title: 'Scenes',
      summary: 'Save the visible configuration as a Scene and launch it with a button.',
      items: [
        ['Save scene', 'Save shaders, decks, and parameters, including text and object or image layers.'],
        ['Fade', 'Seconds until the new scene. With 0 it cuts immediately. General blackout overrides any fade.'],
        ['List of cues', 'Add cue repeats a scene; arrows change the order. Previous and Next traverse the list, also in Perform.'],
        ['Stage and Take', 'Prepares a scene or a cue and change it whenever you want with Take. Delete removes the preview.'],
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
      summary: 'How the image exits each projector: region, crop, edge blend, geometry, and content zones.',
      items: [
        ['Output', 'Choose the physical projector. Each output has a canvas region, crop, gamma, brightness, and edge blending.'],
        ['Geometry', 'Four corners, keystone, and deformation mesh to adjust the image to the wall. Projection grid is used for alignment.'],
        ['Zones', 'Draws outlines over surfaces (3 to 16 points) and gives them content: color, gradient, pulse, outline, scene region, mask or shader. Drag the vertices to refine; with Alt they move freely.'],
        ['Zone: outline', 'Draws only the edge line. Styles: solid, chase, draw, dashes, lightning, echo, sparkle and rainbow; width, halo, brightness and speed are adjusted in pixels of the projector.'],
        ['Zone: shader', 'A shader from the catalog within the zone. Maximum 4 distinct at a time. It costs render time: see the budget in the manual (Zone budget).'],
        ['Zone: mask', 'Keeps a window or hole dark. Masks cover the lit zones.'],
        ['Zone timelines', 'Each zone can have acts with times: fades, movement, drawing, shader, image or MP4 clip.'],
        ['Venues', 'Save the Outputs layout with the venue name and retrieve it there.'],
      ] },
    { id: 'launchpad', title: 'Launchpad',
      summary: 'Configure a Novation Launchpad Mini: assign a function to each pad from the browser.',
      items: [
        ['Pads', 'Press a pad in the grid (or on the device) and choose its function: Momentary (active while you hold it), Toggle (switches), Step (adds or subtracts), Set value, Scene or Slider (groups from 2 to 16 pads).'],
        ['Save', 'Save preserves the layout with the show; Revert discards changes.'],
        ['LEDs', 'In Devices, choose the output port (LEDs) for the pads to light up. It has not yet been tested with a real Launchpad.'],
      ] },
    { id: 'song', title: 'Song',
      summary: 'Rehearsal with a song: waveform, markers, and lyrics.',
      items: [
        ['Upload song', 'Upload an audio and click on the wave to move.'],
        ['Markers', 'A marker changes to a saved scene, shows a line of text, or both, at a specific moment.'],
        ['Use the nearest pulse', 'Adjust time to the nearest detected pulse.'],
      ] },
    { id: 'tempo', title: 'Tempo',
      summary: 'Internal clock and oscillators to move things in time.',
      items: [
        ['Clock', 'Activate it, choose manual BPM or by audio, and press Apply tempo.'],
        ['Tap tempo', 'Marks the pulse with touches without leaving Perform.'],
        ['Oscillators', 'Up to four (lfo.1 to lfo.4): sine, triangle, ramp, or random, with their duration in beats. They serve as a source in Inputs and Triggers.'],
        ['Pulses', 'clock.beat sounds on each quarter note and clock.bar at the start of each measure.'],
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
      summary: 'Rules "when X happens, do Y".',
      items: [
        ['Source (when)', 'Any Inputs source (MIDI, audio, OSC, GPIO, clock) with a condition, for example when it rises above a certain level.'],
        ['Action (what it does)', 'Set a parameter, change shader, show or hide a deck, change an object or an image, launch a scene or put a text.'],
        ['In the next pulse', 'Delays the action until the next clock pulse.'],
      ] },
    { id: 'timeline', title: 'Timeline',
      summary: 'Tracks with linear or stepped keys, and movement recording.',
      items: [
        ['Duration', 'Set the show duration here; zones and markers use this clock.'],
        ['⏺ Record', 'With the show running, press Record, move sliders or MIDI knobs, and press Stop: each touched parameter becomes a track.'],
        ['Quantize', 'The selector next to Record adjusts the times to a grid.'],
      ] },
    { id: 'lib', title: 'Library',
      summary: 'Shaders, demos, audio presets, projects and export.',
      items: [
        ['Shaders', 'Only those measured on the Pi (25 fps or more at the projector\'s resolution). Each card shows a thumbnail, author, and license. Stage prepares it, Take takes it.'],
        ['Demos and Start a show', 'Example shows ready to launch and startup recipes.'],
        ['Audio presets', 'Pre-wired sound reactions: Aurora, Pulse 3D, Oscilloscope, Warp Drive and more. Loading one replaces the open show.'],
        ['Projects', 'Save and load complete Projects. This is where the work is saved.'],
        ['Export / import show', 'A portable show with its media, to take it to another machine.'],
      ] },
    { id: 'devices', title: 'Devices',
      summary: 'Activate and configure MIDI, audio, OSC, and GPIO from the web.',
      items: [
        ['Sources', 'Activate the ones you use. MIDI ports and detected audio cards are listed.'],
        ['Rehearsal', 'Simulated sources for testing without hardware.'],
        ['Apply and restart', 'Save the configuration and restart the Inputs hub.'],
        ['Log', 'Hub output, useful if something doesn\'t arrive.'],
      ] },
    { id: 'inputs', title: 'Inputs',
      summary: 'All live sources with their values, and the bindings of each to a parameter.',
      items: [
        ['Live values', 'Each source (MIDI, audio, OSC, GPIO, clock, LFO) shows how it moves.'],
        ['Link', 'Choose a parameter, press Assign (learn), and move the controller. The low-high range is edited.'],
        ['Audio bands', 'audio.b1 to b8 are eight bands per octave; serve as source for any binding.'],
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
    summary: 'Only work if you are not typing in a field.',
    items: [
      ['B', 'General blackout.'],
      ['Space', 'Play or pause.'],
      ['Alt + 1 … 9', 'Opens the panel that occupies that position in the list.'],
      ['Ctrl + Z', 'Undo.'],
      ['Ctrl + Shift + Z', 'Redo.'],
      ['? o F1', 'Opens and closes this help.'],
      ['Esc', 'Closes the help. In XY Morph it also releases the pad.'],
    ],
  };

  const byId = new Map(TOPICS.map(topic => [topic.id, topic]));
  const matches = (topic, query) => !query || [topic.title, topic.summary, ...topic.items.flat()]
    .some(text => text.toLowerCase().includes(query));

  A.addCSS(`
#help-btn{min-width:var(--touch);font-weight:700}
#help{position:fixed;top:0;right:0;bottom:0;width:min(420px,100vw);z-index:60;display:flex;flex-direction:column;
  background:var(--panel);border-left:1px solid var(--line);box-shadow:-8px 0 24px rgba(0,0,0,.45)}
#help header{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid var(--line);background:var(--bg2)}
#help header h2{margin:0;font-size:15px;flex:1}
#help .help-search{margin:10px 12px 0;padding:8px 10px;min-height:var(--touch);border-radius:var(--r-sm);
  border:1px solid var(--line);background:var(--bg);color:var(--text);font:inherit}
#help .help-body{flex:1;overflow-y:auto;padding:10px 12px 24px}
#help .help-here{margin:0 0 6px;color:var(--amber);font-size:11px;letter-spacing:1.2px;text-transform:uppercase}
#help details{border:1px solid var(--line-soft);border-radius:var(--r-sm);margin:0 0 8px;background:var(--panel2)}
#help summary{cursor:pointer;padding:9px 10px;font-weight:600;min-height:var(--touch);box-sizing:border-box}
#help details[open]{border-color:var(--line)}
#help .help-in{padding:0 10px 10px}
#help .help-sum{margin:0 0 8px;color:var(--dim);font-size:13px;line-height:1.45}
#help dl{margin:0}
#help dt{margin:8px 0 2px;font-size:13px;font-weight:600;color:var(--accent)}
#help dd{margin:0;font-size:13px;line-height:1.45}
#help .help-none{color:var(--dim);font-size:13px}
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

  function fill() {
    const query = search.value.trim().toLowerCase();
    const current = byId.get(A.current);
    const live = A.live && A.live.active;
    const ordered = [GENERAL, ...TOPICS, KEYS];
    const kids = [];
    if (current && !query) {
      kids.push(E('p', { class: 'help-here' }, 'This panel'), card(current, true, true),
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

  function open() {
    fill();
    drawer.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    search.focus();
  }
  function close() {
    if (drawer.hidden) return;
    drawer.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    button.focus();
  }
  function toggle() { drawer.hidden ? open() : close(); }

  // The drawer follows the panel in view.
  const select = A.select;
  A.select = id => { select(id); if (!drawer.hidden && !search.value.trim()) fill(); };

  document.addEventListener('keydown', event => {
    const typing = event.target.closest && event.target.closest('input, textarea, select, [contenteditable="true"]');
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
