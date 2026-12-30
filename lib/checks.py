"""What a new image must pass before it counts as finished.

Each check answers a question the first start would otherwise answer on the
phone. One BAD, and the build leaves no finished folder."""
import io
import json
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import apk
import bootimg
import camera
import elf
import fonts as lists
import image as recipe
import kernel
from common import HERE, run

# where init looks for settings, in its order; a later file wins (system/core/init/property_service.cpp)
SETTINGS = (("google", "/system/build.prop"), ("google", "/system/system_ext/etc/build.prop"),
            ("vendor", "/default.prop"), ("vendor", "/build.prop"), ("odm", "/etc/build.prop"),
            ("google", "/system/product/etc/build.prop"))
# which app's signature gets which SELinux rights, in the order Android reads them; vendor's is ours, laid over Samsung's
SIGNATURES = ("/system/etc/selinux/plat_mac_permissions.xml", "/system/system_ext/etc/selinux/system_ext_mac_permissions.xml",
              "/system/product/etc/selinux/product_mac_permissions.xml", "/system/etc/s24u/vendor_mac_permissions.xml")


class Report:
    def __init__(self):
        self.lines, self.bad = [], 0

    def ok(self, good, text):
        self.bad += not good
        self.lines.append(("ok   " if good else "BAD  ") + text)
        print("   " + self.lines[-1], flush=True)

    def note(self, text):
        self.lines.append("     " + text)
        print("   " + self.lines[-1], flush=True)


def fits(google, samsung, report):
    """Does Google's side still carry what a vendor side of Android 14 needs?"""
    version = samsung.read("vendor", "/etc/selinux/plat_sepolicy_vers.txt").decode().strip()
    report.ok(google.exists(f"/system/etc/selinux/mapping/{version}.cil"), f"the policy still knows vendor's version, {version}")
    vndk = re.search(rb"^ro\.vndk\.version=(\d+)", samsung.read("vendor", "/build.prop"), re.M).group(1).decode()
    report.ok(google.exists(f"/system/system_ext/apex/com.android.vndk.v{vndk}.apex"), f"the old libraries for vendor are there, VNDK {vndk}")
    report.ok(google.exists("/system/system_ext/bin/hwservicemanager") and google.exists("/system/system_ext/etc/init/hwservicemanager.rc"),
              "the old service manager, HIDL's, still starts")
    levels = {m.decode() for n in samsung.ls("vendor", "/etc/vintf")
              for m in re.findall(rb'<manifest[^>]*target-level="(\d+)"', samsung.read("vendor", "/etc/vintf/" + n))}
    report.ok(bool(levels) and all(google.exists(f"/system/etc/vintf/compatibility_matrix.{x}.xml") for x in levels),
              f"vendor's level, {', '.join(sorted(levels))}, is still supported")
    devices = google.read("/system/etc/ueventd.rc").decode()
    report.ok("import /vendor/etc/ueventd.rc" in devices and "import /odm/etc/ueventd.rc" in devices, "Samsung's device rules are read")
    skip = google.read("/system/system_ext/etc/init/config/skip_mount.cfg").decode().split("\n")
    report.ok("/product" in skip and "/system_ext" in skip, "Samsung's product and system_ext are skipped at the start")
    report.ok(re.search(rb"^system\s+/system\s+ext4\s", samsung.read("vendor", "/etc/fstab.qcom"), re.M) is not None,
              "Samsung's fstab takes a system on ext4")


def recovery(samsung, report):
    """Samsung's own recovery must not come back over yours: s24u.rc stops the one service that writes it."""
    stopped = re.findall(rb"^\s+stop (\S+)", recipe.recipe("s24u.rc"), re.M)
    writers = []
    for folder in ("/etc/init", "/etc/init/hw"):
        for name in samsung.ls("vendor", folder):
            if not name.endswith(".rc"):
                continue
            text = samsung.read("vendor", f"{folder}/{name}")
            writers += re.findall(rb"^service (\S+) .*install-recovery", text, re.M)
            writers += [b"?" + name.encode()] if re.search(rb"by-name/recovery", text) else []
    report.ok(sorted(set(writers)) == sorted(stopped), f"what writes the recovery at a start, {b', '.join(writers).decode() or 'nothing'}, is stopped")


