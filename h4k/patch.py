"""Version-specific, offline edits to a private copy of Heroes IV."""

import hashlib
import struct
from array import array

from . import hooks
from .modes import layout_for

EXE_SHA256 = "b7c2f6caeeba640b1c5f1d812b172938bb4dd4ec62e34ec93ad827bd1ffaec87"
IMAGE_BASE = 0x400000
PE = 0x118
OPTIONAL = PE + 24
ALIGNMENT = 4096
SECTION_TABLE = OPTIONAL + 0xE0
DIRECTORIES = OPTIONAL + 96
IMPORTS = DIRECTORIES + 8
LOAD_CONFIG = DIRECTORIES + 10 * 8
# The final aligned bytes of the original .text section hold the short
# import thunks needed by the game's five-byte calls.
THUNKS = 0x96F310
CONFIG_OFFSET = 0x900
DDRAW7 = bytes.fromhex("c05ee6159c3bd211b92f00609797ea5b")
DDRAW4 = bytes.fromhex("9a50599cbd39d1118c4a00c04fd930c5")
# Immediate operands used for dispatch, mode changes, and DirectDraw
# enumeration in each of the three classes. Identical numbers elsewhere
# have unrelated uses. Image.constant checks every operand before writing.
WIDTHS = (
    (
        0x4ACCFD,
        0x4ACE06,
        0x4ADF60,
        0x4B56F2,
        0x4B5799,
        0x4B57B1,
        0x584267,
        0x62B8DB,
        0x69FBCB,
        0x76DA15,
        0x76E535,
        0x773E81,
        0x773F2C,
        0x773F44,
        0x7CA793,
        0x7CA847,
        0x7CBA74,
        0x8AC64B,
        0x8C8F90,
        0x8D2B6D,
    ),
    (
        0x4A35A8,
        0x4A397F,
        0x4ACD09,
        0x4B56FD,
        0x58427A,
        0x62B8F0,
        0x69FBDA,
        0x76DA20,
        0x76E552,
        0x773E8C,
        0x7CA91D,
        0x7CA9D1,
        0x8AC652,
        0x8D2B7D,
    ),
    (
        0x4A35AF,
        0x4A398A,
        0x4ACD11,
        0x4AD91E,
        0x4B5706,
        0x4B5737,
        0x62B8F7,
        0x69FBE5,
        0x76DA27,
        0x76E563,
        0x773E95,
        0x773EB2,
        0x773ECA,
        0x7CAAA7,
        0x7CAB5B,
        0x8AC659,
        0x8D2B8D,
    ),
)
HEIGHTS = (
    (0x4B5794, 0x4B57B9, 0x584270, 0x773F27, 0x773F4C, 0x8D2B76),
    (0x4B5759, 0x4B5776, 0x584284, 0x773EEC, 0x773F09, 0x8D2B86),
    (0x8D2B96,),
)
CAPTIONS = (0xA75930, 0xA75918, 0xA758F8)


def verify(data, expected, name):
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(
            f"{name} is not the supported English GOG file. "
            f"Expected SHA-256 {expected}, found {actual}."
        )


def checksum(image):
    """PE checksum with the checksum field already zeroed."""
    words = array("H", image)
    if struct.pack("=H", 1) != b"\1\0":
        words.byteswap()
    total = sum(words)
    while total > 65535:
        total = (total & 65535) + (total >> 16)
    return total + len(image)


def link_imports(image, section):
    """Add the game's one new DLL to its existing load-time dependencies."""
    base = hooks.BASE - IMAGE_BASE
    original, length = struct.unpack_from("<II", image, IMPORTS)
    if (original, length) != (0x6442F8, 260) or any(
        image[original + length - 20 : original + length]
    ):
        raise ValueError("Unexpected Heroes IV import directory")
    # Keep the new directory, hints and lookup table together with the
    # original import names in .rdata. Only the new IAT goes into .h4k.
    rdata = SECTION_TABLE + 40
    used, rva, capacity, pos = struct.unpack_from("<4I", image, rdata + 8)
    directory = (rva + used + 15) & ~15
    imports = image[original : original + length - 20]
    descriptor = len(imports)
    imports.extend(bytes(40))
    library = directory + len(imports)
    imports.extend(hooks.DLL_NAME.encode("ascii") + b"\0")
    imports.extend(bytes(-len(imports) % 4))
    names = bytearray()
    for hint, name in enumerate(hooks.EXPORTS):
        names.extend(struct.pack("<I", directory + len(imports)))
        imports.extend(struct.pack("<H", hint) + name.encode("ascii") + b"\0")
        imports.extend(bytes(len(imports) % 2))
    names.extend(bytes(4))
    imports.extend(bytes(-len(imports) % 4))
    lookup = directory + len(imports)
    imports.extend(names)
    addresses = base + len(section)
    section.extend(names)
    struct.pack_into("<5I", imports, descriptor, lookup, 0, 0, library, addresses)
    end = directory + len(imports)
    if pos != rva or end > rva + capacity or any(image[directory:end]):
        raise ValueError("Unexpected Heroes IV read-only data alignment")
    image[directory:end] = imports
    struct.pack_into("<I", image, rdata + 8, end - rva)
    struct.pack_into("<II", image, IMPORTS, directory, length + 20)

    # The additional import address table is in writable, non-executable
    # data. Leave the game's original IAT and section permissions unchanged.
    start = THUNKS - IMAGE_BASE
    size, rva, raw_size, file_pos = struct.unpack_from("<4I", image, SECTION_TABLE + 8)
    end = start + 6 * len(hooks.EXPORTS)
    if not (rva == file_pos and rva + size <= start < end <= rva + raw_size):
        raise ValueError("Unexpected Heroes IV text section")
    if any(image[start:end]):
        raise ValueError("Expected unused file alignment bytes after the game code")
    for slot in range(len(hooks.EXPORTS)):
        struct.pack_into(
            "<2sI", image, start + 6 * slot, b"\xff\x25", IMAGE_BASE + addresses + 4 * slot
        )
    struct.pack_into("<I", image, SECTION_TABLE + 8, end - rva)


