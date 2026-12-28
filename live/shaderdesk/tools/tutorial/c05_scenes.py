"""Chapter 5: scenes, cues and running the show."""
import shows

TITLE = "Scenes, cues and the show itself"
LINES = ("Keeping a look, and how it comes in", "The running order and auto-cycle", "Get ready, Perform and Freeze")
SIMULATE = False                                  # a knob that moves by itself would stop "Get the show ready"


def before(s):
    shows.gala(s)
    show = shows.get(s.url, "/api/state")["show"]
    show["tracks"], show["bindings"] = [], []
    show["loop"] = True
    shows.post(s.url, "/api/configure", show)
    shows.post(s.url, "/api/scene", {"action": "launch", "name": "Doors open"})
    shows.post(s.url, "/api/update", {"kaleidoscope": .4, "hue": .8})
    s.open()
    s.page.evaluate("App.select('scenes')")


def play(s):
    page = s.page
    scene = lambda verb, name: page.get_by_role("button", name=f"{verb} {name}", exact=True)  # noqa: E731
    s.say("A look you like becomes a scene: everything that is on the output, kept under a name.")
    s.wait(1.8)
    s.uncard()
    s.wall()
    s.say("Write the name, choose how long it takes to come in, and press Save this look.")
    s.click(page.get_by_label("Scene name", exact=True), after=.1)
    page.keyboard.press("Control+a")
    s.type("Toast", each=.1)
    s.click("button", "Fade 1 s", after=.4)
    s.click("button", "Save this look", after=1)
    s.quiet()
    s.say("The transition is how the picture changes: a crossfade, a dip to black, wipes, an iris, a glitch, and more.")
    style = page.get_by_label("Transition style")
    s.over(style)
    s.wait(1.2)
    style.select_option(label="Iris")
    s.quiet()
    s.say("These are your scenes. One press, and it goes to the wall with its own fade.")
    s.block = "end"
    s.click(scene("Launch", "Main set"), after=2.4)
    s.click(scene("Launch", "Doors open"), after=2)
    s.quiet()
    s.say("Edit has the rest: change its fade, rename it, overwrite it with what is on screen, duplicate it or delete it.")
    s.click(page.locator("summary[aria-label='Edit Finale'], summary:has-text('Edit')").nth(3), after=.5)
    s.show(page.get_by_role("button", name="Delete Finale"), "end")
    s.over("button", "Fade and transition of Finale")
    s.quiet()

    s.say("The cue list is the running order. Go launches the next one.")
    s.block = "center"
    s.click(page.get_by_role("button", name="Go to "), after=2.4)
    s.quiet()
    s.say("Drag a cue by its handle to move it, or use the arrows.")
    handle = page.get_by_role("button", name="Drag to move cue 3").first
    s.show(handle)
    a, b = handle.bounding_box(), page.get_by_role("button", name="Drag to move cue 1").first.bounding_box()
    s.drag((a["x"] + a["width"] / 2, a["y"] + a["height"] / 2), (b["x"] + b["width"] / 2, b["y"] + 4), 1.4)
    s.wait(.8)
    s.quiet()
    s.say("Auto-cycle launches the next cue by itself, every so many seconds, even with the browser closed.")
    s.click(page.get_by_role("button", name="Auto-cycle", exact=True), after=1.5)
    s.quiet()
    s.say("Whenever something changes the picture by itself, this strip at the bottom says what it is, with a button to stop it.")
    stop = page.get_by_role("button", name="Stop", exact=True).last
    s.ring(stop.locator("xpath=.."), seconds=4)
    s.wait(4)
    s.unring()
    s.click(stop, after=.6)
    s.quiet()

    s.say("Before the audience arrives, press Get the show ready. It walks through every scene once.")
    s.click(page.get_by_role("button", name="Get the show ready"), after=2)
    s.quiet()
    s.say("That way nothing stutters later, every card gets its own picture, and missing files are listed while there is time.")
    page.wait_for_function("!['idle', 'running'].includes(document.querySelector('.pr-card').dataset.mode)", timeout=60000)
    s.wait(1)
    s.quiet()
    s.say("Then comes the evening. Perform locks everything that edits the show in this browser.")
    s.click("button", "Perform mode", after=2)
    s.quiet()
    s.say("Page Down and Page Up move through the cues, so an ordinary presentation clicker works too.")
    s.wait(1.4)
    s.keys("Page Down", press="PageDown")
    s.wait(2)
    s.quiet()
    s.say("Freeze holds the picture on the wall. You can launch or prepare what you like, and the audience sees nothing.")
    s.click("#frz", after=1.6)
    s.keys("Page Down", press="PageDown")
    s.quiet()
    s.say("Press it again, and the wall is live with the new scene.")
    s.wait(1)
    s.click("#frz", after=2)
    s.quiet()
    s.click("button", "Perform mode", after=.5)
