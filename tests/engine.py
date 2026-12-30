"""Paired tests against the local English executable and an in-memory 4K build.

Run from the repository root with python3 -m tests.engine '/path/to/HoMM 4 Complete'.
Requires Linux, GNU as/ld and qemu-system-i386. Nothing is installed.
"""

import re
import struct
import sys
import unittest
import zlib
from pathlib import Path

from h4k.patch import Image, verify
from . import actions, income
from .x86 import run


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stock = (GAME / "heroes4.exe").read_bytes()
        cls.images = [stock]
        for linked in (True, False):
            patched = Image(stock, linked=linked)
            patched.gameplay()
            patched.display(3840, 2160)
            cls.images.append(patched.finish())

    def pairs(self, before, cases, make, ranges, n):
        program = before + "".join(make(*args) for args in cases)
        for fixed, image in enumerate(self.images):
            values = run(image, program, ranges)
            self.assertEqual(len(values), n * len(cases), values[:n])
            for i, args in enumerate(cases):
                yield fixed, args, values[i * n : (i + 1) * n]

    def map_member(self, name, sha256):
        path = GAME / "maps" / name
        if not path.is_file():
            self.skipTest(f"Optional GOG map unavailable: {path}")
        data = path.read_bytes()
        verify(data, sha256, name)
        # Only the first gzip member of the verified .h4c is needed here.
        return zlib.decompress(data[15:], 31)

    def test_map_morale(self):
        maps = (
            (
                "Contest Maps/Black Jack.h4c",
                "937a6963c9fded1297773909cc129f52f7cefbd7a3a41a485943ded53c06d155",
                [
                    51505,
                    51541,
                    67636,
                    67672,
                    68155,
                    68191,
                    68674,
                    68710,
                    69193,
                    69229,
                    69712,
                    69748,
                ],
            ),
            (
                "Contest Maps/Who First.h4c",
                "f931adbc586eb48d53e381fde4b7b7056fdc482e409ebe65dacb6841bb1bc0af",
                [1996, 2116, 3542, 4083, 4626, 5166, 5671, 6217],
            ),
            (
                "Escape from Biggun's Playground.h4c",
                "e308aa255b71050dab246a4b1c7562c80788b06a758479618cecdd079fbdd2ac",
                [2070, 2359, 2637],
            ),
        )
        cases = []
        for name, digest, offsets in maps:
            data = self.map_member(name, digest)
            records = list(re.finditer(rb"\x0a\x00((?:inc|dec)_morale)(..)", data, re.DOTALL))
            self.assertEqual([m.start(1) for m in records], offsets, name)
            for record in records:
                target, amount = record[2]
                cases.append((2 if record[1] == b"dec_morale" else 3, amount, target))
        self.assertCountEqual(
            cases, [(2, 1, 1)] * 3 + [(2, 6, 1)] * 8 + [(3, 6, 1)] * 6 + [(3, 6, 2)] * 6
        )
        self.check_combat(cases)

    def test_combat(self):
        cases = [(kind, n) for kind in range(4) for n in (0, 1, 3, 6, 10, 20, 127, 128, 200, 255)]
        self.check_combat(cases)

    def check_combat(self, cases):
        for fixed, args, row in self.pairs(
            actions.stream + actions.combatpre, cases, actions.action, actions.COMBAT, 7
        ):
            kind, n = args[:2]
            delta = n if kind % 2 else -n
            restored = delta if fixed else delta % 256
            cap = lambda value: max(-10, min(10, value))
            self.assertEqual(
                row,
                [
                    delta,
                    delta,
                    cap(delta),
                    actions.NAME_LENGTHS[kind] + 7,
                    restored,
                    restored,
                    cap(restored),
                ],
                (fixed, kind, n),
            )

    def test_population(self):
        cases = [
            (kind, n, slot)
            for kind in (4, 5)
            for slot in range(8)
            for n in (0, 1, 3, 7, 10, 12, 32767, 32768, 40000, 65535)
        ]
        for fixed, (kind, n, slot), row in self.pairs(
            actions.stream, cases, actions.action, actions.POPULATION, 5
        ):
            delta = n if kind == 5 else -n
            restored = delta if fixed else delta % 65536
            self.assertEqual(
                row,
                [delta, max(0, 10 + delta), 12, restored, max(0, 10 + restored)],
                (fixed, kind, n, slot),
            )

    def test_tavern(self):
        cases = [
            (days, reload)
            for days in (*range(11), 14, 30, 255, 256, 257, 260, 263, 365)
            for reload in (False, True)
        ]
        for fixed, (days, reload), row in self.pairs(
            actions.tavpre, cases, actions.tavern, actions.CALENDAR, 5
        ):
            saved = days % 256 if reload else days
            stock = [days, days, saved, max(1, 8 - saved), 0]
            self.assertEqual(row, [0, 0, 0, 7, 0] if fixed else stock, (fixed, days, reload))

    def test_map_prisons(self):
        maps = (
            (
                "In War with the In-Laws.h4c",
                "fb7e494b45dd4d2948b259bfb4c30e5ea5a1bfe51a1a84f89be06c6adadf78a8",
                172438,
            ),
            (
                "Contest Maps/Vengeance of the Undead.h4c",
                "6e3c9fda5336c4862a1be119f5d9fd8871f52d4a8dbc9e393323dac45e6e9946",
                92237,
            ),
        )
        cases = []
        for name, digest, offset in maps:
            data = self.map_member(name, digest)
            custom, built, built_hi, allowed, allowed_hi = struct.unpack_from(
                "<BIHIH", data, offset
            )
            self.assertEqual((custom, built_hi, (built | allowed) & 256), (1, 0, 0))
            cases.append((built, allowed, 8, allowed_hi))
        self.check_prison(cases)

    def test_prison(self):
        cases = [
            (built, 0xFFFFFCFF | allowed, version)
            for version in (6, 7, 8)
            for built, allowed in (
                (1, 0),
                (1, 256),
                (1, 512),
                (1, 768),
                (257, 256),
                (513, 512),
                (769, 768),
                (257, 0),
                (769, 512),
            )
        ]
        self.check_prison(cases)

    def check_prison(self, cases):
        for fixed, args, row in self.pairs(actions.stream, cases, actions.town, actions.TOWN, 8):
            built, allowed, version = args[:3]
            prison = int(not fixed or bool((built | allowed) & 256))
            tavern = int(bool((built | allowed) & 512))
            # Initialization also supplies a Village Hall when missing.
            expected = ((built | 1) & ~256) | (256 if prison else 0)
            self.assertEqual(
                row,
                [
                    built,
                    allowed - 2**32,
                    int(bool(built & 256)),
                    expected,
                    allowed - 2**32,
                    prison,
                    prison,
                    tavern,
                ],
                (fixed, built, allowed, version),
            )

    def test_income(self):
        cases = [
            (location, setting, ai, 0, 0, True)
            for location in income.where
            for setting in range(5)
            for ai in (0, 1)
        ]
        cases += [
            (location, 4, 1, slot, 10, hero)
            for location in income.where
            for slot in range(7)
            for hero in (True, False)
        ]
        for fixed, args, row in self.pairs(
            income.fullincsetup, cases, income.earnings, income.RANGES, 5
        ):
            place, setting, ai, slot, farmers, hero = args
            payout = 500 + farmers + (780 if hero else 0)
            town = place == income.where[0]
            forecast = 500 if town and not fixed else payout
            subtotal = payout if town and fixed else 500
            factor = struct.unpack_from("<f", self.images[0], 0x579ACC + 4 * setting)[0]
            adjusted = payout + (int(forecast * (factor - 1)) if ai else 0)
            self.assertEqual(row, [forecast, subtotal, payout, ai, adjusted], (fixed, args))


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit(__doc__)
    GAME = Path(sys.argv.pop())
    unittest.main(verbosity=2)
