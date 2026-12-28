"""Chapter 10: the advanced panels."""
import re
import tempfile
from pathlib import Path

import docshots
import shows

TITLE = "Advanced: tools for bigger shows"
LINES = ("Layers, XY Morph and Launchpad", "Song, Arrangement and Event", "Macros, Live Workspace and Amiga")
VIEW = "all"
CORNERS = {"Calm": {"mando1": .2, "mando4": .55, "speed": .4, "feedback": 0}, "Lava": {"mando1": .45, "mando4": .95, "speed": .7, "feedback": 0},
           "Forest": {"mando1": .75, "mando4": .3, "speed": .7, "feedback": .5}, "Storm": {"mando1": 1, "mando4": .75, "speed": 1.8, "feedback": .85}}
MACRO = {"id": "energy", "name": "Energy", "targets": [        # mando4 is the palette of the look
    {"param": "speed", "low": .2, "high": 1.6}, {"param": "mando4", "low": .45, "high": 1}, {"param": "kaleidoscope", "low": 0, "high": .8}]}
CLIPS = {"Ember": "1a0500 b7280a ff8c1a 3d0a00", "Ocean": "001a33 0077b6 48cae4 03045e", "Orchid": "1b0033 c2185b ff80ab 311b92"}


def before(s):
    shows.gala(s)
    show = shows.get(s.url, "/api/state")["show"]
    show["tracks"], show["bindings"] = [], []
    clips = [shows.clip(name, *colours.split()) for name, colours in CLIPS.items()]
    for path in clips:
        shows.upload(s.url, path)
    pads = [{"id": path.stem.lower(), "name": path.stem, "clip": path.name, "beats": 0} for path in clips]
    show["performance"] = {**(show.get("performance") or {}), "pads": pads}
    shows.post(s.url, "/api/configure", show)
    shows.post(s.url, "/api/shader", {"id": "plasma_clasico"})  # its four knobs change the picture at a glance
    shows.post(s.url, "/api/morph", {"action": "configure", "params": list(CORNERS["Calm"])})
    for corner, (name, values) in enumerate(CORNERS.items()):
        shows.post(s.url, "/api/update", values)
        shows.post(s.url, "/api/morph", {"action": "capture", "corner": corner, "name": name})
    shows.post(s.url, "/api/update", CORNERS["Calm"])
    s.song = Path(tempfile.gettempdir(), "Opening song.wav")
    docshots.song_wav(s.song)
    s.open()
    s.page.evaluate("App.select('layers')")


