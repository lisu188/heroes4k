"""Trace the menu selection through the game's display change down to the driver."""

from .x86 import asm


def driver_calls(width, height):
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
        (0x71EEE0, asm("ret 8")),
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
                mov eax, [esp+8]
                mov [0x200004], eax
                mov eax, [esp+12]
                mov [0x200008], eax
                mov eax, [esp+16]
                cmp dword ptr [0x20000c], 0
                jne 1f
                mov [0x20000c], eax
                mov eax, [0x230000]
                ret 24
            1:  mov [0x200010], eax
                xor eax, eax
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
            mov ecx, 10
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
        for i in range(10):
            code += f"mov eax, [{0x200000+4*i}]\ncall put\n"
        if full:
            expected += [0x13, width, height, 16, 15 if retry else 0, 0, 0, width, height, 1]
        else:
            expected += [8, 0, 0, 0, 0, dw // 2 - 4, dh // 2 - 14, width + 8, height + 28, 1]
    return code, ranges, expected
