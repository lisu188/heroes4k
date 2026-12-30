"""Verify the C++ layout and the installer's selection against shared display cases."""

import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from h4k import hooks
from h4k.modes import layout_for

ROOT = Path(__file__).resolve().parents[1]
# Width and height map to the original skin and its top-left offset.
ACCEPT = {
    (1280, 720): (800, 600, 240, 60),
    (1280, 766): (800, 600, 240, 83),
    (1280, 768): (1024, 768, 128, 0),
    (1280, 1022): (1024, 768, 128, 127),
    (1280, 1024): (1280, 1024, 0, 0),
    (1366, 768): (1024, 768, 171, 0),
    (1600, 900): (1024, 768, 288, 66),
    (1920, 1080): (1280, 1024, 320, 28),
    (2560, 1440): (1280, 1024, 640, 208),
    (3440, 1440): (1280, 1024, 1080, 208),
    (3838, 2158): (1280, 1024, 1279, 567),
    (3840, 2160): (1280, 1024, 1280, 568),
}
REJECT = [
    (0, 0),
    (798, 600),
    (800, 598),
    (800, 600),
    (1024, 768),
    (1278, 720),
    (1280, 718),
    (1365, 768),
    (1366, 767),
    (3840, 2162),
    (3842, 2160),
]


class Geometry(unittest.TestCase):
    def test_upstream(self):
        shared = ROOT / "src/shared"
        header = (shared / "hd_geometry.h").read_text(encoding="ascii").encode("ascii")
        self.assertEqual(
            hashlib.sha256(header).hexdigest(),
            "6e483479b1592c366e4bcb703abdb8580217bb13289a9c10d195359011b5f796",
        )
        self.assertEqual(
            hooks.GEOMETRY_NOTICE, (shared / "LICENSE").read_text(encoding="ascii").encode("ascii")
        )

    @unittest.skipUnless(shutil.which("g++"), "C++17 compiler required")
    def test_layout(self):
        rows = []
        expected = []
        for (w, h), (sw, sh, x, y) in ACCEPT.items():
            skin = layout_for(w, h)
            self.assertEqual((skin.width, skin.height), (sw, sh))
            rows.append(f"{w} {h} {skin.width} {skin.height}\n")
            expected.append(f"1 {x} {y}")
        for w, h in REJECT:
            with self.assertRaises(ValueError):
                layout_for(w, h)
            rows.append(f"{w} {h} 800 600\n")
            expected.append("0 0 0")

        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp) / "geometry.exe"
            subprocess.run(
                [
                    "g++",
                    "-std=c++17",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-O2",
                    ROOT / "tests/geometry.cpp",
                    "-o",
                    check,
                ],
                check=True,
            )
            out = subprocess.check_output([check], input="".join(rows), text=True)
        self.assertEqual(out.splitlines(), expected)
