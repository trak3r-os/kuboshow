"""Chapter 2: Play, a picture on the wall in one tap."""
import shows

TITLE = "Play: a picture in one tap"
LINES = ("Moods and looks", "Effects you hold, and colour that follows the music", "The autopilot, and keeping what you like")


def before(s):
    shows.post(s.url, "/api/preview", {"enabled": True})
    s.open()
    s.page.evaluate("App.select('play')")
    s.block = "nearest"
    s.wait(1)
    for key in "fghj":                             # built once, so that no notice covers the picture later
        s.page.keyboard.down(key)
        s.page.wait_for_timeout(900)
        s.page.keyboard.up(key)
    s.page.wait_for_timeout(5000)


def play(s):
    page = s.page
    tab = lambda name: page.locator(".pl-tabs button", has_text=name)  # noqa: E731
    look = lambda name: page.locator("button:visible", has_text=name)  # noqa: E731
    s.say("Play is the page the desk opens on. There is nothing to build first, and nothing you do here changes your show.")
    s.wait(2)
    s.uncard()
    s.say("The big picture is what the projector shows at this moment.")
    s.ring({"x": 134, "y": 86, "width": 665, "height": 374}, seconds=2.6)
    s.say("Under it are the moods: Party, Chill, Cosmos, Retro and Organic, with eight looks in each.")
    s.ring(".pl-tabs", seconds=3)
    s.wait(1.8)
    s.click(tab("Cosmos"), after=.6)
    s.say("Tap a look, and it fades in on every surface you have mapped.")
    s.click(look("Hyperspace"), after=2.5)
    s.say("Tap another, and it takes over.")
    s.click(look("Black hole"), after=2.2)
    s.click(tab("Retro"), after=.5)
    s.click(look("Synthwave"), after=2)
    s.say("Next look follows the row. Surprise me picks any look of any mood, and gives the colours a turn.")
    s.click(page.get_by_role("button", name="Next look"), after=1.8)
    s.click("button", "Surprise me", after=2)
    s.quiet()
    s.click(look("Boing ball"), after=.6)

    s.say("These are effects you hold. They last as long as your finger stays down, or the key: A to K on the keyboard.")
    s.wait(1.2)
    s.press(page.get_by_role("button", name="Kaleido"), seconds=1.6)
    s.press(page.get_by_role("button", name="Swirl"), seconds=1.5)
    s.press(page.get_by_role("button", name="Pixels"), seconds=1.3)
    s.say("Hold two and they combine. Flash and Strobe never go over three flashes a second, for safety.")
    page.evaluate("Tut.keys(['F', 'H'], 2600)")
    page.keyboard.down("f")
    page.keyboard.down("h")
    s.wait(2.4)
    page.keyboard.up("f")
    page.keyboard.up("h")
    s.quiet()
    s.say("Light, Colour and Speed act on whatever is on the wall.")
    s.slide(page.get_by_label("Colour", exact=True), to=.85, seconds=1.2)
    s.slide(page.get_by_label("Speed", exact=True), to=.75, seconds=.8)
    s.say("With sound coming in, the bass drives light and speed, and each beat splits the colours.")
    s.ring(page.get_by_role("button", name="Moves with music"), seconds=3)
    s.say("Without a microphone, tap the beat a few times and it follows your tempo.")
    s.wait(1.2)
    for _ in range(5):
        s.click(page.get_by_role("button", name="Tap the beat"), after=.12)
    s.quiet()

    s.say("If you would rather leave it alone, press Autopilot. It changes the look by itself, even with this page closed.")
    s.wait(1.4)
    s.click(page.get_by_role("button", name="Autopilot").first, after=1)
    s.quiet()
    s.say("Further down you choose how often it changes, and from which mood.")
    every = page.locator("select:visible").filter(has=page.locator("option", has_text="10 s")).first
    s.over(every)
    s.wait(.4)
    every.select_option(label="20 s")
    s.wait(.5)
    mood = page.locator("select:visible").filter(has=page.locator("option", has_text="All moods")).first
    s.over(mood)
    mood.select_option(label="Cosmos")
    s.quiet()
    s.say("The desk can even start it when it is switched on. Power the Pi and the projector, and there is a picture.")
    boot = page.locator("select:visible").filter(has=page.locator("option", has_text="starts the autopilot")).first
    s.ring(boot, seconds=3)
    s.over(boot)
    s.quiet()

    s.unring()
    s.say("When you find a look you like, press Keep as a scene. It joins your show, with your colour and speed.")
    s.click(page.get_by_role("button", name="Keep as a scene"), after=1.4)
    s.click(page.locator("dialog[open]").get_by_role("button", name="Keep", exact=True), after=1)
    s.quiet()
    s.say("And Back to my show returns to what was on before you started.")
    s.click(page.get_by_role("button", name="Back to my show"), after=1.5)
    s.quiet()
    s.say("Play also starts the games and the drawings that the audience plays from their phones. They have a chapter of their own.")
    s.ring(page.get_by_text("Games on the wall", exact=True).locator("xpath=ancestor::*[self::section or contains(@class, 'card')][1]"), seconds=4)
