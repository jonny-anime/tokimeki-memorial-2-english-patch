"""Menu and system text in the game's code (not in scene scripts).

Plain Shift-JIS, NUL-terminated strings in the EXE, the main engine and the
8 code overlays (docs/game-internals.md section 13). A string is taken when

  * it starts on a 4-byte boundary and its NUL is followed by zero padding
    to the next one (strings in these files always are; code and data that
    happen to look like text usually are not), and
  * the code points at it: a u32 pointer, or a lui + addiu/ori pair, or it
    is one of a run of 4 or more such strings at a constant stride (tables
    indexed by number: the phone book, the date places in the phone module).
    When every entry of such a table is padded to the same width, the game
    draws exactly that many cells (verified, experiment 11: the phone book
    showed garbage after a shorter name and cut a longer one), so English
    is padded to it and may not exceed it.

Place names in scene scripts (the label shown when you're somewhere) are
records in the script's data area: scene_places().

Verified on screen (experiments 9, 10): such strings are drawn by the normal
text routine, so English letter pairs work in them. They are replaced in
place: the English must fit the string's field (its bytes, NUL and padding).
"""
import collections
import hashlib
import itertools
import re
import struct

import cdimage
import glyphpatch
import overlays as OV

SJ = rb"(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc])"
STR = re.compile(rb"(?:" + SJ + rb"|[\x20-\x7e]|\n|\x08[0-9]){1,160}\x00")
# 0x08 + digit: the text window's colour change ("{c3}" in the translation
# files; seen in the disc-change and memory-card messages)
COLOR = re.compile("\x08([0-9])")
# memory-card file titles in the EXE (shown by the console's card manager,
# which needs full-width Shift-JIS): never translated
EXE_TITLES = (0x80015C18, 0x80015D18)
ENGINE_ADDR, ENGINE_SIZE = 0x800C0000, 0x60000
ENGINE_SECTOR = {"SLPM_863.55": 2252}            # Disc 1; the others: 1559
EXE_BASE = 0x80015800
# The name-entry screen's module (Disc 1, tools/namepatch.py): only its
# prompts and messages. The kana rows, symbol list and kanji rows between
# them are the input grids, which namepatch / evsname rewrite.
NAME_MODULE = {"SLPM_863.55": (2038 * 2048, 0x800C0000, 0xE000)}
NAME_TEXT = [(0x800C0188, 0x800C0248),      # name, birthday and blood-type prompts
             (0x800C2170, 0x800C2908)]      # memory card, E.V.S. and girl-name messages
# The E.V.S. ("SOUND ROOM") module (Disc 1, tools/evsgrid.py): stored with
# every byte +0x64 and the first byte dropped. Only its messages: it also
# holds the reading grid, the kana pieces it builds voiced nicknames from
# and a list of words refused as names, which must stay as they are.
# The childhood engine (Disc 1, the prologue's scenes; also loaded at
# 0x800C0000): only its speech mark 「, the rest is digit tiles and data.
CHILD_MODULE = {"SLPM_863.55": (35248 * 2048, 0x800C0000, 0x2BC00)}
CHILD_TEXT = [(0x800C021C, 0x800C0220)]
# The graduation-day event module (Disc 1, sectors 8967-8973, loaded at
# 0x801811E0): the subtitles of the song in the ending without a partner,
# 18 lines reached through a table of (start frame, end frame, pointer) at
# 0x801843A0. Only those lines.
GRAD_MODULE = {"SLPM_863.55": (8967 * 2048, 0x801811E0, 7 * 2048)}
GRAD_TEXT = [(0x80181430, 0x801815F8)]
# The opening (first day, Discs 1 and 2): an event module whose first strings
# are the hero's lines, typed out piece by piece by engine 0x800EC9A0 (text
# grid from column 4, a new line after column 24). Taken: offsets 8-0x5C
# (あれから７年 / か… / 帰ってきたんだなぁ。 / あっ、ひびきの高校だ。); the 「
# before them (offset 4) stays, as do the pieces that are only dots.
OPEN_MODULE = {"SLPM_863.55": (31936 * 2048, 0x801811E0, 0x1000),
               "SLPM_863.56": (266524 * 2048, 0x80181228, 0x1000)}
