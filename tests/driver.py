"""Trace the menu selection through the game's display change down to the driver."""

from typing import NamedTuple

from .x86 import asm


def driver_setup():
    # The original game code sets its cooperative level and requests an
    # exclusive mode or centers a window. Simulate the APIs at their borders.
    ranges = [
        (0x773E7A, 0x773F5E),
        (0x773F5E, asm("ret")),
        (0x8D3750, 0x8D3A97),
        (0x411114, 0x411179),  # GOG pre-resize adapter
        (0x8D22D0, 0x8D2439),
        (0x71ED50, asm("xor eax, eax\nret")),
        (0x71F490, asm("ret 4")),
        (
            0x71EEE0,
            asm("""
                mov edx, [esp+4]
                mov eax, [edx+8]
                mov [0x200028], eax
                mov eax, [edx+12]
                mov [0x20002c], eax
                ret 8
            """),
        ),
        (0x8D2C20, asm("inc dword ptr [0x200024]\nret")),
        (0x220000, asm("ret 12")),  # SetWindowLong
        (0x220010, asm("ret 8")),  # GetWindowRect
        (
            0x220020,
            asm("""
                mov eax, [esp+4]
                cmp dword ptr [esp+8], 0x90000000
                je 1f
                sub dword ptr [eax], 4
                sub dword ptr [eax+4], 24
                add dword ptr [eax+8], 4
                add dword ptr [eax+12], 4
            1:  ret 16
            """),  # AdjustWindowRectEx
        ),
        (0x220080, asm("mov eax, [esp+4]\nmov eax, [0xad2500+eax*4]\nret 4")),
        (
            0x220100,
            asm("""
                mov eax, [esp+8]
                mov [0x200014], eax
                mov eax, [esp+12]
                mov [0x200018], eax
                mov eax, [esp+16]
                mov [0x20001c], eax
                mov eax, [esp+20]
                mov [0x200020], eax
                ret 24
            """),  # MoveWindow
        ),
        (
            0x220200,
            asm("""
                mov eax, [esp+12]
                mov [0x200000], eax
                xor eax, eax
                ret 12
            """),  # SetCooperativeLevel
        ),
        (
            0x220300,
            asm("""
                cmp dword ptr [0x20000c], 0
                jne 1f
                mov eax, [esp+8]
                mov [0x200004], eax
                mov eax, [esp+12]
                mov [0x200008], eax
                mov eax, [esp+16]
                mov [0x20000c], eax
                mov eax, [0x230000]
                ret 24
            1:  mov eax, [esp+16]
                cmp dword ptr [0x200010], 0
                jne 2f
                mov [0x200010], eax
                mov eax, [0x230004]
                ret 24
            2:  mov ecx, [0x200030]
                mov [0x20003c+ecx], eax
                mov eax, [esp+12]
                mov [0x200038+ecx], eax
                mov eax, [esp+8]
                mov [0x200034+ecx], eax
                add dword ptr [0x200030], 12
                cmp eax, [0x230008]
                sete al
                movzx eax, al
                dec eax
                ret 24
            """),  # SetDisplayMode
        ),
    ]
    code = """
        sub esp, 0x100
        mov dword ptr [0x970208], 0x220000
        mov dword ptr [0x97022c], 0x220010
        mov dword ptr [0x97020c], 0x220020
        mov dword ptr [0x970210], 0x220080
        mov dword ptr [0x970214], 0x220100
        mov dword ptr [0xad2544], 0x220500
        mov dword ptr [0x220500], 0x220600
        mov dword ptr [0x220650], 0x220200
        mov dword ptr [0x220654], 0x220300
    """
    return code, ranges


