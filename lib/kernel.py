"""A kernel's own table of names, read out of its image, and a module's needs held against it.

Made for arm64 kernels 6.1, the image unpacked."""
import re
import struct


def names(d):
    """Every name in the kernel's table, as (type letter, name)."""
    digits = b"".join(b"%d\0" % i for i in range(10))
    for m in re.finditer(re.escape(digits), d):
        p = m.start()
        for _ in range(0x30):                       # back over the 0x30 tokens before "0"
            p = d.rindex(b"\0", 0, p - 1) + 1
        for start in (p, *(p + k for k in range(1, 9))):
            if start % 8:
                continue
            tokens, q = [], start
            for _ in range(256):
                e = d.index(b"\0", q)
                tokens.append(d[q:e])
                q = e + 1
            index, off, good = struct.unpack_from("<256H", d, (q + 7) & ~7), 0, True
            for i in range(256):
                if index[i] != off:
                    good = False
                    break
                off += len(tokens[i]) + 1
            if good:
                return _list(d, start, tokens)
    raise ValueError("no table of names in this kernel")


def _decode(d, q, n, tokens):
    out = []
    for _ in range(n):
        length = d[q]
        q += 1
        if length & 0x80:
            length = (length & 0x7F) | (d[q] << 7)
            q += 1
        if not length:
            return None
        out.append(b"".join(tokens[c] for c in d[q:q + length]))
        q += length
    return out


def _list(d, start, tokens):
    good = re.compile(rb"[A-Za-z?][ -~]+$")
    for p in range(start - 8, max(0, start - (12 << 20)), -8):
        n, zero = struct.unpack_from("<II", d, p)
        if zero or not 40000 < n < 500000:
            continue
        some = _decode(d, p + 8, 600, tokens)
        if some and all(good.match(x) for x in some):
            every = _decode(d, p + 8, n, tokens)
            if every and all(good.match(x) for x in every):
                return [(chr(x[0]), x[1:].decode()) for x in every]
    raise ValueError("no list of names in this kernel")


def needs(module):
    """The names a kernel module asks the kernel for."""
    if module[:4] != b"\x7fELF":
        raise ValueError("the module is no ELF file")
    at = struct.unpack_from("<Q", module, 40)[0]
    step, count, _ = struct.unpack_from("<HHH", module, 58)
    sections = [struct.unpack_from("<IIQQQQIIQQ", module, at + i * step) for i in range(count)]
    out = []
    for s in sections:
        if s[1] != 2:
            continue
        strings = sections[s[6]][4]
        for o in range(s[4] + 24, s[4] + s[5], 24):
            name, _, _, section, _, _ = struct.unpack_from("<IBBHQQ", module, o)
            if section == 0 and name:
                out.append(module[strings + name:module.index(b"\0", strings + name)].decode())
    return out


def missing(kernel, module):
    """How many names the module asks for, and which of them the kernel lacks.
    A compiler's tail on a kernel name (.llvm.123, $abc) is cut, as the loader does."""
    have = {re.split(r"\$|\.llvm\.", n)[0] for _, n in names(kernel)}
    wanted = needs(module)
    return len(wanted), [n for n in wanted if n not in have]
