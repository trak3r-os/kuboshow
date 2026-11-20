"""Genera los emblemas/logotipos de neon (PNG 1024x1024) en assets/.
Propios, MIT. Uso: python3 make_emblemas.py [carpeta_destino]"""
import os
import sys
import math
from PIL import Image, ImageDraw

S = 2048
FINAL = 1024
MARGIN = 80

CYAN = (0, 229, 255)
MAGENTA = (255, 64, 200)
AMBER = (255, 176, 32)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def _attenuate(color, factor):
    return (int(color[0] * factor), int(color[1] * factor), int(color[2] * factor))


def glow_line(draw, pts, color, width):
    w1 = width * 3
    w2 = width * 1.8
    w3 = width
    draw.line(pts, fill=_attenuate(color, 0.25), width=int(w1), joint="curve")
    draw.line(pts, fill=_attenuate(color, 0.55), width=int(w2), joint="curve")
    draw.line(pts, fill=color, width=int(w3), joint="curve")


def glow_polygon(draw, pts, color, width):
    w1 = width * 3
    w2 = width * 1.8
    w3 = width
    draw.line(pts + [pts[0]], fill=_attenuate(color, 0.25), width=int(w1), joint="curve")
    draw.line(pts + [pts[0]], fill=_attenuate(color, 0.55), width=int(w2), joint="curve")
    draw.line(pts + [pts[0]], fill=color, width=int(w3), joint="curve")


def glow_ellipse(draw, cx, cy, rx, ry, color, width):
    w1 = width * 3
    w2 = width * 1.8
    w3 = width
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=_attenuate(color, 0.25), width=int(w1))
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=_attenuate(color, 0.55), width=int(w2))
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color, width=int(w3))


def glow_circle(draw, cx, cy, r, color, width):
    glow_ellipse(draw, cx, cy, r, r, color, width)


def glow_arc(draw, cx, cy, r, start, end, color, width):
    w1 = width * 3
    w2 = width * 1.8
    w3 = width
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=start, end=end,
             fill=_attenuate(color, 0.25), width=int(w1))
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=start, end=end,
             fill=_attenuate(color, 0.55), width=int(w2))
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=start, end=end,
             fill=color, width=int(w3))


def glow_dot(draw, cx, cy, r, color):
    draw.ellipse([cx - r * 3, cy - r * 3, cx + r * 3, cy + r * 3],
                 fill=_attenuate(color, 0.25))
    draw.ellipse([cx - r * 1.8, cy - r * 1.8, cx + r * 1.8, cy + r * 1.8],
                 fill=_attenuate(color, 0.55))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def new_canvas():
    img = Image.new("RGB", (S, S), BLACK)
    return img, ImageDraw.Draw(img)


def save(img, path):
    small = img.resize((FINAL, FINAL), Image.LANCZOS)
    small.save(path, "PNG")


C0 = S // 2


def _p(a, r, cx=C0, cy=C0):
    """Punto polar (a en radianes, 0 = derecha, positivo hacia arriba)."""
    return (cx + r * math.cos(a), cy - r * math.sin(a))


def timon_barco(destino):
    img, d = new_canvas()
    R = 800
    glow_circle(d, C0, C0, R, CYAN, 10)
    glow_circle(d, C0, C0, R - 60, CYAN, 6)
    glow_circle(d, C0, C0, 150, MAGENTA, 10)
    glow_circle(d, C0, C0, 60, WHITE, 6)
    for k in range(8):
        a = k * math.pi / 4
        glow_line(d, [_p(a, 150), _p(a, R + 150)], AMBER, 14)      # radio con empuñadura
        glow_dot(d, *_p(a, R + 150), 18, MAGENTA)
        b = a + math.pi / 8                                      # adorno entre radios
        glow_line(d, [_p(b, R - 60), _p(b, R - 140)], CYAN, 6)
    save(img, os.path.join(destino, "timon_barco.png"))


