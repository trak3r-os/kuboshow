/* panel_guide.js — first panel: how a project is built, step by step, plus a glossary. Text in Spanish like the UI. */
(() => {
  const E = App.el;

  const STEPS = [
    { title: 'Start a show', panels: ['lib'],
      text: 'In Library, load a “Start a show” template or a demo, or continue with the show already on screen. Loading replaces the current show, so save what you want to keep before (step 7).' },
    { title: 'Choose the look', panels: ['mesa', 'lib'],
      text: 'In Desk, you choose the shader of deck A (and B if you want to mix two) and adjust it: hue, speed, level, and knobs 1 to 4. Mix transitions from A to B. Look for more shaders in Library → Shaders. Double-clicking a control returns it to its default value.' },
    { title: 'Save scenes', panels: ['scenes'],
      text: 'When you like a look, press “Save Scene” in Scenes: saves shader, decks, and controls, with an entrance fade. Add cues to order the show; Previous and Next traverse them during the live performance.' },
    { title: 'Adjust the projection', panels: ['proj'],
      text: 'In Projection, you choose the output and fit the image on the wall with the corners, keystone, and grid. In Zones, you draw outlines on surfaces (doors, windows, cubes) and give them content: color, gradient, pulse, animated outline, a region of the scene, a custom shader, or a mask that leaves that space dark.' },
    { title: 'Animate it over time', panels: ['timeline', 'proj'],
      text: 'In Timeline, you set the duration of the show and place keyframes on the controls. In Projection → Zones → Zone timelines, you program acts by zone (shader, image, clip, or outline). Play starts the show\'s clock: the keyframes, acts, and animated outlines follow it.' },
    { title: 'Connect knobs and audio', panels: ['devices', 'inputs'],
      text: 'In Devices, activate MIDI, audio, or OSC. To link a knob, press “Assign” next to a Desk control and move the knob. In Inputs, you see all live sources and adjust the range of each binding. The shaders also read the audio bands without linking anything.' },
    { title: 'Save the Project', panels: ['lib'],
      text: 'In Library → Projects, type a name and press Save. To return to it, press it in the list. What you do not save is lost when restarting the Pi.' },
    { title: 'Perform', panels: ['scenes', 'mesa'],
      text: 'During the event press “Perform”: locks editing and leaves only what\'s necessary to operate. “● LIVE” turns off the output immediately (blackout) and another press restores it. The “?” button explains the panel you\'re in.' },
  ];

  const TERMS = [
    ['Project', 'The complete show saved with name: scenes, cues, bindings, timeline, outputs, and zones.'],
    ['Show and clock', 'The show has a duration and a clock (playhead) that advances with Play. What is animated in time follows it.'],
    ['Shader', 'A program that draws the image on the GPU. There are hundreds in Library, with their cost (low, medium, high).'],
    ['Deck A and B', 'Two image sources (shader, image, 3D object, text, video...). Mix mixes them.'],
    ['Control', 'A value that can be moved: hue, speed, level, knob 1 to 4… Those that go from 0 to 1 are shown from 0 to 100.'],
    ['Scene', 'A photo of the look: shader, decks, and controls, with their fade.'],
    ['Cue', 'A step in the show list that launches a scene. Navigate with Previous and Next.'],
    ['Stage and Take', 'Stage prepares a scene in the preview without touching the output; Take sends it to the output.'],
    ['Output', 'A physical projector, with its canvas region, geometry, color and edge blending.'],
    ['Zone', 'An outline of 3 to 16 points drawn over a real surface, with its own content.'],
    ['Outline (outline)', 'Zone that only draws its border, animated: chase, draw, contour loop, dashes…'],
    ['Mask', 'Zone that leaves a dark hole and covers what is below.'],
    ['Act', 'A time segment in the line of a zone, with its content and movement.'],
    ['Keyframe', 'A value set at a moment in the show; between two keys the value is interpolated.'],
    ['Source', 'A live signal: a MIDI knob, an audio band, an OSC message, an LFO…'],
    ['Binding', 'Links a source to a control with a range: moving the knob moves the control.'],
    ['Blackout', 'Blackout output without stopping anything. “● LIVE” button or B key.'],
    ['Perform', 'Mode that locks editing in this tab to not break anything during the event.'],
  ];

  App.addCSS(`
.p-guide{max-width:880px}
.p-guide h1{font-size:20px;margin:0 0 6px}
.p-guide .gd-lead{color:var(--dim);line-height:1.5;margin:0 0 18px}
.p-guide ol{list-style:none;padding:0;margin:0 0 24px;counter-reset:step}
.p-guide li{counter-increment:step;display:grid;grid-template-columns:36px minmax(0,1fr);gap:4px 12px;
  padding:12px;margin:0 0 10px;border:1px solid var(--line-soft);border-radius:var(--r-sm);background:var(--panel2)}
.p-guide li::before{content:counter(step);grid-row:span 3;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;
  background:var(--accent);color:var(--bg);font-weight:700}
.p-guide li h2{margin:4px 0 0;font-size:15px}
.p-guide li p{margin:0;line-height:1.5}
.p-guide .gd-go{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.p-guide .gd-tips{border-left:3px solid var(--amber);padding:8px 12px;margin:0 0 24px;background:var(--panel2);line-height:1.5}
.p-guide dl{display:grid;grid-template-columns:minmax(120px,190px) minmax(0,1fr);gap:8px 16px;margin:0}
.p-guide dt{font-weight:600;color:var(--accent)}
.p-guide dd{margin:0;line-height:1.45}
@media(max-width:560px){.p-guide dl{grid-template-columns:1fr}.p-guide dd{margin-bottom:6px}}
`);

  const go = id => {
    const panel = App.panels.find(p => p.id === id);
    return panel && E('button', { class: 'btn sm', type: 'button', onclick: () => App.select(id) }, 'Go to ' + panel.title);
  };

  App.panel({
    id: 'guide', title: 'Guide', order: 1,
    init(root) {
      root.append(
        E('h1', {}, 'How to create a project'),
        E('p', { class: 'gd-lead' }, 'A project is your named saved show. It is assembled in this order; each step has a button that takes you to the panel. The sidebar shows only the basic panels: “Show all”, at the end of the bar, shows the advanced panels (Launchpad, macros, triggers, layers…) and other controls to operate: in Desk, the Live/Staged bar, recording, video export, tap tempo and zone cues; in Scenes and Library, the Stage/Take buttons; in Inputs, the source simulator.'),
        E('ol', {}, STEPS.map(step => E('li', {},
          E('h2', {}, step.title), E('p', {}, step.text), E('div', { class: 'gd-go', 'data-panels': step.panels.join(' ') })))),
        E('div', { class: 'gd-tips' },
          E('strong', {}, 'To move values: '),
          'the values from 0 to 1 are displayed from 0 to 100. With the mouse over a field or slider, the wheel moves it by a step and Shift + wheel, a fine step. Ctrl+Z undoes.'),
        E('h1', {}, 'Glossary'),
        E('dl', {}, TERMS.map(([term, text]) => [E('dt', {}, term), E('dd', {}, text)])));
    },
    render() {
      // Panels register in any order, so the "go to" buttons are filled once all of them exist.
      for (const box of this.root.querySelectorAll('.gd-go:empty')) box.append(...box.dataset.panels.split(' ').map(go).filter(Boolean));
    },
  });
})();
