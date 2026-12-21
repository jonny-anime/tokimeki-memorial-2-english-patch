"""Bo-Taoshi (Disc 1 module 60331; copies on other discs found by content):
Japanese drawn into 4-bit textures. The instruction board (r60569:1384 ...
r60577:416) is an atlas like the 100 m dash's and is not done here.

  results()  r60621:624 勝利 / 敗北 -> VICTORY / DEFEAT; r60622:392 引き分け -> DRAW
             (3-px index 1 outline, 0xF rim, striped fill; tools/art/dash.py)
  setup()    r60581:792 the team-setup sheet: tactic names (index 8, shadow 4,
             transparent background), their two-character abbreviations (index 8
             in 0xA boxes), the stats 力 / 素早さ / 耐久力 (8, shadow 3) and the
             view buttons 全体表示 / 個人表示 (fill 0xA, outline 7)."""
import numpy as np
from .festival import bold, small, centred, put
from .common import outline
from .dash import _word

# (row of the 9-px label, name box x0-x1, abbreviation box x0-x1, name, abbreviation)
TACTICS = [(0, (2, 41), (42, 62), "Breach", "BRE"),       # 守備崩し / 守崩
           (16, (2, 41), (42, 63), "Charge", "CHG"),      # 突撃
           (32, (2, 41), (43, 63), "Flank", "FLK"),       # 回り込み / 回込
           (48, (2, 41), (42, 63), "Block", "BLK"),       # 迎撃
           (64, (2, 41), (42, 62), "Zone D", "ZON"),      # 区域防御 / 区防
           (80, (2, 41), (46, 59), "Wall", "WAL"),        # 壁
           (96, (2, 41), (43, 63), "Pole", "POL")]        # 旗持ち / 旗持
STATS = [(0, (64, 80), "Pow", 5),                         # 力
         (0, (84, 116), "Speed", 6),                      # 素早さ
         (16, (64, 98), "Stamina", 5)]         # the icon at x 99 stays                   # 耐久力
VIEWS = [(35, "Team"), (51, "Solo")]                      # 全体表示 / 個人表示 (x 66-102)


def results(px, key):
    out = np.zeros_like(px)
    if key == "r60621:624":
        _word(px, out, "VICTORY", 0, height=34, stretch=True)
        _word(px, out, "DEFEAT", 64, height=34, stretch=True)
    else:
        _word(px, out, "DRAW", 0)
    return out


def _shadowed(px, m, box, fill, shade):
    g = centred(px, m, box)
    px[np.roll(np.roll(g, 1, 0), 1, 1) & ~g] = shade
    px[g] = fill


def setup(px):
    px = px.copy()
    for y, (n0, n1), (a0, a1), name, abbr in TACTICS:
        px[y:y + 10, n0:n1] = 0                       # the name: transparent around it
        _shadowed(px, small(name), (n0, y, n1, y + 10), 0x8, 0x4)
        inner = px[y + 1:y + 9, a0 + 1:a1 - 1]        # the abbreviation box keeps its frame
        inner[inner == 0x8] = 0xA
        m = small(abbr)
        g = centred(px, m, (a0, y, a1, y + 10))
        px[g] = 0x8
    px[0:10, 64:128] = 0                              # 力 素早さ row, gaps included
    for y, (x0, x1), text, pitch in STATS:
        px[y:y + 10, x0:x1] = 0
        _shadowed(px, small(text, pitch), (x0, y, x1, y + 10), 0x8, 0x3)
    for y, text in VIEWS:
        px[y:y + 10, 64:104] = 0
        m = small(text)
        g = centred(px, m, (64, y, 104, y + 10))
        px[outline(g) & ~g] = 0x7
        px[g] = 0xA
    return px