def settings(google, samsung, report):
    """Do our settings hold once init has read every file?"""
    value, where = {}, {}
    for side, path in SETTINGS:
        body = (google.read(path) if side == "google" else samsung.read(side, path)) or b""
        for line in body.decode("utf-8", "replace").split("\n"):
            key, eq, v = line.strip().partition("=")
            if eq and not key.startswith("#"):
                value[key.rstrip("?")], where[key.rstrip("?")] = v, path
    ours = google.read("/system/product/etc/build.prop").decode().split("# s24u:", 1)[1]
    ours = dict(x.split("=", 1) for x in ours.split("\n") if "=" in x and not x.startswith("#"))
    lost = [k for k, v in ours.items() if value.get(k) != v]
    report.ok(bool(ours) and not lost, f"{len(ours)} settings of ours hold over Samsung's" + (": lost " + ", ".join(lost) if lost else ""))
    report.note(f"adb: ro.adb.secure={value.get('ro.adb.secure')}, persist.sys.usb.config={value.get('persist.sys.usb.config')}")


def signatures(google, report):
    """Does Android take these lists? One entry with no right of its own, or one signature
    named twice, and it refuses them all, and the start with them (SELinuxMMAC.java)."""
    count, seen, odd = 0, {}, []
    for path in SIGNATURES:
        if not google.exists(path):
            continue
        for entry in ET.fromstring(google.read(path)).iter("signer"):
            count += 1
            keys = frozenset(filter(None, [entry.get("signature"), *(c.get("signature") for c in entry.findall("cert"))]))
            what = f"{os.path.basename(path)}, entry {count}"
            if not keys or entry.find("seinfo") is None:
                odd.append(what + " gives no right of its own")
            if keys in seen:
                odd.append(f"{what} names the same signature as {seen[keys]}")
            seen[keys] = what
    report.ok(count > 0 and not odd, f"Android takes all {count} entries of its lists of signatures" + (": " + "; ".join(odd[:5]) if odd else ""))


def features(google, samsung, report):
    """The features we name: does somebody name them already?"""
    ours = set(re.findall(rb'<feature name="([^"]+)"', recipe.recipe("s24u.xml")))
    theirs = set()
    for path in ("/system/etc/permissions", "/system/system_ext/etc/permissions", "/system/product/etc/permissions"):
        if google.exists(path):
            for name, _ in google.listdir(google.look(path)):
                if name.endswith(".xml") and name != "s24u.xml":
                    theirs |= set(re.findall(rb'<feature name="([^"]+)"', google.read(f"{path}/{name}")))
    for name in samsung.ls("vendor", "/etc/permissions"):
        theirs |= set(re.findall(rb'<feature name="([^"]+)"', samsung.read("vendor", "/etc/permissions/" + name)))
    report.ok(not ours & theirs, f"the {len(ours)} features we name are named by nobody else" + (": " + b", ".join(ours & theirs).decode() if ours & theirs else ""))


