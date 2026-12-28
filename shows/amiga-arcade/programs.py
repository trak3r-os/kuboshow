"""The list the Amiga works through: what each scene is called (exactly as the Amiga asks for it), what its title
card says and which frame it gets. pictures.py and build.py both read it.

frame: cabinet, crt, cinema, horizon, monitor (aa_screen.glsl); cube, corridor (aa_stage.glsl): each is a shader aa_<frame>.
clip: the loop that stands in for the live picture in the recorded version (clips/aa_<clip>.mp4).
"""

# key, scene name, frame, hue, style, top line, big lines, info line, sign, opening, top band, bottom band
# opening = seconds the title stays before the picture is shown: what the Amiga needs before there is something to
# see (measured on the real machine). top/bottom band = the part of the picture the program leaves black, hidden by
# the frame (the screen gets wider and the picture bigger). The recorded clip of a program is clips/aa_<key>.mp4.
PROGRAMS = [
    ("talk", "Amiga Talks", "monitor", .55, "ice", "THE MACHINE HAS SOMETHING TO SAY", ["AMIGA", "TALKS"],
     "TYPED BY NOBODY  +  A REAL AMIGA 4000", "AMIGA TALKS", 2.2, 0.0, 0.0),
    ("mi1", "Monkey Island", "cabinet", .78, "neon", "THE SECRET OF", ["MONKEY", "ISLAND"],
     "1990  +  LUCASFILM GAMES", "MONKEY ISLAND", 8.5, 0.0, 0.20),
    ("requiem", "Requiem", "cube", .08, "gold", "A DEMO", ["REQUIEM"],
     "2006  +  THE BLACK LOTUS", "REQUIEM", 6.5, 0.105, 0.125),
    ("bass", "Beneath a Steel Sky", "cinema", .05, "copper", "BENEATH A", ["STEEL", "SKY"],
     "1994  +  REVOLUTION SOFTWARE", "BENEATH A STEEL SKY", 13.0, 0.10, 0.135),
    ("settlers", "The Settlers", "crt", .30, "gold", "THE", ["SETTLERS"],
     "1993  +  BLUE BYTE", "THE SETTLERS", 4.8, 0.0, 0.0),
    ("circle", "Perfect Circle", "corridor", .52, "ice", "A DEMO", ["PERFECT", "CIRCLE"],
     "2001  +  THE BLACK LOTUS", "PERFECT CIRCLE", 5.0, 0.10, 0.11),
    ("worms", "Worms", "horizon", .98, "copper", "THE DIRECTOR'S CUT", ["WORMS"],
     "1997  +  TEAM17 / OCEAN", "WORMS", 6.0, 0.0, 0.0),
    ("arla", "Arla", "cube", .62, "neon", "A DEMO", ["ARLA"],
     "AMIGA AGA DEMO", "ARLA", 7.5, 0.10, 0.105),
    ("cyber", "CyberCinematastic", "cinema", .60, "ice", "A DEMO", ["CYBER", "CINEMATASTIC"],
     "2000  +  LOONIES", "CYBERCINEMATASTIC", 2.2, 0.10, 0.105),
    ("concrete", "Concrete", "corridor", .10, "copper", "A DEMO", ["CONCRETE"],
     "1999  +  EPHIDRENA", "CONCRETE", 36.0, 0.105, 0.125),
]
FIELDS = ("key", "name", "frame", "hue", "style", "top", "lines", "info", "sign", "opening", "band_top", "band_bottom")
PROGRAMS = [dict(zip(FIELDS, p)) for p in PROGRAMS]

# the order of the list; "@..." are the scenes that are not programs
ORDER = ["@coin", "talk", "mi1", "requiem", "bass", "@wall", "settlers", "circle", "worms", "arla", "cyber",
         "concrete", "@over"]
# seconds the Amiga stays in each (loading included)
SECONDS = {"@coin": 12, "talk": 36, "mi1": 75, "requiem": 80, "bass": 75, "@wall": 24, "settlers": 75, "circle": 110,
           "worms": 60, "arla": 60, "cyber": 60, "concrete": 100, "@over": 24}
