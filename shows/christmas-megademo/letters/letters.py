"""Letter atlas, 1024x1024 RGBA: 8 rows of 32 bevelled 32x32 letters, then three 1024x256 logos.
letters.py out.png chrome|xmas|neon LOGO1 LOGO2 LOGO3 "SCROLL TEXT" (up to 256 characters)"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def glyph(ch):  # drawn at 16x16 and doubled: chunky pixels, light from the top left
    if ch == " ": return np.zeros((32, 32, 4), np.uint8)
    f = ImageFont.truetype(F, 60); d = ImageDraw.Draw(Image.new("L", (1, 1))); b, cap = d.textbbox((0, 0), ch, font=f), d.textbbox((0, 0), "H", font=f)
    top, low = (b[1], b[3]) if ch in "¡¿ÑÁÉÍÓÚÜ" else (cap[1], cap[3] + 10)
    im = Image.new("L", (max(1, b[2] - b[0]), low - top)); ImageDraw.Draw(im).text((-b[0], -top), ch, 255, font=f)
    w = min(14, max(4, round(im.width * 14 / 46))); m = np.asarray(im.resize((w, 15), Image.BOX)) > 110
    g = np.zeros((16, 16), bool); x = (16 - w) // 2; g[0:15, x:x + w] = m
    up = np.roll(g, 1, 0); up[0] = 0; lf = np.roll(g, 1, 1); lf[:, 0] = 0; dn = np.roll(g, -1, 0); dn[-1] = 0; rt = np.roll(g, -1, 1); rt[:, -1] = 0
    v = np.where(g & ~(up & lf), 255, np.where(g & ~(dn & rt), 95, 175)) * g
    out = np.zeros((16, 16, 4), np.uint8); out[..., :3] = v[..., None]; out[..., 3] = g * 255
    return out.repeat(2, 0).repeat(2, 1)
STYLE = {  # gradient down the letter, inner edge, outline
    "chrome": ([(0, (20, 60, 200)), (.3, (120, 190, 255)), (.47, (255, 255, 255)), (.5, (60, 25, 10)), (.68, (210, 110, 30)), (.9, (255, 225, 120)), (1, (255, 255, 230))], (235, 245, 255), (8, 6, 30)),
    "xmas": ([(0, (255, 120, 90)), (.35, (235, 30, 40)), (.7, (170, 0, 30)), (1, (90, 0, 30))], (255, 205, 90), (30, 0, 14)),
    "neon": ([(0, (255, 240, 90)), (.45, (255, 70, 170)), (.55, (230, 30, 220)), (1, (50, 220, 255))], (255, 255, 255), (20, 0, 50))}
def logo(word, style):  # drawn at 512x128 and doubled
    grad, edge, line = STYLE[style]; f = ImageFont.truetype(F, 200); d = ImageDraw.Draw(Image.new("L", (1, 1))); b = d.textbbox((0, 0), word, font=f)
    im = Image.new("L", (b[2] - b[0], b[3] - b[1])); ImageDraw.Draw(im).text((-b[0], -b[1]), word, 255, font=f)
    w = min(488, round(im.width * 104 / im.height * 1.25)); m = Image.new("L", (512, 128)); m.paste(im.resize((w, 104), Image.LANCZOS), ((512 - w) // 2, 14)); g = np.asarray(m) > 128
    y = np.clip((np.arange(128) - 14) / 104, 0, 1); c = np.stack([np.interp(y, [s[0] for s in grad], [s[1][k] for s in grad]) for k in range(3)], -1); c = (c // 24 * 24)[:, None, :].repeat(512, 1)
    grow = lambda a, n: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(n))) > 0
    c[g & grow(~g, 5)] = edge; body = g.copy(); snow = np.zeros_like(g)
    if style == "xmas":  # snow settles on every top edge, thicker and drooping here and there
        for x in range(512):
            k = 7 + int(4 * np.sin(x * .23) + 3 * np.sin(x * .071 + 1)); col = g[:, x]
            for y0 in np.flatnonzero(col & ~np.roll(col, 1)): snow[max(0, y0 - 5):y0 + max(2, min(k, int(col[y0:].argmin() or 128) - 3)), x] = True
        body |= snow
    o = grow(body, 7); out = np.zeros((128, 512, 4), np.uint8); out[..., 3] = o * 255; out[g, :3] = c[g]; out[o & ~g, :3] = line
    if snow.any(): out[snow, :3] = (248, 252, 255); low = snow & ~np.roll(snow, -2, 0); out[low, :3] = (170, 205, 245)
    return out.repeat(2, 0).repeat(2, 1)
out, style, *words, text = sys.argv[1:]; assert len(words) == 3 and len(text) <= 256, len(text)
A = np.zeros((1024, 1024, 4), np.uint8)
for i, ch in enumerate(text): A[i // 32 * 32:i // 32 * 32 + 32, i % 32 * 32:i % 32 * 32 + 32] = glyph(ch)
for i, w in enumerate(words): A[256 + 256 * i:512 + 256 * i] = logo(w, style)
Image.fromarray(A).save(out); print(out, len(text), "characters")
