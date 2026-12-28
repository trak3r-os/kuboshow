"""Chapter 7: a whole building from a phone, and living walls."""
import re

import house
import shows

TITLE = "A building, from your phone"
LINES = ("One photo finds the windows and doors", "Looks that fit them, and lining up", "Living walls")


def before(s):
    shows.post(s.url, "/api/preview", {"enabled": True})
    shows.post(s.url, "/api/play", {"action": "look", "id": "chill_1"})
    s.open()
    s.page.evaluate("App.select('proj')")
    s.page.get_by_role("button", name="Zones", exact=True).click()
    house.show(s, 452, 24, 800)
    s.page.evaluate("Tut.phone('/facade', 88)")
    s.page.wait_for_timeout(2500)


def play(s):
    page = s.page
    phone = page.frame(name="phone")
    tap = lambda name, after=.6: s.click(phone.locator("#bar button", has_text=name), after=after)  # noqa: E731
    s.say("To project on a building you do not have to draw anything. A phone, one photo and two minutes will do.")
    s.wait(2.4)
    s.uncard()
    s.say("On the phone, open the address of the desk with /facade at the end. There is a button for it in Create event, too.")
    s.quiet()
    s.say("The projector is on, and points at the building. This one is a drawing, so that you can see where the light falls.")
    s.quiet()
    s.say("First, light the wall. The projector turns it white, with a square mark near each corner.")
    s.wait(.8)
    tap("Light the wall", after=2)
    s.quiet()
    s.say("Now take one photo with the four marks in it. A little from one side is fine: the phone straightens it.")
    s.wait(3.4)
    picture = house.photo(s.url)
    with page.expect_file_chooser() as chooser:
        tap("Take the photo", after=.1)
    chooser.value.set_files({"name": "photo.jpg", "mimeType": "image/jpeg", "buffer": picture})
    phone.get_by_role("heading", name="Check the shapes").wait_for(timeout=20000)
    s.quiet()
    s.say("It finds the windows and the doors by itself. Tap one to say what it is, or to delete it.")
    box = phone.locator("#content svg, #content canvas").first.bounding_box()
    s.wait(1.2)
    left, top, right, low = house.LIT
    x, y, w, h = house.HALL
    s.glide(box["x"] + box["width"] * (x + w / 2 - left) / (right - left), box["y"] + box["height"] * (y + h * .6 - top) / (low - top))
    page.evaluate("Tut.tap()")
    page.mouse.click(*s.pos)
    s.wait(1)
    s.click(phone.locator(".roles button", has_text="Door"), after=.8)
    s.quiet()
    s.say("If one is missing, tap it and it is added. When they are right, go on to the looks.")
    s.wait(1)
    if phone.locator("#bar button", has_text="Done").count():
        tap("Done")
    tap("Choose a look", after=1)
    s.quiet()
    s.say("Each look is fitted to these very shapes. Tap one, and it is on the building.")
    kits = phone.locator(".kits .kit")
    s.click(kits.nth(0), after=4)
    s.quiet()
    s.say("Try as many as you like. Each one has several scenes, and changes by itself every twenty seconds.")
    s.click(kits.nth(1), after=3.4)
    s.click(kits.nth(2), after=3)
    s.quiet()
    s.say("Then line it up. Nudge the picture, turn it, or pull a single corner, until it sits on the real windows.")
    tap("Line it up", after=.8)
    pad = phone.locator("#content button")
    s.click(pad.nth(1), after=.4)
    s.click(pad.nth(1), after=.8)
    s.quiet()
    s.say("Give the place a name and save it. Another night, with the projector in the same spot, it is one press away.")
    name = phone.locator("#name")
    s.click(name, after=.1)
    page.keyboard.press("Control+a")
    s.type("Old town hall", each=.07)
    tap("Save this facade", after=1.2)
    s.quiet()

    s.say("On the desk, those shapes are ordinary zones: all of the last chapter works on them. Stop, at the bottom, keeps this scene on.")
    page.evaluate("Tut.phone('')")
    house.show(s, 0, 0, 0, on=False)
    s.wait(.4)
    house.show(s, 960, 70, 300)
    s.wait(1.6)
    s.quiet(-2.2)
    s.click(page.locator("button", has_text=re.compile("^Stop$")), after=.5)
    s.quiet()
    s.say("And there is Living wall. It fills the space between them with a picture that knows where they are.")
    s.wait(1)
    s.click(page.get_by_role("button", name="Living wall", exact=True), after=1.4)
    s.click(page.locator("dialog.desk-pick .desk-pick-card[data-id=facade_rain]"), after=1.5)
    s.click(page.locator("dialog.desk-pick").get_by_role("button", name="Keep"), after=.5)
    s.quiet()
    s.say("Rain runs around the windows and drips from the sills.")
    house.show(s, 330, 24, 800)
    s.wait(3)
    s.quiet()

    def another(name):
        page.evaluate("""name => {
          const show = App.show(), outputs = structuredClone(show.outputs);
          for (const zone of outputs[0].zones) if (/^facade_/.test(zone.shader || '') && zone.points[2].join() === '1,1') zone.shader = name;
          return App.configure({...show, outputs});
        }""", name)
    s.say("Fire climbs out of them.")
    another("facade_fire")
    s.wait(3.5)
    s.quiet()
    s.say("Bricks push out in a wave. There are twelve of them, and they can follow the music.")
    another("facade_bricks")
    s.wait(3)
    another("facade_echo")
    s.wait(1.5)
    s.quiet()
    s.say("The same tracing works on a big screen: load a Reference photo in Zones, and press Find surfaces.")
    house.show(s, 0, 0, 0, on=False)
    s.wait(.3)
    s.over(page.get_by_role("button", name="Reference photo", exact=True))
    s.ring(page.get_by_role("button", name="Reference photo", exact=True), seconds=3)
    s.quiet()