OPEN_TEXT = (8, 0x5C)
# The Extras ("OMAKE ROOM") screens and the minigames they start (Disc 1; each
# is a module loaded at 0x800C0000 through the table at sector 541). Sizes of
# the first four are not in the EXE's table: taken from where their code and
# pointer tables end on the disc.
EXTRA_MODULES = {"SLPM_863.55": [
    ("OMAKE", 63825 * 2048, 0x800C0000, 28 * 2048),      # the Extras menu
    ("ALBUM", 71655 * 2048, 0x800C0000, 32 * 2048),      # album data: messages, names
    ("ENDLIST", 134899 * 2048, 0x800C0000, 56 * 2048),   # the list of endings
    ("EVENTS", 73672 * 2048, 0x800C0000, 76 * 2048)]}    # event titles
# The memory card check at boot (resource table entry 0, sector 543 on all
# five discs, loaded at 0x800C0000; its code and data end at 0x25FD).
CARDCHK = ("CARDCHK", 543 * 2048, 0x800C0000, 0x2600)
# The block the boot code loads from sector 541 to 0x80010800 (the resource
# table is in it): the disc names the disc-change messages put together
# ("【ＤＩＳＣ　２】", "【アペンドディスク　３】"), pointed at from the EXE only.
BOOT = ("BOOT", 541 * 2048, 0x80010800, 0x1000)
# Not taken yet: the minigame modules at sectors 60331 and 62927.
# The two festival minigame modules (resource table entries 107 and 103,
# loaded at 0x800C0000; Discs 1, 2 and 4): a copy of the {char:NN} name table
# (rewritten by tools/strpack.py), the result screen, and in entry 107 the
# die-cutting shapes' hints. The scripts inside them are tools/minigames.py's.
FESTA_MODULES = {"SLPM_863.55": [("FESTA1", 60955, 42), ("FESTA2", 62106, 58)],
                 "SLPM_863.56": [("FESTA1", 291616, 42), ("FESTA2", 292767, 58)],
                 "SLPM_863.58": [("FESTA1", 293283, 42), ("FESTA2", 294434, 58)]}
# The cavalry battle (騎馬戦) module: resource table entry 105 (offset 0x348),
# loaded at 0x800C0000, Discs 2 and 4 (same layout on both). Instructions,
# formation names, the girls' lines (pointer tables at 0x800E6910-0x800E6B10),
# stat labels, team colours, names. Drawn with the EXE's text routines.
# Left alone: number templates (１０, 　０) and a stray "ァ\n".
KIBA_MODULE = {"SLPM_863.56": 288790, "SLPM_863.58": 290457}
KIBA_SIZE = 0x30000
KIBA_SKIP = {0x800C2470, 0x800E6D10, 0x800E16D8}
# Culture festival stage shows: the shows' subtitles, drawn with the EXE's
# text routines. (name, sector, load address, size, text start, text end)
# Disc 2: the period play 親子連れ狐 and the science club's robot; Disc 3: the
# fairy tale シンジテラ (resource table entries 0x3E0 and 0x400, loaded at
# 0x800C0000). The brass band announcement is a file loaded at 0x801031D0
# (entry 0x300) whose code draws it through the stage module's window.
STAGE_MODULES = {
    "SLPM_863.56": [("STAGE1", 275126, 0x800C0000, 0x5F000, 0x800C1000, 0x800C1200),
                    ("STAGE2", 275510, 0x800C0000, 0xB3000, 0x80146500, 0x80146800),
                    ("BRASS", 276327, 0x801031D0, 0x90800, 0x801039F8, 0x80103A48)],
    "SLPM_863.57": [("STAGE3", 279453, 0x800C0000, 0xDD000, 0x80130600, 0x80130780),
                    ("BRASS", 279902, 0x801031D0, 0x90800, 0x801039F8, 0x80103A48)]}
