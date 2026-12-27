#!/usr/bin/env python3
"""Reads the table of Android's "super" partition, by code of its own.

"super" holds the logical partitions, system, vendor and the rest; its table
says which piece of it belongs to which. Google's tools write that table; this
only reads it, so it can witness what they wrote.

  python3 -I lib/lp.py show <super>             the parts, their pieces, the free room
  python3 -I lib/lp.py check <super>            every copy of the table the same, no two pieces overlap
  python3 -I lib/lp.py sum <super> <part>...    a part's size and sha256
  python3 -I lib/lp.py cat <super> <part>       a part's bytes

<super> is the raw partition or a copy of it, not Android's sparse format."""
import collections
import hashlib
import io
import os
import struct
import sys

SECTOR, MIB = 512, 1 << 20
GEOMETRY, TABLE = 4096, 12288       # where the two start, by Android's format

Part = collections.namedtuple("Part", "attributes group pieces")    # pieces: (first sector, sectors)
Table = collections.namedtuple("Table", "raw parts groups first size")


def part_bytes(part):
    return sum(n for _, n in part.pieces) * SECTOR


def table(f, at=TABLE):
    """The table at one place, its checksums held; None where there is none."""
    f.seek(at)
    h = f.read(256)
    if len(h) < 256 or struct.unpack_from("<I", h)[0] != 0x414C5030:
        return None
    header = struct.unpack_from("<I", h, 8)[0]
    tables = struct.unpack_from("<I", h, 44)[0]
    where = [struct.unpack_from("<III", h, 80 + 12 * i) for i in range(4)]     # partitions, extents, groups, devices
    f.seek(at)
    raw = f.read(header + tables)
    head = bytearray(raw[:header])
    head[12:44] = bytes(32)
    t = raw[header:]
    if hashlib.sha256(head).digest() != raw[12:44] or hashlib.sha256(t).digest() != raw[48:80]:
        raise ValueError("the table's own checksum is wrong")

    def rows(kind):
        start, count, step = where[kind]
        return [start + i * step for i in range(count)]

    def name(o):
        return t[o:o + 36].split(b"\0")[0].decode()

    extents = [struct.unpack_from("<QIQI", t, o) for o in rows(1)]
    groups = [(name(o), struct.unpack_from("<Q", t, o + 40)[0]) for o in rows(2)]
    parts = {}
    for o in rows(0):
        attributes, first, count, group = struct.unpack_from("<IIII", t, o + 36)
        parts[name(o)] = Part(attributes, groups[group][0], [(e[2], e[0]) for e in extents[first:first + count]])
    first, _, _, size = struct.unpack_from("<QIIQ", t, rows(3)[0])
    return Table(raw, parts, dict(groups), first, size)


def geometry(f, at=GEOMETRY):
    f.seek(at)
    g = f.read(4096)
    magic, length = struct.unpack_from("<II", g)
    z = bytearray(g[:length])
    z[8:40] = bytes(32)
    if magic != 0x616C4467 or hashlib.sha256(z).digest() != g[8:40]:
        raise ValueError("no geometry, or its checksum is wrong")
    return struct.unpack_from("<III", g, 40), g


def data(f, part):
    for sector, count in part.pieces:
        f.seek(sector * SECTOR)
        left = count * SECTOR
        while left:
            b = f.read(min(left, 4 * MIB))
            if not b:
                raise ValueError("the image ends early")
            left -= len(b)
            yield b


def digest(f, part):
    h = hashlib.sha256()
    for b in data(f, part):
        h.update(b)
    return h.hexdigest()


