"""What a program asks for and what a library gives: names of libraries and functions."""
import json
import struct
import subprocess

WEAK, GLOBAL, UNIQUE = 2, 1, 10


def scan(d):
    """None for no ELF file, {"bits": 32} for a 32-bit one, else needed, undef, defs."""
    if d[:4] != b"\x7fELF":
        return None
    if d[4] != 2:
        return {"bits": 32}
    table = struct.unpack_from("<Q", d, 32)[0]
    step, count = struct.unpack_from("<HH", d, 54)
    segments = [struct.unpack_from("<IIQQQQQQ", d, table + i * step) for i in range(count)]
    dynamic = next((s for s in segments if s[0] == 2), None)
    out = {"bits": 64, "needed": [], "undef": [], "defs": []}
    if not dynamic:
        return out

    def place(address):
        for s in segments:
            if s[0] == 1 and s[3] <= address < s[3] + s[5]:
                return s[2] + address - s[3]
        raise ValueError(hex(address))

    tags, needed, o = {}, [], dynamic[2]
    while True:
        tag, value = struct.unpack_from("<qQ", d, o)
        o += 16
        if tag == 0:
            break
        if tag == 1:
            needed.append(value)
        else:
            tags[tag] = value
    strings = place(tags[5])

    def text(i):
        return d[strings + i:d.index(b"\0", strings + i)].decode("latin-1")

    out["needed"] = [text(i) for i in needed]
    symbols = 0                                     # how many, from either hash table
    if 4 in tags:
        symbols = struct.unpack_from("<II", d, place(tags[4]))[1]
    if 0x6FFFFEF5 in tags:
        h = place(tags[0x6FFFFEF5])
        buckets, first, bloom, _ = struct.unpack_from("<IIII", d, h)
        heads = struct.unpack_from(f"<{buckets}I", d, h + 16 + bloom * 8)
        chain = h + 16 + bloom * 8 + buckets * 4
        last = max(heads, default=0)
        if last >= first:
            while not struct.unpack_from("<I", d, chain + (last - first) * 4)[0] & 1:
                last += 1
            symbols = max(symbols, last + 1)
        else:
            symbols = max(symbols, first)
    if 6 not in tags:
        return out
    at = place(tags[6])
    for i in range(1, symbols):
        name, info, _, section, _, _ = struct.unpack_from("<IBBHQQ", d, at + 24 * i)
        if not name:
            continue
        if section == 0:
            if info >> 4 != WEAK:
                out["undef"].append(text(name))
        elif info >> 4 in (GLOBAL, WEAK, UNIQUE):
            out["defs"].append(text(name))
    return out


def vendor(image, to):
    """Every ELF file of Samsung's vendor image, scanned into a JSON file."""
    def dump(*args):
        return subprocess.run(["dump.erofs", *args, image], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout

    found, todo, seen = {}, ["/"], 0
    while todo:
        folder = todo.pop()
        for line in dump("--path=" + folder, "--ls").decode("utf-8", "replace").splitlines():
            w = line.split()
            if len(w) < 3 or not w[0].isdigit() or w[2] in (".", ".."):
                continue
            node, kind, path = w[0], w[1], folder.rstrip("/") + "/" + w[2]
            if kind == "2":
                todo.append(path)
            elif kind == "1":
                seen += 1
                try:
                    r = scan(dump("--nid=" + node, "--cat"))
                except (ValueError, IndexError, KeyError, struct.error) as e:
                    r = {"error": repr(e)}
                if r:
                    found[path] = r
            elif kind == "7":
                found[path] = {"link": dump("--nid=" + node, "--cat").decode("latin-1")}
    with open(to, "w") as f:
        json.dump(found, f)
    return seen
