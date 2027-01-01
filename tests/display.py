"""Display regression tests running the generated copy's real x86 branches.

The test VM has no Windows desktop. Record calls at the Win32/DirectDraw and
window boundaries and check the arguments the game actually passes to them.
"""

import sys
import unittest
from pathlib import Path

from h4k import hooks
from h4k.modes import LAYOUTS, layout_for
from h4k.patch import Image
from .driver import ActiveDisplay, driver_calls, rejected_mode
from .x86 import asm, run

# Buffers at 0x200000 and 0x210000 are empty scratch space in the test VM.
# Observe SetMode and the game window's new client rectangle.
set_mode = """
    mov eax, [esp+4]
    mov [0x200000], eax
    mov [0xad2508], eax
    mov eax, [esp+8]
    mov [0x200004], eax
    mov [0xad250c], eax
    movzx eax, byte ptr [esp+16]
    mov [0x200008], eax
    ret
"""
resize = """
    mov edx, [esp+4]
    mov eax, [edx+8]
    sub eax, [edx]
    mov [0x20000c], eax
    mov eax, [edx+12]
    sub eax, [edx+4]
    mov [0x200010], eax
    ret 8
"""
window = """
    mov eax, [esp+4]
    mov dword ptr [eax], 19
    mov dword ptr [eax+4], 23
    mov edx, [0xad2508]
    add edx, 19
    mov [eax+8], edx
    mov edx, [0xad250c]
    add edx, 23
    mov [eax+12], edx
    ret
"""


def rectangle(first):
    return asm(f"""
        mov eax, [esp+{first}]
        mov [0x200000], eax
        mov eax, [esp+{first+4}]
        mov [0x200004], eax
        ret
    """)


def words(base, count):
    return "".join(f"mov eax, [{base+4*i}]\ncall put\n" for i in range(count))


def mode_case(w, h, fullscreen, entry):
    return f"""
    mov dword ptr [0x210100], {w}
    mov dword ptr [0x2100fc], {fullscreen}
    xor ebx, ebx
    mov esi, 0x210000
    call 0x773e7a
    {words(0x200000, 5)}
    mov ebx, 0x210000
    xor edi, edi
    call 0x4b56eb
    {words(0x200000, 5)}
    mov dword ptr [0xad2508], {w}
    mov dword ptr [0xad250c], {h}
    push 0xad2508
    call 0x584260
    add esp, 4
    call put
    mov dword ptr [0x210090], 0
    mov dword ptr [0x210098], {w}
    xor ebx, ebx
    mov esi, 0x210000
    mov edi, esi
    call 0x4a359b
    {words(0x2100cc, 2)}
    mov esi, {w}
    call {entry('guild_class')}
    setl bl
    setg bh
    movzx eax, bx
    call put
    push 1
    push 0x214000
    push 20
    push 10
    push 0
    call {entry('menu_picture')}
    {words(0x200000, 2)}
    add esp, 20
    push 20
    push 10
    push 0
    call {entry('town_picture')}
    {words(0x200000, 2)}
    add esp, 12
    push 20
    push 10
    call {entry('battlefield')}
    {words(0x200000, 2)}
    add esp, 8
    push 0x200000
    call {entry('town_size')}
    add esp, 4
    {words(0x200000, 4)}
    """


# Original blocks up to the point where they rejoin the calling function.
def block(begin, end):
    return [(begin, end), (end, asm("ret"))]


