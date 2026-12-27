#!/usr/bin/env python3
"""Your own fonts in Android's two lists of fonts.

  python3 -B lib/fonts.py <system.img> [<characters>]    which file draws each

FONTS names a folder: the weights of one text family, each a file of its own,
and at most one colour emoji font. The families of recipe/fonts.txt draw with
the text family, the emoji font stands before Google's, and Google's fonts stay
behind both, for every character yours lack.

Android reads font_fallback.xml (SystemFonts.java); fonts.xml is the same list
for programs that read it themselves. How a font is picked for a character is
minikin's, FontCollection.cpp; pick() below follows it."""
import collections
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET

import ext4
from common import HERE, Stop

LISTS = ("/system/etc/font_fallback.xml", "/system/etc/fonts.xml")
FOLDER = "/system/fonts/"
EMOJI, TEXT = 0xFE0F, 0xFE0E        # written after a character, they ask for one look of it
COLOUR = ("CBDT", "COLR", "sbix", "SVG ")

# covers: the characters it draws; pairs: selector -> the characters it names together with it
Font = collections.namedtuple("Font", "ps weight italic colour covers pairs")
Family = collections.namedtuple("Family", "name lang fonts")      # fonts: (file, index, weight, italic, for)


def read(body, index=0):
    """What a font file says about itself; ValueError when it is none."""
    try:
        return _read(body, index)
    except (struct.error, IndexError, KeyError, UnicodeDecodeError) as e:
        raise ValueError(f"broken: {e!r}") from e


def _read(body, index):
    at = struct.unpack_from(">I", body, 12 + 4 * index)[0] if body[:4] == b"ttcf" else 0
    if body[at:at + 4] not in (b"\0\1\0\0", b"OTTO", b"true"):
        raise ValueError("not a TrueType or OpenType font")
    tables = {}
    for i in range(struct.unpack_from(">H", body, at + 4)[0]):
        tag, _, start, size = struct.unpack_from(">4sIII", body, at + 12 + 16 * i)
        if start + size > len(body):
            raise ValueError("cut short")
        tables[tag.decode("latin-1")] = body[start:start + size]
    covers, pairs = _characters(tables["cmap"])
    os2 = tables.get("OS/2", bytes(64))
    return Font(_name(tables["name"]), struct.unpack_from(">H", os2, 4)[0], bool(struct.unpack_from(">H", os2, 62)[0] & 1),
                any(t in tables for t in COLOUR), covers, pairs)


def _name(t):
    """The PostScript name, by which Android tells fonts apart"""
    _, count, texts = struct.unpack_from(">HHH", t, 0)
    for i in range(count):
        platform, _, _, kind, size, at = struct.unpack_from(">6H", t, 6 + 12 * i)
        if kind == 6:
            return t[texts + at:texts + at + size].decode("latin-1" if platform == 1 else "utf-16-be")
    return ""


def _characters(t):
    covers, pairs = set(), {}
    for i in range(struct.unpack_from(">H", t, 2)[0]):
        platform, encoding, at = struct.unpack_from(">HHI", t, 4 + 8 * i)
        kind = struct.unpack_from(">H", t, at)[0]
        if kind == 14:
            for k in range(struct.unpack_from(">I", t, at + 6)[0]):
                b = t[at + 10 + 11 * k:at + 21 + 11 * k]
                plain, other = struct.unpack_from(">II", b, 3)
                found = pairs.setdefault(int.from_bytes(b[:3], "big"), set())
                for n in range(struct.unpack_from(">I", t, at + plain)[0] if plain else 0):
                    r = t[at + plain + 4 + 4 * n:at + plain + 8 + 4 * n]
                    first = int.from_bytes(r[:3], "big")
                    found.update(range(first, first + r[3] + 1))
                for n in range(struct.unpack_from(">I", t, at + other)[0] if other else 0):
                    found.add(int.from_bytes(t[at + other + 4 + 5 * n:at + other + 7 + 5 * n], "big"))
        elif (platform, encoding) in ((3, 1), (3, 10)) or platform == 0:
            if kind == 4:
                n = struct.unpack_from(">H", t, at + 6)[0] // 2
                ends, starts, deltas, offsets = (struct.unpack_from(f">{n}H", t, at + 14 + 2 * n * k + 2 * (k > 0)) for k in range(4))
                for s in range(n):
                    for c in range(starts[s], ends[s] + 1):
                        glyph = c
                        if offsets[s]:
                            glyph = struct.unpack_from(">H", t, at + 16 + 6 * n + 2 * s + offsets[s] + 2 * (c - starts[s]))[0]
                        if c != 0xFFFF and glyph and (glyph + deltas[s]) & 0xFFFF:
                            covers.add(c)
                        elif c != 0xFFFF and not offsets[s] and (glyph + deltas[s]) & 0xFFFF:
                            covers.add(c)
            elif kind == 12:
                for n in range(struct.unpack_from(">I", t, at + 12)[0]):
                    first, last, glyph = struct.unpack_from(">III", t, at + 16 + 12 * n)
                    covers.update(range(first + (glyph == 0), last + 1))
    return covers, pairs