def fonts(google, cfg, report):
    """Does Android find every font its lists name, and a letter in every family? Without its first family nothing starts."""
    files = lists.Files(google)
    for path in lists.LISTS:
        try:
            families, aliases = lists.parse(google.read(path))
        except (ValueError, SyntaxError) as e:         # a broken list, or a number that is none
            report.ok(False, f"{path} can't be read: {e}")
            continue
        named, odd = [f for f in families if f.name], []
        for f in families:
            what = f.name or f.lang or "a nameless family"
            if not f.fonts:
                odd.append(f"{what} has no font")
            fixed = [x[2:] for x in f.fonts]
            if f.name and len(set(fixed)) < len(fixed):         # Android refuses the whole list then
                odd.append(f"{what} names one weight twice")
            for name, index, *_ in f.fonts:
                try:
                    if not files.get(name, index).covers:
                        odd.append(f"{name} draws nothing")
                except (FileNotFoundError, ValueError) as e:
                    odd.append(f"{name}: {e}")
        odd += [f"{a} stands for {b}, which isn't there" for a, b in aliases.items() if b not in {f.name for f in named}]
        if not families or families[0].name != "sans-serif":
            odd.append("sans-serif isn't the first family")
        if not odd:
            links = {f.name: lists.chain(families, f.name) for f in named}
            odd += [f"{n} can't draw {c}" for n, x in links.items() for c in "Aa0. " if not lists.pick(files, x, ord(c))]
        report.ok(not odd, f"{os.path.basename(path)}: {len(families)} families, every font there, every one draws letters" + (": " + "; ".join(sorted(set(odd))[:8]) if odd else ""))
        if odd or not cfg.get("FONTS"):
            continue
        text, emoji = lists.folder(cfg["FONTS"])
        off = [n for n in (lists.names() if text else ()) if lists.pick(files, links[n], ord("A")) not in text]
        off += ["emoji"] if emoji and lists.pick(files, links["sans-serif"], 0x1F600) not in emoji else []
        report.ok(not off, "your fonts draw " + ", ".join([*(lists.names() if text else ()), *(["the emoji"] if emoji else [])]) + (": not " + ", ".join(off) if off else ""))
        for name, (_, font) in emoji.items():
            lost = [c for c in font.covers if lists.pick(files, links["sans-serif"], c, lists.EMOJI) not in (name, None)]
            if lost:
                report.note(f"{len(lost)} emoji of yours show as Google's when U+FE0F follows, since {name} doesn't name those pairs; the first is {chr(min(lost))}")


