"""Inspect the generated Heroes4K module and supply its segments to the diskless test VM."""

import struct
from functools import lru_cache

from h4k import hooks
from h4k.patch import IMAGE_BASE, IMPORTS, THUNKS, checksum

# Exercise a non-preferred base inside the test VM's 32 MiB address space.
TEST_BASE = 0x1500000


def word(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def cstring(data, offset):
    return data[offset : data.index(0, offset)].decode("ascii")


@lru_cache(maxsize=2)
def dll_sections(base=TEST_BASE):
    # This fixture is specific to the module generated from src/hooks.s.
    dll = bytearray(hooks.DLL)
    pe = word(dll, 0x3C)
    assert dll[pe : pe + 6] == b"PE\x00\x00\x4c\x01"
    opt = pe + 24
    assert word(dll, opt + 16) == 0  # no code runs under the loader lock
    preferred = word(dll, opt + 28)
    stored = word(dll, opt + 64)
    struct.pack_into("<I", dll, opt + 64, 0)
    assert checksum(dll) == stored
    sections = {}
    memory = bytearray(word(dll, opt + 56))
    for index in range(struct.unpack_from("<H", dll, pe + 6)[0]):
        at = opt + 224 + index * 40
        name, size, rva, raw, disk = struct.unpack_from("<8sIIII", dll, at)
        assert word(dll, at + 36) & 0xA0000000 != 0xA0000000
        assert size <= raw and rva + size <= len(memory)
        memory[rva : rva + size] = dll[disk : disk + size]
        sections[name.rstrip(b"\0")] = (rva, size)
    table = word(dll, opt + 96)
    assert cstring(memory, word(memory, table + 12)) == hooks.DLL_NAME
    count, functions, names, order = struct.unpack_from("<4I", memory, table + 24)
    exports = {}
    code, size = sections[b".text"]
    for i in range(count):
        name = cstring(memory, word(memory, names + 4 * i))
        ordinal = struct.unpack_from("<H", memory, order + 2 * i)[0]
        address = word(memory, functions + 4 * ordinal)
        assert code <= address < code + size
        exports[name] = base + address
    assert tuple(exports) == hooks.EXPORTS

    # Only the nine references to our local .rdata constants move with this
    # DLL. The game's own addresses remain fixed.
    reloc, total = struct.unpack_from("<II", dll, opt + 96 + 5 * 8)
    page, block = struct.unpack_from("<II", memory, reloc)
    assert page == code and block == total
    table, length = sections[b".rdata"]
    targets = []
    for (fixup,) in struct.iter_unpack("<H", memory[reloc + 8 : reloc + block]):
        if not fixup:
            continue
        assert fixup >> 12 == 3
        at = page + (fixup & 4095)
        relative = word(memory, at) - preferred
        assert table <= relative < table + length
        targets.append(relative)
        struct.pack_into("<I", memory, at, base + relative)
    assert targets == list(range(table, table + 9 * 4, 4))
    return exports, (base, bytes(memory))


def game_sections(image):
    if len(image) == 0x691000:
        return []  # original game
    data = bytearray(image[0x691000:])
    directory, size = struct.unpack_from("<II", image, IMPORTS)
    if directory == 0x6442F8:
        assert data[: len(hooks.CODE) - 12] == hooks.CODE[:-12]
        return [(hooks.BASE, data)]  # standalone
    assert size == 280 and image[directory : directory + 240] == image[0x6442F8:0x6443E8]
    lookup, stamp, chain, name, iat = struct.unpack_from("<5I", image, directory + 240)
    assert stamp == chain == 0 and not any(image[directory + 260 : directory + size])
    assert cstring(image, name) == hooks.DLL_NAME
    exports, dll = dll_sections()
    start = THUNKS - IMAGE_BASE
    stubs = image[start : start + 6 * len(exports)]
    for slot, function in enumerate(hooks.EXPORTS):
        hint = word(image, lookup + slot * 4)
        assert cstring(image, hint + 2) == function
        entry = IMAGE_BASE + iat + slot * 4
        assert struct.unpack_from("<2sI", stubs, slot * 6) == (b"\xff\x25", entry)
        assert word(data, entry - hooks.BASE) == hint
        struct.pack_into("<I", data, entry - hooks.BASE, exports[function])
    assert word(image, lookup + len(exports) * 4) == 0
    assert word(data, entry - hooks.BASE + 4) == 0
    return [(THUNKS, stubs), (hooks.BASE, data), dll]
