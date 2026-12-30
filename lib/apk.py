#!/usr/bin/env python3
"""A change to the code of one of Google's apps: its code taken apart by apktool,
the recipe's patch applied, put together again, and the new code laid into
Google's own package.

  python3 -I -B lib/apk.py splice <original.apk> <new.zip> <out.apk> <name>...

The package keeps its signing block. That holds for an app of the system
partition only: Android reads such a signature's certificate and does not hold
the files against it. The same inputs give the same bytes."""
import io
import os
import re
import shutil
import struct
import sys
import zipfile
import zlib

from common import Stop, run

CODE = re.compile(r"^classes\d*\.dex$")


def splice(data, new, names):
    """"data", a signed package, with the files "names" taken from the zip "new"."""
    names = set(names)
    end = data.rfind(b"PK\5\6")
    count, cd_size, cd_start = struct.unpack_from("<HII", data, end + 10)
    signed = data[cd_start - 16:cd_start] == b"APK Sig Block 42"      # a .jar of the framework has none
    block = data[cd_start - struct.unpack_from("<Q", data, cd_start - 24)[0] - 8:cd_start] if signed else b""
    fresh = zipfile.ZipFile(new)
    body, directory, at, done = bytearray(), bytearray(), cd_start, set()
    for _ in range(count):
        assert data[at:at + 4] == b"PK\1\2"
        entry = bytearray(data[at:at + 46])
        method, = struct.unpack_from("<H", entry, 10)
        crc, size, plain = struct.unpack_from("<III", entry, 16)
        name_len, extra_len, comment_len = struct.unpack_from("<HHH", entry, 28)
        where, = struct.unpack_from("<I", entry, 42)
        rest = data[at + 46:at + 46 + name_len + extra_len + comment_len]
        name = rest[:name_len]
        at += 46 + len(rest)
        local_name, local_extra = struct.unpack_from("<HH", data, where + 26)
        payload_at = where + 30 + local_name + local_extra
        payload, extra = data[payload_at:payload_at + size], data[payload_at - local_extra:payload_at]
        if name.decode() in names:
            done.add(name.decode())
            raw = fresh.read(name.decode())
            crc, plain = zlib.crc32(raw), len(raw)
            if method == 8:
                packer = zlib.compressobj(9, zlib.DEFLATED, -15)
                payload = packer.compress(raw) + packer.flush()
            else:
                payload = raw
            size = len(payload)
        if method == 0:  # keep a stored file's alignment, a library's to its page
            step = 16384 if name.endswith(b".so") else 4
            start = len(body) + 30 + name_len + len(extra)
            extra = extra + bytes((payload_at % step - start) % step)
        flags, = struct.unpack_from("<H", entry, 8)
        struct.pack_into("<H", entry, 8, flags & ~8)
        struct.pack_into("<III", entry, 16, crc, size, plain)
        struct.pack_into("<I", entry, 42, len(body))
        body += struct.pack("<4sHHHHHIIIHH", b"PK\3\4", *struct.unpack_from("<HHH", entry, 6),
                            *struct.unpack_from("<HH", entry, 12), crc, size, plain, name_len, len(extra))
        body += name + extra + payload
        directory += entry + rest
    for name in sorted(names - done):  # files the original doesn't have, stored plain
        raw, encoded = fresh.read(name), name.encode()
        crc, offset = zlib.crc32(raw), len(body)
        extra = bytes(-(offset + 30 + len(encoded)) % 4)
        body += struct.pack("<4sHHHHHIIIHH", b"PK\3\4", 20, 0, 0, 0, 0x21, crc, len(raw), len(raw), len(encoded), len(extra))
        body += encoded + extra + raw
        directory += struct.pack("<4sHHHHHHIIIHHHHHII", b"PK\1\2", 20, 20, 0, 0, 0, 0x21, crc, len(raw), len(raw),
                                 len(encoded), 0, 0, 0, 0, 0, offset) + encoded
        count += 1
    body += block
    tail = bytearray(data[end:])
    struct.pack_into("<HH", tail, 8, count, count)
    struct.pack_into("<II", tail, 12, len(directory), len(body))
    return bytes(body) + bytes(directory) + bytes(tail)


def _apktool(cfg):
    tool = cfg.get("APKTOOL") or "apktool"
    return [cfg.get("JAVA") or "java", "-jar", tool] if tool.endswith(".jar") else [tool]


def patched(cfg, original, patch, work):
    """The package "original" with the file "patch" applied to its code, as bytes."""
    name = os.path.splitext(os.path.basename(patch))[0]
    folder = os.path.join(work, name)
    source, decoded, built = folder + ".apk", os.path.join(folder, "decoded"), folder + "-built.apk"
    os.makedirs(folder)
    with open(source, "wb") as f:
        f.write(original)
    env = {"HOME": folder}              # apktool keeps files in its home: ours, not yours
    run(_apktool(cfg) + ["d", "-r", "-f", "-o", decoded, source], log=folder + "-decode.log", env=env)
    # code of Google's that has changed around a line of ours stops the build. The
    # ceiling keeps git from taking a repository above the work folder for this one
    run(["git", "-C", decoded, "apply", "--verbose", "--whitespace=nowarn", patch], log=folder + "-patch.log",
        env={"GIT_CEILING_DIRECTORIES": folder})
    run(_apktool(cfg) + ["b", "-o", built, decoded], log=folder + "-build.log", env=env)
    with zipfile.ZipFile(built) as z:
        names = [n for n in z.namelist() if CODE.match(n)]
    if not names:
        raise Stop(f"apktool built no code; see {folder}-build.log")
    out = splice(original, built, names)
    shutil.rmtree(folder)
    return out


def signing_block(data):
    """The signing block of a package, or None."""
    end = data.rfind(b"PK\5\6")
    start, = struct.unpack_from("<I", data, end + 16)
    if data[start - 16:start] != b"APK Sig Block 42":
        return None
    return data[start - struct.unpack_from("<Q", data, start - 24)[0] - 8:start]


if __name__ == "__main__":
    if len(sys.argv) < 6 or sys.argv[1] != "splice":
        sys.exit(__doc__)
    with open(sys.argv[2], "rb") as f:
        out = splice(f.read(), sys.argv[3], sys.argv[5:])
    with open(sys.argv[4], "wb") as f:
        f.write(out)