def ancla(destino):
    img, d = new_canvas()
    glow_circle(d, C0, 330, 90, CYAN, 12)                                   # argolla
    glow_line(d, [(C0, 420), (C0, 1560)], CYAN, 16)                         # caña
    glow_line(d, [(C0 - 260, 640), (C0 + 260, 640)], CYAN, 16)              # cepo
    glow_arc(d, C0, 1260, 520, 0, 180, CYAN, 16)                            # brazos curvos
    for sx in (-1, 1):
        x = C0 + sx * 520
        glow_polygon(d, [(x, 1260), (x + sx * 120, 1160), (x + sx * 20, 1100)], MAGENTA, 12)
    pts = [(C0 + 70 * math.sin(i * 0.45), 700 + i * 16) for i in range(0, 53)]
    glow_line(d, pts, AMBER, 10)                                            # cuerda
    pts = [(C0 - 70 * math.sin(i * 0.45 + 1.2), 700 + i * 16) for i in range(0, 53)]
    glow_line(d, pts, AMBER, 10)
    save(img, os.path.join(destino, "ancla.png"))


def faro_haz(destino):
    img, d = new_canvas()
    cx, base, top = 760, 1700, 700
    glow_polygon(d, [(cx - 170, base), (cx + 170, base), (cx + 90, top), (cx - 90, top)], CYAN, 12)
    for i in range(1, 5):
        y = top + (base - top) * i / 5
        w = 90 + 80 * i / 5
        glow_line(d, [(cx - w, y), (cx + w, y)], MAGENTA if i % 2 else CYAN, 10)
    glow_polygon(d, [(cx - 120, top), (cx + 120, top), (cx + 120, top - 110), (cx - 120, top - 110)], CYAN, 10)
    glow_polygon(d, [(cx - 130, top - 110), (cx, top - 250), (cx + 130, top - 110)], MAGENTA, 10)
    ly = top - 55
    glow_dot(d, cx, ly, 26, WHITE)
    for k in range(-9, 10):                                                 # haces hacia ambos lados
        for s in (-1, 1):
            a = math.radians(k * 2.2)
            glow_line(d, [(cx + s * 40, ly), (cx + s * 1100 * math.cos(a), ly - 1100 * math.sin(a))],
                      AMBER, 5)
    for i in range(10):
        glow_line(d, [(80 + i * 90, base + 50 + 18 * math.sin(i)), (140 + i * 90, base + 50 + 18 * math.sin(i + 1))],
                  CYAN, 7)
    save(img, os.path.join(destino, "faro_haz.png"))


def rosa_vientos(destino):
    img, d = new_canvas()
    glow_circle(d, C0, C0, 880, CYAN, 8)
    glow_circle(d, C0, C0, 800, CYAN, 5)
    glow_circle(d, C0, C0, 330, MAGENTA, 6)
    for g in range(0, 360, 10):
        a = math.radians(g)
        glow_line(d, [_p(a, 800), _p(a, 880 if g % 90 == 0 else 840)], CYAN, 5)
    for k in range(16):                                                      # 16 puntas
        a = k * math.pi / 8
        if k % 4 == 0:
            L, W, col = 780, 0.16, AMBER
        elif k % 2 == 0:
            L, W, col = 560, 0.13, MAGENTA
        else:
            L, W, col = 400, 0.10, CYAN
        glow_polygon(d, [_p(a, L), _p(a + W, 60), _p(a - W, 60)], col, 8)
    glow_dot(d, C0, C0, 18, WHITE)
    save(img, os.path.join(destino, "rosa_vientos.png"))


def proyector_haz(destino):
    img, d = new_canvas()
    x0, y0 = 330, C0
    glow_polygon(d, [(x0 - 250, y0 - 150), (x0 + 30, y0 - 150), (x0 + 30, y0 + 150), (x0 - 250, y0 + 150)], CYAN, 12)
    glow_circle(d, x0 + 30, y0, 80, MAGENTA, 12)
    glow_circle(d, x0 + 30, y0, 35, WHITE, 8)
    glow_line(d, [(x0 - 170, y0 + 150), (x0 - 170, y0 + 230)], CYAN, 10)
    glow_line(d, [(x0 - 60, y0 + 150), (x0 - 60, y0 + 230)], CYAN, 10)
    xe, he = 1960, 640                                                       # pantalla lejana
    glow_polygon(d, [(xe, y0 - he), (xe, y0 + he)] and [(xe, y0 - he), (xe, y0 + he), (xe - 1, y0 + he), (xe - 1, y0 - he)],
                 AMBER, 10)
    for s in (-1, 1):
        glow_line(d, [(x0 + 110, y0 + s * 55), (xe, y0 + s * he)], AMBER, 10)
    for i in range(1, 8):                                                    # rejilla proyectada
        t = i / 8.0
        x = x0 + 110 + (xe - x0 - 110) * t * t
        h = 55 + (he - 55) * t * t
        glow_line(d, [(x, y0 - h), (x, y0 + h)], CYAN, 5)
    for j in range(-3, 4):
        glow_line(d, [(x0 + 110, y0 + j * 18), (xe, y0 + j * he / 3.5 * 0.97)], CYAN, 4)
    save(img, os.path.join(destino, "proyector_haz.png"))


