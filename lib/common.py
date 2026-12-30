"""What every step shares: its printing, its programs, its checksums, the config."""
import hashlib
import os
import shlex
import shutil
import subprocess
import time

HERE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
MIB = 1 << 20
# One fixed moment for every date a tool writes, the one Google's own files
# carry, so the same inputs give the same image, byte for byte. e2fsck reads
# a variable of its own.
EPOCH = "1230768000"
DATES = {"SOURCE_DATE_EPOCH": EPOCH, "E2FSCK_TIME": EPOCH}

PATHS = ("FIRMWARE", "WORK", "ROOT", "SECILC", "AAPT2", "ADB", "FONTS", "APKTOOL", "JAVA")
CHOICES = ("ADB_OPEN", "DATA_PLAIN", "ROOT_SHELL", "SYSTEM_RW", "LEFT_EDGE_RECENTS", "SIDE_BUTTON", "ALL_LENSES")
PATCHES = ("LEFT_EDGE_RECENTS", "SIDE_BUTTON")       # choices that change Google's code, with apktool
OF_THE_ROOT = ("ROOT_SHELL", "SYSTEM_RW", "SIDE_BUTTON")     # choices that mean nothing without it


class Stop(Exception):
    """The build can't go on. Its text says why, and what to do about it."""


def say(text):
    print(f"\n## {text}  ({time.strftime('%H:%M:%S')})", flush=True)


def run(args, log=None, ok=(0,), env=None):
    """Shows a command, runs it, keeps its words in "log", stops when it fails."""
    args = [str(a) for a in args]
    print("   $ " + shlex.join(args), flush=True)
    r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace", env={**os.environ, **DATES, **(env or {})})
    if log:
        with open(log, "w") as f:
            f.write(r.stdout)
    if r.returncode not in ok:
        raise Stop(f"{args[0]} ended with {r.returncode}:\n" + "\n".join(r.stdout.splitlines()[-15:]))
    return r.stdout


def sha256(path, start=0, length=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(start)
        left = length
        while left is None or left > 0:
            b = f.read(4 * MIB if left is None else min(left, 4 * MIB))
            if not b:
                break
            h.update(b)
            left = None if left is None else left - len(b)
    return h.hexdigest()


def need(programs):
    missing = [p for p in programs if not shutil.which(p)]
    if missing:
        raise Stop("these programs are missing: " + ", ".join(missing) + "; README.md names their packages")


def config(path):
    """KEY=value lines. A choice left empty stops the build: none is made for you."""
    if not os.path.exists(path):
        raise Stop(f"no {path}: copy config.default to config and fill it in")
    c = {}
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, eq, value = line.partition("=")
            key, value = key.strip(), value.split(" #")[0].strip()
            if not eq or key not in PATHS + CHOICES:
                raise Stop(f"{path}, line {n}: not a setting: {line}")
            c[key] = os.path.expanduser(value)
    for key in CHOICES:
        if key in OF_THE_ROOT and not c.get("ROOT"):
            c[key] = "no"
        if c.get(key) not in ("yes", "no"):
            raise Stop(f"{path}: {key} is yes or no, and it is yours to choose; config.default says what each means")
        c[key] = c[key] == "yes"
    for key in ("FIRMWARE", "WORK"):
        if not c.get(key):
            raise Stop(f"{path}: {key} is empty")
    for name in ("kernelsu.ko", "ksud") if c.get("ROOT") else ():
        if not os.path.exists(os.path.join(c["ROOT"], name)):
            raise Stop(f"{path}: ROOT holds no {name}; root/build makes it")
    return c
