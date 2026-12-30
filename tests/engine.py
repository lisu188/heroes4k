"""Paired tests against the local English executable and an in-memory 4K build.

Run from the repository root with python3 -m tests.engine '/path/to/HoMM 4 Complete'.
Requires Linux, GNU as/ld and qemu-system-i386. Nothing is installed.
"""

import struct
import sys
import unittest
from pathlib import Path

from h4k.patch import Image
from . import actions, income
from .x86 import run


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stock = (GAME / "heroes4.exe").read_bytes()
        patched = Image(stock)
        patched.gameplay()
        patched.display(3840, 2160)
        cls.images = [stock, patched.finish()]

    def pairs(self, before, cases, make, ranges, n):
        program = before + "".join(make(*args) for args in cases)
        for fixed, image in enumerate(self.images):
            values = run(image, program, ranges)
            self.assertEqual(len(values), n * len(cases), values[:n])
            for i, args in enumerate(cases):
                yield fixed, args, values[i * n : (i + 1) * n]

    def test_combat(self):
        cases = [(kind, n) for kind in range(4) for n in (0, 1, 3, 6, 10, 20, 127, 128, 200, 255)]
        for fixed, (kind, n), row in self.pairs(
            actions.stream + actions.combatpre, cases, actions.action, actions.COMBAT, 7
        ):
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
        for fixed, (built, allowed, version), row in self.pairs(
            actions.stream, cases, actions.town, actions.TOWN, 8
        ):
            prison = int(not fixed or bool((built | allowed) & 256))
            tavern = int(bool((built | allowed) & 512))
            expected = (built & ~256) | (256 if prison else 0)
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
