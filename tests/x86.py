"""Exercise selected game routines at their linked addresses in a 32 MiB VM.

All binaries, including the temporary ELF, stay in memory. A test supplies
only the game ranges it needs. Missing calls or unexpected paths fail the
test instead of falling through to a full Windows process.
"""

import contextlib
import os
import struct
import subprocess

from h4k import hooks


@contextlib.contextmanager
def ramfile():
    fd = os.memfd_create("heroes4k-test")
    try:
        yield fd, f"/proc/self/fd/{fd}"
    finally:
        os.close(fd)


def asm(source, addr=0x100000):
    prefix = ".intel_syntax noprefix\n.code32\n.text\n"
    with ramfile() as (obj, path), ramfile() as (out, binary):
        subprocess.run(
            ["as", "--32", "-o", path, "-"],
            input=(prefix + source + "\n").encode(),
            pass_fds=(obj,),
            check=True,
        )
        subprocess.run(
            [
                "ld",
                "-m",
                "elf_i386",
                "--oformat",
                "binary",
                "-nostdlib",
                "-Ttext",
                hex(addr),
                "-e",
                hex(addr),
                "-o",
                binary,
                path,
            ],
            pass_fds=(obj, out),
            check=True,
        )
        return os.pread(out, os.fstat(out).st_size, 0)


EXIT = "mov dx,0xf4\nmov eax,6\nout dx,eax\nhlt\n"
PUT = """
put:
    pushad
    mov ecx,4
    mov dx,0xe9
1:  out dx,al
    ror eax,8
    loop 1b
    popad
    ret
"""


def elf(image, source, ranges):
    base = 0x100000
    boot = struct.pack("<III", 0x1BADB002, 0, 0xE4524FFE)
    boot += asm(
        "cli\ncld\nmov esp,0x1e00000\nfninit\n" + source + "\n" + EXIT + PUT, base + len(boot)
    )
    parts = [(base, boot)]
    for start, end in ranges:
        if isinstance(end, int):
            chunk = image[start - 0x400000 : end - 0x400000]
            assert len(chunk) == end - start
        else:
            chunk = end
        parts.append((start, chunk))
    if len(image) > 0x691000:
        parts.append((hooks.BASE, image[0x691000:]))
    header = struct.pack(
        "<16sHHIIIIIHHHHHH",
        b"\x7fELF\x01\x01\x01" + bytes(9),
        2,
        3,
        1,
        base + 12,
        52,
        0,
        0,
        52,
        32,
        len(parts),
        0,
        0,
        0,
    )
    segment_table, data = bytearray(), bytearray()
    last = 0
    for va, chunk in sorted(parts):
        if va < last:
            raise ValueError(f"Overlapping test segment at {va:#x}")
        last = va + len(chunk)
        pos = len(header) + 32 * len(parts) + len(data)
        segment_table += struct.pack("<8I", 1, pos, va, va, len(chunk), len(chunk), 7, 1)
        data += chunk
    return header + segment_table + data


def run(image, source, ranges):
    kernel = elf(image, source, ranges)
    with ramfile() as (fd, path):
        if os.write(fd, kernel) != len(kernel):
            raise OSError("Incomplete in-memory test image")
        proc = subprocess.run(
            [
                "qemu-system-i386",
                "-machine",
                "pc,accel=tcg",
                "-m",
                "32",
                "-nodefaults",
                "-no-user-config",
                "-no-reboot",
                "-nic",
                "none",
                "-monitor",
                "none",
                "-serial",
                "none",
                "-display",
                "none",
                "-audiodev",
                "none,id=silent",
                "-debugcon",
                "stdio",
                "-device",
                "isa-debug-exit,iobase=0xf4,iosize=0x04",
                "-kernel",
                path,
            ],
            pass_fds=(fd,),
            capture_output=True,
            timeout=120,
        )
    if proc.returncode != 13:
        raise AssertionError(f"Guest exit {proc.returncode}, {proc.stderr[:500]!r}")
    return [v for v, in struct.iter_unpack("<i", proc.stdout)]
