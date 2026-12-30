"""Read and reshape the local, palette-indexed Heroes IV screen layouts."""

import io
import struct
from dataclasses import dataclass

from .resources import pack_string, string, take, u16


@dataclass
class Layer:
    name: str
    palette: bytes
    mode: int
    box: tuple
    body: bytes

    @classmethod
    def read(cls, src):
        colors = u16(src)
        if not (1 <= colors <= 256 and u16(src) == 1):
            raise ValueError("Invalid layer palette")
        palette = take(src, 3 * colors)
        name = string(src).decode("ascii")
        mode = take(src, 1)[0]
        box = struct.unpack("<4i", take(src, 16))
        w, h = box[2] - box[0], box[3] - box[1]
        if mode not in (0, 1, 4) or not (0 < w <= 3840 and 0 < h <= 2160):
            raise ValueError(f"Unsupported layer {name}: {mode}, {box}")
        spans = take(src, 8 * h)
        count = 0
        for left, end, offset in struct.iter_unpack("<HHI", spans):
            if offset != count or not left <= end <= w:
                raise ValueError(f"Inconsistent scanline in {name}")
            count += end - left
        # The reader at 0x595cae adds 0x83 before shifting by 7.
        extra = (count + 1) // 2 + (count + 131) // 128 if mode == 4 else 0
        return cls(name, palette, mode, box, spans + take(src, count + extra))

    def encode(self):
        return (
            struct.pack("<HH", len(self.palette) // 3, 1)
            + self.palette
            + pack_string(self.name.encode("ascii"))
            + struct.pack("<B4i", self.mode, *self.box)
            + self.body
        )

    def move(self, dx, dy):
        x, y, right, bottom = self.box
        self.box = x + dx, y + dy, right + dx, bottom + dy

    def rows(self):
        """Yield cropped scanlines as (left, colors, opacity or None)."""
        start = (self.box[3] - self.box[1]) * 8
        spans = list(struct.iter_unpack("<HHI", self.body[:start]))
        pixels = spans[-1][2] + spans[-1][1] - spans[-1][0]
        alpha = None
        if self.mode == 4:
            packed = self.body[start + pixels : start + pixels + (pixels + 1) // 2]
            alpha = bytearray(len(packed) * 2)
            alpha[::2] = packed.translate(bytes(i & 15 for i in range(256)))
            alpha[1::2] = packed.translate(bytes(i >> 4 for i in range(256)))
        for left, end, pos in spans:
            stop = pos + end - left
            yield (
                left,
                self.body[start + pos : start + stop],
                None if alpha is None else bytes(alpha[pos:stop]),
            )

    def replace(self, box, rows):
        """Rebuild row offsets, packed alpha and two-bit block classifications."""
        x, y, right, bottom = box
        spans, pixels, alpha = bytearray(), bytearray(), bytearray()
        for left, colors, opacity in rows:
            if not 0 <= left <= left + len(colors) <= right - x:
                raise ValueError(f"Bad new span in {self.name}")
            spans += struct.pack("<HHI", left, left + len(colors), len(pixels))
            pixels += colors
            if self.mode == 4:
                if len(opacity) != len(colors):
                    raise ValueError("Mismatched alpha length")
                alpha += opacity
        if len(spans) != 8 * (bottom - y):
            raise ValueError("Mismatched layer height")
        if self.mode == 4:
            summary = bytearray((len(pixels) + 131) // 128)
            for i in range(0, len(pixels), 32):
                block = alpha[i : i + 32]
                # All transparent, all opaque, binary mask, or fractional.
                clear, solid = block.count(0), block.count(15)
                flag = (
                    0
                    if clear == len(block)
                    else 1 if solid == len(block) else 2 if solid + clear == len(block) else 3
                )
                summary[i // 128] |= flag << ((i // 32 % 4) * 2)
            if len(alpha) % 2:
                alpha.append(0)
            pixels.extend(lo | hi << 4 for lo, hi in zip(alpha[::2], alpha[1::2]))
            pixels += summary
        self.box = box
        self.body = bytes(spans + pixels)


def decode_layout(data):
    src = io.BytesIO(data)
    layers = [Layer.read(src) for _ in range(u16(src))]
    if src.read(1):
        raise ValueError("Trailing data in screen layout")
    return layers


def encode_layout(layers):
    return struct.pack("<H", len(layers)) + b"".join(layer.encode() for layer in layers)
