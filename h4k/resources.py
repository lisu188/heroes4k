"""Read the game's local H4R tables and produce a small, independent overlay."""

import gzip
import io
import struct
from pathlib import Path

from .patch import verify

TEXT_SHA256 = "54cf38a5b58d5dee0420fcda9b0f8dbc74114539ac0cdbaddabd2ac708a4b433"
README_SHA256 = "540589d912c99a86e68a8d2a35e2b61e201b00f06f2b5de33f1482031ba64f48"


def take(src, n):
    result = src.read(n)
    if len(result) != n:
        raise ValueError("Truncated game resource")
    return result


def u16(src):
    return int.from_bytes(take(src, 2), "little")


def u32(src):
    return int.from_bytes(take(src, 4), "little")


def string(src):
    return take(src, u16(src))


def pack_string(value):
    return struct.pack("<H", len(value)) + value


def directory(src):
    if take(src, 4) != b"H4R\x05":
        raise ValueError("Not a Heroes IV H4R archive")
    src.seek(u32(src))
    count = u32(src)
    if count > 32768:
        raise ValueError("Invalid archive member count")
    result = {}
    for _ in range(count):
        pos, size, expanded, _stamp = struct.unpack("<4I", take(src, 16))
        name = string(src).decode("latin-1")
        string(src)  # original build directory
        string(src)  # alternate name
        method = u32(src)
        result[name] = (pos, size, expanded, method)
    return result


def member(src, index, name):
    if name not in index:
        raise ValueError(f"Missing game resource {name}")
    pos, size, expanded, method = index[name]
    if not (0 < size <= 32 << 20 and 0 < expanded <= 32 << 20):
        raise ValueError(f"Unexpected size for {name}")
    src.seek(pos)
    content = take(src, size)
    if method == 3:
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as compressed:
            content = compressed.read(expanded + 1)
    elif method != 0:
        raise ValueError(f"Unknown compression for {name}")
    if len(content) != expanded:
        raise ValueError(f"Incorrect resource size for {name}")
    return content


def archive(resources):
    """Write a version 5 directory and gzip members with no build paths."""
    header = bytearray(b"H4R\x05" + struct.pack("<II", 8, len(resources)))
    cursor = len(header) + sum(26 + len(name) for name in resources)
    bodies = bytearray()
    for name, value in sorted(resources.items()):
        packed = gzip.compress(value, compresslevel=6, mtime=0)
        # CPython 3.11/12 delegate mtime=0 to zlib, which may expose the
        # host OS in gzip byte 9. Use the same header on Linux and Windows.
        packed = packed[:9] + b"\xff" + packed[10:]
        header += struct.pack("<4I", cursor, len(packed), len(value), 0)
        header += pack_string(name.encode("ascii")) + struct.pack("<HHI", 0, 0, 3)
        bodies.extend(packed)
        cursor += len(packed)
    return bytes(header + bodies)


def decode_table(data):
    src = io.BytesIO(data)
    rows = [[string(src) for _ in range(u16(src))] for _ in range(u32(src))]
    # strings.Text has a sorted index of row numbers after the strings.
    # No key or row moves, so retain that index byte for byte.
    return rows, src.read()


def encode_table(rows, suffix=b""):
    out = bytearray(struct.pack("<I", len(rows)))
    for row in rows:
        out.extend(struct.pack("<H", len(row)))
        for text in row:
            out.extend(pack_string(text))
    return bytes(out) + suffix


TRANSFORM = (
    b"Levels 1-2 become Skeletons, 3 Ghosts, 4 Vampires. Black and "
    b"Faerie Dragons become Bone Dragons. Experience limits the number."
)
HELP = {
    "table.Artifacts.h4d": (
        b"ankh_of_life",
        7,
        b"Adds 10 percentage points to Resurrection. A hero without "
        b"the skill recovers 10% of eligible casualties.",
    ),
    "table.skills.h4d": (b"combat_grandmaster", 2, None),
    "table.buildings.h4d": (b"skeleton transformer", 9, TRANSFORM),
    "strings.Text.h4d": (b"skeleton_transformer_text.misc", 1, TRANSFORM),
    "table.Spells.h4d": (
        b"sanctuary",
        33,
        b"Protects friendly troops from spells and attacks for up to 6 rounds. "
        b"Any action except defend, wait or move ends it. Your entire side "
        b"must wait 3 rounds after it ends to cast it again.",
    ),
}


def help_resources(path: Path):
    original = path.read_bytes()
    verify(original, TEXT_SHA256, "Data/text.h4r")
    src = io.BytesIO(original)
    index = directory(src)
    result = {}
    for name, (key, col, text) in HELP.items():
        rows, suffix = decode_table(member(src, index, name))
        matches = [row for row in rows if row and row[0] == key]
        if len(matches) != 1 or len(matches[0]) <= col:
            raise ValueError(f"Expected one field for {key!r} in {name}")
        row = matches[0]
        if text is None:
            if row[col].count(b"by 4.") != 1:
                raise ValueError("Unexpected Grandmaster Melee description")
            text = row[col].replace(b"by 4.", b"by 6.")
        row[col] = text
        result[name] = encode_table(rows, suffix)
    return result


def corrected_readme(path: Path):
    data = path.read_bytes()
    verify(data, README_SHA256, "Readme.txt")
    lines = data.splitlines(keepends=True)
    lines[78] = b"Hundreds  250-499\r\n"
    lines[178:180] = [
        b"Sanctuary lasts up to 6 rounds. Once it ends, the entire side must\r\n",
        b"wait 3 rounds before casting it again. Turn order affects the boundary.\r\n",
    ]
    return b"Heroes4K - corrected local reference\r\n\r\n" + b"".join(lines)
