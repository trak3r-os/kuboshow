# KuboShow Live implementation agenda

KuboShow will support making a music video, performing live, running an event, and operating an installation from the same project. The first release brings saved scenes into a Preview and Live workflow, then adds three ready-to-run templates. The rest of the agenda builds on the same scenes, inputs, media, and renderer.

## Implementation turns

Codex owns the contract, patch integration, and verification. DeepSeek leads implementation that spans components or needs broad repository context. Mistral reviews changes and writes focused tests or fixes. Qwen takes small, self-contained assignments with short context. Each turn starts from the accepted output of the preceding turn. Keep credentials, project data, and private session history outside model prompts.

| Turn | Author | Deliverable | Acceptance |
|---|---|---|---|
| 1A | DeepSeek | Stage, cancel, and take a saved cue using the existing scene API. | Staging leaves the active output alone. Taking uses the existing fade and blackout behavior. A stale Take cannot launch a newly staged cue. |
| 1B | DeepSeek | Add staged cue controls to the Desk and Scenes. | Operators can distinguish Live and Staged, see the fade, and take or clear the staged cue by keyboard or touch. Existing GO and scene controls still work. |
| 1C | Mistral and Qwen | Review the implementation and check it independently. Mistral owns backend tests and any corrections. Qwen owns a small browser test for staging and Take. | Test stale commands, repeated cue names, project changes, blackout, and browser interaction. |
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

## Verification and delivery

- Preserve saved project compatibility and current direct scene, trigger, and recording entry points. Test project reloads and cue changes alongside the new paths.
- Exercise each milestone through its normal browser controls, including a narrow touch viewport and a keyboard workflow. Use the existing Python, Mesa, and Chromium suites where applicable.
- Record Pi frame times at a named output and internal resolution. Include preview, camera, dual output, or recording when the recipe claims to support that combination. Reserve the Pi Library qualification for a completed HDMI measurement.
- Verify milestones with four reusable rehearsals covering a song video, a live camera performance, an event rundown, and an idle-to-active installation.

## Handoff

**Active item** — Turn 1A, saved cue staging and Take. The first patch targets `SceneBank` and `Store.scene()` through the current authenticated scene route. The browser controls and offscreen image follow in their own turns.

**Shared repository** — `KuboShow-Live`. Start each turn from the last verified diff. Update this section with the active item and the remaining verification when the turn closes.

## Reference projects

- Creative techniques from the authors of the [modular webcam patch](https://www.reddit.com/r/creativecoding/comments/1ruljoa/), [geometric trail avoidance](https://www.reddit.com/r/generative/comments/pwi1ch/), [Gray–Scott study](https://www.reddit.com/r/generative/comments/1tvqf7f/), [plotter crosshatching](https://www.reddit.com/r/PlotterArt/comments/1oqgazw/), and [kinetic typography walkthrough](https://www.reddit.com/r/generative/comments/1xiq1lt/).
- Workflow examples from the [first-show VJ discussion](https://www.reddit.com/r/vjing/comments/1mtnl8m/), [solo audiovisual stage setup](https://www.reddit.com/r/ableton/comments/1tqe5oj/), [confidence monitor discussion](https://www.reddit.com/r/CommercialAV/comments/1p5nzqy/), and [projection planning tool](https://www.reddit.com/r/TouchDesigner/comments/1sa2lr4/).
