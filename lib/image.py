"""Everything this project changes in Google's image, and the proof that it changes nothing else.

changes() makes the list out of recipe/, your choices and the two originals.
apply() writes it into the image and reads every file back. compare() holds the
result against Google's own list. So a new image of Google's goes through the
same list, and the build stops where it no longer fits."""
import collections
import io
import os
import re
import stat
import tempfile
import zipfile

import ext4
import fonts
import overlay
from common import HERE, Stop, run

SYSTEM = b"u:object_r:system_file:s0\0"
VENDOR = b"u:object_r:vendor_configs_file:s0\0"
ROOTFS = b"u:object_r:rootfs:s0\0"
DATE = "20090101000000"             # what Google's own files carry
CALL = re.compile(rb"^([a-z0-9_]+):", re.M)

# whose settings an overlay in recipe/overlay lies over: the file's name, and that package
LAID_OVER = {"android": "/system/framework/framework-res.apk"}

# body is None for a folder; replaces says that Google has a file of that name
Item = collections.namedtuple("Item", "path body mode uid gid label replaces")


def recipe(name):
    with open(os.path.join(HERE, "recipe", name), "rb") as f:
        return f.read()


def package(google, path):
    """The file system inside one of Android's packages, opened; ValueError when it isn't ext4."""
    z = zipfile.ZipFile(io.BytesIO(google.read(path)))
    if "original_apex" in z.namelist():
        z = zipfile.ZipFile(io.BytesIO(z.read("original_apex")))
    with tempfile.NamedTemporaryFile(prefix="s24u-apex-") as f:
        f.write(z.read("apex_payload.img"))
        f.flush()
        return ext4.Ext4(f.name)    # stays open after the file's name is gone


def _added(old, new, what):
    """Google's file with our lines behind it; stops when Google has one of them already."""
    lines = [x for x in new.split(b"\n") if x and x[:1] not in b"#;"]
    keys = [x.split(b"=")[0] + b"=" if b"=" in x else x for x in lines]
    twice = [k.decode() for k in keys if b"\n" + k in b"\n" + old or keys.count(k) > 1]
    if twice:
        raise Stop(f"{what} holds already: {', '.join(twice)}; take it out of recipe/ if it says the same")
    return old.rstrip(b"\n") + b"\n" + new


def _plain(fstab):
    """Samsung's own fstab, the encryption words taken off the /data line."""
    out, found = [], 0
    for line in fstab.decode().split("\n"):
        if "by-name/userdata" in line:
            source, mount, kind, options, flags = line.split("\t")
            if mount != "/data" or kind != "f2fs" or "fileencryption=" not in flags:
                raise Stop("Samsung's /data line is not the one this knows: " + line)
            options = ",".join(o for o in options.split(",") if o != "inlinecrypt")
            flags = ",".join(f for f in flags.split(",")
                             if f and not f.startswith(("fileencryption=", "metadata_encryption=", "keydirectory=")))
            line = "\t".join((source, mount, kind, options, flags))
            found += 1
        out.append(line)
    if found != 1:
        raise Stop(f"Samsung's fstab has {found} lines for /data")
    return "\n".join(out).encode()


def _calls(google, samsung):
    """Samsung's lists of allowed system calls, Android 14's, each whole list with
    what Google allows its own codec service since. A codec service the kernel
    kills for one such call can hang the whole start."""
    inside = package(google, "/system/apex/com.android.media.swcodec.capex")
    newer = [x for x in inside.read("/etc/seccomp_policy/mediaswcodec.policy").split(b"\n") if CALL.match(x)]
    names = samsung.ls("vendor", "/etc/seccomp_policy")
    if len(newer) < 40 or not names:
        raise Stop("the lists of allowed system calls are not where they were")
    for name in names:
        body = samsung.read("vendor", "/etc/seccomp_policy/" + name)
        has, more = set(CALL.findall(body)), []
        if len(has) >= 40 and not name.endswith("-arm.policy"):         # whole lists for 64-bit programs
            more = [x for x in newer if CALL.match(x).group(1) not in has]
            body = body.rstrip(b"\n") + b"\n# s24u: allowed to Google's own codec service by now\n" + b"\n".join(more) + b"\n"
        if more:
            print(f"   {name}: {len(has)} calls, {len(more)} more")
        yield name, body