def folder(path):
    """The text fonts by weight, and the emoji font or None: file name -> (body, Font)"""
    text, emoji = {}, {}
    names = sorted(n for n in os.listdir(path) if n.lower().endswith((".ttf", ".otf"))) if os.path.isdir(path) else []
    if not names:
        raise Stop(f"FONTS={path}: no .ttf or .otf in there")
    styles = {}
    for n in names:
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(ttf|otf)", n):
            raise Stop(f"{n}: a font's file name takes letters, digits, - and _ alone")
        with open(os.path.join(path, n), "rb") as f:
            body = f.read()
        try:
            font = read(body)
        except ValueError as e:
            raise Stop(f"{path}/{n}: {e}") from e
        if font.colour:
            emoji[n] = body, font
            continue
        # Android refuses the whole list over two fonts of one weight and slant
        twin = styles.setdefault((font.weight, font.italic), n)
        if twin != n:
            raise Stop(f"{twin} and {n} are both weight {font.weight}{' italic' if font.italic else ''}; Android takes one")
        text[n] = body, font
    if len(emoji) > 1:
        raise Stop("more than one colour emoji font: " + ", ".join(emoji))
    if text and (400, False) not in styles:
        raise Stop("no upright font of weight 400 among the text fonts")
    main = text[styles[400, False]][1].covers if text else set()
    if text and not set(range(0x21, 0x7F)) <= main:
        raise Stop(styles[400, False] + " lacks some of the plain letters, digits and signs")
    for n, (_, font) in text.items():
        # Android asks the weight nearest to 400 alone what the family can draw
        if main - font.covers:
            raise Stop(f"{n} lacks {len(main - font.covers)} characters that {styles[400, False]} has, the first U+{min(main - font.covers):04X}: they "
                       "would show as empty boxes. Leave that file out: Android slants or thickens the others itself")
    return text, emoji


def names():
    """recipe/fonts.txt: the families that draw with yours"""
    with open(os.path.join(HERE, "recipe", "fonts.txt")) as f:
        return [x.split()[0] for x in f if x.strip() and not x.startswith("#")]


def _lines(fonts):
    out = []
    for n, (_, f) in sorted(fonts.items(), key=lambda x: (x[1][1].weight, x[1][1].italic)):
        weight = 400 if f.colour else f.weight
        out.append(f'    <font weight="{weight}" style="{"italic" if f.italic and not f.colour else "normal"}" postScriptName="{f.ps}">{n}</font>\n')
    return "".join(out)


def edit(old, text, emoji, what):
    """Google's list with yours in it, every other line left as it is"""
    s = old.decode()
    if text:
        first = None
        for name in names():
            found = list(re.finditer(rf'^  <family name="{re.escape(name)}"[^>]*>\n(.*?)^  </family>\n', s, re.M | re.S))
            if len(found) != 1:
                raise Stop(f"{what} has {len(found)} families named {name}, not one")
            m = found[0]
            first = first or m.group(1)
            s = s[:m.start(1)] + _lines(text) + s[m.end(1):]
        # what Google's own first font drew alone, it still draws: last of all, so nothing else changes hands
        at = s.index("  <alias ")
        s = s[:at] + "  <family>\n" + first + "  </family>\n" + s[at:]
    if emoji:
        at = s.find('  <family lang="und-Zsye">')
        if at < 0:
            raise Stop(f"{what} has no family for emoji")
        s = s[:at] + '  <family lang="und-Zsye">\n' + _lines(emoji) + "  </family>\n" + s[at:]
    return s.encode()


