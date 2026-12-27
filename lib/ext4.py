#!/usr/bin/env python3
"""Reads an ext4 image without mounting it, so nothing here needs root.

  python3 -I lib/ext4.py sums <image>          every entry: mode uid gid links size time sha256 labels path
  python3 -I lib/ext4.py ls <image> <folder>
  python3 -I lib/ext4.py find <image> <regex>  the paths that match, with their size
  python3 -I lib/ext4.py cat <image> <path>

For Android's system images and the images inside its packages: extents, no
journal to replay, no inline data."""
import hashlib
import os
import re
import stat
import struct
import sys

XATTR = {1: "user.", 2: "system.posix_acl_access", 3: "system.posix_acl_default", 4: "trusted.", 6: "security.", 7: "system."}


class Ext4:
    def __init__(self, path):
        self.f = open(path, "rb")
        sb = self.pread(1024, 1024)
        if struct.unpack_from("<H", sb, 56)[0] != 0xEF53:
            raise ValueError(f"{path} holds no ext4")
        self.bs = 1024 << struct.unpack_from("<I", sb, 24)[0]
        first = struct.unpack_from("<I", sb, 20)[0]
        self.per_group = struct.unpack_from("<I", sb, 40)[0]
        self.inode_size = struct.unpack_from("<H", sb, 88)[0]
        wide = struct.unpack_from("<I", sb, 96)[0] & 0x80
        self.desc_size = (struct.unpack_from("<H", sb, 254)[0] if wide else 32) or 32
        self.descs = (first + 1) * self.bs
        self.tables = {}

    def pread(self, at, n):
        return os.pread(self.f.fileno(), n, at)

    def inode(self, n):
        group, i = divmod(n - 1, self.per_group)
        if group not in self.tables:
            d = self.pread(self.descs + group * self.desc_size, self.desc_size)
            at = struct.unpack_from("<I", d, 8)[0]
            if self.desc_size >= 64:
                at |= struct.unpack_from("<I", d, 40)[0] << 32
            self.tables[group] = self.pread(at * self.bs, self.per_group * self.inode_size)
        return self.tables[group][i * self.inode_size:(i + 1) * self.inode_size]

    def meta(self, r):
        """mode, uid, gid, links, flags, size"""
        mode, uid, low = struct.unpack_from("<HHI", r, 0)
        gid, links = struct.unpack_from("<HH", r, 24)
        flags = struct.unpack_from("<I", r, 32)[0]
        high = struct.unpack_from("<I", r, 108)[0]
        uid |= struct.unpack_from("<H", r, 120)[0] << 16
        gid |= struct.unpack_from("<H", r, 122)[0] << 16
        return mode, uid, gid, links, flags, low | high << 32

    def extents(self, node):
        magic, n, _, depth = struct.unpack_from("<HHHH", node, 0)
        if magic != 0xF30A:
            raise ValueError("a file without extents")
        for i in range(n):
            e = node[12 + 12 * i:24 + 12 * i]
            if depth == 0:
                block, length, high, low = struct.unpack("<IHHI", e)
                yield block, (length if length <= 32768 else length - 32768), high << 32 | low, length > 32768
            else:
                _, low, high = struct.unpack_from("<IIH", e, 0)
                yield from self.extents(self.pread((high << 32 | low) * self.bs, self.bs))

    def data(self, r):
        mode, _, _, _, flags, size = self.meta(r)
        if stat.S_ISLNK(mode) and size < 60 and not flags & 0x80000:
            yield r[40:40 + size]
            return
        if flags & 0x10000000:
            raise ValueError("inline data")
        at = 0
        for block, length, place, unwritten in sorted(self.extents(r[40:100])):
            while at < block * self.bs and at < size:       # a hole
                n = min(1 << 20, block * self.bs - at, size - at)
                yield bytes(n)
                at += n
            left, off = min(length * self.bs, size - at), place * self.bs
            while left > 0:
                n = min(1 << 20, left)
                yield bytes(n) if unwritten else self.pread(off, n)
                off += n
                left -= n
                at += n
        while at < size:
            n = min(1 << 20, size - at)
            yield bytes(n)
            at += n

    def xattrs(self, r):
        out = {}

        def entries(b, p, base):
            while p + 16 <= len(b) and b[p:p + 4] != b"\0\0\0\0":
                length, kind, at, _, size = struct.unpack_from("<BBHII", b, p)
                name = XATTR.get(kind, f"{kind}:") + b[p + 16:p + 16 + length].decode()
                out[name] = b[base + at:base + at + size].hex()
                p += (16 + length + 3) // 4 * 4

        extra = struct.unpack_from("<H", r, 128)[0] if self.inode_size > 128 else 0
        if extra and r[128 + extra:132 + extra] == struct.pack("<I", 0xEA020000):
            entries(r, 132 + extra, 132 + extra)
        block = struct.unpack_from("<I", r, 104)[0] | struct.unpack_from("<H", r, 118)[0] << 32
        if block:
            b = self.pread(block * self.bs, self.bs)
            if b[:4] != struct.pack("<I", 0xEA020000):
                raise ValueError("a broken block of labels")
            entries(b, 32, 0)
        return out

    def listdir(self, r):
        b, p = b"".join(self.data(r)), 0
        while p + 8 <= len(b):
            ino, step, length, _ = struct.unpack_from("<IHBB", b, p)
            if step < 8:
                break
            if ino:
                yield b[p + 8:p + 8 + length].decode(), ino
            p += step

    def walk(self, n=2, path="/"):
        r = self.inode(n)
        yield path, r
        if stat.S_ISDIR(self.meta(r)[0]):
            for name, i in sorted(self.listdir(r)):
                if name not in (".", ".."):
                    yield from self.walk(i, path.rstrip("/") + "/" + name)

    def look(self, path):
        n, parts = 2, [x for x in path.split("/") if x]
        for k, part in enumerate(parts):
            names = dict(self.listdir(self.inode(n)))
            if part not in names:
                raise FileNotFoundError(path)
            n = names[part]
            r = self.inode(n)
            if stat.S_ISLNK(self.meta(r)[0]) and k < len(parts) - 1:
                raise ValueError(f"{part} in {path} is a link to " + b"".join(self.data(r)).decode())
        return self.inode(n)

    def exists(self, path):
        try:
            self.look(path)
        except FileNotFoundError:
            return False
        return True

    def read(self, path):
        return b"".join(self.data(self.look(path)))

    def entry(self, path):
        """content, mode, uid, gid, SELinux label; a folder's content is empty"""
        r = self.look(path)
        mode, uid, gid = self.meta(r)[:3]
        body = b"" if stat.S_ISDIR(mode) else b"".join(self.data(r))
        return body, mode, uid, gid, bytes.fromhex(self.xattrs(r).get("security.selinux", ""))

    def find(self, regex):
        rx = re.compile(regex)
        for path, r in self.walk():
            if rx.search(path):
                yield path, self.meta(r)[5]

    def sums(self):
        """path -> mode, uid, gid, links, size, time, sha256, labels: all that tells two images apart"""
        out = {}
        for path, r in self.walk():
            mode, uid, gid, links, _, size = self.meta(r)
            digest = "-"
            if stat.S_ISREG(mode) or stat.S_ISLNK(mode):
                h = hashlib.sha256()
                for b in self.data(r):
                    h.update(b)
                digest = h.hexdigest()
            labels = ",".join(f"{k}={v}" for k, v in sorted(self.xattrs(r).items())) or "-"
            out[path] = (f"{mode:06o}", uid, gid, links, 0 if stat.S_ISDIR(mode) else size,
                         struct.unpack_from("<I", r, 16)[0], digest, labels)
        return out


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("sums", "ls", "find", "cat") or (sys.argv[1] != "sums" and len(sys.argv) != 4):
        sys.exit(__doc__)
    command, e = sys.argv[1], Ext4(sys.argv[2])
    if command == "sums":
        for path, s in e.sums().items():
            print(*s, path)
    elif command == "ls":
        for name, i in sorted(e.listdir(e.look(sys.argv[3]))):
            r = e.inode(i)
            m = e.meta(r)
            print(f"{m[0]:06o} {m[1]}:{m[2]} {m[5]:>10} {name}" + (" -> " + b"".join(e.data(r)).decode() if stat.S_ISLNK(m[0]) else ""))
    elif command == "find":
        for path, size in e.find(sys.argv[3]):
            print(f"{size:>10} {path}")
    else:
        for b in e.data(e.look(sys.argv[3])):
            sys.stdout.buffer.write(b)


if __name__ == "__main__":
    main()
