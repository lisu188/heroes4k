"""Regenerate the portable installer payload with GNU binutils."""

from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 0xAD9000
DLL_NAME = "Heroes4K.dll"
PARAMETERS = ("active_width", "skin_width", "skin_height", "resource_name")


def link_dll(tmp, addresses, exports):
    """Use the Windows PE linker for exports and base relocations."""
    obj = tmp / "linked.o"
    definitions = tmp / "Heroes4K.def"
    dll = tmp / DLL_NAME
    definitions.write_text(
        f"LIBRARY {DLL_NAME}\nEXPORTS\n" + "".join(f"    {name}\n" for name in exports),
        encoding="ascii",
    )
    flags = ["--defsym", "LINKED=1"]
    for symbol in PARAMETERS:
        flags.extend(["--defsym", f"{symbol}={addresses[symbol]:#x}"])
    subprocess.run(["as", "--32", *flags, "-o", obj, ROOT / "src/hooks.s"], check=True)
    subprocess.run(
        [
            "ld",
            "-mi386pe",
            "--dll",
            "--subsystem",
            "windows",
            "--no-leading-underscore",
            "--no-insert-timestamp",
            "--enable-reloc-section",
            "--dynamicbase",
            "--nxcompat",
            "--major-os-version",
            "4",
            "--minor-os-version",
            "0",
            "--major-subsystem-version",
            "4",
            "--minor-subsystem-version",
            "0",
            "--image-base",
            "0x1200000",
            "-e",
            "0",
            "-s",
            "-o",
            dll,
            obj,
            definitions,
        ],
        check=True,
    )
    return dll.read_bytes()


def python_bytes(name, data):
    text = data.hex()
    lines = [f"{name} = bytes.fromhex("]
    lines.extend(f'    "{text[i:i + 72]}"' for i in range(0, len(text), 72))
    return lines + [")"]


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
        addresses = {}
        for line in symbols.splitlines():
            offset, kind, name = line.split()
            if kind != "T":
                raise ValueError(f"Unresolved symbol or data in hooks: {line}")
            addresses[name] = BASE + int(offset, 16)
        body = binary.read_bytes()
        exports = sorted(set(addresses) - set(PARAMETERS))
        linked = link_dll(Path(tmp), addresses, exports)
    result = [
        '"""Generated from src/hooks.s by tools/assemble.py. Do not edit."""',
        f"BASE = {BASE:#x}",
        "ENTRY = {",
    ]
    result.extend(f'    "{name}": {addr:#x},' for name, addr in addresses.items())
    result.extend(["}", *python_bytes("CODE", body)])
    result.extend([f'DLL_NAME = "{DLL_NAME}"', "EXPORTS = ("])
    result.extend(f'    "{name}",' for name in exports)
    return "\n".join(result + [")", *python_bytes("DLL", linked), ""])


if __name__ == "__main__":
    (ROOT / "h4k/hooks.py").write_bytes(generate().encode("ascii"))