def _signatures(body):
    """Samsung's list of which app's signature gets which SELinux rights, less the
    entries that only name packages. Android 18 skips a package's line, and one
    entry with nothing left makes it refuse the whole list, and the start with it."""
    for entry in re.findall(rb"<signer\b.*?</signer>", body, re.S):
        if b"<seinfo" not in re.sub(rb"<package\b.*?</package>", b"", entry, flags=re.S):
            names = b", ".join(re.findall(rb'<package\s+name="([^"]*)"', entry)).decode()
            print(f"   vendor_mac_permissions.xml: without the entry for {names}")
            body = body.replace(entry, b"", 1)
    return body


def overlays():
    """The overlays of the recipe: (its file, the package it lies over)."""
    folder = os.path.join(HERE, "recipe", "overlay")
    return [(os.path.join(folder, n), n[:-4]) for n in sorted(os.listdir(folder)) if n.endswith(".xml")]


def _overlay(cfg, google, values, target):
    with tempfile.NamedTemporaryFile(prefix="s24u-", suffix=".apk") as f:
        f.write(google.read(LAID_OVER[target]))
        f.flush()
        return overlay.make(cfg.get("AAPT2") or "aapt2", f.name, values, target, os.path.join(cfg["WORK"], "keys"))


def changes(cfg, google, samsung):
    items = []

    def folder(path, label, mode=0o040755):
        items.append(Item(path, None, mode, 0, 0, label, False))

    def new(path, body, label, mode=0o100644, gid=0):
        items.append(Item(path, body, mode, 0, gid, label, False))

    def add(path, lines, what):
        old, mode, uid, gid, label = google.entry(path)
        items.append(Item(path, _added(old, lines, what), mode, uid, gid, label, True))

    # Samsung's radio, camera, audio and fingerprint parts keep their
    # calibration on the partition vendor mounts here
    folder("/efs", ROOTFS, 0o040771)
    # settings: the last file init reads, so ours hold over Samsung's vendor
    props = (recipe("adb-open.prop") if cfg["ADB_OPEN"] else b"") + recipe("product.prop")
    add("/system/product/etc/build.prop", props, "Google's product settings")
    add("/system/etc/selinux/plat_sepolicy.cil", recipe("policy.cil"), "Google's policy")
    # what lies over Samsung's vendor, laid there by init from s24u.rc
    rc = recipe("s24u.rc")
    folder("/system/etc/s24u", SYSTEM)
    if cfg["DATA_PLAIN"]:
        new("/system/etc/s24u/fstab.qcom", _plain(samsung.read("vendor", "/etc/fstab.qcom")), VENDOR)
    else:
        rc = b"\n".join(x for x in rc.split(b"\n") if b"fstab.qcom" not in x and b"without encryption" not in x)
    lists = _signatures(samsung.read("vendor", "/etc/selinux/vendor_mac_permissions.xml"))
    new("/system/etc/s24u/vendor_mac_permissions.xml", lists, VENDOR)
    folder("/system/etc/s24u/seccomp_policy", VENDOR)
    for name, body in _calls(google, samsung):
        new("/system/etc/s24u/seccomp_policy/" + name, body, VENDOR)
    new("/system/etc/permissions/s24u.xml", recipe("s24u.xml"), SYSTEM)
    new("/system/etc/init/s24u.rc", rc, SYSTEM)
    new("/system/bin/s24u-guard", recipe("s24u-guard"), SYSTEM, 0o100755, 2000)
    # the root, loaded by a service of ours in init's first moment
    if cfg.get("ROOT"):
        script = recipe("s24u-root")
        if cfg["ROOT_SHELL"]:
            script = script.replace(b"\nSHELL_TOO= ", b"\nSHELL_TOO=allow_shell=1 ", 1)
        new("/system/bin/s24u-root", script, SYSTEM, 0o100755, 2000)
        new("/system/etc/init/s24u-root.rc", recipe("s24u-root.rc"), SYSTEM)
        for name, mode in (("ksud", 0o100755), ("kernelsu.ko", 0o100644)):
            with open(os.path.join(cfg["ROOT"], name), "rb") as f:
                new("/system/etc/s24u/" + name, f.read(), SYSTEM, mode)
    # what Android has to know about this phone's front
    for values, target in overlays():
        name = "S24u" + "".join(x.capitalize() for x in target.split("."))
        folder("/system/product/overlay/" + name, SYSTEM)
        new(f"/system/product/overlay/{name}/{name}.apk", _overlay(cfg, google, values, target), SYSTEM)
    # your fonts, and Android's two lists of fonts with them in
    files, lists = fonts.changes(cfg, google)
    for path, body in files:
        new(path, body, SYSTEM)
    for path, body in lists:
        items.append(Item(path, body, *google.entry(path)[1:], True))
    return items