class Image:
    def __init__(self, original, *, linked=True):
        verify(original, EXE_SHA256, "heroes4.exe")
        self.data = bytearray(original)
        self.edits = []
        self.linked = linked
        self.code = bytearray(hooks.ENTRY["resource_name"] - hooks.BASE)
        if not linked:
            self.code[: len(hooks.CODE)] = hooks.CODE

    def edit(self, va, replacement, expected=None):
        # .text, .rdata and the initialized part of .data are file aligned.
        pos = va - IMAGE_BASE
        end = pos + len(replacement)
        if pos < 0x1000 or end > 0x68E000:
            raise ValueError(f"Unmapped patch at {va:#x}")
        if expected is not None and self.data[pos:end] != expected:
            raise ValueError(f"Unexpected instruction or value at {va:#x}")
        if any(start < end and pos < stop for start, stop in self.edits):
            raise ValueError(f"Overlapping edits at {va:#x}")
        self.data[pos:end] = replacement
        self.edits.append((pos, end))

    def constant(self, va, before, after):
        self.edit(va, struct.pack("<I", after), struct.pack("<I", before))

    def entry(self, name):
        if self.linked:
            return THUNKS + 6 * hooks.EXPORTS.index(name)
        return hooks.ENTRY[name]

    def hook(self, va, target, span=5, jump=False):
        opcode = b"\xe9" if jump else b"\xe8"
        disp = self.entry(target) - va - 5
        self.edit(va, opcode + struct.pack("<i", disp) + b"\x90" * (span - 5))

    def gameplay(self):
        # Keep the original autosaves and high scores out of the mod's paths.
        self.edit(0xA52184, b"h4ksv/", b"games/")
        self.edit(0xA69AF4, b"h4ksv", b"games")
        self.edit(0xA6F8B0, b"data\\h4k_scores.dat\0", b"data\\high_scores.dat")
        self.edit(0xA6F624, b"4k_display", b"resolution")
        self.hook(0x81F16E, "load_stat", 6)
        self.hook(0x81F709, "load_population")
        self.hook(0x470C61, "hire", 12)
        self.hook(0x470DF0, "tavern_day", jump=True)
        self.hook(0x89A997, "prison", 9)
        self.hook(0x7E1163, "forecast")
        self.hook(0x7E14EB, "breakdown")

    def directdraw4(self):
        """Use the Windows 98 factory and request the IDirectDraw4 interface."""
        self.edit(
            0xA44C9C,
            b"\0\0DirectDrawCreate\0\0\0",
            b"\x08\0DirectDrawCreateEx\0",
        )
        self.edit(0x9995F0, DDRAW4, DDRAW7)
        self.hook(0x8D27F5, "legacy_display")

    def display(self, width, height):
        """Map one slot to the chosen size. Keep native controls and captions."""
        slot, base_w, base_h = layout_for(width, height)
        self.edit(
            0xA87760 + 6 * slot,
            struct.pack("<HHB", width, height, 1),
            struct.pack("<HHB", base_w, base_h, 0),
        )
        for symbol, value in (
            ("active_width", width),
            ("skin_width", base_w),
            ("skin_height", base_h),
        ):
            struct.pack_into("<I", self.code, hooks.ENTRY[symbol] - hooks.BASE, value)

        # Start this copy in its own mode even if the original last ran at
        # 800x600. Keep the original fullscreen/window setting and setup path.
        start = b"\xc7\x44\x24\x4c" + struct.pack("<I", width)
        start += b"\xbe" + struct.pack("<I", height)
        self.edit(0x73D922, start + b"\xeb" + bytes([0x73D986 - 0x73D922 - len(start) - 2]))

        for va in WIDTHS[slot]:
            self.constant(va, base_w, width)
        for va in HEIGHTS[slot]:
            self.constant(va, base_h, height)
        if slot == 0:
            self.hook(0x4A35B5, "small_view", 12)
        else:
            va = 0x4A35DF if slot == 1 else 0x4A35C9
            self.constant(va, (base_w - 800) // 2, (width - 800) // 2)
            self.constant(va + 10, (base_h - 600) // 2, (height - 600) // 2)

        # Several windows identify a mode by width alone. A 1280x720,
        # 1280x768 or 1280x800 build cannot also offer stock 1280x1024.
        if slot != 2 and width == 1280:
            self.constant(0xA8776C, 1280 + (1024 << 16), 0)
            for va in WIDTHS[2]:
                self.constant(va, 1280, 0)

        # The stock width comparison reuses 1024 as the height of mode 3.
        # Load the fullscreen byte directly so the third height is independent.
        third_height = struct.pack("<I", height if slot == 2 else 1024)
        self.edit(0x4B5710, b"\x0f\xb6\x93\xfc\0\0\0\xbd" + third_height + b"\x90\x90")
        self.edit(0x773E9F, b"\x0f\xb6\x86\xfc\0\0\0\xbf" + third_height + b"\x90\x90")
        # Only the caption is text. The neighboring IDs identify controls
        # in dialog.options and must keep their stock names.
        # All three fields occupy 12 bytes including padding. The 1024
        # skin also covers four-digit heights from 1000 through 1022.
        self.edit(
            CAPTIONS[slot],
            f"{width} x {height}\0".encode("ascii").ljust(12, b"\0"),
            f"{base_w} x {base_h}".encode("ascii").ljust(12, b"\0"),
        )

        self.hook(0x75FA98, "guild_class", 6)
        self.hook(0x8D2819, "startup_display", jump=True)
        self.hook(0x8D2848, "startup_format")
        self.hook(0x8D286D, "initial_surface")
        self.hook(0x8D2CC5, "surface_format")
        self.hook(0x8D2CDB, "window_clipper", 0x8D2D00 - 0x8D2CDB)
        self.hook(0x8D2DEF, "surface_format", 7)
        self.hook(0x8D3933, "display_surface")
        for va in (0x773F59, 0x4B57C6):
            self.hook(va, "resize_client")
        self.hook(0x76DBD8, "menu_picture")
        self.hook(0x8B683A, "town_picture")
        for va in (0x62AE28, 0x62C608):
            self.hook(va, "battlefield")
        for va in (0x8B40BB, 0x8B43BB, 0x8B61E4, 0x8B66F5, 0x8B6A3B):
            self.hook(va, "town_size")

    def finish(self, archive_name="Heroes4K.h4r"):
        """Append one section after .rsrc, outside the game's BSS."""
        image = self.data
        rva = hooks.BASE - IMAGE_BASE
        self.hook(0x73CFED, "overlay")
        section = self.code + b"data/" + archive_name.encode("ascii") + b"\0"
        header = SECTION_TABLE + 4 * 40
        # The linker stored the game's load configuration immediately after
        # the last section header. Preserve all 64 bytes, including affinity.
        config, length = struct.unpack_from("<II", image, LOAD_CONFIG)
        if (
            struct.unpack_from("<I", image, OPTIONAL + 56)[0] != rva
            or (config, length) != (header, 64)
            or len(image) % ALIGNMENT
            or len(section) > CONFIG_OFFSET
        ):
            raise ValueError("Unexpected PE section layout")
        section.extend(bytes(CONFIG_OFFSET - len(section)))
        section.extend(image[config : config + length])
        struct.pack_into("<II", image, LOAD_CONFIG, rva + CONFIG_OFFSET, length)
        if self.linked:
            link_imports(image, section)
        if len(section) > ALIGNMENT:
            raise ValueError("Heroes4K section exceeds one page")
        struct.pack_into(
            "<8s6I2HI",
            image,
            header,
            b".h4k",
            len(section),
            rva,
            ALIGNMENT,
            len(image),
            0,
            0,
            0,
            0,
            0xC0000040 if self.linked else 0x60000020,
        )
        struct.pack_into("<H", image, PE + 6, 5)
        field = OPTIONAL + (8 if self.linked else 4)
        struct.pack_into("<I", image, field, struct.unpack_from("<I", image, field)[0] + ALIGNMENT)
        struct.pack_into("<I", image, OPTIONAL + 56, rva + ALIGNMENT)
        image.extend(section.ljust(ALIGNMENT, b"\0"))
        struct.pack_into("<I", image, OPTIONAL + 64, 0)
        struct.pack_into("<I", image, OPTIONAL + 64, checksum(image))
        return bytes(image)