class Display(unittest.TestCase):
    def test_menu_background(self):
        # Exercise the original case-insensitive layer lookup. Record the
        # order, object and five arguments of both window constructors.
        def constructor(address):
            return asm(f"""
                inc dword ptr [0x200000]
                mov eax, [0x200000]
                mov [{address}], eax
                mov [{address + 4}], ecx
                push esi
                push edi
                lea esi, [esp+12]
                mov edi, {address + 8}
                mov ecx, 5
                rep movsd
                pop edi
                pop esi
                mov eax, [{address + 4}]
                ret 20
            """)

        ranges = [
            # Use the original menu's handle address, assignment and layer
            # lookup argument. The handle owns a reference and a layout.
            *block(0x76DB2D, 0x76DB33),
            *block(0x776847, 0x77684C),
            *block(0x76DC96, 0x76DC9C),
            *block(0x76DBCA, 0x76DBDD),
            (0x58E950, 0x58EA2B),
            (0x8E2FE0, 0x8E3033),
            (0x8E30AB, 0x8E30B0),
            (0xA54C28, 0xA54C33),
            (0x220000, b"Background\0Missing\0"),
            (0x8D98A0, asm("mov eax, [esp+4]\nmov [0x200004], eax\nmov eax, [0x210800]\nret")),
            (0x597E50, constructor(0x200008)),
            (0x599EA0, constructor(0x200024)),
        ]
        code = """
            mov dword ptr [0x211008], 0x212000
            mov dword ptr [0x21100c], 0x21200c
            mov dword ptr [0x212008], 0x213000
        """
        expected = []
        for padded, layout, name, allocation in [
            (True, 0x211000, 0x220000, 0x214000),
            (True, 0x211000, 0x22000B, 0x214000),
            (True, 0x211000, 0x220000, 0),
            (True, 0, 0x220000, 0x214000),
            (False, 0x211000, 0x220000, 0x214000),
        ]:
            w, h = (3840, 2160) if padded else (1024, 768)
            code += f"""
                xor eax, eax
                mov edi, 0x200000
                mov ecx, 16
                rep stosd
                mov dword ptr [0xad2508], {w}
                mov dword ptr [0xad250c], {h}
                mov esi, 0x210000
                call 0x76db2d
                mov esi, ecx
                mov edi, 0x211800
                mov eax, {layout}
                call 0x776847
                mov dword ptr [0x213008], {name}
                mov dword ptr [0x210800], {allocation}
                mov esi, 0x210000
                call 0x76dc96
                mov eax, ecx
                call put
                xor ebp, ebp
                xor ebx, ebx
                mov eax, 0x215000
                mov edi, esp
                call 0x76dbca
                sub edi, esp
                mov eax, edi
                call put
                {words(0x200000, 16)}
            """
            found = padded and layout and name == 0x220000
            attached = bool(found and allocation)
            order = 2 if attached else 1
            expected += [layout, 0, order, 0xC8 if found else 0]
            expected += [1, allocation, 0x213000, 0, 0, 0x210000, 1] if attached else [0] * 7
            dx, dy = (1280, 568) if padded else (0, 0)
            expected += [order, 0x215000, 0x2100C8, dx, dy, 0x210000, 1]
        stock = (GAME / "heroes4.exe").read_bytes()
        for linked in (True, False):
            with self.subTest(linked=linked):
                image = Image(stock, linked=linked)
                image.display(3840, 2160)
                self.assertEqual(run(image.finish(), code, ranges), expected)

    def test_directdraw4(self):
        # Exercise the actual four-argument caller. Stand in for the Windows
        # factory, QueryInterface and Release. The fake query deliberately
        # writes a non-null result on failure to check the error path.
        ranges = [
            *block(0x8D27E7, 0x8D27FA),
            (0x9995F0, 0x999600),
            (
                0x220000,
                asm("""
                    mov edx, [esp+8]
                    mov eax, [0x230000]
                    test eax, eax
                    js 1f
                    mov dword ptr [edx], 0x220800
                1:  ret 12
                """),
            ),
            (
                0x220100,
                asm("""
                    mov edx, [esp+8]
                    mov edx, [edx]
                    mov [0x230008], edx
                    mov edx, [esp+12]
                    mov dword ptr [edx], 0x220900
                    mov eax, [0x230004]
                    ret 12
                """),
            ),
            (0x220200, asm("inc dword ptr [0x23000c]\nret 4")),
        ]
        code = """
            mov dword ptr [0x970018], 0x220000
            mov dword ptr [0x220800], 0x220700
            mov dword ptr [0x220700], 0x220100
            mov dword ptr [0x220708], 0x220200
        """
        for create, query in [(-2, 0), (0, -3), (0, 0)]:
            code += f"""
                mov dword ptr [0x230000], {create}
                mov dword ptr [0x230004], {query}
                mov dword ptr [0x230008], 0
                mov dword ptr [0x23000c], 0
                mov dword ptr [0xad2544], -1
                mov ebx, esp
                call 0x8d27e7
                call put
                sub ebx, esp
                mov eax, ebx
                call put
                {words(0x230008,2)}
                {words(0xad2544,1)}
            """
        iid = 0x9C59509A - (1 << 32)
        stock = (GAME / "heroes4.exe").read_bytes()
        for linked in (True, False):
            with self.subTest(linked=linked):
                patched = Image(stock, linked=linked)
                patched.display(3840, 2160)
                patched.directdraw4()
                image = patched.finish()
                self.assertIn(b"DirectDrawCreate\0", image)
                self.assertNotIn(b"DirectDrawCreateEx\0", image)
                self.assertEqual(
                    run(image, code, ranges),
                    [-2, 0, 0, 0, 0, -3, 0, iid, 1, 0, 0, 0, iid, 1, 0x220900],
                )

    def test_startup_failures(self):
        # Record entry to primary surface creation and the next rendering
        # stage. Both stages need a valid object in the original game.
        ranges = [
            (0x8D27FA, 0x8D281E),
            (0x8D281E, asm("mov eax, 1\nret")),
            (0x8D2954, asm("xor eax, eax\nret")),
            (0x8D2C20, asm("inc dword ptr [0x220100]\nret")),
            (0x220400, asm("mov eax, [0x220104]\nret 12")),
        ]
        code = """
            mov dword ptr [0x220000], 0x220300
            mov dword ptr [0x220350], 0x220400
        """
        for draw, surface, cooperative in [
            (0, 0, 0),
            (0x220000, 0, 0),
            (0x220000, 0x220800, -1),
            (0x220000, 0x220800, 0),
        ]:
            code += f"""
                mov dword ptr [0xad2544], {draw}
                mov dword ptr [0xad2548], {surface}
                mov dword ptr [0x220100], 0
                mov dword ptr [0x220104], {cooperative}
                call 0x8d27fa
                call put
                mov eax, [0x220100]
                call put
            """
        stock = (GAME / "heroes4.exe").read_bytes()
        self.assertEqual(run(stock, code, ranges), [1, 1, 1, 1, 1, 1, 1, 1])
        for linked in (True, False):
            with self.subTest(linked=linked):
                patched = Image(stock, linked=linked)
                patched.display(3840, 2160)
                self.assertEqual(run(patched.finish(), code, ranges), [0, 0, 0, 1, 0, 0, 1, 1])

    def test_window_clipper(self):
        # The windowed path creates a clipper, attaches it to the game
        # window and makes it available to the renderer. Simulate both
        # failures and confirm that only an acquired object is released.
        ranges = [
            *block(0x8D2CDB, 0x8D2D00),
            (
                0x220000,
                asm("""
                    mov edx, [esp+12]
                    mov eax, [0x230008]
                    mov [edx], eax
                    mov eax, [0x230000]
                    ret 16
                """),
            ),
            (
                0x220100,
                asm("""
                    mov eax, [esp+12]
                    mov [0x23000c], eax
                    mov eax, [0x230004]
                    ret 12
                """),
            ),
            (0x220200, asm("inc dword ptr [0x230010]\nret 4")),
        ]
        code = """
            xor ebx, ebx
            mov dword ptr [0xad2530], 0x234567
            mov dword ptr [0xad2544], 0x220800
            mov dword ptr [0x220800], 0x220700
            mov dword ptr [0x220710], 0x220000
            mov dword ptr [0x220900], 0x220600
            mov dword ptr [0x220620], 0x220100
            mov dword ptr [0x220608], 0x220200
        """
        for create, clipper, attach in [(-1, 0, 0), (0, 0, 0), (0, 0x220900, -2), (0, 0x220900, 0)]:
            code += f"""
                mov dword ptr [0x230000], {create}
                mov dword ptr [0x230004], {attach}
                mov dword ptr [0x230008], {clipper}
                mov dword ptr [0x23000c], 0
                mov dword ptr [0x230010], 0
                mov dword ptr [0xad2540], -1
                call 0x8d2cdb
                {words(0x23000c,2)}
                {words(0xad2540,1)}
            """
        stock = (GAME / "heroes4.exe").read_bytes()
        for linked in (True, False):
            with self.subTest(linked=linked):
                patched = Image(stock, linked=linked)
                patched.display(3840, 2160)
                self.assertEqual(
                    run(patched.finish(), code, ranges),
                    [0, 0, 0, 0, 0, 0, 0x234567, 1, 0, 0x234567, 0, 0x220900],
                )

    def test_pixel_format(self):
        # Pixel format queries must not leave the old depth in use on
        # failure, even if the driver writes partial data. Check all three
        # original call sites and both register pairs.
        sites = ((0x8D2848, 5), (0x8D2CC5, 5), (0x8D2DEF, 7))
        ranges = [
            (
                0x220000,
                asm("""
                    mov edx, [esp+8]
                    mov dword ptr [edx+12], 16
                    mov eax, [0x230000]
                    ret 8
                """),
            )
        ]
        code = """
            mov dword ptr [0x220800], 0x220700
            mov dword ptr [0x220754], 0x220000
        """
        for site, size in sites:
            ranges.extend(block(site, site + size))
            registers = (
                "mov ecx, 0x230100\nmov esi, 0x220800\nmov eax, 0x220700"
                if site == 0x8D2848
                else "mov edx, 0x230100\nmov eax, 0x220800\nmov ecx, 0x220700"
            )
            for status in (-1, 0):
                code += f"""
                    mov dword ptr [0x230000], {status}
                    mov dword ptr [0x230100], 32
                    mov dword ptr [0x23010c], -1
                    {registers}
                    call {site}
                    call put
                    {words(0x23010c,1)}
                """
        stock = (GAME / "heroes4.exe").read_bytes()
        self.assertEqual(run(stock, code, ranges), [-1, 16, 0, 16] * 3)
        for linked in (True, False):
            with self.subTest(linked=linked):
                patched = Image(stock, linked=linked)
                patched.display(3840, 2160)
                self.assertEqual(run(patched.finish(), code, ranges), [-1, 0, 0, 16] * 3)

    def test_driver_calls(self):
        stock = (GAME / "heroes4.exe").read_bytes()
        for _, width, height in LAYOUTS:
            with self.subTest(stock=(width, height)):
                code, ranges, expected = driver_calls(width, height)
                self.assertEqual(run(stock, code, ranges), expected)
        for size in (
            (1280, 720),
            (1366, 768),
            (1920, 1080),
            (2560, 1440),
            (3840, 720),
            (1280, 2160),
            (3840, 2160),
        ):
            code, ranges, expected = driver_calls(*size)
            for linked in (True, False):
                with self.subTest(resolution=size, linked=linked):
                    patched = Image(stock, linked=linked)
                    patched.display(*size)
                    self.assertEqual(run(patched.finish(), code, ranges), expected)

    def test_rejected_mode(self):
        stock = (GAME / "heroes4.exe").read_bytes()
        small, medium, large = (800, 600), (1024, 768), (1280, 1024)
        all_slots = (0, 1, 2)
        # Control. The original proceeds with the rejected dimensions.
        code, ranges, expected = rejected_mode(large, [(all_slots, None, [])], original=True)
        self.assertEqual(run(stock, code, ranges), expected)
        cases = {
            (3840, 2160): [
                (all_slots, medium, [medium]),
                (all_slots, small, [medium, small]),
                ((0, 2), small, [small]),
                ((2,), None, []),
                (all_slots, None, [medium, small]),
                (all_slots, None, [medium, small], ActiveDisplay(small, reuse=True)),
                (all_slots, None, [medium, small], ActiveDisplay(medium, reuse=True, depth=15)),
                (all_slots, None, [medium, small], ActiveDisplay((1024, 600))),
                ((0, 2), None, [small], ActiveDisplay(medium)),
                (all_slots, None, [medium, small], ActiveDisplay(small, flags=6)),
                (all_slots, None, [medium, small], ActiveDisplay(small, format_size=0)),
                (all_slots, None, [medium, small], ActiveDisplay(small, rgb=0)),
                (all_slots, None, [medium, small], ActiveDisplay(small, depth=32)),
            ],
            (1366, 768): [(all_slots, large, [large]), ((0, 1), small, [small])],
            (1280, 720): [
                (all_slots, medium, [medium]),
                (all_slots, None, [medium], ActiveDisplay(large)),  # disabled original slot
                (all_slots, None, [medium], ActiveDisplay((0, 0))),
            ],
        }
        for size, trials in cases.items():
            code, ranges, expected = rejected_mode(size, trials)
            for linked in (True, False):
                with self.subTest(resolution=size, linked=linked):
                    patched = Image(stock, linked=linked)
                    patched.display(*size)
                    self.assertEqual(run(patched.finish(), code, ranges), expected)

    def test_change_modes(self):
        self.check_modes(True)
        self.check_modes(False)

    def check_modes(self, linked):
        stock = (GAME / "heroes4.exe").read_bytes()
        ranges = [
            *block(0x73D922, 0x73D986),
            *block(0x73CFE5, 0x73CFF5),
            (
                0x7FF910,
                asm("""
                    mov eax, [esp+4]
                    mov edx, [0x200080]
                    mov [0x200084+edx*4], eax
                    inc dword ptr [0x200080]
                    ret
                """),
            ),
            *block(0x773E7A, 0x773F5E),
            *block(0x4B56EB, 0x4B57CB),
            *block(0x4A359B, 0x4A35ED),
            (0x584260, 0x584295),
            (0x8D3750, asm(set_mode)),
            (0x71EEE0, asm(resize)),
            (0x8D2E20, asm(window)),
            (0x599EA0, rectangle(8)),
            (0x597E50, rectangle(8)),
            (0x5A6500, rectangle(4)),
            (0x63BE00, 0x63C03F),
            (0x8D98A0, asm("mov eax, [esp+4]\nret")),
        ]
        for size in [
            (1280, 720),
            (1280, 766),
            (1280, 768),
            (1280, 800),
            (1280, 1022),
            (1280, 1024),
            (1366, 768),
            (1600, 900),
            (1600, 1000),
            (1920, 1080),
            (2560, 1440),
            (3440, 1440),
            (3838, 2158),
            (3840, 2160),
        ]:
            selected = layout_for(*size)
            patched = Image(stock, linked=linked)
            entry = patched.entry
            patched.gameplay()
            patched.display(*size)
            image = patched.finish()
            code = f"""
                sub esp, 0x100
                mov dword ptr [0x200080], 0
                call 0x73cfe5
                {words(0x200080,3)}
                call 0x73d922
                mov eax, [esp+0x4c-4]
                call put
                mov eax, esi
                call put
                mov byte ptr [0xaaf0bc], 1
                mov dword ptr [0xaaf0b8], 0x210000
                push 16
                call {entry('initial_surface')}
                call put
                {words(0xaaf10c,1)}
                {words(0xaaf104,1)}
                {words(0xaaf0fc,1)}
                mov dword ptr [0xaaf10c], 0x7c00
                call {entry('initial_surface')}
                add esp, 4
                {words(0xaaf10c,1)}
            """
            # The first archive is the mod's private overlay, followed by new.h4r.
            expected = [2, hooks.ENTRY["resource_name"], 0xA6F774]
            expected += [*size, 16, 0xF800, 0x07E0, 0x001F, 0x7C00]
            for slot, x, y in LAYOUTS:
                if slot != selected.slot and size[0] == x:
                    continue
                w, h = size if slot == selected.slot else (x, y)
                dx, dy = (w - x) // 2, (h - y) // 2
                for fullscreen in (0, 1):
                    code += mode_case(w, h, fullscreen, entry)
                    expected += [w, h, fullscreen, w, h] * 2
                    expected += [slot, (w - 800) // 2, (h - 600) // 2, (1, 0, 256)[slot]]
                    expected += [10 + dx, 20 + dy, 10 + dx, 20, 10 + dx, 20 + dy]
                    expected += [19, 23, 19 + x, 23 + y]
            with self.subTest(resolution=size, linked=linked):
                self.assertEqual(run(image, code, ranges), expected)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Run python3 -m tests.display /path/to/game")
    GAME = Path(sys.argv.pop())
    unittest.main(verbosity=2)
