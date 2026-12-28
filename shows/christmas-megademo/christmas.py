from kit import *
show("Christmas Megademo", [
    scene("Amiga Presents", live=True, layers=[letters("amiga", .8, .5)], vignette=.3, bloom=.2),
    scene("Merry Christmas", clip="nav_copos", layers=[letters("xmas", .8, 0, 0, .35)], bloom=.3, transition="iris"),
    scene("Vector Tree", clip="nav_arbol", layers=[letters("xmas", 0, .45, 0, .3)], bloom=.35, transition="dissolve"),
    scene("Boing in the Snow", clip="amiga_boing", layers=[clip("night", "nav_copos", .4, "multiply"), letters("xmas", 0, .5, 0, .75, .95)], crt=.35, transition="wipe-right"),
    scene("Spinning Gift", clip="nav_regalo", layers=[letters("xmas", 0, .6, 1, .3)], bloom=.3, transition="iris"),
    scene("Candy Cane", clip="nav_caramelo", layers=[letters("xmas", 0, .4, 1, .25)], bloom=.2, transition="wipe-up"),
    scene("Plasma on Ice", live=True, layers=[clip("flakes", "nav_copos", .75), letters("amiga", .4, .4, 0, .3)], bloom=.25, transition="crossfade"),
    scene("Snowy Mountains", clip="nav_monte", layers=[letters("xmas", 0, .3, 0, .85)], vignette=.3, transition="dissolve"),
    scene("Copper Christmas", clip="nav_copper", layers=[clip("bobs", "amiga_bolas", .9), letters("xmas", .4, .5, 0, .3)], bloom=.25, transition="wipe-up"),
    scene("Star Tunnel", clip="amiga_tunel", layers=[letters("xmas", 0, .6, 1, .4)], kaleidoscope=.5, transition="iris"),
    scene("Shade Party", clip="amiga_shadebobs", layers=[clip("kefrens", "amiga_kefrens", .7), letters("amiga", .2, .7, 1, .25)], bloom=.4, mirror=.5, transition="glitch"),
    scene("Happy 2027", clip="nav_2027", layers=[sprite("confetti", "confetti_burst", scale=1.6, opacity=.9), letters("xmas", 1, .4, 0, .3)], bloom=.45, transition="iris"),
], quality={"mode": "manual", "scale": .67})
