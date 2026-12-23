# KuboShow Live implementation agenda

KuboShow will support making a music video, performing live, running an event, and operating an installation from the same project. The first release brings saved scenes into a Preview and Live workflow, then adds three ready-to-run templates. The rest of the agenda builds on the same scenes, inputs, media, and renderer.

## Implementation turns

Codex owns the contract, patch integration, and verification. DeepSeek leads implementation that spans components or needs broad repository context. Mistral reviews changes and writes focused tests or fixes. Qwen takes small, self-contained assignments with short context. Each turn starts from the accepted output of the preceding turn. Keep credentials, project data, and private session history outside model prompts.

| Turn | Author | Deliverable | Acceptance |
|---|---|---|---|
| 1A | DeepSeek | Stage, cancel, and take a saved cue using the existing scene API. | Staging leaves the active output alone. Taking uses the existing fade and blackout behavior. A stale Take cannot launch a newly staged cue. |
| 1B | DeepSeek | Add staged cue controls to the Desk and Scenes. | Operators can distinguish Live and Staged, see the fade, and take or clear the staged cue by keyboard or touch. Existing GO and scene controls still work. |
| 1C | Mistral and Qwen | Review the implementation and check it independently. Mistral owns backend corrections. Qwen owns focused scene API tests. | Test stale commands, repeated cue names, project changes, blackout, and browser interaction. |
| 1D | DeepSeek | Render a low-resolution staged cue offscreen and expose its preview image. | Preview follows the selected revision. Clearing it reclaims its resources. Shader or media failure leaves the current output usable. |
| 1E | DeepSeek | Make Preview and Live visible together and add the template entry points. | The staged image is separate from the actual output monitor. Show the status of the selected cue while it loads. On a phone, GO, Back, Take, and Blackout remain easy to reach. |
| 1F | Mistral | Check end-to-end behavior and measure Preview overhead on the Pi. | Rehearse a cue on the browser and the Pi. Record frame times while previewing, taking, and capturing the program output. |

After that cycle, keep DeepSeek on the larger items and assign review and smaller tasks to Mistral or Qwen. Keep a short handoff in the item with the branch or diff, tests and results, and one concrete next action. Limit concurrent writes to the same files by assigning a single author per turn.

## Product milestones

| Milestone | Scope | Done when |
|---|---|---|
| 1. Preview and Take | Stage saved scenes, show Preview beside Live, take with a fade, and keep the current cue, next cue, blackout, input health, and recording status visible. Preserve direct GO for existing shows and controllers. | During a rehearsal the operator can inspect a different scene while the audience sees the current one. Keyboard and mobile controls pass browser checks. The Pi publishes measured preview overhead. |
| 2. Templates and Library | Add **Song Visualizer**, **Live Camera Remix**, and **Event Rundown**. Expose a few relevant controls such as Energy, Color, Motion, and Trails. Add motion previews, favorites, input requirements, license filters, recipe-level Pi measurements, and loading a recipe into Preview. | A new operator can start each template with the sample assets, replace its inputs, and find another suitable look without looking up a shader name. |
| 3. Visual source mapping | Build on the current MIDI and OSC Learn flow and the live audio bands. Show signal and output values together. Offer range, smoothing, attack and release, threshold, and simple mappings. Save scene-level mappings and add starter mappings for bass, mids, highs, and a beat pulse. | The artist can connect an input, assign Bass to Scale, see and adjust the response, and recover that mapping when reopening the show. Rehearsal mode supplies a signal without hardware. |
| 4. Song timeline | Import a song, show a seekable waveform, and support section and beat markers with manual correction. Attach scenes and lyrics to markers. Record scene takes and controller moves. Retain the original source audio and replay recorded input and timing where available. | The artist can mark a verse and chorus, rehearse a transition, revise the pass, and replay it. Live camera or hardware inputs used in a replay have a recorded source or a visible dependency. |
| 5. Recording and export | Add a single place for Record Live, Export Music Video, and Export Seamless Loop. Offer clean canvas and mapped output, original track or live audio, landscape and vertical framing, and download or destination status. Add separate capture tracks where supported and exact frame counts for loop exports. | An operator produces a playable MP4 from the interface. The exported audio stays aligned, the selected output and aspect ratio are correct, and the render reports errors and progress. Pi live recording and desktop export have measured profiles. |
| 6. Event operation | Add an Event Rundown template with current and next items, notes, repeat and skip, preflight for missing signals or assets, and a confidence display. Add reusable names, lower thirds, timers, and score fields driven by manual data or a controller. Support a configurable fallback look for lost media or input. | Rehearse a conference, a theatre cue sequence, and a sports graphics change from the same event project. A guest confidence display can follow status and timers without operator controls. |
| 7. Venue setup and show packages | Guide output identification, alignment grids, warp and overlap checks, color matching, and venue profile save and recall. Package assets and references for off-machine rehearsal. Add scheduled looping for exhibitions, portable setup notes, and a planned backup-output rehearsal. | Move a package to a second machine, verify assets, restore the intended layout, and align two outputs. Test playback recovery separately from hardware failover. |
| 8. External show sync | Add Ableton Link as a tempo and phase source, opt-in timecode for repeatable performances, and a stage-control bridge where useful. Keep manual GO available and surface clock source, lock state, and behavior on signal loss. | A performer can rehearse a repeatable sequence with a clock source, reconnect after loss, and resume from the intended position. Test each supported protocol with a real source. |
| 9. Installations | Add camera motion and silhouette inputs, thresholds, idle and return cues, and scheduled startup and looping. Compose these with recipes from the effects agenda. | An installation runs unattended through motion, idle, and source loss. It restores the intended behavior after restart. |

