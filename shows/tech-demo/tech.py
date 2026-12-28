"""Builds the "Under the Hood" show: captions as pictures, scenes, the arrangement that runs them and the clock waves that move every effect."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = Path(__file__).parent; sys.path.insert(0, str(HERE.parent / "christmas-megademo"))
from kit import clip, layer, letters, model, scene, sprite, title
W = 800                 # one picture pixel per projector pixel: pictures on a zone are not touched by the render scale
TOP = {2, 6, 15, 16, 17, 18, 19, 21, 22}      # captions above the picture; a zone holds 48 at most, so the other 48 go below
def f(name, size, *axes):
    font = ImageFont.truetype("/usr/share/fonts/truetype/ubuntu/" + name, size); font.set_variation_by_axes(list(axes)); return font
TITLE, BODY, CODE, TAG = f("Ubuntu[wdth,wght].ttf", 30, 100, 700), f("Ubuntu[wdth,wght].ttf", 21, 95, 560), [f("UbuntuMono[wght].ttf", s, 650) for s in (19, 18, 17)], f("UbuntuMono[wght].ttf", 15, 700)
KEY = {"float", "vec2", "vec3", "vec4", "mat2", "for", "int", "if", "return", "void", "uniform", "in", "out", "sampler2D"}
FUN = {"sin", "cos", "mod", "fract", "floor", "length", "dot", "mix", "step", "smoothstep", "min", "max", "abs", "atan", "texture", "pow", "exp", "normalize", "clamp", "box", "map", "noise", "fbm", "hash", "fold", "luma", "bayer", "rotate", "src"}
def code_line(d, x, y, text, font):
    import re
    for part in re.findall(r"//.*|[A-Za-z_]\w*|\d[\d.]*|\s+|.", text):
        colour = (110, 135, 150) if part.startswith("//") else (255, 120, 190) if part in KEY else (110, 220, 255) if part in FUN else (255, 205, 100) if part[0].isdigit() else (205, 225, 215)
        d.text((x, y), part, colour, font=font); x += d.textlength(part, font=font)
    return x
def card(n, total, tag, name, body, code):
    """The words of a scene and nothing behind them but a soft shadow, so that the picture keeps the whole screen."""
    im = Image.new("RGBA", (W, 50 + 26 * len(body) + 23 * len(code) + 2 * (len(code) % 2)), (0, 0, 0, 0)); d = ImageDraw.Draw(im); w = d.textlength(tag, font=TAG)
    d.rectangle((18, 15, 30 + w, 36), (30, 200, 235, 255)); d.text((24, 18), tag, (4, 14, 30), font=TAG); d.text((42 + w, 6), name, "white", font=TITLE)
    assert 42 + w + d.textlength(name, font=TITLE) < 700, name
    d.text((782, 18), "%02d/%d" % (n, total), (190, 215, 235), font=TAG, anchor="ra")
    for i, line in enumerate(body): d.text((18, 41 + i * 26), line, (245, 250, 255), font=BODY); assert d.textlength(line, font=BODY) < 766, (name, line, d.textlength(line, font=BODY))
    font = next(c for c in CODE if all(d.textlength(line, font=c) < 764 for line in code))      # the largest size that fits
    for i, line in enumerate(code): code_line(d, 18, 43 + 26 * len(body) + i * 23, line, font)
    shadow = im.getchannel("A").filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3.5)).point(lambda v: min(225, int(v * 1.5)))
    back = Image.new("RGBA", im.size, (0, 0, 0, 0)); back.putalpha(shadow); back.alpha_composite(im); return back
S = []   # (seconds, tag, name, body, code, scene, effect or None)
def add(sec, tag, name, body, code, fx=None, **k): S.append((sec, tag, name, body, code, k, fx))
# ------------------------------------------------------------------ shaders that build themselves
add(9, "START", "UNDER THE HOOD", ["KuboShow Live on a Raspberry Pi 4. A fragment shader is a small program", "that returns one colour. The GPU runs it for every pixel, every frame."],
    ["#version 300 es", "void mainImage(out vec4 fragColor, in vec2 fragCoord)"], shader="pulsr_wormhole", layers=[letters("amiga", .4)])
add(10, "SHADER", "ONE PROGRAM, EVERY PIXEL", ["The program only knows where its pixel is, and the time. Red is x, green is y.", "The pixels start huge and shrink until the picture is whole."],
    ["vec2 uv = fragCoord / iResolution.xy;", "fragColor = vec4(uv, 0.5 + 0.5 * sin(iTime), 1.0);"], shader="user_tech_pixel")
add(11, "SHADER", "PLASMA", ["Four sine waves, added one by one, give each pixel a height.", "Three shifted cosines turn that height into red, green and blue."],
    ["v += sin(p.x + t) + sin(p.y * 1.3 - t * 0.8) + sin(length(p) * 1.8);", "color = 0.5 + 0.5 * cos(6.283 * (v + vec3(0.0, 0.33, 0.67)));"], shader="user_tech_plasma")
add(11, "SHADER", "SIGNED DISTANCE FIELDS", ["How far is the nearest shape? Rings join equal distances; inside is negative.", "A ray can safely jump that far: each green circle is one jump."],
    ["float d = min(length(p - a) - r, box(p - b, size));"], shader="user_tech_sdf")
add(12, "SHADER", "RAY MARCHING", ["The same trick in 3D, one ray per pixel. No triangles: only a formula.", "The step budget grows from 2 to 30. Blue tint = steps this pixel needed."],
    ["for (int i = 0; i < steps; i++) {", "  d = map(origin + ray * t);  t += d;  }"], shader="user_tech_march")
add(11, "SHADER", "FRACTAL NOISE", ["Smooth noise, plus itself at double detail and half strength, five times.", "Then the noise bends its own coordinates, and it starts to flow."],
    ["for (int i = 0; i < 5; i++) { n += a * noise(p); p *= 2.03; a *= 0.5; }", "n = fbm(p + 2.6 * fbm(p));"], shader="user_tech_fbm")
add(11, "SHADER", "JULIA SET", ["Every pixel is a complex number z. Square it, add c, repeat.", "Colour = rounds until it escapes. The limit climbs from 2 to 48 rounds."],
    ["z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + c;"], shader="user_tech_julia")
add(10, "SHADER", "THE 2D TUNNEL", ["A flat tile pattern, read through two other coordinates:", "the angle, and one divided by the distance to the centre. There is no 3D."],
    ["vec2 uv = vec2(atan(p.y, p.x) / 6.283, 0.28 / length(p) + time);"], shader="user_tech_tunnel")
add(8, "SHADER", "METABALLS", ["Each ball adds r2 / d2 to a field. The skin is where the sum", "reaches 1, so two balls melt together before they touch."],
    ["field += r * r / dot(d, d);", "inside = smoothstep(0.97, 1.03, field);"], shader="user_tech_metaballs")
add(8, "SHADER", "TESSERACT", ["A four-dimensional cube: 16 corners, 32 edges. It turns in the XW", "and YZ planes, and is divided by its distance along W."],
    ["float x2 = x * cos(a) - w * sin(a);", "float persp = 1.0 / (3.0 - w2);"], shader="user_tech_tesseract")
add(8, "SHADER", "GRID RAYCASTER", ["The 1992 way to do 3D: a ray crosses a 16 x 16 map from cell to cell.", "The wall it hits is drawn as tall as 1 / distance."],
    ["if (side.x < side.y) { side.x += delta.x; cell.x += step_x; }"], shader="raycaster_corridor")
add(8, "SHADER", "HYPERBOLIC TILING", ["An infinite plane inside a circle. Three mirrors fold every point,", "up to 20 rounds, until it lands in the one tile that is really drawn."],
    ["h = h - 2.0 * max(0.0, dot(mirror, h)) * mirror;   // three times a round"], shader="hyperbolic_poincare", fixed=dict(mando4=.5, mando2=.42))
add(8, "SHADER", "TRUCHET TILES", ["One tile with two arcs. A hash of its position decides whether to flip it.", "No tile knows its neighbours, yet every line meets the next one."],
    ["p.x *= hash(floor(p)) < 0.5 ? -1.0 : 1.0;"], shader="scrolling_truchet")
add(8, "SHADER", "LIGHT SHAFTS", ["From each pixel, 12 samples walk towards the lamp.", "Every open sample adds light, a little less each time."],
    ["for (int i = 0; i < 12; i++) {", "  sum += open(q) * decay;  decay *= 0.88;  q += stride;  }"], shader="user_tech_shafts")
# ------------------------------------------------------------------ the engine
add(9, "ENGINE", "SOUND", ["Eight band-pass filters split the input from 40 Hz to 10 kHz, one per octave.", "Their levels and their attacks are plain numbers for any shader."],
    ["uniform float iBand1;   // 40 to 80 Hz", "uniform float iOnset1;  // jumps when that band attacks"], shader="spectrum_bands")
add(9, "ENGINE", "LIVE VIDEO IN", ["An Amiga 4000, emulated on a second Raspberry Pi, comes in through", "HDMI capture. To a shader it is one more texture."],
    ["fragColor = texture(iChannel0, mix(top_left, bottom_right, uv));"], live=True)
add(8, "ENGINE", "68020 CODE", ["This effect is an Amiga program in C, compiled for the Motorola 68020.", "It ran on a simulated CPU; its 256-colour frames became this clip."],
    ["m68k-amigaos-gcc -m68020 -O2 cap.c fx.c gfx.c c2p.c near.s"], clip="nav_arbol")
add(9, "ENGINE", "MESHES AND MATERIALS", ["Real triangles too: 46 models, 16 materials. This chrome reflects a sky", "that is only a formula, and shines more at grazing angles (Fresnel)."],
    ["float fresnel = pow(1.0 - max(dot(N, V), 0.0), 4.0);"], shader="aurora_de_tinta", layers=[model("bull", "bull_head", "cromo", 0, 0, 1.25, 1.2)])
add(8, "ENGINE", "EXTRUDED TEXT", ["Font outlines, cut into triangles and given depth. Twelve typefaces.", "Type a new word on the desk and the mesh is rebuilt while it plays."],
    ["scale = min(1.0, 4.4 / mesh_width);   // long words still fit"], shader="pulsr_galaxy", layers=[title("word", "GLSL", 0, 0, .85, "orbitron", "cromo", rotY=-22.0, rotX=8.0, depth=.45)])
add(9, "ENGINE", "SIX LAYERS", ["Each layer has its own source, effects, blend mode, opacity and mask.", "Here: a shader, laser and crowd sprites, and letters from an atlas."],
    ["rgb = mix(under, blended, layer.a * opacity * mask);"], shader="starfield_warp", layers=[sprite("lasers", "laser_fan", 0, .2, 1.5, blend="add"), sprite("crowd", "crowd_hands", 0, -.25, 1.2), letters("party", .2)])
add(9, "ENGINE", "TWO DECKS, SEVEN BLENDS", ["Two pictures and one fader. Normal, add, screen, multiply, over,", "mask and luma mask. This one is screen, and the fader is moving."],
    ["screen = 1.0 - (1.0 - a) * (1.0 - b);", "out = mix(mix(a, b, fader), screen, 1.0 - abs(2.0 * fader - 1.0));"], fx=("mix", 1.0), shader="plasma_clasico", deckB="live", clip="", blend="screen")
add(9, "ENGINE", "EVERYTHING IS A KNOB", ["Clock, LFOs, sound, MIDI, OSC, gamepads and DMX can drive any number.", "Here the beat clock turns the shape and a slow wave paints it."],
    ["value = low + (high - low) * source;"], shader="aurora_de_tinta", layers=[layer("knot", "object", model="torus_knot_2_5", material="esmalte", spin=0.0, scale=1.15)], bind=[("lfo.1", "hue", 0, 1), ("clock.phase.4", "rotY", -180, 180), ("lfo.2", "rotX", -35, 35)])
# ------------------------------------------------------------------ all 33 effects, one by one
def fx(key, name, body, code, peak=1.0, sec=5.5, **k): add(sec, "EFFECT", name, body, code, fx=(key, peak), **{"shader": "plasma_clasico", **k})
GLOBE, SKY, BALL, FACE = dict(shader="neon_plasma_orb"), dict(shader="pulsr_retrosun"), dict(clip="amiga_boing"), dict(clip="nav_arbol")
fx("bloom", "GLOW", ["Four neighbours, only what is brighter than 0.62, added back."], ["rgb += 0.55 * max(texture(src, uv + offset).rgb - 0.62, 0.0);"], **GLOBE)
fx("aberration", "CHROMATIC ABERRATION", ["Red is read a little to the right, blue a little to the left."], ["r = src(uv + shift).r;   b = src(uv - shift).b;"], **BALL)
fx("vignette", "VIGNETTE", ["Darker with the distance to the centre, like an old lens."], ["rgb *= 1.0 - 0.78 * smoothstep(0.22, 0.70, length(uv - 0.5));"], **BALL)
fx("kaleidoscope", "KALEIDOSCOPE", ["The angle is folded into one 60 degree slice, six times around."], ["angle = abs(mod(angle + 0.52, 1.05) - 0.52);"], **FACE)
fx("mirror", "MIRROR", ["The right half reads the left half. One line of code."], ["uv.x = 0.5 - abs(uv.x - 0.5);"], clip="amiga_cubo")
fx("swirl", "SWIRL", ["Rotate every pixel, more the closer it is to the centre."], ["angle = 5.0 * pow(1.0 - length(p) / 0.75, 2.0);"], **BALL)
fx("ripple", "RIPPLE", ["Push every pixel along its radius with a travelling sine wave."], ["uv += p / r * sin(r * 46.0 - frame * 0.2) * 0.018;"], **BALL)
fx("fluted", "FLUTED GLASS", ["36 vertical ribs, each one bending the picture like a lens."], ["rib = fract(uv.x * 36.0) - 0.5;   uv.x += rib * abs(rib) * 0.22;"], **FACE)
fx("pixelate", "PIXELATE", ["Snap the coordinates to blocks of up to 64 pixels."], ["uv = (floor(uv * cells) + 0.5) / cells;"], .4, **FACE)
fx("feedback", "TRAIL", ["Keep 82 % of the previous frame and mix the new one in."], ["rgb = mix(rgb, texture(history, uv).rgb, 0.82);"], .95, clip="amiga_bolas")
fx("feedback_warp", "WARPED TRAIL", ["The previous frame comes back rotated, and again, and again."], ["rgb = mix(rgb, texture(history, rotate(uv, angle)).rgb, 0.55);"], .75, clip="amiga_bolas")
fx("slit_scan", "SLIT SCAN", ["A strip sweeps across. Inside it time stands still: it shows the last frame."], ["rgb = mix(rgb, texture(history, uv).rgb, inside_strip);"], clip="amiga_rotozoom")
fx("pixel_sort", "PIXEL SORT", ["A dim pixel copies a brighter one beside it, so highlights creep sideways."], ["if (luma(left) > luma(here)) here = left;"], **GLOBE)
fx("ink_edges", "INK EDGES", ["Brightness slope between neighbours. Steep means a line: ink it."], ["edge = length(vec2(right - left, top - bottom));"], **FACE)
fx("screen_print", "SCREEN PRINT", ["Five levels per colour, dithered with a 4 x 4 Bayer matrix."], ["rgb = floor(rgb * 4.0 + bayer(pixel)) / 4.0;"], **SKY)
fx("stipple", "STIPPLE", ["A 6 pixel grid of dots; the dot size follows the brightness."], ["radius = mix(0.12, 0.32, luma(rgb));"], clip="amiga_metabolas")
fx("crosshatch", "CROSSHATCH", ["One set of diagonals in the mid tones, a second one in the dark."], ["lines_a = fract((x + y) / 8.0);   lines_b = fract((x - y) / 8.0);"], **BALL)
fx("duotone", "DUOTONE", ["Shadows lean warm, highlights lean cold."], ["graded = mix(warm, cold, luma(rgb)) * luma(rgb);"], **SKY)
fx("thermal", "THERMAL", ["Brightness read as temperature, from violet to gold."], ["rgb = mix(violet, gold, smoothstep(0.1, 0.9, luma(rgb)));"], clip="nav_monte")
fx("posterize", "POSTERIZE", ["Round every channel to a few flat steps."], ["rgb = floor(rgb * steps + 0.5) / steps;"], .9)
fx("solarize", "SOLARIZE", ["Fold the curve: past the middle, brighter turns darker again."], ["rgb = 1.0 - abs(1.0 - 2.0 * rgb);"])
fx("one_bit", "ONE BIT", ["Black or white, nothing else. Noise decides the close calls."], ["ink = step(noise(pixel), luma(rgb));"], **FACE)
fx("neon_edges", "NEON EDGES", ["Only the colour differences survive, painted with a moving palette."], ["rgb = palette(uv) * smoothstep(0.05, 0.45, length(gx) + length(gy));"], **FACE)
fx("blueprint", "BLUEPRINT", ["Edges in white on blue paper, with a 32 pixel grid."], ["rgb = paper + grid + white * smoothstep(0.04, 0.22, edge);"], clip="amiga_cubo")
fx("night_vision", "NIGHT VISION", ["Lift the shadows, add sensor noise, look through a green tube."], ["rgb = green * (pow(luma(rgb), 0.65) + noise);"], clip="nav_monte")
fx("hologram", "HOLOGRAM", ["Scan lines, a sweeping beam and two colours of light."], ["lines = 0.72 + 0.28 * sin(uv.y * 420.0 - frame * 0.6);"], clip="nav_regalo")
fx("crt", "CRT SCREEN", ["A bright beam every 3 lines and red, green, blue columns."], ["mask = vec3(column == 0, column == 1, column == 2);"], **BALL)
fx("vhs", "VHS TAPE", ["Colour bleeds sideways, tracking wobbles, the tape drops out."], ["uv.x += 0.0025 * sin(uv.y * 31.0 + frame * 0.21);"], clip="amiga_scroller")
fx("led_wall", "LED WALL", ["One sample per 7 x 7 cell, drawn as a round lamp."], ["lamp = 1.0 - smoothstep(0.30, 0.46, length(fract(cell) - 0.5));"], **FACE)
fx("glitch", "GLITCH", ["18 bands. Dice decide which ones jump, in short bursts."], ["uv.x = fract(uv.x + hit * (dice - 0.5) * 0.35);"], **SKY)
fx("grain", "FILM GRAIN", ["A new random number for every pixel and every frame."], ["rgb += 0.18 * (hash(vec3(pixel, frame)) - 0.5);"], clip="nav_monte")
fx("strobe", "SAFE STROBE", ["Five frames on, five frames dimmed: 2.5 flashes a second at 25 fps."], ["rgb *= 1.0 - amount * step(5.0, mod(frame, 10.0));"], .3, **SKY)
fx("flash", "WHITE FLASH", ["The simplest effect of all. Made for the drop."], ["rgb = mix(rgb, vec3(1.0), amount);"], .35, **SKY)
# ------------------------------------------------------------------ out to the wall
add(10, "OUTPUT", "WALLS WITH WINDOWS", ["Every window is an outline. A distance field of them all goes to the shader,", "so rings, fire, rain or ivy start exactly at the real edges."],
    ["float d = contourDistance(uv);   // 0 at the nearest window"], shader="user_tech_windows")
add(12, "THE END", "ONE JSON FILE", ["This whole demo is a text file: scenes start on the beat, waves move effects.", "KuboShow Live: Python, GLSL and a Raspberry Pi 4. Thanks for watching!"],
    ["greetings to everyone who ever counted cycles"], shader="user_tech_tunnel", mando4=1.0, layers=[letters("amiga", .4, .5, 0)])
# ------------------------------------------------------------------ assembly
if __name__ == "__main__":
    total = len(S); ids = json.loads((HERE / "ids.json").read_text()) if (HERE / "ids.json").exists() else {}; (HERE / "cards").mkdir(exist_ok=True)
    effects = {fx[0] for *_, fx in S if fx}; styles = ["crossfade", "wipe-right", "iris", "dissolve", "wipe-up", "glitch"]; scenes, events, acts, t = [], [], {True: [], False: []}, 0.0
    for n, (sec, tag, name, body, code, k, effect) in enumerate(S, 1):
        words = card(n, total, tag, name, body, code); words.save(HERE / "cards" / ("tech_%02d.png" % n)); k = dict(k); label = "%02d %s" % (n, name)
        if k.get("deckB") == "live": k["clip"] = None; k.pop("clip"); extra = {"clip": "nav_copos.mp4"}
        else: extra = {}
        bind = list(k.pop("bind", ()))
        if effect: bind.append(("lfo.4" if tag == "EFFECT" else "lfo.3", effect[0], 0, effect[1]))      # in and out, so that the bare picture is seen too
        if str(k.get("shader", "")).startswith("user_tech_") and "layers" not in k: bind += [("lfo.3", "mando4", .06, 1)]      # builds itself, then takes itself apart
        s = scene(label, fade=.35 if tag == "EFFECT" else .7, transition=styles[n % 6], **{"mando4": 1.0, "bind": bind, **k}); s["base"].update(extra)
        for key in effects: s["base"].setdefault(key, 0)
        if effect: s["base"][effect[0]] = effect[1] if effect[0] != "mix" else .5
        scenes.append(s); events.append({"id": "s%02d" % n, "name": label, "beat": t * 2, "scene": label, "effects": {}})
        top = n in TOP; high = 180 if top else 420; y = ((6 if top else high - words.height - 6) + words.height / 2) / high; stay = min(sec - .7, 7.5)
        acts[top].append({"name": label, "start": round(t + .25, 3), "end": round(t + .25 + stay, 3), "content": "image", "media": ids.get("tech_%02d" % n, "circuitos"), "fadeIn": .35, "fadeOut": .45,
                          "motion": [{"t": 0, "x": .5, "y": y + (-.12 if top else .07), "curve": "ease"}, {"t": .45, "x": .5, "y": y}, {"t": round(stay, 3), "x": .5, "y": y}]})
        t += sec
    # two halves of one picture; each one lays its own captions over it
    zones = [{"name": n, "mode": "scene", "points": [[0, a], [1, a], [1, b], [0, b]], "source": {"x": 0, "y": a, "w": 1, "h": round(b - a, 3)}, "acts": acts[top]} for n, a, b, top in (("Upper part", 0, .3, True), ("Lower part", .3, 1, False))]
    show = {"name": "Under the Hood", "duration": round(t, 3), "loop": True, "scenes": scenes, "cues": [s["name"] for s in scenes], "zones": zones, "quality": {"mode": "manual", "scale": float(sys.argv[1]) if len(sys.argv) > 1 else .67},
            "tempo": {"enabled": True, "mode": "manual", "bpm": 120, "lfos": [{"id": 1, "wave": "sine", "beats": 16}, {"id": 2, "wave": "sine", "beats": 12}, {"id": 3, "wave": "triangle", "beats": 16}, {"id": 4, "wave": "sine", "beats": 8}]},
            "performance": {"meter": {"beats": 4, "unit": 4}, "events": events}}
    (HERE / "show.json").write_text(json.dumps(show, ensure_ascii=False, indent=1)); print(total, "scenes", round(t, 1), "s", sum(len(x.get("bindings", ())) for x in scenes), "bindings", len([1 for *_, e in S if e and e[0] != "mix"]), "effects")
