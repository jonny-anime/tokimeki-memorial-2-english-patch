"""Festival minigames (Katanuki, Goldfish Scoop; Disc 1 modules 60955 and
62106, the same pictures on Discs 2 and 4): Japanese drawn into 4-bit
textures. Every function takes the original indices and returns the edited
ones; only palette indices the picture already uses are written.

Katanuki
  names()    r61266:740 r61267:552 r61268:168  shape-name labels (60x14 boxes on
             a column gradient, text index 0xE) and, in r61266, the 折る / 続ける
             buttons (striped, text 0xF/0xD/0xE; the stripes repeat every 3 rows)
  gauge()    r61268:2016  強 / 弱 diamonds, 景品ゲット (fill 1, outline 5)
  stamp()    r61270:484   済 in its circle (ring 0xB)
  big()      r61270:1744 成功 / 失敗, r61272:1964 時間 / 切れ: textured letters,
             outline 0xC, one word per 128x64 half
  shout()    r61430:896   アチョーッ (bottom rows)
Goldfish Scoop
  results()  s62269:348   本日の結果 (index 3, shadow 4)
  counter()  s62270:372   匹 tile and the 耐久 / 力 gauge labels
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .common import letters, outline

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Poppins-Medium.ttf")

NAMES = {"r61266:740": ["Penguin", "Fighter", "Hachiko", "Exit Sign"],
         "r61267:552": ["Happy Cat", "Moai"],
         "r61268:168": ["Dolphin", "Kung Fu"]}
BUTTONS = ["Break", "Continue"]


def bold(m):
    o = m.copy()
    o[:, 1:] |= m[:, :-1]
    return o


def ttf(text, w, h, size):
    """Poppins mask of text fitted into w x h (shrinking the size if needed)."""
    while size > 6:
        f = ImageFont.truetype(FONT, size)
        x0, y0, x1, y1 = f.getbbox(text)
        if x1 - x0 <= w and y1 - y0 <= h:
            break
        size -= 1
    im = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(im).text((-x0, -y0), text, font=f, fill=255)
    return np.array(im) > 110


def put(px, m, top, left):
    top, left = max(0, top), max(0, left)
    g = np.zeros(px.shape, bool)
    g[top:top + m.shape[0], left:left + m.shape[1]] = m
    return g


def centred(px, m, box):
    x0, y0, x1, y1 = box
    return put(px, m, y0 + (y1 - y0 - m.shape[0]) // 2, x0 + (x1 - x0 - m.shape[1]) // 2)


def small(text, pitch=6):
    """font_en text, cropped to its rows."""
    w = pitch * len(text) - (pitch - 5)
    g = letters(text, 0, 0, 11, w, pitch)
    r = np.where(g.any(1))[0]
    return g[r.min():r.max() + 1] if len(r) else g


# --- Katanuki ---------------------------------------------------------------

def _label_boxes(px):
    """(x0, y0, x1, y1) of the gradient label boxes: frame 0xF, gradient inside."""
    out = []
    ys = [y for y in range(px.shape[0]) if px[y, 1] == 0xF and px[y, 2] not in (0xF, 0)]
    runs, s = [], None
    for y in ys:
        if s is None or y != p + 1:
            if s is not None:
                runs.append((s, p))
            s = y
        p = y
    if s is not None:
        runs.append((s, p))
    for y0, y1 in runs:
        x = 0
        while x < px.shape[1] - 2:
            if px[y0, x] == 0xF and px[y0, x + 1] not in (0xF, 0):
                e = x + 1
                while e < px.shape[1] and px[y0, e] != 0xF:
                    e += 1
                out.append((x + 1, y0, e, y1 + 1))
                x = e
            else:
                x += 1
    return out


def names(px, key):
    px = px.copy()
    for (x0, y0, x1, y1), text in zip(_label_boxes(px), NAMES[key]):
        for x in range(x0, x1):                       # the column gradient back
            px[y0:y1, x] = px[y0, x]
        m = small(text)
        assert m.shape[1] <= x1 - x0 - 2, text
        g = centred(px, m, (x0, y0, x1, y1))
        px[np.roll(np.roll(g, 1, 0), 1, 1) & ~g] = 0xF   # dark edge, as the Japanese
        px[g] = 0xE
    if key == "r61266:740":
        px = _buttons(px)
    return px


def _buttons(px):
    TEXT = (0xF, 0xD, 0xE)
    for (y0, y1), text in zip(_button_rows(px), BUTTONS):
        rows = range(y0, y1)
        xs = [x for x in range(px.shape[1]) if any(px[y, x] in TEXT for y in rows)]
        x0, x1 = min(xs), max(xs) + 1
        for y in rows:
            for x in range(x0, x1):
                if px[y, x] in TEXT:
                    for k in (3, -3, 6, -6, 9, -9):
                        if 0 <= y + k < px.shape[0] and px[y + k, x] not in TEXT and px[y + k, x] != 0:
                            px[y, x] = px[y + k, x]
                            break
        m = bold(small(text, 7))
        g = centred(px, m, (2, y0, 76, y1))
        px[outline(g) & ~g] = 0x1
        px[g] = 0xF
    return px


def _button_rows(px):
    """Row ranges of the button labels: rows holding 0xF inside the striped panels."""
    rows = [y for y in range(46, px.shape[0]) if any(px[y, x] == 0xF for x in range(12, 66))]
    out, s = [], None
    for y in rows:
        if s is None or y > p + 2:
            if s is not None:
                out.append((s, p + 1))
            s = y
        p = y
    if s is not None:
        out.append((s, p + 1))
    return out[:2]


def gauge(px):
    px = px.copy()
    for cy, text in ((20, "Hi"), (60, "Lo")):          # 強 / 弱 in the diamonds
        box = (12, cy - 6, 29, cy + 6)
        x0, y0, x1, y1 = box
        for y in range(y0, y1):
            for x in range(x0, x1):
                if px[y, x] in (0xF, 0xD, 0xE):
                    l = x
                    while l > 0 and px[y, l] in (0xF, 0xD, 0xE):
                        l -= 1
                    px[y, x] = px[y, l]
        m = bold(small(text))
        g = centred(px, m, (x0, y0, x1 + 1, y1))
        px[outline(g) & ~g] = 0x1
        px[g] = 0xF
    px[100:127, 0:128] = 0                            # 景品ゲット
    m = bold(ttf("PRIZE GET!", 116, 20, 22))
    g = centred(px, m, (4, 101, 124, 125))
    px[outline(outline(g)) & ~g] = 0x5
    px[g] = 0x1
    return px


def stamp(px):
    px = px.copy()
    cy, cx = 47, 42                                   # 済 inside its ring (radius 15)
    yy, xx = np.mgrid[0:px.shape[0], 0:px.shape[1]]
    d2 = (yy - cy) ** 2 + (xx - cx) ** 2
    px[d2 < 14.5 ** 2] = 0
    px[(d2 < 16.5 ** 2) & ~np.isin(px, (0xB, 0x8))] = 0  # the glyph touched the ring
    m = bold(small("OK", 7))
    g = centred(px, m, (cx - 12, cy - 12, cx + 13, cy + 13))
    px[outline(g) & ~g] = 0xB
    px[g] = 0xE
    px[0:24, 0:36] = 0                                # the tilted 景品 tag
    im = Image.new("L", (40, 16), 0)
    f = ImageFont.truetype(FONT, 11)
    ImageDraw.Draw(im).text((1, 0), "PRIZE", font=f, fill=255)
    t = np.array(im.rotate(28, expand=True, resample=Image.NEAREST)) > 110
    t = bold(t[np.ix_(t.any(1), t.any(0))])
    g = put(px, t[:22, :34], 1, 1)
    px[outline(g) & ~g] = 0x5
    px[g] = 0x1
    return px


def _textured(px, words, fill_idx, edge=0xC, rim=0xE):
    """One word per 128x64 half: the interior is filled with the original
    letters' texture (their interior indices, sampled in place where the
    Japanese had them, otherwise from the same row of the original)."""
    orig = px.copy()
    interior = ~np.isin(orig, (0, edge, rim, 0xF))
    out = np.zeros_like(px)
    rng = np.random.RandomState(1)
    for half, word in enumerate(words):
        y0 = 64 * half
        m = bold(ttf(word, 120, 44, 44))
        g = centred(out, m, (0, y0, 128, y0 + 64))
        e1 = outline(g) & ~g
        e2 = outline(outline(g)) & ~g & ~e1
        out[e2] = rim
        out[e1] = edge
        for y, x in zip(*np.where(g)):
            if interior[y, x]:
                out[y, x] = orig[y, x]
            else:
                src = [v for v in orig[max(y0, y - 3):y + 4][interior[max(y0, y - 3):y + 4]]]
                out[y, x] = src[rng.randint(len(src))] if src else fill_idx
    return out


def big(px, key):
    words = {"r61270:1744": ("SUCCESS", "FAILED"), "r61272:1964": ("TIME", "UP!")}[key]
    return _textured(px, words, 0x9)


def shout(px):
    px = px.copy()
    px[100:128, 0:104] = 0                            # アチョーッ
    m = bold(ttf("HWAAAH!", 96, 20, 22))
    g = centred(px, m, (2, 103, 100, 127))
    px[outline(g) & ~g] = 0x4
    px[g] = 0xE
    return px


# --- Goldfish Scoop -----------------------------------------------------------

def results(px):
    px = px.copy()
    px[0:46, 0:76] = 0                                # 本日の結果
    for text, y in (("Today's", 6), ("Results", 28)):
        m = bold(small(text, 7))
        g = put(px, m, y, 2)
        px[np.roll(np.roll(g, 1, 0), 1, 1) & ~g] = 0x4
        px[g] = 0x3
    return px


def counter(px):
    px = px.copy()
    # 匹 (the fish counter after a number)
    box = (69, 70, 92, 90)
    x0, y0, x1, y1 = box
    ink = np.isin(px[y0:y1, x0:x1], (0x2, 0x3, 0x4, 0x5, 0x7))
    px[y0:y1, x0:x1][ink] = 0
    m = small("fish", 5)
    g = centred(px, m, box)
    px[g] = 0x3
    # 耐久 / 力 (the scoop's durability gauge label, in two framed tiles)
    for (bx0, by0, bx1, by1), text in (((103, 74, 125, 86), "Poi"), ((103, 106, 119, 118), "HP")):
        px[by0:by1, bx0:bx1] = 0x4
        m = small(text)
        g = centred(px, m, (bx0, by0, bx1, by1))
        px[g] = 0xE
    return px
