"""100 m dash instruction board (Disc 1 r59362:824 "L" and r59365:1384 "R",
8-bit, one shared CLUT; copies on Discs 2 and 4 are found by content).

The board is a sprite atlas: the game draws strips of the two textures at
fixed screen offsets. The strips holding the text were placed by matching
8x8 tiles against a DuckStation save state of the board (every matched tile
agrees with the screen), see the project notes. Only those strips are
written: (texture, x0, y0, x1, y1 in the texture, screen offset x, y).
Screen = texture + offset.
"""
import numpy as np
from .common import letters
from .festival import ttf

TEXT_PIECES = [("L", 24, 40, 128, 64, 29, 39),     # lines 1-2, left  -> x 53-157, y 79-103
               ("R", 80, 88, 112, 112, 77, -9),    # lines 1-2, right -> x 157-189
               ("L", 24, 64, 128, 96, 29, 47),     # lines 3-4, left  -> x 53-157, y 111-143
               ("R", 0, 96, 112, 128, 157, 23),    # lines 3-5, right -> x 157-269, y 119-151
               ("R", 32, 0, 128, 8, 29, 143),      # line 5, left     -> x 61-157, y 143-151
               ("R", 32, 8, 128, 24, 21, 151),     # line 6, left     -> x 53-149, y 159-175
               ("R", 0, 56, 56, 64, 149, 103)]     # line 6, right    -> x 149-205, y 159-167
TITLE = ("L", 0, 0, 128, 40, 29, 31)               # title strip      -> y 31-71
# Other strips that share texture with the ones above (a texture pixel inside
# two strips shows up in two places, so nothing is written there; erasing is
# fine). The right strip of lines 3-5 also starts at row 88 (screen y 111).
OTHER_PIECES = [("R", 0, 88, 112, 96, 157, 23),     # top of the lines 3-5 strip (shares M's texture)
                ("R", 0, 48, 128, 88, 157, 119),    # bottom-right strip (holds line 6's right part)
                ("R", 0, 0, 32, 48, 29, 159),       # bottom-left frame strip
                ("R", 32, 24, 128, 40, 29, 167)]    # bottom strip
ERASE_ALSO = [("R", 0, 88, 112, 96), ("R", 28, 0, 32, 8)]   # (R rows 46-49 are frame: keep)
PAPER = 105
BLACK, RED, BLUE = 127, 226, 2
TITLE_INK, TITLE_SHADE = 17, 68

# (screen x of the first letter, screen y of the font's top row, [(text, colour), ...])
LINES = [(55, 79, [("Press ", BLACK), ("O and X", RED), (" to", BLACK)]),
         (55, 91, [("run. ", BLACK), ("Mash", BLUE), (" them!", BLACK)]),
         (63, 111, [("One", BLUE), (" false start,", BLACK)]),
         (63, 123, [("a 2nd one means ", BLACK), ("disqualified!", RED)]),
         (71, 138, [("Avoid anything that's a ", BLACK), ("foul", BLUE), (".", BLACK)]),
         (61, 159, [("Mash O and X!", RED)])]


def _where(pieces, sx, sy):
    for p in pieces:
        t, x0, y0, x1, y1, ox, oy = p
        tx, ty = sx - ox, sy - oy
        if x0 <= tx < x1 and y0 <= ty < y1:
            return t, tx, ty
    return None


def _shared():
    """Texture pixels inside two or more strips."""
    n = {"L": np.zeros((128, 128), int), "R": np.zeros((128, 128), int)}
    for t, x0, y0, x1, y1, ox, oy in TEXT_PIECES + OTHER_PIECES + [TITLE]:
        n[t][y0:y1, x0:x1] += 1
    return {t: a > 1 for t, a in n.items()}


def apply(L, R):
    tex = {"L": L.copy(), "R": R.copy()}
    shared = _shared()
    for t, x0, y0, x1, y1 in ERASE_ALSO:
        a = tex[t][y0:y1, x0:x1]
        a[a != PAPER] = PAPER
    for t, x0, y0, x1, y1, ox, oy in TEXT_PIECES:           # the Japanese text: paper again
        a = tex[t][y0:y1, x0:x1]
        a[a != PAPER] = PAPER
    title = tex["L"][24:40, 36:128]                          # 100m走 (the pin and frame stay)
    title[title != PAPER] = PAPER
    m = ttf("100m Dash", 88, 14, 17)
    y, x = 25, 40
    tm = np.zeros(tex["L"].shape, bool)
    tm[y:y + m.shape[0], x:x + m.shape[1]] = m
    tex["L"][np.roll(np.roll(tm, 1, 0), 1, 1) & ~tm] = TITLE_SHADE
    tex["L"][tm] = TITLE_INK
    missing = []
    for sx0, sy, parts in LINES:
        sx = sx0
        for text, colour in parts:
            g = letters(text, 0, 0, 11, 6 * len(text), 6)
            for gy, gx in zip(*np.where(g)):
                w = _where(TEXT_PIECES, sx + gx, sy + gy)
                if w is None:
                    missing.append((sx + gx, sy + gy))
                    continue
                t, tx, ty = w
                if shared[t][ty, tx]:
                    missing.append((sx + gx, sy + gy))
                    continue
                tex[t][ty, tx] = colour
            sx += 6 * len(text)
    if missing:
        raise ValueError("board text outside the known strips at %s" % missing[:5])
    return tex["L"], tex["R"]
