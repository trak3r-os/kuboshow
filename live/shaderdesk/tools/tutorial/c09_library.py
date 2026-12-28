"""Chapter 9: content, projects and recordings."""
import shows

TITLE = "The Library: your content"
LINES = ("Ready-made shows, clips and logos", "Five hundred shaders, and yours", "Projects, export and recording")
SHADER = """void mainImage(out vec4 color, in vec2 p) {
  vec2 uv = (p - .5 * iResolution.xy) / iResolution.y;
  float ring = sin(18. * length(uv) - 3. * iTime);
  float star = cos(6. * atan(uv.y, uv.x) + iTime);
  color = vec4(.5 + .5 * cos(ring + star + vec3(0, 2, 4)), 1);
}"""


def before(s):
    shows.gala(s)
    show = shows.get(s.url, "/api/state")["show"]
    show["tracks"], show["bindings"] = [], []
    shows.post(s.url, "/api/configure", show)
    shows.post(s.url, "/api/project", {"action": "save", "name": "Saturday gala"})
    s.clip = shows.clip("Ocean waves", "001a33", "0077b6", "48cae4", "03045e")
    s.open()
    s.page.evaluate("App.select('lib')")
    s.page.wait_for_timeout(2500)


def play(s):
    page = s.page
    button = lambda name, **kw: page.get_by_role("button", name=name, exact=True, **kw).filter(visible=True).first  # noqa: E731
    section = lambda name: page.locator(f"section[aria-label='{name}']").first  # noqa: E731
    s.say("The Library holds everything that can go into a show, and every show you have saved.")
    s.wait(2)
    s.uncard()
    s.wall()
    s.say("At the top are ready-made shows to build on. Loading one replaces the open show, so save yours first.")
    s.over(button("Load Song Visualizer"))
    s.wait(1.5)
    s.over(button("Load Event Rundown"))
    s.quiet()
    s.say("Your own videos come in here: an MP4 from this computer, or from a web address.")
    with page.expect_file_chooser() as chooser:
        s.click(page.locator("input[type=file][accept*=mp4]"), at=(.12, .5), after=.1)
    chooser.value.set_files(str(s.clip))
    s.wait(.6)
    s.click(button("Upload MP4"), after=1.5)
    s.quiet(1)
    s.say("Play clip puts it on the wall, and Trim chooses the part that repeats.")
    s.click(page.locator(".vg-card:visible, [class*=gal] button:visible").filter(has_text="cean").first, after=.8)
    s.click(button("Play clip"), after=2)
    s.quiet()
    s.panel("Library", after=1)
    s.say("Logos and fonts are for your own. A logo in SVG becomes a solid object, a mask, or a set of zones.")
    s.show(page.locator("section[aria-label='Logos and fonts']"))
    s.ring(page.locator("section[aria-label='Logos and fonts']"), seconds=3.5)
    s.quiet()
    s.say("Projects are your shows. Save this one under a name, or load another.")
    s.show(section("Projects"))
    s.ring(section("Projects"), seconds=3.5)
    s.wait(1.4)
    s.click(button("Load project Saturday gala"), after=.5)
    s.click(page.locator("dialog[open]").get_by_role("button", name="Load", exact=True), after=1)
    s.quiet()

    s.say("Then the shaders, more than five hundred. Their cost was measured on a Pi: Low always runs smoothly.")
    s.show(button("Low cost"), "start")
    s.click(button("Low cost"), after=1.2)
    s.quiet()
    s.say("Search, keep only your favourites, the ones with named controls, or the ones cleared for commercial use.")
    s.click(button("Favorites only"), after=.6)
    s.click(button("Favorites only"), after=.4)
    s.over(button("Commercial use only"))
    s.quiet()
    s.say("Have you found one elsewhere, or written it? Import shader takes the code from Shadertoy, plain GLSL or ISF.")
    s.click(button("Import shader"), after=.8)
    s.click(page.get_by_label("Shader code"), after=.1)
    page.keyboard.insert_text(SHADER)
    s.wait(.6)
    s.click(page.get_by_label("Title", exact=True).filter(visible=True), after=.1)
    s.type("My first shader", each=.07)
    s.quiet()
    s.say("It is checked, and it joins the list like any other.")
    s.click(page.locator("dialog[open]").get_by_role("button", name="Import", exact=True), after=2.5)
    if page.locator("dialog[open]").count():
        page.keyboard.press("Escape")
    s.click(page.get_by_label("Search shaders").filter(visible=True), after=.1)
    s.type("my first", each=.08)
    s.wait(.8)
    s.click(button("My first shader"), after=2)
    s.quiet()

    s.say("At the end, Export downloads the whole show as one file, and Import brings it back, here or on another desk.")
    s.show(section("Export and import"))
    s.ring(section("Export and import"), seconds=4)
    s.quiet()
    s.say("And to keep the picture itself: in the advanced view, at the bottom of the Desk, are the Output tools.")
    s.click("#rail .rail-more", after=.4)
    s.panel("Desk", after=.8)
    tools = page.locator("summary:visible, button:visible, h2:visible").filter(has_text="Output tools").first
    s.show(tools)
    s.over(tools)
    s.quiet()
    s.say("Record the projection to a file, stream it to another computer, or render the show to a video, for a client or the web.")
    s.quiet()
