"""Every lens for every camera app: Samsung's camera provider, its short list answered by the full one.

The provider keeps two lists of cameras. The short one, 0 to 4, is all that Android
asks for; One UI asks for a second one, with each lens as a camera of its own, and
gives it to the apps it chooses. Here the function behind the short list jumps to
the one behind the full list: two instructions in one library. LineageOS names the
same cameras to Android in its own provider (EXTRA_IDS)."""
import struct

from common import Stop

LIBRARY = "/lib64/libsamsungcamerahwl_impl.so"
OURS = "/system/etc/s24u/libsamsungcamerahwl_impl.so"
CLASS = b"SamsungCameraProviderImpl"
SHORT, FULL = CLASS + b"15GetCameraIdListE", CLASS + b"18GetCameraIdListAllE"
PACIASP, BTI_C, B = 0xD503233F, 0xD503245F, 0x14000000


def _place(b, name):
    """Where the one function with this in its name starts: (address, place in the file)."""
    sections, = struct.unpack_from("<Q", b, 40)
    count, = struct.unpack_from("<H", b, 60)
    table = [struct.unpack_from("<IIQQQQIIQQ", b, sections + 64 * i) for i in range(count)]
    symbols = next(s for s in table if s[1] == 11)          # SHT_DYNSYM
    names, found = table[symbols[6]][4], set()
    for i in range(symbols[5] // 24):
        at, _, _, _, value, _ = struct.unpack_from("<IBBHQQ", b, symbols[4] + 24 * i)
        if value and name in b[names + at:b.index(0, names + at)]:
            found.add(value)
    if len(found) != 1:
        raise Stop(f"Samsung's camera provider has {len(found)} functions named {name.decode()}, not one")
    address = found.pop()
    segments, = struct.unpack_from("<Q", b, 32)
    for i in range(struct.unpack_from("<H", b, 56)[0]):
        kind, _, offset, start, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", b, segments + 56 * i)
        if kind == 1 and start <= address < start + size:
            return address, offset + address - start
    raise Stop("a function of Samsung's camera provider lies outside its file")


def every_lens(library):
    """The library with the short list answered by the full one."""
    b = bytearray(library)
    (short, at), (full, there) = _place(b, SHORT), _place(b, FULL)
    if any(struct.unpack_from("<I", b, x)[0] != PACIASP for x in (at, there)):
        raise Stop("the functions behind Samsung's camera lists don't start as this knows them")
    # the call comes by a pointer into guarded code: the first word has to be a
    # landing mark, or the provider dies at it with SIGILL (measured)
    struct.pack_into("<II", b, at, BTI_C, B | ((full - short - 4) // 4 & 0x3FFFFFF))
    return bytes(b)
