import copy, json
from pathlib import Path
from kit import *
FAST = {"mode": "manual", "scale": .67}
# ---- DJ set: everything breathes with the sound input
PULSE = [("audio.bass", "bloom", .1, .55), ("audio.beat", "flash", 0, .1)]
HUE = [("lfo.1", "hue", 0, 1)]
show("Event DJ Set", [
    scene("Warm Up", "pulsr_galaxy", layers=[title("name", "DJ SET", 0, 0, 1.2, "audio", "cromo")], bind=PULSE + HUE),
    scene("Decks", "pulsr_skyline", layers=[sprite("decks", "dj_decks", 0, -.45, 1.0)], bind=PULSE + HUE, transition="crossfade"),
    scene("Spectrum", "spectrum_bands", mirror=1, bind=[("audio.beat", "flash", 0, .12)] + HUE, bloom=.35, transition="wipe-up"),
    scene("Disco Ball", "disco_lights_tunnel", layers=[sprite("ball", "disco_ball", 0, .1, .9)], bind=PULSE + HUE, transition="iris"),
    scene("Retro Sun", "pulsr_retrosun", bind=PULSE, transition="wipe-right"),
    scene("Dancer", "kaleidoscope_rotate_warp", layers=[sprite("dancer", "dancer_disco", 0, 0, 1.3)], bind=PULSE + HUE, transition="glitch"),
    scene("Wormhole", "pulsr_wormhole", bind=PULSE + HUE, transition="iris"),
    scene("Amiga Plasma", live=True, layers=[sprite("vinyl", "vinyl_record", 0, 0, 1.1)], kaleidoscope=.6, bind=PULSE, transition="crossfade"),
    scene("Lasers", "starfield_warp", layers=[sprite("lasers", "laser_fan", 0, .3, 1.7, blend="add"), sprite("hands", "crowd_hands", 0, -.55, 1.5)], bind=PULSE + HUE, transition="flash"),
    scene("Shade Bobs", clip="amiga_shadebobs", layers=[clip("bars", "amiga_kefrens", .8)], mirror=1, bind=PULSE, transition="crossfade"),
    scene("Hands Up", "pulsr_planet", layers=[sprite("dj", "dj_hands_up", 0, -.1, 1.3)], bind=PULSE + HUE, transition="wipe-up"),
], 124, quality=FAST)
# ---- Super DJ set: letters, bigger hits, faster changes
HIT = [("audio.bass", "bloom", .15, .8), ("audio.beat", "flash", 0, .22), ("audio.high", "aberration", 0, .5)]
show("Event Super DJ Set", [
    scene("Super DJ Set", "pulsr_wormhole", layers=[letters("party", .8, .5)], bind=HIT, transition="flash"),
    scene("Laser Storm", "starfield_warp", layers=[sprite("lasers", "laser_fan", 0, .3, 1.8, blend="add"), sprite("crowd", "crowd_hands", 0, -.5, 1.6), letters("party", .6, 0)], bind=HIT + HUE, transition="flash"),
    scene("Plasma Skull", live=True, layers=[model("bull", "bull_head", "cromo", 0, 0, 1.3, .9)], kaleidoscope=.7, bind=HIT, transition="glitch"),
    scene("Bass Skyline", "pulsr_skyline", layers=[sprite("dj", "dj_hands_up", 0, .1, 1.2), letters("party", 0, .7, 1)], bind=HIT + HUE, transition="wipe-up"),
    scene("Tunnel Rush", clip="amiga_tunel", layers=[clip("stars", "amiga_estrellas"), letters("party", .4, 0)], kaleidoscope=.6, bind=HIT, transition="iris"),
    scene("Robots", "hexagonal_world_fractal", layers=[sprite("left", "robot_dance", -.5, -.1, 1.0), sprite("right", "robot_dance", .5, -.1, 1.0, sprite_flip=True)], bind=HIT + HUE, transition="glitch"),
    scene("The Drop", "disco_lights_tunnel", layers=[letters("party", .6, .8, 1)], strobe=.35, bind=HIT + HUE, transition="flash"),
    scene("Boombox", "spectrum_bands", layers=[model("boombox", "boombox", "metal_azul", 0, .1, 1.5, .8)], bind=HIT + HUE, transition="wipe-right"),
    scene("Glenz", "kaleidoscope_rotate_warp", layers=[clip("cube", "amiga_cubo", .9), letters("party", .2, 0)], bind=HIT + HUE, transition="glitch"),
    scene("Fire", clip="amiga_fuego", layers=[sprite("bolts", "lightning_bolt", 0, .2, 1.5, blend="add"), letters("party", .4, .5)], bind=HIT, transition="dip"),
    scene("Encore", "pulsr_retrosun", layers=[sprite("confetti", "confetti_burst", 0, 0, 1.7), letters("party", .6, .5, 1)], bind=HIT, transition="flash"),
], 132, quality=FAST)
# ---- Speaker: quiet pictures, the big line is the scene text (so "Send lower third" changes it)
def talk(name, text, shader, small=None, x=0, y=.12, size=.8, sy=-.2, extra=(), **k):
    k = {"level": .55, "speed": .25, "vignette": .35, **k}
    lines = [title("headline", None, x, y, size, "michroma", speed=1.0)]
    if small: lines.append(title("small_line", small, x, sy, .6, "sans"))
    return scene(name, shader, layers=[*extra, *lines], text=text, fade=1.2, **k)
