"""The small images: the kernel out of boot, the root into init_boot, vbmeta's checks off."""
import struct
import subprocess

from common import Stop


def _lz4(args, body):
    return subprocess.run(["lz4", *args], input=body, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout


def kernel(boot):
    if boot[:8] != b"ANDROID!":
        raise Stop("boot.img is no Android boot image")
    k = boot[4096:4096 + struct.unpack_from("<I", boot, 8)[0]]
    if k[56:60] != b"ARM\x64":
        raise Stop("boot.img holds no plain arm64 kernel")
    return k


def vbmeta_off(b):
    """The same vbmeta with 3 in its flags field: hash trees and verification off."""
    b = bytearray(b)
    if b[:4] != b"AVB0" or struct.unpack_from(">I", b, 120)[0] != 0:
        raise Stop("vbmeta.img is not Samsung's untouched one")
    struct.pack_into(">I", b, 120, 3)
    return bytes(b)


def _up(x):
    return (x + 3) // 4 * 4


def _unpack(raw):
    """A ramdisk's entries, as [13 header fields, name, content]; the end mark last."""
    entries, p = [], 0
    while True:
        if raw[p:p + 6] != b"070701":
            raise Stop("init_boot's ramdisk is not in the format this knows")
        fields = [int(raw[p + 6 + 8 * i:p + 14 + 8 * i], 16) for i in range(13)]
        name = raw[p + 110:p + 109 + fields[11]].decode()
        at = _up(p + 110 + fields[11])
        entries.append([fields, name, raw[at:at + fields[6]]])
        if name == "TRAILER!!!":
            return entries
        p = _up(at + fields[6])


def _pack(entries):
    out = bytearray()
    for fields, name, body in entries:
        fields = list(fields)
        fields[6], fields[11] = len(body), len(name.encode()) + 1
        out += b"070701" + b"".join(b"%08x" % x for x in fields) + name.encode() + b"\0"
        out += bytes(_up(len(out)) - len(out)) + body
        out += bytes(_up(len(out)) - len(out))
    return bytes(out)


def with_root(image, loader, module, settings):
    """SukiSU Nova into init_boot, as its own "boot-patch" does (its source,
    userspace/ksud/src/boot_patch.rs, v3.0.0): init becomes init.real, the small
    loader takes its place, the module lies beside it."""
    if image[:8] != b"ANDROID!" or struct.unpack_from("<I", image, 40)[0] != 4 or struct.unpack_from("<I", image, 8)[0]:
        raise Stop("init_boot.img is not a version 4 image without a kernel")
    size = struct.unpack_from("<I", image, 12)[0]
    ramdisk = image[4096:4096 + size]
    if ramdisk[:4] != bytes.fromhex("02214c18"):
        raise Stop("init_boot's ramdisk is not packed as Samsung packs it")
    entries = _unpack(_lz4(["-dc"], ramdisk))
    end = entries.pop()
    names = [e[1] for e in entries]
    if "init" not in names or "init.real" in names or "kernelsu.ko" in names:
        raise Stop("init_boot.img is not Samsung's untouched one")
    first = next(e for e in entries if e[1] == "init")
    first[1] = "init.real"
    number = max(e[0][0] for e in entries)
    for name, mode, body in (("init", 0o100755, loader), ("kernelsu.ko", 0o100755, module), ("ksu_config", 0o100644, settings)):
        if not body:
            continue
        number += 1
        fields = list(first[0])
        fields[0], fields[1], fields[4] = number, mode, 1
        entries.append([fields, name, body])
    packed = _lz4(["-l", "-12", "-c"], _pack(entries + [end]))
    header = bytearray(image[:4096])
    struct.pack_into("<I", header, 12, len(packed))
    struct.pack_into("<I", header, 1580, 0)         # Samsung's signature fits the old ramdisk alone
    out = bytes(header) + packed
    if len(out) > len(image):
        raise Stop("the root makes init_boot too large for its partition")
    return out + bytes(len(image) - len(out))
