"""Frame checks use synthetic colors, positions and archive members."""

import argparse
import io
import struct
import unittest

from h4k.layers import decode_layout, encode_layout
from h4k.modes import Layout
from h4k.resources import archive
from h4k.screens import reshape, surround
from .frame import (
    check_regions,
    count_matches,
    frame_size,
    measure,
    measure_layout,
    measure_stock,
    picture_samples,
    read_ppm,
    samples,
)
from .test_layouts import sample


class Frame(unittest.TestCase):
    def test_require_each_region(self):
        scores = {"menu picture": (10000, 10000), "left bevel": (0, 258), "right bevel": (9, 10)}
        check_regions(scores, 0)
        with self.assertRaisesRegex(ValueError, "Below 90% in left bevel$"):
            check_regions(scores, 90)
        scores["left bevel"] = (258, 258)
        check_regions(scores, 90)
        with self.assertRaisesRegex(ValueError, "right bevel"):
            check_regions(scores, 91)
        # A rounded 90.0% on screen is still less than 90% here.
        with self.assertRaisesRegex(ValueError, "picture"):
            check_regions({"picture": (8999, 10000)}, 90)
        for invalid in (-1, 101):
            with self.assertRaises(ValueError):
                check_regions(scores, invalid)
        for empty in ({}, {"bevel": (0, 0)}):
            with self.assertRaises(ValueError):
                check_regions(empty, 0)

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

    def test_menu_bevels_between_grid_points(self):
        skin = Layout(0, 14, 14)
        for dx, dy in [(11, 0), (0, 11), (11, 11), (1, 1)]:
            w, h = 14 + 2 * dx, 14 + 2 * dy
            layer = sample("Background", (dx, dy, dx + 14, dy + 14))
            surround(layer, 2 * dx, 2 * dy, 14, 14)
            data = encode_layout([layer])
            # Only the single light line on the right is present.
            frame = bytearray(w * h * 3)
            if dx:
                for y in range(dy, dy + 14):
                    pos = 3 * (y * w + w - dx)
                    frame[pos : pos + 3] = bytes([166, 112, 62])
            scores = measure_layout(frame, (w, h), skin, "menu.main", data)
            for side, margin in (("left", dx), ("right", dx), ("top", dy), ("bottom", dy)):
                key = side + " bevel"
                if margin:
                    hits = 2 if side == "right" else 0
                    self.assertEqual(scores[key], (hits, 2 if margin == 1 else 6))
                else:
                    self.assertNotIn(key, scores)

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

    def test_expansion_frame(self):
        size = 1280, 720
        key = "layers.dialog.win_lose.gs_Prologue_x800.h4d"
        layers = [
            sample("Animation", (81, 23, 721, 503)),
            sample("Top", (0, 0, 800, 600)),
            sample("Voice_Over", (23, 528, 768, 589)),
        ]
        encoded = reshape(key, encode_layout(layers), *size)
        movie, frame_layer, subtitles = decode_layout(encoded)
        self.assertEqual(movie.box, (321, 83, 961, 563))
        self.assertEqual(frame_layer.box, (0, 0, *size))
        self.assertEqual(subtitles.box, (263, 588, 1008, 649))
        data = archive({key: encoded})
        # A bright matte cannot count toward the central movie frame.
        frame = bytearray([255]) * (3 * 1280 * 720)
        for y in range(60, 660):
            pos = (1280 * y + 240) * 3
            frame[pos : pos + 800 * 3] = bytes(800 * 3)
        score = measure(frame, size, io.BytesIO(data), "prologue")
        self.assertEqual(score, {"expansion movie frame": (0, 7500)})
        score = measure(bytes([255]) * len(frame), size, io.BytesIO(data), "prologue")
        self.assertEqual(score, {"expansion movie frame": (7500, 7500)})
