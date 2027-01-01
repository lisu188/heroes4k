"""Read-only validation of authentic English GOG assets and local build products."""

import hashlib
import io
import struct
import sys
import unittest
from pathlib import Path

from h4k import hooks
from h4k.layers import decode_layout
from h4k.modes import LAYOUTS, layout_for
from h4k.patch import (
    CAPTIONS,
    CONFIG_OFFSET,
    EXE_SHA256,
    IMAGE_BASE,
    LOAD_CONFIG,
    OPTIONAL,
    PE,
    checksum,
)
from h4k.resources import HELP, corrected_readme, decode_table, directory, help_resources, member
from h4k.screens import originals
from heroes4k import build, stem
from .frame import measure_stock, menu_picture
from .linkage import game_sections


class GameFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = (GAME / "heroes4.exe").read_bytes()
        cls.help = help_resources(GAME / "Data" / "text.h4r")
        cls.source = originals(GAME / "Data")

    def test_text_changes(self):
        src = io.BytesIO((GAME / "Data" / "text.h4r").read_bytes())
        index = directory(src)
        for key, (target, field, _) in HELP.items():
            before, tail = decode_table(member(src, index, key))
            after, extra = decode_table(self.help[key])
            self.assertEqual(tail, extra)
            self.assertEqual(len(before), len(after))
            changed = []
            for row, new in zip(before, after):
                self.assertEqual(len(row), len(new))
                changed.extend((row[0], j) for j, (a, b) in enumerate(zip(row, new)) if a != b)
            self.assertEqual(changed, [(target, field)])
        self.assertIn(b"by 6.", self.help["table.skills.h4d"])
        self.assertIn(b"10 percentage points", self.help["table.Artifacts.h4d"])
        self.assertIn(b"Bone Dragons", self.help["strings.Text.h4d"])
        self.assertIn(b"6 rounds", self.help["table.Spells.h4d"])
        readme = corrected_readme(GAME / "Readme.txt")
        self.assertIn(b"Hundreds  250-499", readme)
        self.assertIn(b"entire side", readme)

    def verify_image(self, image, layout, w, h, linked=True):
        self.assertEqual(len(image), len(self.exe) + 4096)
        self.assertEqual(struct.unpack_from("<H", image, PE + 6)[0], 5)
        entry = OPTIONAL + 224 + 160
        name, size, rva, disk, pos = struct.unpack_from("<8sIIII", image, entry)
        self.assertEqual(name.rstrip(b"\0"), b".h4k")
        self.assertEqual(
            struct.unpack_from("<I", image, entry + 36)[0], 0xC0000040 if linked else 0x60000020
        )
        self.assertEqual(len(game_sections(image)), 3 if linked else 1)
        self.assertEqual(struct.unpack_from("<II", image, LOAD_CONFIG), (rva + CONFIG_OFFSET, 64))
        self.assertEqual(
            image[pos + CONFIG_OFFSET : pos + CONFIG_OFFSET + 64], self.exe[entry : entry + 64]
        )
        self.assertEqual(
            image[OPTIONAL + 16 : OPTIONAL + 20], self.exe[OPTIONAL + 16 : OPTIONAL + 20]
        )
        self.assertEqual((rva + IMAGE_BASE, disk, pos), (hooks.BASE, 4096, len(self.exe)))
        self.assertLessEqual(size, disk)
        self.assertEqual(struct.unpack_from("<I", image, OPTIONAL + 56)[0], rva + disk)
        self.assertEqual(
            image[pos + hooks.ENTRY["resource_name"] - hooks.BASE : pos + CONFIG_OFFSET].rstrip(
                b"\0"
            ),
            f"data/{stem((w,h))}.h4r".encode("ascii"),
        )
        self.assertEqual(
            struct.unpack_from("<HHB", image, 0xA87760 + 6 * layout.slot - IMAGE_BASE), (w, h, 1)
        )
        caption = CAPTIONS[layout.slot] - IMAGE_BASE
        self.assertEqual(
            image[caption : caption + 12].split(b"\0")[0], f"{w} x {h}".encode("ascii")
        )
        for key in ("1280_1024", "1024_768", "800_600"):
            name = key.encode("ascii") + b"\0"
            offset = self.exe.index(name)
            self.assertEqual(image[offset : offset + len(name)], name)
        temp = bytearray(image)
        stored = struct.unpack_from("<I", temp, OPTIONAL + 64)[0]
        struct.pack_into("<I", temp, OPTIONAL + 64, 0)
        self.assertEqual(checksum(temp), stored)

    def compare_picture(self, before, after, dx, dy):
        """Compare every original span after translation to the game's RGB565."""

        def conversions(layer):
            table = list(struct.iter_unpack("BBB", layer.palette))
            colors = [(r >> 3) << 11 | (g >> 2) << 5 | (b >> 3) for b, g, r in table]
            return [bytes(c >> shift & 255 for c in colors).ljust(256, b"\x00") for shift in (0, 8)]

        expected, actual = conversions(before), conversions(after)
        new_rows = iter(after.rows())
        for _ in range(before.box[1] + dy - after.box[1]):
            next(new_rows)
        for i, (start, pixels, mask) in enumerate(before.rows()):
            left, colors, alpha = next(new_rows)
            x = start + before.box[0] + dx - after.box[0] - left
            segment = colors[x : x + len(pixels)]
            for a, b in zip(expected, actual):
                self.assertEqual(pixels.translate(a), segment.translate(b), (before.name, i))
            if mask is not None:
                self.assertEqual(mask, alpha[x : x + len(mask)])
            elif after.mode == 1:
                self.assertEqual(pixels.count(0), segment.count(0))

    def verify_layout(self, key, decoded, base, w, h):
        dx, dy = w - base.width, h - base.height
        old = decode_layout(self.source[key])
        self.assertEqual([it.name for it in decoded], [it.name for it in old])
        for before, after in zip(old, decoded):
            left, top, right, bottom = after.box
            self.assertTrue(
                0 <= left < right <= w and 0 <= top < bottom <= h, (key, after.name, after.box)
            )
            if key.startswith("layers.adventure."):
                if after.name == "Right":
                    self.assertEqual(after.box, (before.box[0] + dx, 0, w, h))
                    self.compare_picture(before, after, dx, dy // 2)
                    continue
                if after.name.lower().split("_")[0] in ("left", "right", "top", "bottom"):
                    continue
                offset_x = dx
                offset_y = dy if base.slot == 0 and left < 499 + dx else dy // 2
            else:
                background = "Bottom" if "win_lose" in key else "Background"
                if "gs_Prologue" in key:
                    background = "Top"
                if after.name == background and (dx or dy):
                    self.assertEqual(after.box, (0, 0, w, h))
                    self.compare_picture(before, after, dx // 2, dy // 2)
                    continue
                offset_x, offset_y = dx // 2, dy // 2
            before.move(offset_x, offset_y)
            self.assertEqual(after.box, before.box, (key, after.name))
            self.assertEqual(after.body, before.body, (key, after.name))

    def test_stock_frames(self):
        for _, width, height in LAYOUTS:
            size = width, height
            blank = bytes(width * height * 3)
            for scene in ("menu.main", "adventure", "town", "combat", "prologue"):
                with self.subTest(resolution=size, scene=scene):
                    scores = measure_stock(blank, size, self.source, scene)
                    if scene == "menu.main":
                        with (GAME / "Data" / "x2.h4r").open("rb") as source:
                            scores["menu picture"] = menu_picture(blank, size, source)
                    self.assertTrue(scores)
                    for matched, total in scores.values():
                        self.assertGreater(total, 0)
                        self.assertEqual(matched, 0)

    def test_build(self):
        for size in [
            (1280, 720),
            (1280, 766),
            (1280, 768),
            (1600, 1000),
            (1280, 1022),
            (1366, 768),
            (1600, 900),
            (1280, 1024),
            (1920, 1080),
            (2560, 1440),
            (3440, 1440),
            (3840, 720),
            (1280, 2160),
            (3838, 2158),
            (3840, 2160),
        ]:
            with self.subTest(resolution=size):
                base = layout_for(*size)
                result = build(self.exe, self.help, self.source, size)
                self.assertEqual(result[hooks.DLL_NAME], hooks.DLL)
                self.verify_image(result[stem(size) + ".exe"], base, *size)
                if size in ((1280, 720), (3840, 2160)):
                    single = build(self.exe, self.help, self.source, size, linked=False)
                    self.assertNotIn(hooks.DLL_NAME, single)
                    self.verify_image(single[stem(size, False) + ".exe"], base, *size, linked=False)
                    key = "Data/" + stem(size) + ".h4r"
                    self.assertEqual(single[key], result[key])
                src = io.BytesIO(result["Data/" + stem(size) + ".h4r"])
                index = directory(src)
                layouts = {k for k in self.source if base.matches(k)}
                self.assertEqual(len(layouts), 7 if base == LAYOUTS[0] else 8)
                self.assertEqual(set(index), layouts | self.help.keys())
                for key in layouts:
                    self.verify_layout(key, decode_layout(member(src, index, key)), base, *size)
                for key, edited in self.help.items():
                    self.assertEqual(member(src, index, key), edited)
        self.assertEqual(
            hashlib.sha256((GAME / "heroes4.exe").read_bytes()).hexdigest(), EXE_SHA256
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Run python3 -m tests.installation /path/to/game")
    GAME = Path(sys.argv.pop())
    unittest.main(verbosity=2)