## Effects and scene recipes

Build these alongside the corresponding product milestone. Each recipe needs an editable starter scene, a short preview, useful labeled controls, and a representative render test. Qualify Pi recipes with their full effect chain and document more expensive options for desktop or export.

| Recipe | Implementation | Useful controls or inputs |
|---|---|---|
| Live Camera Remix | Add displacement, color feedback, and moving camera or silhouette trails. | Dry/wet, decay, distortion, mask, trail reset |
| Slit-scan and Freeze | Use a bounded frame history for spatial delay, with a momentary beat or pad freeze. | Scan axis, delay, hold, trigger |
| Glitch chain | Add composable RGB separation, pixel sorting, false color, and motion smearing. Add codec datamoshing to the export research track. | Intensity, band, threshold, mask, order |
| Flow-field ribbons | Draw streamlines driven by a changing field. Add optional trail avoidance or repulsion at masks. | Field strength, density, color, trail lifetime, pulse injection |
| Living textures | Extend Diffusion Garden with growth presets, live seed injection from a mask, and clear reset behavior. | Regime, growth, pigment, seed, reset |
| Print and illustrated looks | Extend Ink Edges and Screen Print with crosshatching, stipple, duotone, and outline fills. | Density, scale, ink, paper, edge strength |
| Terrain, moiré, and connected tiles | Add topographic bands, interference gratings, and connected Truchet variations with repeatable loop endpoints. | Spacing, scale, seed, rotation, loop duration |
| Kinetic type | Animate timed lyrics and reusable event typography from a common text layer. | Text source, layout, timing, highlight, safe area |
| Motion-reactive scenes | Use camera motion or a silhouette to reveal art, stir shapes, or emit particles. Restore an idle scene after activity ends. | Sensitivity, mask, motion strength, idle timeout |

### Codec datamosh research