STAGE_NAMES = {"STAGE1", "STAGE2", "STAGE3", "BRASS"}
# Pole-toppling (棒倒し): resource table entry at offset 0x350, loaded at
# 0x800C0000 (Disc 2 sector 291004, Disc 4 292671; Disc 1 60331 has the same
# tables 0x14 bytes lower). Its text sits in fixed-size records (zero-padded,
# one line each) indexed by number, so it is written in place, record by
# record. A unit is what the game shows together: a scouting report (2 lines),
# a formation's description (3 lines), a help page (2-8 lines, the counts are
# the game's own table at 0x800D56C4; an empty line is a gap). Units of more
# than one line are one menus.json entry, lines joined with \n, and the
# English must have the same number of lines, each fitting its record.
# (first record, record size, line counts of the units)
BO_MODULE = {"SLPM_863.55": (60331, -0x14), "SLPM_863.56": (291004, 0),
             "SLPM_863.58": (292671, 0)}
BO_SIZE = 119 * 2048
BO_TABLES = [
    (0x800D3340, 21, [2] * 7),            # Takumi's scouting reports
    (0x800D3468, 21, [2] * 8),            # Junichiro's
    (0x800D3D70, 51, [1] * 19),           # prompts, button help, order names
    (0x800D413C, 19, [1] * 30),           # formation names
    (0x800D4378, 47, [3] * 30),           # formation descriptions
    (0x800D5400, 47, [1] * 15),           # help menu
    (0x800D56D8, 47, [2, 3, 3, 2, 2, 3, 2, 3, 5, 8]),   # help pages
    (0x800D5E38, 19, [1] * 6),            # after a match
]


def bo_units(D, B, shift):
    """[(record offsets in D, record size, Japanese lines)] of the pole-toppling
    module bytes D (loaded at B); units whose lines are all empty are left out."""
    out = []
    for start, size, groups in BO_TABLES:
        p = start - B + shift
        for n in groups:
            recs = [p + size * k for k in range(n)]
            lines = [D[r:r + size].split(b"\0")[0].decode("cp932") for r in recs]
            if any(lines):
                out.append((recs, size, lines))
            p += size * n
    return out


# The bancho battle module (resource table entry 102 on Discs 2-5, loaded at
# 0x800C0000; 97 sectors, then a pBAV sound bank). Its own text: move, spell
# and name labels stored as "0<text>0" (the 0s centre the text in the battle
# window: seen on screen, 0ブリザゴ0 shown as 9 blank cells + ブリザゴ), item
# names, the girls' cheer lines, battle messages. An ASCII P stands for the
# hero's name (P「…, Pが負けた): {P} in the translation files. Every string is
# reached by a pointer or lui + addiu. docs/game-internals.md section 18.
BANCHO_MODULE = {"SLPM_863.56": 276616, "SLPM_863.57": 280191,
                 "SLPM_863.58": 278028, "SLPM_863.59": 275218}
BANCHO_SIZE = 97 * 2048
BANCHO_SKIP = {0x800C01C8}          # "Ｏ沢　": the debug menu's default hero name
# Each fight also loads an encounter package (code, data, the fight's own
# lines, then sound) to 0x80164000 from an archive after the module. The
# packages start with u32 id, u32 n, then n x (u32 pointer, u32 value); their
# lines are reached through pointer words in message records near the end of
# the package's data (seen in a save state: record 0x80170B30 -> 0x801640B0).
BPKG_ADDR = 0x80164000
BPKG_SCAN = 9000                    # sectors searched after the module
BPKG_MAX = 200                      # sectors of a package searched for text
BANCHO_STR = re.compile(rb"(0?)((?:" + SJ + rb"|\n|P)+)\1\x00")
# The hints: records of 3 lines x 47 bytes (text + NUL, zero-padded), read as
# base + 141 * n + 47 * line into a 24 x 3 window (FESTA1 0x800C5D5C, Disc 1).
HINT_LINE, HINT_LINES = 47, 3


def festa_hints(D, B, refs):
    """[(module offset, text, bytes, field)] of the hint lines in FESTA1 bytes
    D, found as the referenced address where records of 141 bytes all open
    with 「 (Disc 1: 0x800D38B0; Discs 2 and 4: 0x800D38E0)."""
    rec = HINT_LINE * HINT_LINES
    for t in sorted(refs):
        o, n = t - B, 0
        while D[o + rec * n:o + rec * n + 2] == "「".encode("cp932"):
            n += 1
        if n < 4:
            continue
        out = []
        for k in range(n * HINT_LINES):
            f = o + HINT_LINE * k
            s = D[f:f + HINT_LINE].split(b"\0")[0]
            if s:
                out.append((f, s.decode("cp932"), len(s), HINT_LINE))
        return out
    return []