show("Event Speaker", [
    talk("Welcome", "Bienvenidos", "aurora_de_tinta", "Empezamos enseguida"),
    talk("Speaker Intro", "Nombre del ponente", "cintas_de_luz", "Título de la charla"),
    talk("Talk", "Nombre del ponente", "aurora_de_tinta", None, y=-.8, size=.5, x=-.4, level=.35, speed=.15),
    talk("Key Idea", "Una idea clave", "aurora_de_tinta", "Escribe aquí la frase", hue=.72, speed=.15),
    scene("Laptop", "user_capture_full", ch0="video:captura0", fade=.6),
    talk("Questions", "¿Preguntas?", "aurora_de_tinta", "Levanta la mano", extra=[sprite("bubbles", "speech_bubbles", .55, .6, .5, .9)], hue=.6),
    talk("Coffee Break", "Pausa café", "cintas_de_luz", "Volvemos en 15 minutos", hue=.08),
    talk("Thanks", "¡Gracias!", "aurora_de_tinta", "Hasta la próxima", hue=.85),
], 90, quality=FAST, event={
    "notes": {"Welcome": "Doors open. Low music, house lights half up.", "Speaker Intro": "Write the speaker's name and press Send lower third before launching.", "Talk": "Calm background with the name small at the bottom. Leave it on during the talk.",
              "Key Idea": "One sentence on screen. Change it from the Event panel.", "Laptop": "Shows the HDMI capture input: plug the speaker's laptop in place of the Amiga.", "Questions": "House lights up, hand microphone ready.", "Coffee Break": "15 minutes. Music on.", "Thanks": "Close and thank the sponsors."},
    "timers": {"Welcome": 600, "Speaker Intro": 30, "Talk": 1800, "Questions": 600, "Coffee Break": 900}, "fallback": None})
# ---- Kids: friendly, bright, no flashes and no strobe
def hi(text, y=.72, size=.8, hue=.12): return title("words", text, 0, y, size, "bungee", hue=hue)
show("Event Kids Show", [
    scene("Hello", "rainbow_rings_saturation", layers=[sprite("smile", "smile_face", 0, -.15, 1.1), hi("¡HOLA!")], speed=.6),
    scene("Astronaut", "starfield_warp", layers=[sprite("astronaut", "astronaut_float", 0, -.3, 1.1), hi("¡AL ESPACIO!")], speed=.5, transition="iris"),
    scene("Duck Pond", "moonlit_water", layers=[model("duck", "rubber_duck_toy", "esmalte", 0, -.15, 1.2, .5, hue=.14), hi("¡CUAC!")], hue=.55, speed=.6, transition="wipe-right"),
    scene("Butterflies", "aurora_de_tinta", layers=[sprite("one", "butterflies", -.3, .1, 1.1), sprite("two", "butterflies", .4, -.3, .8, sprite_flip=True)], hue=.3, transition="dissolve"),
    scene("Night Cat", clip="nav_monte", layers=[sprite("cat", "cat_walk", 0, -.45, 1.0), hi("¡MIAU!")], transition="crossfade"),
    scene("Bouncing Ball", clip="amiga_boing", layers=[hi("¡BOING!")], transition="iris"),
    scene("Happy Fish", "aurora_de_tinta", layers=[model("fish", "blub", "esmalte", 0, -.1, 1.3, .5, hue=.04), hi("¡GLU GLU!")], speed=.7, transition="wipe-up"),
    scene("Robot Dance", "disco_lights_tunnel", layers=[sprite("robot", "robot_dance", 0, -.1, 1.3), hi("¡A BAILAR!")], speed=.5, transition="wipe-right"),
    scene("Cow", "plasma_clasico", layers=[model("cow", "spot", "cuadros", 0, 0, 1.3, .6), hi("¡MUUU!")], hue=.35, speed=.5, transition="iris"),
    scene("Christmas Tree", clip="nav_arbol", layers=[letters("xmas", 0, 0, 0, .4), hi("¡FELIZ NAVIDAD!")], transition="dissolve"),
    scene("Big Present", clip="nav_regalo", layers=[letters("xmas", 0, 0, 0, .3), hi("¿QUÉ HABRÁ?")], transition="iris"),
    scene("Bye Bye", "rainbow_rings_saturation", layers=[sprite("confetti", "confetti_burst", 0, 0, 1.6), hi("¡ADIÓS!", 0, .8)], speed=.6, transition="dissolve"),
], 110, quality=FAST)
# ---- Facade: the walls of the "Living Facade" template, slow, with a winter part
demo = json.loads((Path(__file__).resolve().parents[2] / "live/shaderdesk/demos/living_facade.json").read_text())
def wall(name, shader, layers=(), **k): return scene(name, "facade_" + shader, layers=layers, fade=2.0, transition=k.pop("transition", "dissolve"), **{"level": .85, "mando1": .5, "mando2": .5, "mando3": .5, "mando4": .5, **k})
show("Event Facade", [
    wall("Stone Relief", "relief"), wall("Ivy", "growth", mando1=.8, mando4=.8), wall("Wind", "swarm", hue=.6),
    wall("Snowfall", "relief", [letters("xmas", 0, 0, 0, .8)], hue=.6),
    wall("Merry Christmas", "bricks", [letters("xmas", .048, .25, 0, .5)]),
    wall("Fire", "fire", mando1=.65), wall("Circuit", "circuit"), wall("Neon Echo", "echo", bloom=.3), wall("Gold Ripples", "ripples", mando4=.9),
    scene("Copper Wall", clip="nav_copper", layers=[letters("xmas", 0, 0, 0, .4)], fade=2.0, transition="wipe-up"),
    wall("Rain", "rain"), wall("Blueprint", "blueprint"),
], 90, quality={"mode": "manual", "scale": .67}, outputs=copy.deepcopy(demo["outputs"]))
