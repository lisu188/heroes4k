"""Regenerate the portable installer payload with GNU binutils."""

from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 0xAD9000


def generate():
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "hooks.o"
        binary = Path(tmp) / "hooks.bin"
        subprocess.run(["as", "--32", "-o", obj, ROOT / "src/hooks.s"], check=True)
        subprocess.run(
            [
                "ld",
                "-m",
                "elf_i386",
                "--oformat",
                "binary",
                "-nostdlib",
                "-Ttext",
                hex(BASE),
                "-e",
                hex(BASE),
                "-o",
                binary,
                obj,
            ],
            check=True,
        )
        symbols = subprocess.check_output(["nm", "-gn", obj], text=True)
        payload = binary.read_bytes().hex()
    result = [
        '"""Generated from src/hooks.s by tools/assemble.py. Do not edit."""',
        f"BASE = {BASE:#x}",
        "ENTRY = {",
    ]
    for line in symbols.splitlines():
        offset, kind, name = line.split()
        if kind != "T":
            raise ValueError(f"Unresolved symbol or data in hooks: {line}")
        result.append(f'    "{name}": {BASE + int(offset, 16):#x},')
    result.extend(["}", "CODE = bytes.fromhex("])
    result.extend(f'    "{payload[i:i + 72]}"' for i in range(0, len(payload), 72))
    return "\n".join(result + [")", ""])


if __name__ == "__main__":
    (ROOT / "h4k/hooks.py").write_bytes(generate().encode("ascii"))