def check(path):
    """Raises at the first fault, returns a line on what holds."""
    with open(path, "rb") as f:
        (longest, slots, _), one = geometry(f)
        if geometry(f, 2 * GEOMETRY)[1] != one:
            raise ValueError("the two geometries differ")
        t = table(f)
        f.seek(0, 2)
        if f.tell() != t.size:
            raise ValueError("the table is made for another size")
        copies = 0
        for i in range(slots):
            for at in (TABLE + i * longest, TABLE + (slots + i) * longest):
                other = table(f, at)
                if other is None:
                    continue
                if other.raw != t.raw:
                    raise ValueError(f"the copy of the table at {at} differs")
                copies += 1
    used = sorted((s, s + n, name) for name, p in t.parts.items() for s, n in p.pieces)
    if used[0][0] < t.first or used[-1][1] * SECTOR > t.size:
        raise ValueError("a piece lies outside")
    for (_, end, a), (start, _, b) in zip(used, used[1:]):
        if end > start:
            raise ValueError(f"{a} and {b} overlap")
    free = (t.size // SECTOR - t.first - sum(e - s for s, e, _ in used)) * SECTOR // MIB
    return f"{copies} copies of the table, all the same; {len(used)} pieces, none overlap; {free} MiB free"


def take(stream, folder, names):
    """Writes the named parts out of a sparse super image as it streams by, and
    its first MiB, the table, as "super.head": the 13 GB never lie unpacked."""

    def need(n):
        b = bytearray()
        while len(b) < n:
            c = stream.read(n - len(b))
            if not c:
                raise ValueError("the super image ends early")
            b += c
        return bytes(b)

    magic, _, _, header, chunk, block, _, chunks, _ = struct.unpack("<IHHHHIIII", need(28))
    if magic != 0xED26FF3A or header != 28 or chunk != 12:
        raise ValueError("not Android's sparse format")

    def contents():     # place, bytes (4 to repeat, or None for a hole), length
        at = 0
        for _ in range(chunks):
            kind, _, blocks, total = struct.unpack("<HHII", need(chunk))
            n = blocks * block
            if kind == 0xCAC1:
                left = total - chunk
                while left:
                    b = need(min(left, 4 * MIB))
                    yield at, b, len(b)
                    at += len(b)
                    left -= len(b)
            elif kind == 0xCAC2:
                yield at, need(4), n
                at += n
            elif kind == 0xCAC3:
                yield at, None, n
                at += n
            else:
                need(total - chunk)

    head, plan, files, last = bytearray(), None, {}, 0
    for at, b, n in contents():
        if plan is None:
            head += b if b is not None and len(b) == n else (b or bytes(4)) * (n // 4)
            if len(head) < MIB:
                continue
            with open(os.path.join(folder, "super.head"), "xb") as f:
                f.write(head[:MIB])
            t, plan = table(io.BytesIO(bytes(head))), []
            for name in names:
                (sector, count), = t.parts[name].pieces
                files[name] = open(os.path.join(folder, name + ".img"), "xb")
                files[name].truncate(count * SECTOR)
                plan.append((name, sector * SECTOR, (sector + count) * SECTOR))
            last = max(end for _, _, end in plan)
            at, b, n = 0, bytes(head), len(head)
        for name, start, end in plan:
            s, e = max(start, at), min(end, at + n)
            if s < e and b is not None:
                files[name].seek(s - start)
                files[name].write(b[s - at:e - at] if len(b) == n else b * ((e - s) // 4))
        if at + n >= last:
            break
    for f in files.values():
        f.close()


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("show", "check", "sum", "cat"):
        sys.exit(__doc__)
    command, path = sys.argv[1:3]
    if command == "check":
        print(check(path))
        return
    with open(path, "rb") as f:
        t = table(f)
        if command == "show":
            for name, p in t.parts.items():
                print(f"{name:<14} {part_bytes(p):>12} bytes, attributes {p.attributes}, group {p.group}, sectors "
                      + ", ".join(f"{s}+{n}" for s, n in p.pieces))
            for name, limit in t.groups.items():
                print(f"group {name}: at most {limit} bytes")
            print(f"super: {t.size} bytes, the first piece at sector {t.first} or later")
        for name in sys.argv[3:]:
            if command == "sum":
                print(f"{name}: {part_bytes(t.parts[name])} bytes, {digest(f, t.parts[name])}")
            elif command == "cat":
                for b in data(f, t.parts[name]):
                    sys.stdout.buffer.write(b)


if __name__ == "__main__":
    main()
