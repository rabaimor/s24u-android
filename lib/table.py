"""The new table of "super", tried on a copy of the phone's partition.

Samsung's own system, product and system_ext go; the new system gets their room.
Samsung's other parts stay where they are, byte for byte. Two ways lead there,
and both run here first: Google's own library, which fastbootd uses on the
phone, and place.sh, a plain script for a recovery's root shell."""
import hashlib
import os
import subprocess

import lp
from common import HERE, MIB, Stop, run, sha256

GONE = ("product", "system_ext")        # Google's system skips both by its own list


def old(samsung):
    with open(samsung.path("super.head"), "rb") as f:
        return lp.table(f)


def room(t):
    """What system gets: all that Samsung's group allows, less the parts that stay."""
    group = t.parts["system"].group
    stay = sum(lp.part_bytes(p) for n, p in t.parts.items() if p.group == group and n not in GONE + ("system",))
    return (t.groups[group] - stay) // MIB * MIB


def _copy(samsung, size, path):
    """The phone's super as it is, its table real and all else holes."""
    with open(path, "xb") as f:
        f.write(samsung.bytes("super.head"))
        f.truncate(size)


def _mib(sectors):
    if sectors * lp.SECTOR % MIB:
        raise Stop("a piece of system does not lie on a whole MiB")
    return sectors * lp.SECTOR // MIB


def _held(path, image_sum, report, way):
    """Reads the copy back through its table, with our own reader."""
    with open(path, "rb") as f:
        t = lp.table(f)
        same = lp.digest(f, t.parts["system"]) == image_sum
    report.ok(same, f"{way}: system reads back whole; {lp.check(path)}")
    return t


def make(samsung, image, image_sum, folder, work, report):
    """Writes table.bin and place.sh into the folder, each way rehearsed."""
    before, size = old(samsung), os.path.getsize(image)
    copy = os.path.join(work, "super-by-google.img")
    _copy(samsung, before.size, copy)
    for name in GONE:
        run(["lpadd", "--replace", copy, name, "default"])
    run(["lpadd", "--replace", copy, "system", "default", image])
    after = _held(copy, image_sum, report, "fastbootd's library")
    moved = [n for n, p in before.parts.items() if n not in GONE + ("system",) and after.parts[n] != p]
    report.ok(not moved and lp.part_bytes(after.parts["system"]) == size and not after.parts["system"].attributes & 1,
              "Samsung's other parts stay where they are, and system may be written")
    with open(copy, "rb") as f:
        head = f.read(MIB)
    os.remove(copy)
    with open(os.path.join(folder, "table.bin"), "xb") as f:
        f.write(head)

    pieces, keep, at, end = [], [], 0, 1
    for sector, count in after.parts["system"].pieces:
        start, n = _mib(sector), _mib(count)
        if start > end:
            keep.append((end, start - end))
        pieces.append((at, start, n))
        at, end = at + n, start + n
    values = {
        "SIZE": before.size, "IMAGE": image_sum, "TABLE_NEW": hashlib.sha256(head).hexdigest(),
        "TABLE_OLD": sha256(samsung.path("super.head")),
        "PIECES": "\n".join("%d %d %d" % p for p in pieces), "KEEP": "\n".join("%d %d" % k for k in keep)}
    with open(os.path.join(HERE, "recipe", "place.sh")) as f:
        script = f.read()
    for name, value in values.items():
        if script.count(f"@{name}@") != 1:
            raise Stop(f"recipe/place.sh has no single place for {name}")
        script = script.replace(f"@{name}@", str(value))
    place = os.path.join(folder, "place.sh")
    with open(place, "x") as f:
        f.write(script)

    copy = os.path.join(work, "super-by-hand.img")
    _copy(samsung, before.size, copy)
    env = {**os.environ, "S": copy, "W": work}
    r = subprocess.run(["sh", place, "write"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    report.ok(r.returncode == 0 and "DONE" in r.stdout, "place.sh runs through on the copy" + ("" if r.returncode == 0 else ":\n" + r.stdout[-600:]))
    if r.returncode == 0:
        same = _held(copy, image_sum, report, "place.sh")
        report.ok(same.raw == after.raw, "both ways end in the same table")
    os.remove(copy)
