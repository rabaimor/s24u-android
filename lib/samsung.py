"""Samsung's side, taken out of the firmware you downloaded.

The recipe reads settings from Samsung's vendor and odm partitions and tests
against them, and it needs the table of "super" and three small images. One
pass over the package takes them out; they stay in WORK/samsung/<build>/, so
the next image of Google's starts without this step. Nothing is flashed from
the package, and nothing of it is part of this project."""
import os
import re
import subprocess
import tarfile
import threading
import zipfile

import elf
import lp
from common import Stop, say, sha256

MODEL = "S928B"
SMALL = ("boot.img", "init_boot.img", "vbmeta.img")
PARTS = ("odm", "vendor")


class Samsung:
    def __init__(self, folder):
        self.folder, self.build = folder, os.path.basename(folder)

    def path(self, name):
        return os.path.join(self.folder, name)

    def bytes(self, name):
        with open(self.path(name), "rb") as f:
            return f.read()

    def _dump(self, part, *args):
        r = subprocess.run(["dump.erofs", *args, self.path(part + ".img")], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return None if r.returncode or b"failed" in r.stderr else r.stdout      # it ends with 0 even for a path that isn't there

    def read(self, part, path):
        """A file's content, or None where there is no such file."""
        return self._dump(part, "--path=" + path, "--cat")

    def ls(self, part, path):
        """The names of the plain files in a folder, sorted."""
        lines = (self._dump(part, "--path=" + path, "--ls") or b"").decode().splitlines()
        rows = [x.split() for x in lines]
        return sorted(w[2] for w in rows if len(w) == 3 and w[0].isdigit() and w[1] == "1")


def _packages(firmware):
    """The AP and BL packages as (name, a function that opens it), from the zip or an unpacked folder."""
    if os.path.isdir(firmware):
        names = os.listdir(firmware)

        def opener(n):
            return open(os.path.join(firmware, n), "rb")
    else:
        z = zipfile.ZipFile(firmware)
        names, opener = z.namelist(), z.open
    out = {}
    for start in ("BL", "AP"):
        found = [n for n in names if re.match(start + r"_.*\.tar(\.md5)?$", os.path.basename(n))]
        if len(found) != 1:
            raise Stop(f"{firmware}: one {start}_….tar.md5 expected, {len(found)} found")
        out[start] = found[0], opener
    return out


def _unlz4(source):
    """The unpacked stream of an .lz4 member."""
    p = subprocess.Popen(["lz4", "-dc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def feed():
        try:
            while b := source.read(1 << 20):
                p.stdin.write(b)
            p.stdin.close()
        except (BrokenPipeError, ValueError):       # enough was read
            pass

    t = threading.Thread(target=feed, daemon=True)
    t.start()

    def end():
        p.stdout.close()
        p.kill()
        t.join()
        p.wait()

    return p.stdout, end


def _take(package, wanted, folder):
    name, opener = package
    left = set(wanted)
    with opener(name) as f, tarfile.open(fileobj=f, mode="r|", bufsize=1 << 20) as tar:
        for m in tar:
            plain = m.name.removesuffix(".lz4")
            if plain not in left:
                continue
            source = tar.extractfile(m)
            stream, end = _unlz4(source) if m.name.endswith(".lz4") else (source, lambda: None)
            if plain == "super.img":
                lp.take(stream, folder, PARTS)
            else:
                with open(os.path.join(folder, plain), "xb") as out:
                    while b := stream.read(1 << 20):
                        out.write(b)
            end()
            print("  ", plain, flush=True)
            left.discard(plain)
            if not left:
                return
    raise Stop(f"{name} lacks {', '.join(sorted(left))}")


def get(cfg):
    """Samsung's side of the firmware in the config, taken out on the first run."""
    packages = _packages(cfg["FIRMWARE"])
    build = re.match(r"AP_([A-Z0-9]+)", os.path.basename(packages["AP"][0])).group(1)
    if not build.startswith(MODEL):
        raise Stop(f"the firmware is for {build[:5]}, this recipe for the SM-{MODEL}")
    folder = os.path.join(cfg["WORK"], "samsung", build)
    if os.path.exists(os.path.join(folder, "SHA256")):
        say(f"Samsung's {build}: taken out already, {folder}")
        return Samsung(folder)
    say(f"Samsung's {build}: taking its parts out of the firmware, once")
    part = folder + ".part"
    os.makedirs(part)
    _take(packages["BL"], ["vbmeta.img"], part)
    _take(packages["AP"], ["boot.img", "init_boot.img", "super.img"], part)
    print("   scanning vendor's programs", flush=True)
    seen = elf.vendor(os.path.join(part, "vendor.img"), os.path.join(part, "vendor-elf.json"))
    print(f"   {seen} files")
    sums = "".join(f"{sha256(os.path.join(part, n))}  {n}\n" for n in sorted(os.listdir(part)))
    with open(os.path.join(part, "SHA256"), "w") as f:
        f.write(sums)
    os.rename(part, folder)
    return Samsung(folder)