def play(s):
    page = s.page
    button = lambda name, **kw: page.get_by_role("button", name=name, exact=True, **kw).filter(visible=True).first  # noqa: E731
    s.say("These panels appear with Advanced view. You can run a whole show without them. They are for when you need more.")
    s.wait(2.4)
    s.uncard()
    s.wall()
    s.say("Layers stacks up to six sources instead of two decks. Each has its opacity, its way of blending and its own effects.")
    s.click(button("Add"), after=.8)
    s.click(button("Add"), after=.8)
    s.quiet()
    s.say("You work on a draft. Apply to program sends it to the wall, and Stage preview lets you look at it first.")
    s.over(button("Stage preview"))
    s.wait(1)
    s.click(button("Apply to program"), after=2)
    s.quiet()
    page.keyboard.press("Control+z")

    s.say("XY Morph keeps four settings of the controls, one in each corner of a pad. Move a finger between them, and the picture follows.")
    s.panel("XY Morph", after=1)
    pad = page.locator("#p-morph canvas:visible, .morph-pad:visible, #p-morph [role=application]").first.bounding_box()
    at = lambda x, y: (pad["x"] + x * pad["width"], pad["y"] + y * pad["height"])  # noqa: E731
    s.drag(at(.5, .5), at(.08, .08), 1.0, release=False)
    s.drag(at(.08, .08), at(.92, .1), 1.5, release=False)
    s.drag(at(.92, .1), at(.9, .92), 1.6, release=False)
    s.drag(at(.9, .92), at(.1, .9), 1.6)
    s.quiet()
    s.click(button("Release"), after=.4)
    s.say("Launchpad is for the pads of that name: looks, effects you hold, colour and speed. Without one, press them here.")
    s.panel("Launchpad", after=1)
    s.click(button("Neon grid"), after=1.4)
    s.press(button("Kaleido"), seconds=1)
    s.click(button("Hyperspace"), after=1.4)
    s.quiet()
    s.say("Edit changes what each pad does, and the map is saved with the show.")
    s.over(button("Edit"))
    s.quiet()
    shows.post(s.url, "/api/play", {"action": "back"})

    s.say("Song is for rehearsing to music. Upload the track, and you get its waveform.")
    s.panel("Song", after=.6)
    page.locator("#song-upload").set_input_files(str(s.song))
    s.click(button("Upload"), after=4)
    s.quiet()
    s.say("Put a marker at each moment that matters, with the scene that should come in. It changes by itself, on time.")
    for name, seconds, scene in (("Intro", "0", "Doors open"), ("Drop", "16", "Main set")):
        s.click(page.get_by_label("Marker name"), after=.05)
        page.keyboard.press("Control+a")
        s.type(name, each=.05)
        page.get_by_label("Time (seconds)").fill(seconds)
        page.locator("select:visible:has(option:text-is('None'))").first.select_option(label=scene)
        s.click(button("Add marker"), after=.5)
    s.quiet()
    s.say("Arrangement does the same in bars and beats: sections, scenes, clips, words and effects on one ruler.")
    s.panel("Arrangement", after=1)
    s.over(page.get_by_label("Section or event name"))
    s.quiet()
    s.say("Event is the running sheet: notes for each scene, a countdown, a score, and a line of text for the picture.")
    s.panel("Event", after=1)
    s.click(page.get_by_label("Lower third text"), after=.1)
    s.type("Please welcome our host", each=.04)
    s.click(button("Send lower third"), after=1.5)
    s.quiet()
    s.say("Confidence opens the notes and the clock on a second screen, to read and not to touch.")
    s.over(page.get_by_text("Confidence", exact=True))
    s.quiet()

    s.say("A macro moves several controls with one slider. This one, Energy, raises the speed, the colour and an effect together.")
    page.evaluate("App.post('/api/overlay', { text: null })")
    show = shows.get(s.url, "/api/state")["show"]              # not before: a macro holds its controls, and XY Morph moves the same ones
    show["performance"]["macros"] = [MACRO]
    shows.post(s.url, "/api/configure", show)
    s.panel("Macros", after=.8)
    macro = page.locator("#p-macros input[type=range]:visible, input[type=range]:visible").first
    s.slide(macro, to=.95, seconds=2.2)
    s.wait(1)
    s.slide(macro, to=.25, seconds=1.4)
    s.quiet()
    s.say("Clips plays your videos from pads. They can wait for the next beat or bar, so every start falls on the music.")
    s.panel("Clips", after=1)
    s.over(page.get_by_label("Launch timing").filter(visible=True))
    s.wait(.8)
    s.click(page.locator(".music-pads:visible button", has_text="Ember"), after=2)
    s.click(page.locator(".music-pads:visible button", has_text="Orchid"), after=1)
    s.quiet()
    s.say("And Live Workspace puts what you need on one screen, with two monitors: what is on the wall, and what comes next.")
    s.wall(False)
    s.panel("Live Workspace", after=1.2)
    s.quiet()
    s.say("Stage next prepares the next scene where nobody sees it. Take sends it to the wall.")
    s.click(button("Stage next"), after=2.6)
    s.click(button("Take"), after=2)
    s.quiet()
    s.say("Last, for a few lucky ones, Amiga. The desk plays a real Commodore Amiga over the network.")
    s.panel("Amiga", after=1)
    s.quiet()
    s.say("Type its address, and each scene can bring an effect and a text to it. Its picture comes in through a capture stick.")
    s.over(page.get_by_label("Address of the Amiga"))
    s.wait(1)
    s.over(page.locator("select:visible").filter(has=page.locator("option", has_text=re.compile("No change"))).first)
    s.quiet()
