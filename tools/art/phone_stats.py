"""Phone book (OV1, Discs 2-5): the girls' status table that Takumi shows.
Its header 文系 理系 芸術 運動 雑学 is baked into the notebook background,
an 8-bit strip of four 128x128 image records drawn twice (one per binder
page; Disc 2 r23380:440 r23381:1900 r23382:496 r23382:1308 and r23384:916
r23385:772 r23385:1388 r23386:128). Both strips put the labels at the same
place: rows 8-21, columns between the dividers at x 222-262, 265-306,
309-350, 353-394 and 397-439 of the 512-px strip. The kanji are white
(0xE3) with a black outline (0x01) and some shading on flat paper (0xD8).
The English (the main screen's names) is drawn the same way: font_en
letters in 0xE3, 1-px 0x01 outline, centred in each column."""
import numpy as np
from .common import letters, outline

PAPER, FILL, LINE = 0xD8, 0xE3, 0x01
ROWS = (7, 22)                                   # cleared rows (exclusive end)
COLUMNS = [((222, 263), "Lit."), ((265, 307), "Sci."), ((309, 351), "Art"),
           ((353, 395), "Sports"), ((397, 440), "Trivia")]


def apply_strip(px):
    """px: the 512-px-wide strip (4 records side by side, 128 rows)."""
    px = px.copy()
    y0, y1 = ROWS
    for (x0, x1), text in COLUMNS:
        px[y0:y1, x0:x1] = PAPER
        w = 6 * len(text) - 1
        assert w + 2 <= x1 - x0, text
        g = letters(text, 0, 0, 11, w)
        rows = np.where(g.any(1))[0]
        g = g[rows.min():rows.max() + 1]
        h = g.shape[0]
        top = y0 + (y1 - y0 - h) // 2
        left = x0 + (x1 - x0 - w) // 2
        m = np.zeros(px.shape, bool)
        m[top:top + h, left:left + w] = g
        px[outline(m)] = LINE
        px[m] = FILL
    return px


def apply(pieces):
    """pieces: the four 128x128 records of one strip, left to right ->
    the four edited records."""
    out = apply_strip(np.hstack(pieces))
    return [out[:, 128 * i:128 * (i + 1)] for i in range(4)]
