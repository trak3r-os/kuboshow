"""Chapter 11: the audience takes part."""
import house
import shows

TITLE = "The audience takes part"
LINES = ("Painting on the wall", "Games on the building", "Drawings that come alive")

# Two more guests: strokes of their own colours, sent as their phones would.
GUESTS = """(() => { let t = 0; window.guests = setInterval(() => { t += .05;
  [['aa11', .55, .28, 1.1], ['bb22', .12, .74, .8]].forEach(([who, hue, x, k]) => fetch('/api/touch', { method: 'POST',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ who, hue, points: [
      { id: 0, x: x + .16 * Math.cos(t * 2.1 * k), y: .5 + .3 * Math.sin(t * 3.1 * k), down: true }] }) }));
}, 50); })()"""


def before(s):
    shows.post(s.url, "/api/preview", {"enabled": True})
    shows.post(s.url, "/api/play", {"action": "look", "id": "touch_1"})
    s.open()
    s.page.evaluate("App.select('play')")
    s.block = "nearest"


def play(s):
    page = s.page
    button = lambda name: page.get_by_role("button", name=name, exact=True).filter(visible=True).first  # noqa: E731
    s.say("The last chapter is for your guests. From a phone on the same network they can paint, play and draw on the wall.")
    s.wait(2.4)
    s.uncard()
    s.say("Everything starts from Play. Touch the wall, up here, is the pad for painting with light.")
    s.over(page.locator("#p-play .pl-touch"))
    s.ring(page.locator("#p-play .pl-touch"), seconds=2.6)
    s.quiet()
    s.wall(at=(60, 116, 750))
    page.evaluate("Tut.phone('/touch', 890)")
    s.say("On the phone, the dark pad is the wall. Wherever a finger goes, light follows.")
    s.wait(1.8)
    phone = page.frame(name="phone")
    pad = phone.locator("#pad")
    pad.wait_for(state="visible")

    def at(x, y):
        box = pad.bounding_box()
        return box["x"] + x * box["width"], box["y"] + y * box["height"]
    s.drag(at(.2, .7), at(.75, .25), 1.2)
    s.drag(at(.8, .7), at(.25, .35), 1.2)
    s.quiet()
    s.say("Every phone has its own colour, and up to eight fingers paint at once. Here come two more guests.")
    page.evaluate(GUESTS)
    s.drag(at(.5, .2), at(.5, .8), 1.4)
    s.drag(at(.35, .75), at(.65, .7), 1.4)
    s.quiet()
    s.say("The looks under the pad all answer to touch: paint, a pool of water, sparks, whirls.")
    s.click(phone.locator("#looks button", has_text="Splash"), after=.8)
    s.drag(at(.2, .5), at(.8, .5), 1.6)
    s.click(phone.locator("#looks button", has_text="Sparkler"), after=.8)
    s.drag(at(.8, .3), at(.3, .7), 1.6)
    s.quiet()
    page.evaluate("clearInterval(window.guests)")
    s.wall(False)
    page.evaluate("Tut.phone('')")

    s.say("Next, the games. If your show has zones, they become the board: here, the seven windows of our drawn building.")
    show = shows.get(s.url, "/api/state")["show"]
    show["outputs"][0]["zones"] = house.zones()
    shows.post(s.url, "/api/configure", show)
    s.show(button("Start game"), "center")
    s.ring(page.get_by_text("Games on the wall", exact=True).locator("xpath=ancestor::*[self::section or contains(@class, 'card')][1]"), seconds=3)
    s.quiet()
    s.say("Choose one, and press Start game. The phones join with the code on the wall, and each one gets a colour.")
    s.click(button("Window Breaker"), after=.5)
    s.click(button("Start game"), after=.8)
    house.show(s, 40, 24, 800)
    page.evaluate("Tut.phone('/game', 890)")
    s.wait(1.8)
    phone = page.frame(name="phone")
    s.click(phone.locator("#go"), after=1)
    s.quiet()
    s.say("This is Window Breaker. The finger moves the paddle, and the ball puts the windows out, one by one.")
    track = phone.locator("#track").bounding_box()
    middle = track["y"] + track["height"] / 2
    for part in (.8, .3, .65, .2, .75, .45):
        s.drag((s.pos if part != .8 else (track["x"] + track["width"] * .5, middle)), (track["x"] + track["width"] * part, middle), .8)
    s.quiet()
    s.say("There is also Building Pong, left against right, and Whack the Window, a race to tap the one that lights up.")
    for part in (.3, .7, .5):
        s.drag(s.pos, (track["x"] + track["width"] * part, middle), .9)
    s.quiet()
    house.show(s, 0, 0, 0, on=False)
    page.evaluate("Tut.phone('')")
    s.say("Stop game gives the wall back exactly as it was.")
    s.click(button("Stop game"), after=1)
    s.quiet()

    show["outputs"][0]["zones"] = []
    shows.post(s.url, "/api/configure", show)
    s.say("And the drawings. Start with an aquarium, a night sky or a jungle, or let the creatures walk over your own show.")
    s.show(button("Over the wall"), "center")
    s.wait(1)
    s.click(button("Aquarium"), after=1.5)
    s.quiet()
    s.wall(at=(60, 116, 750))
    page.evaluate("Tut.phone('/draw', 890)")
    s.say("On the phone, a guest picks a creature and paints it.")
    s.wait(1.6)
    phone = page.frame(name="phone")
    s.click(phone.locator("#bodies [data-kind=fish]"), after=.7)
    s.click(phone.locator('#colours [data-colour="#ff4757"]'), after=.2)
    s.click(phone.locator("#tools [data-tool=fill]"), after=.2)
    board = phone.locator("#board").bounding_box()
    on = lambda x, y: (board["x"] + board["width"] * x / 512, board["y"] + board["height"] * y / 512)  # noqa: E731
    s.glide(*on(240, 190))
    page.evaluate("Tut.tap()")
    page.mouse.click(*on(240, 190))
    s.wait(.4)
    s.click(phone.locator("#colours button").nth(3), after=.2)
    brush = phone.locator("#tools [data-tool]").first
    s.click(brush, after=.2)
    s.drag(on(170, 200), on(330, 210), .7)
    s.drag(on(180, 250), on(320, 255), .7)
    s.quiet()
    s.say("Then, Send it to the wall.")
    s.click(phone.locator("#send"), after=1)
    s.quiet()
    s.say("It waits for your yes on the desk, unless you tell it to show drawings at once.")
    s.wall(False)
    page.evaluate("Tut.phone('')")
    s.wait(.7)
    s.over(page.locator(".pl-draw .cr-wait"))
    s.wait(.8)
    s.click(page.locator(".pl-draw .cr-yes"), after=.8)
    s.quiet()
    s.wall(at=(140, 60, 1000))
    s.say("And there it goes, swimming with the rest. The phone can make it jump.")
    s.wait(3)
    s.quiet(1)
    s.say("That is the whole desk. The manual in the repository has every detail, and the question mark has the short version.")
    s.quiet()
    s.say("Now switch on a projector, and have a good show.")
    s.quiet(1.5)