def sol_retro(destino):
    img, d = new_canvas()
    R, cy = 640, 800
    sol = Image.new("RGB", (S, S), BLACK)
    sd = ImageDraw.Draw(sol)
    for y in range(cy - R, cy + R):                                         # degradado ambar -> magenta
        t = (y - (cy - R)) / (2.0 * R)
        col = tuple(int(AMBER[i] * (1 - t) + MAGENTA[i] * t) for i in range(3))
        w = math.sqrt(max(R * R - (y - cy) ** 2, 0))
        sd.line([(C0 - w, y), (C0 + w, y)], fill=col)
    for i in range(7):                                                      # barras cada vez mas gruesas
        t = i / 6.0
        y = cy + 40 + t * (R - 40)
        sd.rectangle([0, y, S, y + 8 + 34 * t], fill=BLACK)
    img.paste(sol, (0, 0), sol.convert("L").point(lambda v: 255 if v else 0))
    hor = cy + R * 0.0 + 700
    glow_line(d, [(0, hor), (S, hor)], CYAN, 10)
    for i in range(-12, 13):                                                # rejilla en perspectiva
        glow_line(d, [(C0 + i * 40, hor), (C0 + i * 260, S - 10)], CYAN, 5)
    for j in range(1, 8):
        y = hor + (S - hor) * (j / 7.0) ** 2
        glow_line(d, [(0, y), (S, y)], CYAN, 5)
    save(img, os.path.join(destino, "sol_retro.png"))


def barco_wireframe(destino):
    img, d = new_canvas()
    cx, wl = C0, 1280
    glow_polygon(d, [(cx - 560, wl - 200), (cx + 560, wl - 200), (cx + 380, wl), (cx - 380, wl)], CYAN, 14)
    glow_line(d, [(cx - 560, wl - 200), (cx - 640, wl - 290), (cx - 560, wl - 200)], CYAN, 12)
    for mx, h in ((cx - 170, 800), (cx + 190, 700)):                         # mastiles
        glow_line(d, [(mx, wl - 200), (mx, wl - 200 - h)], CYAN, 12)
    glow_polygon(d, [(cx - 170, wl - 230), (cx - 170, wl - 940), (cx - 540, wl - 230)], MAGENTA, 12)
    glow_polygon(d, [(cx + 190, wl - 230), (cx + 190, wl - 840), (cx + 520, wl - 230)], AMBER, 12)
    glow_polygon(d, [(cx - 170, wl - 960), (cx - 170, wl - 1000), (cx - 40, wl - 980)], WHITE, 8)
    glow_line(d, [(cx - 170, wl - 1000), (cx + 570, wl - 200)], CYAN, 5)     # estay
    for k in range(3):                                                        # olas
        pts = [(x, wl + 40 + k * 80 + 28 * math.sin(x / 90.0 + k)) for x in range(120, S - 120, 16)]
        glow_line(d, pts, CYAN if k % 2 == 0 else MAGENTA, 9)
    save(img, os.path.join(destino, "barco_wireframe.png"))