def driver_calls(width, height):
    code, ranges = driver_setup()
    expected = []
    # The window needs at least 10 spare horizontal and 60 spare vertical
    # pixels. The stock driver retries a rejected 16-bit mode at 15 bits.
    for request, dw, dh, retry, full in [
        (0, 200, 200, False, False),
        (1, 200, 200, False, True),
        (0, 0, 0, True, True),
        (0, 10, 60, False, False),
        (0, 9, 60, False, True),
        (0, 10, 59, False, True),
    ]:
        code += f"""
            mov edi, 0x200000
            mov ecx, 12
            xor eax, eax
            rep stosd
            mov byte ptr [0xad2554], 1
            mov dword ptr [0xad2500], {width+dw}
            mov dword ptr [0xad2504], {height+dh}
            mov dword ptr [0x230000], {0x88760078 if retry else 0}
            mov byte ptr [0x2100fc], {request}
            mov dword ptr [0x210100], {width}
            xor ebx, ebx
            mov esi, 0x210000
            call 0x773e7a
        """
        for i in range(12):
            code += f"mov eax, [{0x200000+4*i}]\ncall put\n"
        if full:
            expected += [0x13, width, height, 16, 15 if retry else 0, 0, 0, width, height, 1]
        else:
            expected += [8, 0, 0, 0, 0, dw // 2 - 4, dh // 2 - 14, width + 8, height + 28, 1]
        expected += [width, height]
    return code, ranges, expected


class ActiveDisplay(NamedTuple):
    size: tuple
    reuse: bool = False
    depth: int = 16
    status: int = 0
    flags: int = 0x1006
    format_size: int = 32
    rgb: int = 0x40


def rejected_mode(size, cases, *, original=False):
    """Reject the custom size twice, then accept only the indicated stock width."""
    code, ranges = driver_setup()
    ranges += [
        (0xA87760, 0xA87772),
        (0x4B56EB, 0x4B57CB),
        (0x4B57CB, asm("ret")),
        (
            0x220400,
            asm("""
                inc dword ptr [0x20004c]
                mov edx, [esp+8]
                mov eax, [edx]
                mov [0x200050], eax
                mov eax, [0x230010]
                mov [edx+4], eax
                mov eax, [0x230014]
                mov [edx+8], eax
                mov eax, [0x230018]
                mov [edx+12], eax
                mov eax, [0x23001c]
                mov [edx+72], eax
                mov eax, [0x230020]
                mov [edx+76], eax
                mov eax, [0x230024]
                mov [edx+84], eax
                mov eax, [0x23000c]
                ret 8
            """),  # GetDisplayMode may leave data even when it fails.
        ),
    ]
    code += "mov dword ptr [0x220630], 0x220400\n"
    expected = []
    for enabled, accepted, attempts, *reports in cases:
        (active,) = reports or (ActiveDisplay((800, 600), status=-1),)
        code += f"""
            mov dword ptr [0x23000c], {active.status}
            mov dword ptr [0x230010], {active.flags}
            mov dword ptr [0x230014], {active.size[1]}
            mov dword ptr [0x230018], {active.size[0]}
            mov dword ptr [0x23001c], {active.format_size}
            mov dword ptr [0x230020], {active.rgb}
            mov dword ptr [0x230024], {active.depth}
        """
        for caller in (
            "mov esi, 0x210000\nxor ebx, ebx\ncall 0x773e7a",
            "mov ebx, 0x210000\nxor edi, edi\ncall 0x4b56eb",
        ):
            code += """
                mov edi, 0x200000
                mov ecx, 21
                xor eax, eax
                rep stosd
                mov byte ptr [0xad2554], 1
                mov dword ptr [0xad2500], 800
                mov dword ptr [0xad2504], 600
                mov dword ptr [0x230000], 0x88760078
                mov dword ptr [0x230004], 0x88760078
                mov byte ptr [0x2100fc], 0
            """
            for slot in range(3):
                code += f"mov byte ptr [{0xa87764+slot*6}], {int(slot in enabled)}\n"
            code += f"""
                mov dword ptr [0x230008], {accepted[0] if accepted else 0}
                mov dword ptr [0x210100], {size[0]}
                {caller}
            """
            for addr in [*(0x200000 + 4 * i for i in range(21)), 0xAD2508, 0xAD250C]:
                code += f"mov eax, [{addr}]\ncall put\n"
            actual = accepted or (active.size if active.reuse else size)
            expected += [0x13, *size, 16, 15, 0, 0, *actual, 1, *actual, 12 * len(attempts)]
            for attempt in attempts:
                expected += [*attempt, 16]
            expected += [0] * (6 - 3 * len(attempts))
            expected += [0, 0] if original or accepted else [1, 124]
            expected += list(actual)
    return code, ranges, expected