def _plain_japanese(t):
    """Two or more characters, all kana, kanji or full-width: what the Extras
    modules' labels look like. Keeps code and data that pass for a string out."""
    return len(t) >= 2 and all("\u3000" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" or
                               "\uff00" <= c <= "\uffef" or c in "\n…‥『』「」・！？○×△□" for c in t)
EVS_MODULE = {"SLPM_863.55": (1505 * 2048, 0x800C0000, 96 * 2048 - 1)}
EVS_TEXT = [(0x800C02E0, 0x800C03BC),       # button patterns, names
            (0x800C0488, 0x800C0B00),       # labels, memory card messages, girl names
            (0x800C17A0, 0x800C1DBC),       # E.V.S. data messages
            (0x800E6900, 0x800E6910)]       # "の読み方" after the name


class UIString:
    def __init__(self, module, off, addr, ja, size, field):
        self.module, self.off, self.addr = module, off, addr
        self.ja, self.size, self.field = ja, size, field   # bytes of text; bytes available incl. NUL
        self.count_off = None      # scene place records: disc offset of the character count
        self.cells = None          # fixed-width tables: the game draws exactly this many cells
        self.obf = 0               # added to every byte written (the EVS module is stored +0x64)
        self.wrap = b""            # written before and after the text (the battle module's "0")
        self.records = None        # fixed-size records, one per line (pole-toppling)

    @property
    def max_bytes(self):
        n = self.field - 1 - 2 * len(self.wrap)
        return min(n, 2 * self.cells) if self.cells else n

    @property
    def text(self):
        """The Japanese without its full-width-space padding (what translators see)."""
        return self.ja.rstrip("\u3000")

    @property
    def id(self):
        """Same text, same id, whatever its padding or place. The battle
        module's strings get ids of their own: its fields are small and fixed,
        while the same names elsewhere sit in tables the builder repacks."""
        battle = self.module == "BANCHO" or self.module.startswith("BPKG")
        key = ("BANCHO:" if battle else "") + self.text
        return "ui-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]

    @property
    def where(self):
        return "%s@%08x" % (self.module, self.addr)


