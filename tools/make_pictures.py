"""Rebuild the English pictures in pictures/ from your own discs.

The PNGs in pictures/ are what the patch builder uses (pictures/pictures.json);
this script shows how each was made and can make them again: it reads the
original Japanese picture from the disc image, applies the edit in
tools/art/ and writes the PNG (keeping the palette of an existing PNG, else
a grey ramp; only the indices matter to the game).

usage:
  python tools/make_pictures.py --disc1 "Disc 1.bin" --disc2 "Disc 2.bin" [--check] [--only NAME ...]
--check compares with the PNGs in pictures/ instead of writing them.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_scripts as X  # noqa: E402
import pictures  # noqa: E402
from art import botaoshi, dash, dash_board, date_tiles, festival, file_select, name_buttons, phone_stats, stat_labels, title_menu  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pictures")


def recipes(get):
    def board(memo={}):
        if "b" not in memo:
            memo["b"] = dash_board.apply(get(1, "r59362:824", 128, 8), get(1, "r59365:1384", 128, 8))
        return memo["b"]

    """{png name: function() -> indices}; get(disc, chunk) reads an original."""
    def stats():
        return stat_labels.apply(get(2, "966:1472"))

    def hands():
        ja = get(2, "966:1472")
        return date_tiles.apply(stat_labels.with_record(get(2, "r11403:516"), ja, stat_labels.apply(ja)))

    def title(side):
        return lambda: title_menu.apply(get(2, "728:1988"), get(2, "730:1820"))[side]

    def phone(strip, i):
        names = {"a": ["r23380:440", "r23381:1900", "r23382:496", "r23382:1308"],
                 "b": ["r23384:916", "r23385:772", "r23385:1388", "r23386:128"]}[strip]
        return lambda: phone_stats.apply([get(2, n, 128, 8) for n in names])[i]

    return {
        "name_buttons.png": lambda: name_buttons.apply(get(1, "s2067:952")),
        "name_buttons_packet.png": lambda: name_buttons.apply(get(1, "73751:1416")),
        "main_stats.png": stats,
        "main_stats_hands.png": hands,
        "file_select_date.png": lambda: file_select.buttons(file_select.date_box(get(2, "968:1440")), file_select.NEW_LOAD),
        "file_select_copy.png": lambda: file_select.buttons(get(2, "967:1880"), file_select.COPY_ERASE),
        "file_select_save.png": lambda: file_select.buttons(get(2, "s966:152"), file_select.SAVE),
        "file_select_rebuild.png": lambda: file_select.buttons(get(2, "969:360"), file_select.REBUILD),
        "title_menu_left.png": title(0),
        "title_menu_right.png": title(1),
        "phone_stats_a1.png": phone("a", 1),
        "phone_stats_a2.png": phone("a", 2),
        "phone_stats_a3.png": phone("a", 3),
        "phone_stats_b1.png": phone("b", 1),
        "phone_stats_b2.png": phone("b", 2),
        "phone_stats_b3.png": phone("b", 3),
        "katanuki_names_1.png": lambda: festival.names(get(1, "r61266:740"), "r61266:740"),
        "katanuki_names_2.png": lambda: festival.names(get(1, "r61267:552"), "r61267:552"),
        "katanuki_names_3.png": lambda: festival.names(get(1, "r61268:168"), "r61268:168"),
        "katanuki_gauge.png": lambda: festival.gauge(get(1, "r61268:2016")),
        "katanuki_stamp.png": lambda: festival.stamp(get(1, "r61270:484")),
        "katanuki_result.png": lambda: festival.big(get(1, "r61270:1744"), "r61270:1744"),
        "katanuki_timeup.png": lambda: festival.big(get(1, "r61272:1964"), "r61272:1964"),
        "katanuki_shout.png": lambda: festival.shout(get(1, "r61430:896")),
        "goldfish_results.png": lambda: festival.results(get(1, "s62269:348")),
        "goldfish_counter.png": lambda: festival.counter(get(1, "s62270:372")),
        "dash_places_12.png": lambda: dash.places(get(1, "r59359:432"), "r59359:432"),
        "dash_places_34.png": lambda: dash.places(get(1, "r59359:1832"), "r59359:1832"),
        "dash_verdicts.png": lambda: dash.verdicts(get(1, "r59360:1436")),
        "dash_ready.png": lambda: dash.bubbles(get(1, "r59349:752"), "r59349:752"),
        "dash_set.png": lambda: dash.bubbles(get(1, "r59353:4"), "r59353:4"),
        "dash_back.png": lambda: dash.back(get(1, "r59371:224", 128, 8)),
        "dash_board_L.png": lambda: board()[0],
        "dash_board_R.png": lambda: board()[1],
        "botaoshi_results.png": lambda: botaoshi.results(get(1, "r60621:624"), "r60621:624"),
        "botaoshi_draw.png": lambda: botaoshi.results(get(1, "r60622:392"), "r60622:392"),
        "botaoshi_setup.png": lambda: botaoshi.setup(get(1, "r60581:792")),
    }


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--disc1")
    ap.add_argument("--disc2")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args(argv)
    paths = {1: a.disc1, 2: a.disc2}
    data, cache = {}, {}

    def get(disc, name, width=64, bpp=4):
        if not paths[disc]:
            raise LookupError("needs --disc%d" % disc)
        if disc not in data:
            data[disc] = X.read_user_data(paths[disc])
        if (disc, name) not in cache:
            c = pictures._chunk_at(data[disc], name)
            cache[disc, name] = pictures.pixels(c, width, bpp)
        return cache[disc, name].copy()

    bad = 0
    for png, make in recipes(get).items():
        if a.only and png not in a.only:
            continue
        try:
            px = make()
        except LookupError as e:
            print("%-26s skipped (%s)" % (png, e))
            continue
        dst = os.path.join(OUT, png)
        if a.check:
            old = np.array(Image.open(dst)) if os.path.exists(dst) else None
            same = old is not None and old.shape == px.shape and (old == px).all()
            n = "missing" if old is None else "same" if same else "%d pixels differ" % int((old != px).sum())
            print("%-26s %s" % (png, n))
            bad += not same
            continue
        im = Image.fromarray(px.astype(np.uint8), "P")
        im.putpalette(Image.open(dst).getpalette() if os.path.exists(dst)
                      else [v * 17 for v in range(16) for _ in range(3)] if px.max() < 16
                      else [v for v in range(256) for _ in range(3)])
        im.save(dst)
        print("%-26s written" % png)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