# ---------- 6. cubo_isometrico ----------
def cubo_isometrico(destino):
    img, d = new_canvas()
    cx, cy = S // 2, S // 2
    size = S // 2 - MARGIN - 100

    # outer cube (isometric wireframe)
    # top face
    top = [
        (cx, cy - size),
        (cx + size * 0.866, cy - size * 0.5),
        (cx, cy),
        (cx - size * 0.866, cy - size * 0.5),
    ]
    # bottom-left face
    left = [
        (cx - size * 0.866, cy - size * 0.5),
        (cx, cy),
        (cx, cy + size),
        (cx - size * 0.866, cy + size * 0.5),
    ]
    # bottom-right face
    right = [
        (cx + size * 0.866, cy - size * 0.5),
        (cx, cy),
        (cx, cy + size),
        (cx + size * 0.866, cy + size * 0.5),
    ]

    glow_polygon(d, top, CYAN, 8)
    glow_polygon(d, left, CYAN, 8)
    glow_polygon(d, right, CYAN, 8)

    # inner rotated cube
    inner_size = size * 0.55
    inner_top = [
        (cx, cy - inner_size),
        (cx + inner_size * 0.866, cy - inner_size * 0.5),
        (cx, cy),
        (cx - inner_size * 0.866, cy - inner_size * 0.5),
    ]
    inner_left = [
        (cx - inner_size * 0.866, cy - inner_size * 0.5),
        (cx, cy),
        (cx, cy + inner_size),
        (cx - inner_size * 0.866, cy + inner_size * 0.5),
    ]
    inner_right = [
        (cx + inner_size * 0.866, cy - inner_size * 0.5),
        (cx, cy),
        (cx, cy + inner_size),
        (cx + inner_size * 0.866, cy + inner_size * 0.5),
    ]

    glow_polygon(d, inner_top, MAGENTA, 6)
    glow_polygon(d, inner_left, MAGENTA, 6)
    glow_polygon(d, inner_right, MAGENTA, 6)

    # diagonals
    glow_line(d, [(cx - size * 0.866, cy - size * 0.5), (cx + size * 0.866, cy + size * 0.5)], MAGENTA, 5)
    glow_line(d, [(cx + size * 0.866, cy - size * 0.5), (cx - size * 0.866, cy + size * 0.5)], MAGENTA, 5)

    save(img, os.path.join(destino, "cubo_isometrico.png"))


# ---------- 8. mandala_geometrico ----------
def mandala_geometrico(destino):
    img, d = new_canvas()
    cx, cy = S // 2, S // 2
    R = S // 2 - MARGIN

    # outer circle
    glow_circle(d, cx, cy, R, CYAN, 8)
    glow_circle(d, cx, cy, R * 0.85, MAGENTA, 6)
    glow_circle(d, cx, cy, R * 0.55, AMBER, 6)
    glow_circle(d, cx, cy, R * 0.25, CYAN, 6)

    # 12-fold symmetry polygons
    for i in range(12):
        ang = i * math.pi / 6
        # outer polygon (hexagon-ish)
        pts = []
        for j in range(6):
            a = ang + j * math.pi / 3
            r = R * 0.75
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        glow_polygon(d, pts, MAGENTA, 5)

        # inner triangle
        pts2 = []
        for j in range(3):
            a = ang + j * 2 * math.pi / 3
            r = R * 0.45
            pts2.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        glow_polygon(d, pts2, AMBER, 4)

        # radial line
        glow_line(d, [(cx, cy), (cx + math.cos(ang) * R * 0.85, cy + math.sin(ang) * R * 0.85)], CYAN, 4)

    glow_dot(d, cx, cy, 20, WHITE)

    save(img, os.path.join(destino, "mandala_geometrico.png"))


# ---------- 9. sello_circular ----------
def sello_circular(destino):
    img, d = new_canvas()
    cx, cy = S // 2, S // 2
    R = S // 2 - MARGIN

    # 3 concentric rings
    glow_circle(d, cx, cy, R, CYAN, 8)
    glow_circle(d, cx, cy, R * 0.85, MAGENTA, 6)
    glow_circle(d, cx, cy, R * 0.65, AMBER, 6)

    # 24 notches
    for i in range(24):
        ang = i * math.pi / 12
        r1 = R * 0.85
        r2 = R * 0.75
        x1 = cx + math.cos(ang) * r1
        y1 = cy + math.sin(ang) * r1
        x2 = cx + math.cos(ang) * r2
        y2 = cy + math.sin(ang) * r2
        glow_line(d, [(x1, y1), (x2, y2)], CYAN, 4)

    # 5-point star
    star_pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = R * 0.45 if i % 2 == 0 else R * 0.22
        star_pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    glow_polygon(d, star_pts, MAGENTA, 6)

    # triangles around
    for i in range(6):
        ang = i * math.pi / 3
        pts = []
        for j in range(3):
            a = ang + j * 2 * math.pi / 3
            r = R * 0.55
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        glow_polygon(d, pts, AMBER, 4)

    glow_dot(d, cx, cy, 14, WHITE)

    save(img, os.path.join(destino, "sello_circular.png"))




def main(destino):
    os.makedirs(destino, exist_ok=True)
    timon_barco(destino)
    ancla(destino)
    faro_haz(destino)
    rosa_vientos(destino)
    proyector_haz(destino)
    cubo_isometrico(destino)
    sol_retro(destino)
    mandala_geometrico(destino)
    sello_circular(destino)
    barco_wireframe(destino)


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    main(destino)