def policy(google, samsung, secilc, work, report):
    """Do the two sides' SELinux rules compile together, as init compiles them at the start?
    Without that the phone doesn't start. The order is init's (system/core/init/selinux.cpp)."""
    version = samsung.read("vendor", "/etc/selinux/plat_sepolicy_vers.txt").decode().strip()

    def out(name, body):
        path = os.path.join(work, name.replace("/", "_"))
        with open(path, "wb") as f:
            f.write(body)
        return path

    def files():
        for part, prefix in (("system", "/system/etc/selinux/"), ("system_ext", "/system/system_ext/etc/selinux/"),
                             ("product", "/system/product/etc/selinux/")):
            for name in (f"{'plat' if part == 'system' else part}_sepolicy.cil", f"mapping/{version}.cil", f"mapping/{version}.compat.cil"):
                if google.exists(prefix + name):
                    yield part + "/" + name, out(part + "_" + name, google.read(prefix + name))

    ours = dict(files())
    first, second = ours.pop("system/plat_sepolicy.cil"), ours.pop(f"system/mapping/{version}.cil")
    vendor = [out("vendor_" + n, samsung.read("vendor", "/etc/selinux/" + n)) for n in ("plat_pub_versioned.cil", "vendor_sepolicy.cil")]
    odm = samsung.read("odm", "/etc/selinux/odm_sepolicy.cil")
    vendor += [out("odm_sepolicy.cil", odm)] if odm else []
    result = os.path.join(work, "policy")
    r = subprocess.run([secilc, first, "-m", "-M", "true", "-G", "-N", "-c", "33", second, "-o", result, "-f", "/dev/null",
                        *ours.values(), *vendor], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    good = r.returncode == 0 and os.path.getsize(result) > 1 << 20
    report.ok(good, "the policy compiles with Samsung's vendor side" + ("" if good else ":\n" + "\n".join(r.stdout.splitlines()[:12])))


PACKAGES = r"/apex/com\.android\.(vndk\.v34|runtime|i18n|os\.statsd|neuralnetworks|art|media|adbd|virt|resolv|tethering)\.c?apex$"


def programs(google, samsung, report):
    """Does every program of Samsung's find every library and function it asks for?
    It may use its own libraries, the packed VNDK, and what Google lends to vendors, "llndk"."""
    with open(samsung.path("vendor-elf.json")) as f:
        theirs = json.load(f)

    def scan(e, path):
        try:
            r = elf.scan(e.read(path))
        except (ValueError, IndexError, KeyError):
            return None
        return set(r["defs"]) if r and r["bits"] == 64 else None

    paths = [p for p, _ in google.find(r"^/system/(lib64/|apex/|system_ext/apex/|etc/llndk|product/|system_ext/etc/llndk)|llndk\.libraries")]
    lent = set(google.read(next(p for p in paths if re.search(r"etc/llndk\.libraries.*\.txt$", p))).decode().split())
    system = {}
    for p in paths:
        if re.search(r"^/system/lib64/(bootstrap/)?[^/]+\.so$", p) and (d := scan(google, p)) is not None:
            system.setdefault(os.path.basename(p), set()).update(d)
    packs = {}
    for p in paths:
        if m := re.search(PACKAGES, p):
            try:
                inside = recipe.package(google, p)
            except ValueError:
                report.note(f"Google's package {m.group(1)} is not ext4 and was not read; what needs it would show below")
                continue
            for q, _ in inside.find(r"^/lib64/.*\.so$"):
                if (d := scan(inside, q)) is not None:         # a library may well give nothing
                    packs.setdefault(m.group(1), {}).setdefault(os.path.basename(q), set()).update(d)
    own, needs = {}, {}
    for p, r in theirs.items():
        if "/lib64/" in p and "defs" in r:
            own.setdefault(os.path.basename(p), set()).update(r["defs"])
            needs[os.path.basename(p)] = r["needed"]
    for p, r in theirs.items():
        if "/lib64/" in p and "link" in r and os.path.basename(r["link"]) in own:
            own.setdefault(os.path.basename(p), own[os.path.basename(r["link"])])

    def gives(name):
        if name in own:
            return own[name]
        if name in packs.get("vndk.v34", {}):
            return packs["vndk.v34"][name]
        if name in lent or name in ("libc.so", "libm.so", "libdl.so", "libdl_android.so"):
            found = [x for x in (system.get(name), *[p.get(name) for p in packs.values()]) if x is not None]
            return set().union(*found) if found else None
        return None

    def closure(names):
        seen, todo = set(), list(names)
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += needs.get(x, [])
        return seen

    loose, count = set(), 0
    for p, r in theirs.items():
        if "needed" not in r:
            continue
        count += 1
        loose |= {f"{p} asks for the library {n}" for n in r["needed"] if gives(n) is None}
        have = set().union(*[gives(n) or set() for n in closure(r["needed"])])
        lacks = sorted(u for u in r["undef"] if u not in have and u not in r["defs"])
        if lacks:
            loose.add(f"{p} asks for {len(lacks)} functions, the first {lacks[0]}")
    with open(os.path.join(HERE, "recipe", "loose-ends.txt")) as f:
        known = {x.strip() for x in f if x.strip() and not x.startswith("#")}
    fresh = sorted(loose - known)
    report.ok(not fresh, f"{count} programs and libraries of Samsung's find what they ask for" + (":\n       " + "\n       ".join(fresh[:20]) if fresh else ""))
    report.note(f"{len(loose & known)} loose ends of Samsung's own, the same under One UI" + (f"; {len(known - loose)} of the known ones are gone" if known - loose else ""))


# what s24u-guard runs; each is a file or a link in /system/bin
GUARD = ("sh", "blockdev", "sha256sum", "cut", "cat", "mkdir", "chmod", "dd", "log", "setprop", "getprop", "cmd", "grep", "sleep",
         "inotifyd", "pgrep", "wc", "id", "sed")


def guard(google, report):
    """Does the guard of the bootloader's partitions find every program it runs?"""
    text = recipe.recipe("s24u-guard").decode()
    odd = [p for p in GUARD if not google.exists("/system/bin/" + p) or not re.search(rf"\b{p}\b", text)]
    report.ok(not odd, f"the guard finds the {len(GUARD)} programs it runs" + (": not " + ", ".join(odd) if odd else ""))
    rights = set(re.findall(rb"^\s+seclabel (\S+)", recipe.recipe("s24u.rc"), re.M))
    report.ok(rights == {b"u:r:s24u:s0"} and b"(type s24u)" in google.read("/system/etc/selinux/plat_sepolicy.cil"),
              "our own services have their domain, u:r:s24u:s0, in the policy")


def overlays(google, cfg, report):
    """Does Android still know every setting an overlay of ours names? One it doesn't know is dropped without a word."""
    for values, target in recipe.overlays():
        with tempfile.NamedTemporaryFile(prefix="s24u-", suffix=".apk") as f:
            f.write(google.read(recipe.LAID_OVER[target]))
            f.flush()
            table = run([cfg.get("AAPT2") or "aapt2", "dump", "resources", f.name])
        has = set(re.findall(r"^\s*resource 0x[0-9a-f]+ (\S+)", table, re.M))
        named = {f"{'array' if x.tag.endswith('array') else x.tag}/{x.get('name')}" for x in ET.parse(values).getroot()}
        named = {n for n in named if not n.split("/")[1].startswith("s24u_")}
        odd = sorted(named - has)
        report.ok(bool(named) and not odd, f"the {len(named)} settings laid over {target}'s are ones it knows" + (": not " + ", ".join(odd) if odd else ""))


def left_edge(google, cfg, report):
    """Is SystemUI's patched package whole, its signature still Google's, its old compiled code out?"""
    if not cfg["LEFT_EDGE_RECENTS"]:
        return
    body = google.read(recipe.SYSTEMUI + "/SystemUI.apk")
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        broken = z.testzip()
    report.ok(broken is None and apk.signing_block(body) is not None and not google.exists(recipe.SYSTEMUI + "/oat"),
              "SystemUI's package reads back whole, keeps Google's signing block, and its old compiled code is out")


def side_button(google, cfg, report):
    """Is Android's patched core whole, its old compiled code out, and does init answer what the button sets?"""
    if not cfg["SIDE_BUTTON"]:
        return
    with zipfile.ZipFile(io.BytesIO(google.read(recipe.SERVICES))) as z:
        broken, code = z.testzip(), b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
    rc = google.read("/system/etc/init/s24u-button.rc")
    said = [w for w in (b"sys.s24u.button.double", b"sys.s24u.button.hold") if w in code and w in rc]
    old = google.exists("/system/framework/oat/arm64/services.odex")
    report.ok(broken is None and len(said) == 2 and not old,
              "Android's core reads back whole, sets what init listens to, and its old compiled code is out")


def lenses(google, samsung, cfg, report):
    """Does our copy of the camera library differ from Samsung's in two instructions alone, and is it laid over it?"""
    if not cfg["ALL_LENSES"]:
        return
    ours, theirs = google.read(camera.OURS), samsung.read("vendor", camera.LIBRARY)
    places = {i // 4 for i, (a, b) in enumerate(zip(ours, theirs)) if a != b}
    laid = b"/vendor" + camera.LIBRARY.encode() + b" bind" in google.read("/system/etc/init/s24u.rc")
    report.ok(laid and len(ours) == len(theirs) and len(places) == 2 and max(places) - min(places) == 1,
              "the camera library is Samsung's but for two instructions, and init lays it over Samsung's")


def writable(google, cfg, report):
    """Can the step that lets system be written run, and is there no journal a crash could leave open?"""
    if not cfg["SYSTEM_RW"]:
        return
    lacks = [p for p in ("sh", "dmctl", "blockdev") if not google.exists("/system/bin/" + p)]
    report.ok(not lacks and recipe.LIFT in google.read("/system/etc/init/s24u-root.rc"),
              "the writable system's step is in the root's start and finds its programs" + (": not " + ", ".join(lacks) if lacks else ""))
    # COMPAT_HAS_JOURNAL: Android mounts system read-only, and there ext4 can't replay a journal
    journal = int.from_bytes(google.pread(1024 + 92, 4), "little") & 4
    report.ok(not journal, "system has no journal, which a start after a crash could not replay")


def root(samsung, module, report):
    """Is it the module that keeps to Samsung's ways, does its kernel have every function it asks for, and does it bring the rights its own start runs with?"""
    report.ok(b"patch_text disabled for this Samsung target" in module, "the root's module is the one of root/build; the released one resets this kernel")
    count, missing = kernel.missing(bootimg.kernel(samsung.bytes("boot.img")), module)
    report.ok(not missing, f"the {count} kernel functions the root asks for are in Samsung's kernel" + (": missing " + ", ".join(missing[:10]) if missing else ""))
    rights = set(re.findall(rb"\bu:r:\w+:s0\b", recipe.recipe("s24u-root.rc"))) - {b"u:r:s24u:s0"}
    report.ok(bool(rights) and all(b"exec " + r + b" root --" in module for r in rights),
              "what the root starts runs with the rights it brings, " + b", ".join(sorted(rights)).decode())
