"""100 m dash (Disc 1 module 59116; copies on other discs found by content):
Japanese drawn into textures. The instruction board itself (8-bit records
r59362:824 / r59365:1384) is an atlas of strips the game assembles on
screen; it is not done here (its strip layout is not yet known).

  places()  r59359:432 1位 / 2位, r59359:1832 3位 / 4位   (4-bit, one per 128x64 half)
  verdicts() r59360:1436 失格 / 反則                     (4-bit)
  bubbles() r59349:752 いちについて, r59353:4 よーい      (4-bit speech bubbles)
  back()    r59371:224 ※今なら×ボタンで前に戻ります     (8-bit; two framed rows the
            game draws side by side: row 1 = x 0-127, row 2 = x 0-30 after it)
The big words: striped fill (5, 6, 7, varying by row), a 3-px index 1
outline and an index 0xF rim, as the Japanese."""
import numpy as np
from PIL import Image
from .festival import bold, ttf, put, centred, small
from .common import outline, letters


def _grow(g, n):
    for _ in range(n):
        g = outline(g)
    return g


def _word(px, out, word, y0, edge=0x1, rim=0xF, thick=3, height=46, stretch=False):
    orig = px
    interior = ~np.isin(orig, (0, edge, rim))
    if stretch:                      # condensed: draw wide, squeeze to 120 x height
        m = bold(ttf(word, 400, 60, 40))
        m = np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((120 - 2 * thick, height), Image.NEAREST)) > 0
    else:
        m = bold(ttf(word, 120 - 2 * thick, height, height + 10))
    g = centred(out, m, (0, y0, 128, y0 + 64))
    ring = _grow(g, thick) & ~g
    out[_grow(g, thick + 1) & ~g & ~ring] = rim
    out[ring] = edge
    rng = np.random.RandomState(2)
    for y, x in zip(*np.where(g)):
        band = orig[max(y0, y - 1):y + 2][interior[max(y0, y - 1):y + 2]]
        out[y, x] = orig[y, x] if interior[y, x] else (band[rng.randint(len(band))] if len(band) else 5)
    return out


def places(px, key):
    words = {"r59359:432": ("1st", "2nd"), "r59359:1832": ("3rd", "4th")}[key]
    out = np.zeros_like(px)
    for half, w in enumerate(words):
        _word(px, out, w, 64 * half)
    return out


def verdicts(px):
    out = np.zeros_like(px)
    _word(px, out, "DISQUALIFIED", 0, height=34, stretch=True)
    _word(px, out, "FOUL!", 64)
    return out


def _bubble(px, box, text):
    px = px.copy()
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        row = px[y, x0:x1]
        nz = np.where(row > 0)[0]
        if len(nz) < 10:
            continue
        a, b = nz[0] + 4, nz[-1] - 4          # keep the shaded rim
        seg = px[y, x0 + a:x0 + b + 1]
        seg[(seg > 0) & (seg < 7)] = 7
    m = bold(small(text))
    g = centred(px, m, (x0, y0, x1, y1))
    px[g] = 0x2                               # the bubble's dark rim colour
    return px


def bubbles(px, key):
    if key == "r59349:752":
        return _bubble(px, (56, 100, 98, 120), "Ready")
    return _bubble(px, (88, 96, 128, 122), "Set")


def back(px):
    px = px.copy()
    BAND, STROKE = 105, 17
    text = "Press X now to go back"
    m = small(text)
    W = 125 + 30                              # row 1 from x 3, row 2 up to its frame at x 30
    canvas = np.zeros((12, W), bool)
    canvas[1:1 + m.shape[0], (W - m.shape[1]) // 2:(W - m.shape[1]) // 2 + m.shape[1]] = m
    px[3:15, 3:128] = BAND                     # row 1 band
    px[19:31, 0:30] = BAND                     # row 2 band
    px[3:15, 3:128][canvas[:, :125]] = STROKE
    px[19:31, 0:30][canvas[:, 125:155]] = STROKE
    return px
