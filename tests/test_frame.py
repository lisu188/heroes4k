"""Frame checks use synthetic colors, positions and archive members."""

import argparse
import io
import struct
import unittest

from h4k.layers import encode_layout
from h4k.modes import Layout
from h4k.resources import archive
from .frame import (
    count_matches,
    frame_size,
    measure,
    measure_stock,
    picture_samples,
    read_ppm,
    samples,
)
from .test_layouts import sample


class Frame(unittest.TestCase):
    def test_exact_capture(self):
        pixel = b"\n\x08\xa1"
        image = b"P6\n1 1\n255\n" + pixel
        self.assertEqual(read_ppm(io.BytesIO(image), (1, 1)), pixel)
        for wrong in (
            image.replace(b"P6", b"P3"),
            image.replace(b"1 1", b"2 1"),
            image.replace(b"255", b"127"),
            image[:-1],
            image + b"\0",
        ):
            with self.assertRaises(ValueError):
                read_ppm(io.BytesIO(wrong), (1, 1))

    def test_channel_order_and_offset(self):
        box = (1, 1, 4, 2)
        layer = sample("LEft", box, 4)
        layer.palette = bytes([0, 0, 0, 0, 0, 0, 255, 54, 18])
        layer.replace(box, [(1, bytes([2, 2]), bytes([8, 15]))])
        self.assertEqual(list(samples(layer, 1)), [(3, 1, (18, 54, 255))])
        pixels = bytes(21) + bytes([16, 52, 248])
        self.assertEqual(count_matches(pixels, (4, 2), samples(layer, 1)), (1, 1))
        self.assertEqual(count_matches(bytes(24), (4, 2), samples(layer, 1)), (0, 1))
        with self.assertRaises(ValueError):
            count_matches(pixels, (3, 2), samples(layer, 1))

    def test_wrong_position(self):
        size = 1366, 768
        layers = [sample("LEft", (0, 0, 1, 1)), sample("Right", (1365, 767, 1366, 768))]
        data = archive({"layers.adventure.1024.h4d": encode_layout(layers)})
        pixels = bytes([255] * 3) + bytes(3 * (1366 * 768 - 1))
        scores = measure(pixels, size, io.BytesIO(data), "adventure")
        self.assertEqual(scores, {"left": (1, 1), "right": (0, 1)})
        with self.assertRaises(ValueError):
            measure(pixels, size, io.BytesIO(data), "menu.main")

    def test_stock_fallback(self):
        size = frame_size("800X600", True)
        self.assertEqual(size, (800, 600))
        with self.assertRaises(argparse.ArgumentTypeError):
            frame_size("800x600", False)
        with self.assertRaises(argparse.ArgumentTypeError):
            frame_size("3840x2160", True)
        source = {
            "layers.menu.main.0800.h4d": encode_layout(
                [sample("New_Released", (799, 599, 800, 600))]
            )
        }
        frame = bytes(3 * (800 * 600 - 1)) + bytes([255] * 3)
        self.assertEqual(measure_stock(frame, size, source, "menu.main"), {"new_released": (1, 1)})
        with self.assertRaises(ValueError):
            measure_stock(frame, (1280, 720), source, "menu.main")
        with self.assertRaises(ValueError):
            measure_stock(frame[:-1], size, source, "menu.main")

    def test_center_picture(self):
        # Two distinctive colors, two covered by buttons and four black pixels.
        raw = struct.pack("<4I", 1, 2, 4, 24)
        raw += bytes([22, 33, 99]) + bytes(6) + bytes([255]) * 3
        raw += bytes(3) + bytes([62, 83, 55]) + bytes(3) + bytes([255]) * 3
        skin = Layout(0, 4, 2)
        size = 8, 6
        points = list(picture_samples(raw, skin, size, 1))
        self.assertEqual(points, [(2, 2, (99, 33, 22)), (3, 3, (55, 83, 62))])
        frame = bytearray(8 * 6 * 3)
        for x, y, color in points:
            at = 3 * (y * 8 + x)
            frame[at : at + 3] = bytes(color)
        self.assertEqual(count_matches(frame, size, points), (2, 2))
        self.assertEqual(count_matches(bytes(3) + frame[:-3], size, points), (0, 2))
        with self.assertRaises(ValueError):
            list(picture_samples(raw[:-1], skin, size))
