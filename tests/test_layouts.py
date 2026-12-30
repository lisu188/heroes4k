"""Synthetic layers exercise border tiling, palette masks, and control movement."""

import struct
import unittest

from h4k.layers import Layer, decode_layout, encode_layout
from h4k.screens import adventure, surround

PALETTE = b"\0\0\0\x08\x08\x08\xff\xff\xff"


def sample(name, box, mode=1):
    layer = Layer(name, PALETTE, mode, box, b"")
    w = box[2] - box[0]
    h = box[3] - box[1]
    row = bytes([2]) * w
    layer.replace(box, [(0, row, bytes([15]) * w)] * h)
    return layer


class Layers(unittest.TestCase):
    def test_packed_alpha(self):
        for count in (1, 2, 31, 32, 33, 124, 125, 126, 127, 128, 129, 256, 511):
            box = (0, 0, count, 1)
            layer = sample("test", box, 4)
            self.assertEqual(len(layer.body), 8 + count + (count + 1) // 2 + (count + 131) // 128)
            alpha = bytes(i % 16 for i in range(count))
            row = (0, b"\x01" * count, alpha)
            layer.replace(box, [row])
            if count > 1:
                self.assertEqual(layer.body[8 + count], 0x10)
            (loaded,) = decode_layout(encode_layout([layer]))
            self.assertEqual(list(loaded.rows()), [row])

    def test_alpha_summary(self):
        box = (0, 0, 128, 1)
        alpha = bytes(32) + bytes([15]) * 32 + bytes([0, 15]) * 16 + bytes([8]) * 32
        layer = sample("test", box, 4)
        layer.replace(box, [(0, b"\x02" * 128, alpha)])
        self.assertEqual(layer.body[-2:], bytes([0b11100100, 0]))

    def test_original_control_shapes(self):
        sidebar = sample("Right", (946, 0, 1280, 1024), 0)
        end = sample("end_turn", (1209, 925, 1273, 1014))
        top = sample("Top", (0, 0, 934, 16), 0)
        left = sample("Left_Border", (6, 80, 58, 1024), 4)
        bottom = sample("Bottom", (58, 1016, 880, 1024), 0)
        art = end.body
        layers = [sidebar, end, top, left, bottom]
        adventure(layers, 2560, 1136)
        self.assertEqual(sidebar.box, (3506, 0, 3840, 2160))
        self.assertEqual(end.box, (3769, 1493, 3833, 1582))
        self.assertEqual(end.body, art)
        self.assertEqual(top.box, (0, 0, 3494, 16))
        self.assertEqual(left.box, (6, 80, 58, 2160))
        self.assertEqual(bottom.box, (58, 2152, 3440, 2160))
        self.assertEqual(decode_layout(encode_layout(layers)), layers)

    def test_fixed_screen_center(self):
        layer = sample("Background", (0, 822, 1280, 1024), 4)
        layer.move(320, 28)
        surround(layer, 640, 56)
        self.assertEqual(layer.box, (0, 0, 1920, 1080))
        pixels = list(layer.rows())
        # Preserve town artwork and leave its animated picture visible.
        self.assertEqual(pixels[850][1][320:1600], bytes([2]) * 1280)
        self.assertEqual(pixels[200][2][320:1600], bytes(1280))
        self.assertEqual(pixels[200][2][319], 15)
        self.assertEqual(pixels[1052][2][320], 15)

    def test_bad_span(self):
        layer = sample("a", (0, 0, 2, 1))
        layer.body = struct.pack("<HHI", 0, 3, 0) + b"ab"
        with self.assertRaisesRegex(ValueError, "scanline"):
            decode_layout(encode_layout([layer]))
