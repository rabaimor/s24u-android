"""The small images: the kernel out of boot, vbmeta's checks off."""
import struct

from common import Stop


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