A control encode of a two-second, 25 fps synthetic fixture used a 12-frame GOP, B-frames disabled, and fixed scene-cut behavior. FFprobe counted five intra frames and 45 predicted frames. Future experiments can compare changes against this control and verify that the final export preserves the requested frame count and plays across clients. The live Glitch Chain recipe uses Pixel Sort and Feedback Warp. [FFmpeg encoder options](https://ffmpeg.org/ffmpeg-codecs.html), [FFprobe reference](https://ffmpeg.org/ffprobe.html)

## Verification and delivery

- Preserve saved project compatibility and current direct scene, trigger, and recording entry points. Test project reloads and cue changes alongside the new paths.
- Exercise each milestone through its normal browser controls, including a narrow touch viewport and a keyboard workflow. Use the existing Python, Mesa, and Chromium suites where applicable.
- Record Pi frame times at a named output and internal resolution. Include preview, camera, dual output, or recording when the recipe claims to support that combination. Reserve the Pi Library qualification for a completed HDMI measurement.
- Verify milestones with four reusable rehearsals covering a song video, a live camera performance, an event rundown, and an idle-to-active installation.

## Handoff

**Completed** — Turns 1A through 1C. DeepSeek authored scene staging and the Desk and Scenes controls. Mistral supplied backend corrections, and Qwen supplied focused regression tests. Chromium checks covered named scene staging, exact cue selection, Clear, and keyboard Take at 390 and 1400 px widths.

**Preview and Take** — Turns 1D and 1E deliver the revision-scoped staged image and the side-by-side Desk monitors. Chromium checked the Stage and Take flow at 390 and 1400 px widths. The staged image route checks operator access.

**Pi rehearsal** — Turn 1F measured a Pi 4 offscreen at 640 × 360 while the installed HDMI service remained active. Median frame times were 33.3 ms live, 32.9 ms with the staged preview, and 33.9 ms with the preview and recording. The 95th-percentile times were 33.5, 36.2, and 60.2 ms respectively. Take completed during recording and the TS file contained data. This measurement covers a single light shader and one offscreen output.

### Integrated and rehearsed

| Milestone | Verified in this checkout | Remaining acceptance work |
|---|---|---|
| Templates and Library | The starter shows have playable previews and Desk controls. The new recipes have playable previews. The Library includes favorites, license filters, and Stage followed by Take. | HDMI measurements per recipe and previews for older library entries. |
| Visual source mapping | Input bindings support threshold, attack, release, and a response curve. The current cue can override a show-wide binding. A clock-driven check verified smoothing and manual override. | Hardware Learn rehearsal and an editor dedicated to cue mappings. |
| Song timeline | Chromium on a 390 px viewport uploaded and played a track, reopened a marker, and switched the scene and lyric during playback. Recording a manual take preserved a coincident lyric and a controller track. | Synchronized capture and replay of live camera and external source streams. |
| Recording and export | The Desk export queue takes a TS recording, a show render, or a verified loop. Browser rehearsals verified the new queue entries and a 720 × 1280 recording export of 24 frames at 30 fps. FFprobe verified separate original and live audio streams. A moiré render passed with 64 frames over eight seconds. | Rehearse parallel raw camera and program capture on the production rig. |
| Event operation | The event template exposes current and next cues, notes, timers, scores, and lower thirds. Missing clips and render errors show in preflight. A simulated persistent loss launched the configured fallback. | Conference, theatre, and sports rehearsals with the intended rooms and signals. |
| Venue setup | The Projection panel saves and recalls venue layouts. The package tool builds, verifies, and restores clips, original audio, and setup notes to a second directory. | Second-machine and two-projector rehearsals with physical backup output. |
| External show sync | The Store and Tempo panel accept Link and timecode. Link passed with two native peers. Browser tests checked guest access, waiting, lock, and timeout. | External production clock and physical show-control rehearsals. |
| Installations | The Motion Installation template supports opt-in scheduled startup and camera-driven scene changes. Simulated inputs passed startup, motion, idle, loss, and recovery. An overnight window and a restored named startup project are supported. The Pi decoded one frame from the USB capture device during the signal probe. | Sustained camera input, repeated restart, and unattended exhibition rehearsals. |

Four animated studies rendered through the Desk on Mesa. The post-process rehearsal verified Crosshatch, Stipple, Duotone, Thermal, Pixel Sort, Feedback Warp, and Slit Scan. The two new history effects retained pixels from the preceding frame and cleared history on blackout. Diffusion Garden accepts seed pulses from bass onsets and from a selected mask channel. Flow Ribbons responds to the selected mask gradient. A Mesa test verified pixel changes for both shaders with the same texture. Kinetic text is available through timed lyrics and event lower thirds. Trail avoidance driven by accumulated history and codec datamoshing remain on the research track. The current slit-scan recipe reuses the preceding frame.

The final suite ran 829 tests with 14 skips. Chromium passed the original Desk workflow plus the song, export, event, Library, installation setup, and clock rehearsals. GLES validated the shaders and the post-process history checks. Repeat the end-to-end rehearsals with the intended onsite signals before relying on them for a live event.

**Shared repository** — `KuboShow-Live`. Start each turn from the last verified diff and update this section at handoff.

## Ideas from BeamWrap, pulsr and glsl-studies

Reviewed in December 2026. [BeamWrap](https://beamwrap.net) and the [pulsrviz.app](https://pulsrviz.app) web app have no open license, so only ideas were taken from them. Code came from the MIT repositories of [pulsr](https://github.com/1337raspberry/pulsr) and [glsl-studies](https://github.com/gokayfem/glsl-studies).

| Idea | Source | Status |
|---|---|---|
| Split a zone into an M × N grid, weld shared corners, ripple a pulse across zones | BeamWrap | Added |
| Eight scene transitions, freeze output, auto-cycle scenes | BeamWrap | Added |
| Import a shader as Shadertoy, GLSL or ISF code | BeamWrap | Added |
| Surface effects (mirror, swirl, ripple, bad TV, LED wall, neon edges, strobe) | BeamWrap | Added as output effects, not per zone |
| Clip gallery with posters and seamless loops | BeamWrap | Added |
| Spectrum history drawn as ridges, tunnels, planet, radar and galaxy | pulsr | Added |
| Random look button | pulsr | Added as **Surprise me** |
| Material and nature studies | glsl-studies | Five live shaders. The rest are baked into clips on a PC |
| Oscillators and audio on any control, tap tempo, phone control, timeline, song markers, warp mesh, edge blending | BeamWrap | Already in KuboShow |
| Different transition for each surface, entering and leaving | BeamWrap | Not done |
| Extrude a neighbor face from an edge, add points along an edge | BeamWrap | Not done |
| Upload an SVG logo or a 3D model and extrude it | BeamWrap | Not done |
| Upload your own font | BeamWrap | Not done |
| Show a computer window or screen on a surface | BeamWrap | Not done. An HDMI capture input covers it |
| Easing choices beyond linear and step on timeline keys | BeamWrap | Not done |

## Reference projects

- Creative techniques from the authors of the [modular webcam patch](https://www.reddit.com/r/creativecoding/comments/1ruljoa/), [geometric trail avoidance](https://www.reddit.com/r/generative/comments/pwi1ch/), [Gray–Scott study](https://www.reddit.com/r/generative/comments/1tvqf7f/), [plotter crosshatching](https://www.reddit.com/r/PlotterArt/comments/1oqgazw/), and [kinetic typography walkthrough](https://www.reddit.com/r/generative/comments/1xiq1lt/).
- Workflow examples from the [first-show VJ discussion](https://www.reddit.com/r/vjing/comments/1mtnl8m/), [solo audiovisual stage setup](https://www.reddit.com/r/ableton/comments/1tqe5oj/), [confidence monitor discussion](https://www.reddit.com/r/CommercialAV/comments/1p5nzqy/), and [projection planning tool](https://www.reddit.com/r/TouchDesigner/comments/1sa2lr4/).

- Additional source ideas from [manual frequency mapping in a galaxy visualizer](https://www.reddit.com/r/creativecoding/comments/1ok3jqz), [live displacement and feedback studies](https://www.reddit.com/r/TouchDesigner/comments/1uhwn6j/abstract_feedback_experiments_for_an_upcoming/), and [camera motion thresholds in an installation](https://www.reddit.com/r/TouchDesigner/comments/1vzwjby/interactive_light_installation/).