def modules(data, path):
    """[(name, byte offset in disc data, RAM address, size)]."""
    with open(path, "rb") as f:
        name, lba, size = glyphpatch.find_exe(f)
        exe = cdimage.read_user_data(f, lba, -(-size // 2048))
    tsize = struct.unpack_from("<I", exe, 0x1C)[0]
    mods = [("EXE", lba * 2048 + 0x800, EXE_BASE, tsize)]
    mods.append(("ENGINE", ENGINE_SECTOR.get(name, 1559) * 2048, ENGINE_ADDR, ENGINE_SIZE))
    for ov in OV.find(data, exe):
        mods.append(("OV%d" % ov.index, ov.start, OV.SLOT_ADDR, ov.size))
    if name in NAME_MODULE:
        mods.append(("NAME",) + NAME_MODULE[name])
    if name in EVS_MODULE:
        mods.append(("EVS",) + EVS_MODULE[name])
    if name in CHILD_MODULE:
        mods.append(("CHILD",) + CHILD_MODULE[name])
    if name in GRAD_MODULE:
        mods.append(("GRAD",) + GRAD_MODULE[name])
    if name in OPEN_MODULE:
        mods.append(("OPENING",) + OPEN_MODULE[name])
    mods += EXTRA_MODULES.get(name, [])
    mods += [CARDCHK, BOOT]
    mods += [(m, sec * 2048, 0x800C0000, n * 2048) for m, sec, n in FESTA_MODULES.get(name, [])]
    for m, sec, base, size, lo, hi in STAGE_MODULES.get(name, []):
        mods.append((m, sec * 2048, base, size))
    if name in BO_MODULE:
        mods.append(("BOTAOSHI", BO_MODULE[name][0] * 2048, 0x800C0000, BO_SIZE))
    if name in KIBA_MODULE:
        mods.append(("KIBA", KIBA_MODULE[name] * 2048, 0x800C0000, KIBA_SIZE))
    if name in BANCHO_MODULE:
        mods.append(("BANCHO", BANCHO_MODULE[name] * 2048, 0x800C0000, BANCHO_SIZE))
        mods += battle_packages(data, BANCHO_MODULE[name] + BANCHO_SIZE // 2048)
    return mods


def battle_packages(data, start):
    """The bancho fights' encounter packages: [("BPKG<id>", offset, address, size)]."""
    found = []
    for sec in range(start, min(start + BPKG_SCAN, len(data) // 2048)):
        o = sec * 2048
        pid, n = struct.unpack_from("<II", data, o)
        if not (90 <= pid <= 200 and 1 <= n <= 16):
            continue
        ptrs = [struct.unpack_from("<I", data, o + 8 + 8 * k)[0] for k in range(n)]
        if all(p == 0 or BPKG_ADDR + 0x80 <= p < 0x80200000 for p in ptrs) and any(ptrs):
            found.append((sec, pid))
    out = []
    for i, (sec, pid) in enumerate(found):
        end = found[i + 1][0] if i + 1 < len(found) else sec + BPKG_MAX
        out.append(("BPKG%d" % pid, sec * 2048, BPKG_ADDR, min(end - sec, BPKG_MAX) * 2048))
    return out


def _refs(D, B):
    n = len(D) // 4
    W = struct.unpack_from("<%dI" % n, D, 0)
    out = collections.Counter(w for w in W if B <= w < B + len(D))
    hi = {}
    for i, w in enumerate(W):
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 0xF:
            hi[rt] = (imm << 16, i)
        elif op in (9, 0xD) and rs in hi and i - hi[rs][1] <= 24:
            v = (hi[rs][0] + ((imm - 0x10000) if op == 9 and imm & 0x8000 else imm)) & 0xFFFFFFFF
            if B <= v < B + len(D):
                out[v] += 1
    return out


def _candidates(D, B, refs=None):
    """Aligned, zero-padded Shift-JIS strings in module bytes D loaded at B;
    with refs, also packed ones (any alignment, right after another string's
    NUL) that the code points at directly: their field is just text + NUL
    (the file-select prompts, "ロードを実行\nしますか？", are such)."""
    for m in STR.finditer(D):
        s, st = m.group()[:-1], m.start()
        e = m.end()
        field_end = (e + 3) & ~3
        if st % 4 or D[e:field_end].strip(b"\0"):
            if refs is None or not refs.get(B + st) or (st and D[st - 1] != 0):
                continue
            field_end = e                  # packed: no padding to use
        elif st and D[st - 1] != 0 and not B <= struct.unpack_from("<I", D, st - 4)[0] < B + len(D):
            continue                       # not after zero padding or a pointer: inside other data
        try:
            t = COLOR.sub(r"{c\1}", s.decode("cp932"))
        except UnicodeDecodeError:
            continue
        bare = re.sub(r"\{c[0-9]\}", "", t)
        if not any(ord(c) > 0x3000 for c in bare) or any(c.isascii() and c not in " \n" for c in bare):
            continue                       # no Japanese, or printf-style ASCII inside
        yield st, t, len(s), field_end - st


def _bancho_candidates(D, B, refs):
    """The battle module's strings: (start, text, bytes of text, field, wrap)."""
    for m in BANCHO_STR.finditer(D):
        st, e = m.start(), m.end()
        if st % 4 or not refs.get(B + st) or B + st in BANCHO_SKIP:
            continue
        field_end = (e + 3) & ~3
        if D[e:field_end].strip(b"\0"):
            field_end = e
        try:
            t = m.group(2).decode("cp932")
        except UnicodeDecodeError:
            continue
        bare = t.replace("P", "")
        if not (_plain_japanese(bare) or m.group(1) and _plain_japanese(bare * 2)):
            continue                       # (a wrapped label may be one character: 0純0)
        yield st, t.replace("P", "{P}"), len(m.group(2)), field_end - st, m.group(1)


def scan(data, path):
    """Strings the code points at, plus tables: runs of 4 or more strings at a
    constant stride (name lists indexed by number, e.g. the phone book)."""
    out = []
    for name, off, B, size in modules(data, path):
        shift, obf = 0, 0
        if name == "EVS":                  # module byte i is disc byte i + 1, stored + 0x64
            D = bytes((b - 0x64) & 0xFF for b in data[off + 1:off + 1 + size])
            shift, obf = 1, 0x64
        else:
            D = data[off:off + size]
        refs = _refs(D[:len(D) // 4 * 4], B)
        if name == "BOTAOSHI":
            shift = next(v[1] for v in BO_MODULE.values() if v[0] * 2048 == off)
            for recs, size, lines in bo_units(D, B, shift):
                u = UIString(name, off + recs[0], B + recs[0], "\n".join(lines),
                             len(lines[0].encode("cp932")), size)
                u.records = [off + r for r in recs]
                out.append(u)
            for st, t, n, f in _candidates(D, B, refs):     # ＨＰ： (pointed at)
                if refs.get(B + st) and B + st < 0x800C1000:
                    out.append(UIString(name, off + st, B + st, t, n, f))
            continue
        if name == "BANCHO" or name.startswith("BPKG"):
            for st, t, n, f, wrap in _bancho_candidates(D, B, refs):
                u = UIString(name, off + st, B + st, t, n, f)
                u.wrap = wrap
                out.append(u)
            continue
        cand = list(_candidates(D, B, refs))
        if name == "EVS":
            cand = [c for c in cand if any(lo <= B + c[0] < hi for lo, hi in EVS_TEXT)]
        if name == "CHILD":
            cand = [c for c in cand if any(lo <= B + c[0] < hi for lo, hi in CHILD_TEXT)]
        if name == "NAME":
            cand = [c for c in cand if any(lo <= B + c[0] < hi for lo, hi in NAME_TEXT)]
        if name == "GRAD":
            cand = [c for c in cand if any(lo <= B + c[0] < hi for lo, hi in GRAD_TEXT)]
        if name in STAGE_NAMES:
            lo, hi = next((l, h) for v in STAGE_MODULES.values() for m, sec, b, size, l, h in v if m == name)
            cand = [c for c in cand if lo <= B + c[0] < hi]
        if name == "KIBA":
            cand = [c for c in cand if B + c[0] not in KIBA_SKIP]
        if name == "OPENING":
            cand = [c for c in cand if OPEN_TEXT[0] <= c[0] < OPEN_TEXT[1]]
        if name == "CARDCHK" or any(name == m[0] for v in EXTRA_MODULES.values() for m in v):
            cand = [c for c in cand if _plain_japanese(c[1])]
        hints = []
        if name.startswith("FESTA"):
            cand = [c for c in cand if _plain_japanese(c[1])]
            hints = festa_hints(D, B, refs) if name == "FESTA1" else []
            if hints:
                lo, hi = hints[0][0], hints[-1][0] + HINT_LINE
                cand = [c for c in cand if not lo <= c[0] < hi]
        if name == "BOOT":
            cand = [c for c in cand if c[1].startswith("【") and c[1].endswith("】")]
            refs = {B + c[0]: 1 for c in cand}
        take = {st for st, t, n, f in cand if refs.get(B + st)}
        starts = [st for st, t, n, f in cand]
        texts = {st: t for st, t, n, f in cand}
        fixed = {}
        i = 0
        while i < len(starts) - 3:          # constant-stride runs
            d = starts[i + 1] - starts[i]
            j = i + 1
            while j + 1 < len(starts) and starts[j + 1] - starts[j] == d:
                j += 1
            if j - i + 1 >= 4 and d <= 64:
                take.update(starts[i:j + 1])
                # consecutive entries padded with full-width spaces to the same
                # width (3 or more; a run can take in the first entry of the next
                # table): the game draws that many cells
                for _, grp in itertools.groupby(starts[i:j + 1], key=lambda st: len(texts[st])):
                    grp = list(grp)
                    if len(grp) >= 3 and any("\u3000" in texts[st] for st in grp) and \
                            all(len(texts[st].encode("cp932")) == 2 * len(texts[st]) for st in grp):
                        for st in grp:
                            fixed[st] = len(texts[st])
            i = j if j > i + 1 else i + 1
        take.update(h[0] for h in hints)
        for st, t, n, f in cand + hints:
            if st not in take:
                continue
            if name == "EXE" and EXE_TITLES[0] <= B + st < EXE_TITLES[1]:
                continue                   # memory-card file titles: leave alone
            u = UIString(name, off + shift + st, B + st, t, n, f)
            u.cells = fixed.get(st)
            u.obf = obf
            out.append(u)
    return out


def scene_places(data, blocks):
    """Place names in scene-script data (docs/game-internals.md section 13.2).
    The third u16 at +0x22 of the block header is the offset of a table of
    32-byte records (2-byte aligned) ending with u16 0xFFFF:

        u16 id, u8 background, u8 number of characters, 28-byte Shift-JIS name

    Records whose character count doesn't match their name are skipped.
    Returns UIStrings whose module is "SCENE:<block key>"; .count_off is the
    disc offset of the character count (rewritten with the number of cells
    drawn)."""
    out = []
    for b in blocks:
        code = struct.unpack_from("<H", data, b.off + 4)[0]
        r = struct.unpack_from("<H", data, b.off + 0x26)[0]
        if not 0x30 <= r < code:
            continue
        while r + 32 <= code and data[b.off + r:b.off + r + 2] != b"\xff\xff":
            p = b.off + r
            t = data[p + 4:p + 32].rstrip(b"\0")
            ok = len(t) >= 2 and b"\0" not in t and len(t) % 2 == 0 and data[p + 3] == len(t) // 2
            if ok:
                try:
                    txt = t.decode("cp932")
                except UnicodeDecodeError:
                    ok = False
            if ok and len(txt) == len(t) // 2 and all(ord(c) > 0x3000 for c in txt) and txt.strip("\u3000"):
                u = UIString("SCENE:" + b.key, p + 4, r + 4, txt, len(t), 28)
                u.count_off = p + 3
                out.append(u)
            r += 32
    return out


def encode_records(text, ja, size, n):
    """English for a unit of n fixed-size records -> [bytes] (one per line,
    no NUL). Raises ValueError when the line count differs or a line is too
    long for its record."""
    lines = text.split("\n")
    if len(lines) != n:
        raise ValueError("needs %d lines (\\n), has %d" % (n, len(lines)))
    jl = ja.split("\n")
    out = []
    for k, line in enumerate(lines):
        b = encode(line, jl[k] if k < len(jl) else "") if line else b""
        if len(b) > size - 1:
            raise ValueError("line %d takes %d bytes, at most %d fit" % (k + 1, len(b), size - 1))
        out.append(b)
    return out


def encode(text, ja, cells=None):
    """English (font_en charset; other characters full-width) -> bytes, no NUL.
    Padded with blank cells to `cells` cells (fixed-width tables: the game
    draws that many cells whatever the NUL), or, for a Japanese field padded
    with full-width spaces, to its width."""
    import font_en
    if text == "{none}":                 # an empty string (e.g. a dropped honorific)
        return b""
    out, pend = bytearray(), []

    def flush():
        if pend:
            out.extend(font_en.pair_code(pend[0], pend[1] if len(pend) > 1 else " "))
            pend.clear()
    raw_lead = any(line.startswith(" ") for line in ja.split("\n"))
    text = re.sub(r"\{c([0-9])\}", lambda m: "\x01" + m.group(1), text)
    line_start = True
    for ch in text.replace("{P}", "\x00"):
        if ch == "\x01":                  # {cN}: colour change, 0x08 + digit
            flush()
            out += b"\x08"
            continue
        if out[-1:] == b"\x08" and ch.isdigit():
            out += ch.encode()
            continue
        if raw_lead and line_start and ch == " ":
            out += b" "                    # leading half-width spaces, as the Japanese has them
            continue
        line_start = ch == "\n"
        if ch == "\x00":                  # {P}: the battle module's hero-name mark, ASCII P
            flush()
            out += b"P"
            continue
        if ch == "\n":                    # line break: the menu text routine's 0x0A
            flush()
            out += b"\n"
            continue
        if font_en.is_supported(ch):
            pend.append(ch)
            if len(pend) == 2:
                flush()
        else:
            flush()
            out += font_en.wide(ch)
    flush()
    width = cells or (len(ja) if ja.endswith("　") else 0)
    if width:
        while len(out) < 2 * width:
            out += font_en.pair_code(" ", " ")
    return bytes(out)
