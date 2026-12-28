"""Chapter 6: the projector and its zones."""
import re

import shows

TITLE = "Projection: fitting the wall"
LINES = ("Corners, keystone and the test pattern", "Zones: one outline for each surface", "Frames, shapes that change, and acts in time")


def before(s):
    shows.gala(s)
    show = shows.get(s.url, "/api/state")["show"]
    show["tracks"], show["bindings"], show["duration"], show["loop"] = [], [], 24, True
    shows.post(s.url, "/api/configure", show)
    s.open()
    s.page.evaluate("App.select('proj')")


def play(s):
    page = s.page
    button = lambda name: page.get_by_role("button", name=name, exact=True).filter(visible=True).first  # noqa: E731

    def corner(x, y):
        """A corner of the output on the layout canvas, which has a margin of 22 pixels."""
        box = page.locator("canvas:visible").first.bounding_box()
        return box["x"] + 22 + x * (box["width"] - 44), box["y"] + 22 + y * (box["height"] - 44)

    def spot(x, y):
        """A point of the projector's picture on the zone canvas."""
        box = page.locator(".pz-canvas").bounding_box()
        return box["x"] + x * box["width"], box["y"] + y * box["height"]

    def card(name):
        return page.locator(".pz-card:visible", has_text=name).first

    s.say("Projection is where the picture meets the wall: first the projector as a whole, then each surface on its own.")
    s.wait(2.2)
    s.uncard()
    s.wall()
    s.say("Each output is one projector. With two, the desk can set them side by side and blend the overlap.")
    s.ring(page.locator(".pj-chip"), button("＋ Output"), button("◐ Auto-overlap"), seconds=4)
    s.quiet()
    s.say("Start with Test. It puts a grid on the wall, so that you can see what you are doing.")
    s.wait(1)
    s.click(button("Test pattern"), after=1.5)
    s.quiet()
    s.say("Then drag the corners until the grid sits straight on the wall. This works from any angle.")
    s.drag(corner(0, 0), corner(.09, .12), 1.6)
    s.wait(.3)
    s.drag(corner(1, 0), corner(.93, .05), 1.3)
    s.quiet()
    s.say("Keystone does the same with a single slider, for when only the top or the bottom is too wide.")
    s.slide(page.get_by_role("slider", name="Keystone"), to=.64, seconds=1.3)
    s.quiet()
    s.say("Below are the part of the picture this projector takes, the black margins, the blend and the colour.")
    for name in ("Region on canvas", "Crop (black)", "Edge-blend", "Color"):
        s.over(button(name))
        s.wait(.55)
    s.quiet()
    s.say("The advanced view adds a mesh for curved walls, colour calibration, and a profile for each venue.")
    s.ring("#rail .rail-more", seconds=3)
    s.quiet()
    s.click(button("Reset corners and keystone"), after=.4)
    s.click(button("Test pattern"), after=.3)

    s.say("Now, zones. A zone is an outline over something real, a window or a door, with its own content.")
    s.wait(.6)
    s.click(button("Zones"), after=1)
    s.quiet()
    s.say("Pick a shape, and drag its white dots onto the corners of the real surface. The light on the wall follows.")
    s.click(button("Rectangle"), after=.8)
    s.show(page.locator(".pz-canvas"), "start")
    s.drag(spot(.2, .25), spot(.07, .30), 1.0)
    s.drag(spot(.8, .25), spot(.42, .22), 1.0)
    s.drag(spot(.8, .75), spot(.42, .74), .9)
    s.drag(spot(.2, .75), spot(.07, .68), .9)
    s.quiet()
    s.say("What it shows is up to you: a colour, a pulse, a shader, a video, an image, or a piece of the main picture.")
    s.wait(1)
    s.click(card("Shader"), after=.6)
    s.click(button("Choose shader"), after=1)
    s.click(page.get_by_label("Find a shader"), after=.1)
    s.type("lens", each=.07)
    s.wait(.5)
    s.click(page.locator("dialog.desk-pick .desk-pick-card", has_text="Lens Blob"), after=1.2)
    s.quiet()
    s.click(page.locator("dialog.desk-pick").get_by_role("button", name="Keep"), after=.6)
    s.say("A second one, an arch. Drag it from the middle to move it, and by the round handle to change its size.")
    s.click(button("Arch"), after=.8)
    s.show(page.locator(".pz-canvas"), "start")
    s.drag(spot(.5, .55), spot(.60, .55), 1.1)
    s.quiet()
    s.say("Outline lights only its edge, and there is a gallery of looks for the line.")
    s.click(card("Outline"), after=1.4)
    s.click(page.get_by_role("button", name="Neon chase").or_(page.locator("button:visible", has_text="Neon chase")).first, after=1.5)
    s.quiet()
    s.say("For anything else, Draw zone. Tap around the surface, and tap the first point again to close it.")
    s.click(button("Draw zone"), after=.6)
    s.show(page.locator(".pz-canvas"), "start")
    for x, y in ((.78, .55), (.96, .78), (.90, .92), (.72, .80), (.78, .55)):
        s.glide(*spot(x, y))
        page.evaluate("Tut.tap()")
        page.mouse.click(*spot(x, y))
        s.wait(.35)
    s.quiet()
    s.say("Any zone can have a frame, an animated line around whatever it shows.")
    s.glide(*spot(.24, .5))
    page.evaluate("Tut.tap()")
    page.mouse.click(*spot(.24, .5))
    s.wait(.4)
    s.click(button("＋ Add frame"), after=2)
    s.quiet()
    s.say("And its outline can change shape: a circle, a star, a heart, and back again.")
    s.glide(*spot(.84, .76)) if page.locator(".pz-canvas").bounding_box()["y"] > 60 else s.show(page.locator(".pz-canvas"), "start")
    s.glide(*spot(.84, .76))
    page.evaluate("Tut.tap()")
    page.mouse.click(*spot(.84, .76))
    s.wait(.4)
    s.click(button("＋ Morph the outline"), after=.5)
    page.evaluate("App.transport('play')")
    s.wait(2)
    s.quiet()
    s.say("Zones can also be split into a grid, copied to all the others, or kept dark, with a mask.")
    s.show(page.locator("summary:visible", has_text="Split into grid"))
    s.over(page.locator("summary:visible", has_text="Split into grid"))
    s.wait(1)
    s.over(card("Mask"))
    s.quiet()

    s.say("Animate gives every zone its own lane in time. The buttons at the top add ready-made movements.")
    page.evaluate("App.transport('stop')")
    s.click(button("Animate"), after=1.2)
    s.quiet()
    s.say("This one is a whole reveal: the frame draws itself, then the content comes in. Tick the box, and the zones take turns.")
    s.click(page.get_by_label("Every zone, one after another"), after=.6)
    s.click(button("Frame, then content"), after=.6)
    page.evaluate("App.transport('play')")
    s.show(page.locator(".za-lane:visible").last)
    s.quiet()
    s.wait(3)
    s.say("Drag a bar to move it in time, and its ends to make it longer. All of it follows the clock of the show.")
    bar = page.locator(".za-clip:visible").last
    s.click(bar, after=.5)
    box = page.locator(".za-clip[aria-pressed=true]:visible").first.bounding_box()
    middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    s.drag(middle, (middle[0] - 45, middle[1]), 1.2)
    s.quiet()
    s.say("One last button: if somebody bumps the projector, Move all shifts every zone together, back into place.")
    page.evaluate("App.transport('pause').then(() => App.transport('seek', { position: 6 }))")
    s.click(button("Shape & content"), after=.6)
    s.click(button("Move all"), after=.8)
    left = page.locator("button:visible", has_text=re.compile("Left$")).first
    for _ in range(4):
        s.click(left, after=.25)
    s.quiet()