def parse(body):
    """The families of a list, in order, and its aliases, name -> the family it stands for"""
    root = ET.fromstring(body)
    families = [Family(x.get("name"), x.get("lang", ""), [
        ("".join(f.itertext()).strip().split("\n")[0].strip(), int(f.get("index", 0)), int(f.get("weight", 400)), f.get("style") == "italic", f.get("fallbackFor"))
        for f in x.iter("font")]) for x in root if x.tag in ("family", "family-list")]
    return families, {a.get("name"): a.get("to") for a in root.iter("alias")}


class Files:
    """The font files of an image, each read once; yours stand in before they are written"""
    def __init__(self, google, more=()):
        self.google, self.known = google, {(n, 0): f for n, (_, f) in dict(more).items()}

    def get(self, name, index=0):
        if (name, index) not in self.known:
            self.known[name, index] = read(self.google.read(FOLDER + name), index)
        return self.known[name, index]


def chain(families, name):
    """The fonts a family draws with, in order: its own, then every nameless one; (font file, Font, own, emoji)"""
    def one(f):
        fonts = [x for x in f.fonts if x[4] == name] or [x for x in f.fonts if not x[4]] or f.fonts
        return min(fonts, key=lambda x: (x[3], abs(x[2] - 400)))
    own = next(f for f in families if f.name == name)
    return [(one(f)[:2], f is own, "Zsye" in f.lang) for f in [own] + [f for f in families if not f.name] if f.fonts]


def pick(files, links, c, selector=0):
    """The file that draws a character, as calcCoverageScore picks it for a text in no special language"""
    best, score = None, 0
    for (name, index), own, emoji in links:
        f = files.get(name, index)
        pair = c in f.pairs.get(selector, ())
        if not pair and c not in f.covers:
            continue
        if own and (pair or not selector):
            return name
        now = 3 if pair else 1 if not selector else 1 + ((selector == EMOJI) == emoji)
        if now > score:
            best, score = name, now
    return best


def changes(cfg, google):
    """(path, body) of the files that come new, and of the two lists that change; nothing with FONTS empty"""
    if not cfg.get("FONTS"):
        return [], []
    text, emoji = folder(cfg["FONTS"])
    new = {**text, **emoji}
    for n in new:
        if google.exists(FOLDER + n):
            raise Stop(f"Google has a font file named {n}; give yours another name")
    lists = []
    for path in LISTS:
        old = google.read(path)
        body = edit(old, text, emoji, path)
        files, was, now = Files(google, new), parse(old)[0], parse(body)[0]
        for name in ("sans-serif", *(names() if text else ())):
            before, after = (set().union(*(files.get(*x[0]).covers for x in chain(f, name))) for f in (was, now))
            if before - after:
                raise Stop(f"{path}: {name} would lose {len(before - after)} characters, the first U+{min(before - after):04X}")
        lists.append((path, body))
    print(f"   your fonts: {len(text)} weights of text, {len(emoji)} of emoji; no character of Google's list is lost")
    return [(FOLDER + n, body) for n, (body, _) in new.items()], lists


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    google = ext4.Ext4(sys.argv[1])
    files, links = Files(google), chain(parse(google.read(LISTS[0]))[0], "sans-serif")
    for c in sys.argv[2] if len(sys.argv) > 2 else "Aőж0☺▶⏸⚡💖😀":
        if ord(c) not in (EMOJI, TEXT):
            print(f"U+{ord(c):04X} {c}  alone {pick(files, links, ord(c))}, as emoji {pick(files, links, ord(c), EMOJI)}, as text {pick(files, links, ord(c), TEXT)}")


if __name__ == "__main__":
    main()