def apply(image, items, work):
    """Writes the list with debugfs, off the mounted world, and reads it back."""
    lines = []
    for n, i in enumerate(items):
        label = os.path.join(work, f"{n}.label")
        with open(label, "wb") as f:
            f.write(i.label)
        if i.body is None:
            lines.append(f"mkdir {i.path}")
        else:
            body = os.path.join(work, f"{n}.file")
            with open(body, "wb") as f:
                f.write(i.body)
            if i.replaces:
                lines.append(f"rm {i.path}")
            lines += [f"cd {os.path.dirname(i.path)}", f"write {body} {os.path.basename(i.path)}", "cd /"]
        lines += [f"set_inode_field {i.path} {k} {v}" for k, v in
                  (("mode", f"0{i.mode:o}"), ("uid", i.uid), ("gid", i.gid),
                   ("mtime", DATE), ("atime", DATE), ("ctime", DATE), ("crtime", DATE))]
        lines.append(f"ea_set -f {label} {i.path} security.selinux")
    script = os.path.join(work, "changes.debugfs")
    with open(script, "w") as f:
        f.write("\n".join(lines) + "\n")
    run(["debugfs", "-w", "-f", script, image], log=os.path.join(work, "changes.log"))
    e = ext4.Ext4(image)
    for i in items:
        if not e.exists(i.path) or e.entry(i.path) != (i.body or b"", i.mode, i.uid, i.gid, i.label):
            raise Stop(f"{i.path} reads back different; the words of debugfs are in {work}/changes.log")
    print(f"   {len(items)} entries written, each read back the same")


def compare(before, after, items):
    """Nothing but the list may differ from Google's image: raises on anything else."""
    wanted = {i.path: i for i in items}
    parents = {os.path.dirname(i.path) for i in items}
    gone = sorted(before.keys() - after.keys())
    new = after.keys() - before.keys()
    changed = set()
    for path in before.keys() & after.keys():
        if before[path] == after[path]:
            continue
        # a folder that got a new folder counts one link more, and that is all
        if path in parents and stat.S_ISDIR(int(before[path][0], 8)) and before[path][:3] + before[path][6:] == after[path][:3] + after[path][6:]:
            continue
        changed.add(path)
    if gone or new != {p for p, i in wanted.items() if not i.replaces} or changed != {p for p, i in wanted.items() if i.replaces}:
        odd = sorted((new | changed) ^ set(wanted))
        raise Stop(f"the image differs from Google's by more than the recipe: gone {gone[:5]}, unexpected {odd[:5]}")
    return f"{len(before)} entries of Google's: {len(changed)} changed, {len(new)} added, the rest the same in content, owner, rights, date and label"
