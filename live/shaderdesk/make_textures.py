import os
import json
import math
import random
import struct
import zlib
from math import sin, cos, sqrt, pi, floor, exp, atan2
from itertools import product

# Constants
WIDTH, HEIGHT = 256, 256
ASSETS_DIR = "assets"
os.makedirs(ASSETS_DIR, exist_ok=True)

# --- Texture Generation Helpers ---
def hsv_to_rgb(h, s, v):
    h = h % 1.0
    if s == 0.0:
        return (v, v, v)
    i = int(h * 6.0)
    f = (h * 6.0) - i
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    i = i % 6
    if i == 0:
        return (v, t, p)
    if i == 1:
        return (q, v, p)
    if i == 2:
        return (p, v, t)
    if i == 3:
        return (p, q, v)
    if i == 4:
        return (t, p, v)
    return (v, p, q)

def _hash(ix, iy):
    n = (ix * 374761393 + iy * 668265263) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1.0

def noise(x, y):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy), _hash(ix + 1, iy)
    c, d = _hash(ix, iy + 1), _hash(ix + 1, iy + 1)
    return (a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fy

def fbm(x, y, octaves=4):
    total = 0.0
    amplitude = 1.0
    for i in range(octaves):
        total += noise(x * (2.0 ** i), y * (2.0 ** i)) * amplitude
        amplitude *= 0.5
    return total

def voronoi(x, y, scale=0.1):
    x = x * scale
    y = y * scale
    ix = int(x)
    iy = int(y)
    min_dist = float('inf')
    for j in range(-1, 2):
        for i in range(-1, 2):
            px = ix + i + noise(ix + i, iy + j)
            py = iy + j + noise(ix + i + 1, iy + j + 1)
            dx = x - px
            dy = y - py
            dist = dx * dx + dy * dy
            if dist < min_dist:
                min_dist = dist
    return min_dist

def generate_texture(name, func, palette_func=None):
    img = bytearray(WIDTH * HEIGHT * 3)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            u = x / (WIDTH - 1)
            v = y / (HEIGHT - 1)
            val = func(u, v)
            if palette_func:
                r, g, b = palette_func(val)
            else:
                r, g, b = hsv_to_rgb(val, 0.8, 0.9)
            idx = (y * WIDTH + x) * 3
            img[idx] = int(r * 255)
            img[idx+1] = int(g * 255)
            img[idx+2] = int(b * 255)
    write_png(os.path.join(ASSETS_DIR, f"{name}.png"), img)

def _chunk(tag, data):
    c = struct.pack('>I', len(data)) + tag + data
    return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

def write_png(filename, pixels):
    width, height = WIDTH, HEIGHT
    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw += bytes(pixels[y * stride:(y + 1) * stride])
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    with open(filename, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + _chunk(b'IHDR', ihdr) + _chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + _chunk(b'IEND', b''))

# --- Texture Generators ---
def plasma(u, v):
    return 0.5 + 0.5 * sin(u * 10 + sin(v * 10 + sin(u * 50 + v * 50)))

def voronoi_neon(u, v):
    return voronoi(u, v, 0.2) * 5.0

def ruido_fbm_cobalto(u, v):
    return fbm(u * 5, v * 5, 5) * 0.5 + 0.5

def malla_hex(u, v):
    u *= 10
    v *= 10
    return (sin(u * pi) * cos(v * pi) + 1) * 0.5

def gradiente_aurora(u, v):
    return (sin(u * 10 + v * 10 + sin(u * 5)) + 1) * 0.5

def circuitos(u, v):
    return abs(sin(u * 20) * cos(v * 20)) * 0.8 + 0.2

def marmol(u, v):
    return (sin(u * 20 + v * 20 + sin(u * 10)) + 1) * 0.5

def cristales(u, v):
    u = u * 2 - 1
    v = v * 2 - 1
    return (atan2(v, u) / pi + 1) * 0.5

def noise_grid(path):
    """256 x 256 random numbers: a shader reads its value noise here, much cheaper than hashing the corners."""
    import random
    from PIL import Image
    numbers = random.Random(20261223)
    Image.frombytes("L", (256, 256), bytes(numbers.randrange(256) for _ in range(65536))).save(path, optimize=True)

# --- 3D Model Generation ---

if __name__ == "__main__":
    for n, f in [("plasma", plasma), ("voronoi_neon", voronoi_neon), ("ruido_fbm_cobalto", ruido_fbm_cobalto),
                 ("malla_hex", malla_hex), ("gradiente_aurora", gradiente_aurora), ("circuitos", circuitos),
                 ("marmol", marmol), ("cristales", cristales)]:
        generate_texture(n, f)
        print("textura", n)
    noise_grid("assets/noise_grid.png")
    print("textura noise_grid")
