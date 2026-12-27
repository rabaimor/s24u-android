#!/usr/bin/env python3
"""The new system as one image for a recovery's own menu, flashed onto Super.

Android's packed image format ("sparse") knows three kinds of pieces: bytes, one
word over and over, and "leave what is there". So this image brings the new
table and the new system alone; Samsung's parts beside them stay as they are.

  python3 -I lib/superimg.py make <table.bin> <system.img> <new file>
  python3 -I lib/superimg.py read <file>    what it writes, with system's sha256, and what it leaves"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import lp

MIB, BLOCK = 1 << 20, 4096
MAGIC, BYTES, WORD, LEAVE = 0xED26FF3A, 0xCAC1, 0xCAC2, 0xCAC3
STEP = 4 * MIB              # read at a time; no piece of bytes is longer
LONGEST = 256 * MIB         # no other piece is longer, so its length fits 32 bits in every reader
SHORT = 16                  # fewer empty blocks in a row than this go along as bytes


def runs(b):
    """The empty and the full stretches of a buffer, in blocks: (empty, first, count)."""
    n, empty = len(b) // BLOCK, bytes(BLOCK)
    if not b.strip(b"\0"):
        return [(True, 0, n)]
    out = []
    for i in range(n):
        e = b[i * BLOCK:(i + 1) * BLOCK] == empty
        if out and out[-1][0] == e:
            out[-1][2] += 1
        else:
            out.append([e, i, 1])
    merged = []
    for e, first, count in out:
        e = e and count >= SHORT
        if merged and merged[-1][0] == e:
            merged[-1][2] += count
        else:
            merged.append([e, first, count])
    return merged


def pack(out, total, parts):
    """parts: (first block, blocks, file, offset in it), in the order they lie. Returns the number of pieces."""
    pieces, at = 0, 0

    def piece(kind, blocks, body=b""):
        nonlocal pieces, at
        out.write(struct.pack("<HHII", kind, 0, blocks, 12 + len(body)) + body)
        pieces, at = pieces + 1, at + blocks

    def many(kind, blocks, body=b""):
        while blocks:
            n = min(blocks, LONGEST // BLOCK)
            piece(kind, n, body)
            blocks -= n

    out.write(bytes(28))
    for first, blocks, f, offset in parts:
        if first < at:
            raise ValueError("the parts overlap or lie out of order")
        many(LEAVE, first - at)
        f.seek(offset)
        empty = 0
        while blocks:
            b = f.read(min(blocks * BLOCK, STEP))
            if not b or len(b) % BLOCK:
                raise ValueError("a file ends early")
            blocks -= len(b) // BLOCK
            for e, start, count in runs(b):
                if e:
                    empty += count
                    continue
                many(WORD, empty, bytes(4))
                empty = 0
                piece(BYTES, count, b[start * BLOCK:(start + count) * BLOCK])
        many(WORD, empty, bytes(4))
    many(LEAVE, total - at)
    out.seek(0)
    out.write(struct.pack("<IHHHHIIII", MAGIC, 1, 0, 28, 12, BLOCK, total, pieces, 0))
    return pieces


def make(table, system, path):
    with open(table, "rb") as t, open(system, "rb") as s, open(path, "xb") as out:
        new = lp.table(t)
        parts, at = [(0, os.path.getsize(table) // BLOCK, t, 0)], 0
        for sector, sectors in new.parts["system"].pieces:
            parts.append((sector * lp.SECTOR // BLOCK, sectors * lp.SECTOR // BLOCK, s, at))
            at += sectors * lp.SECTOR
        if at != os.path.getsize(system):
            raise ValueError("the table gives system another size than the image has")
        return pack(out, new.size // BLOCK, parts)


def read(path):
    """Unpacks it in memory, piece by piece: (the first MiB, the sha256 of the rest it writes, the stretches it leaves)."""
    with open(path, "rb") as f:
        magic, _, _, _, _, block, total, pieces, _ = struct.unpack("<IHHHHIIII", f.read(28))
        if (magic, block) != (MAGIC, BLOCK):
            raise ValueError("not a packed image")
        head, rest, left, at = b"", hashlib.sha256(), [], 0
        for _ in range(pieces):
            kind, _, blocks, size = struct.unpack("<HHII", f.read(12))
            if kind == LEAVE:
                if left and left[-1][0] + left[-1][1] == at:
                    left[-1][1] += blocks
                else:
                    left.append([at, blocks])
            else:
                b = f.read(size - 12)
                if len(b) != size - 12 or (kind == BYTES and len(b) != blocks * BLOCK) or (kind == WORD and b != bytes(4)):
                    raise ValueError(f"a broken piece at block {at}")
                b = b if kind == BYTES else bytes(blocks * BLOCK)
                n = max(0, MIB - at * BLOCK)
                head += b[:n]
                rest.update(b[n:])
            at += blocks
        if at != total or f.read(1):
            raise ValueError("it doesn't end where it says")
    return head, rest.hexdigest(), [(a * BLOCK // MIB, n * BLOCK // MIB) for a, n in left], total * BLOCK, pieces


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "make":
        make(*sys.argv[2:])
        sys.argv[1:] = ["read", sys.argv[4]]
    if len(sys.argv) != 3 or sys.argv[1] != "read":
        sys.exit(__doc__)
    first, sums, leaves, size, count = read(sys.argv[2])
    print(f"for a super of {size} bytes, {count} pieces")
    print(f"the table, its first MiB: {hashlib.sha256(first).hexdigest()}")
    print(f"system: {sums}")
    print("left alone, in MiB: " + ", ".join(f"{a}+{n}" for a, n in leaves))
