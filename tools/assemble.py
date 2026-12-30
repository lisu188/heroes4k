"""Regenerate the portable installer payload with GNU C++ and binutils."""

from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 0xAD9000
DLL_NAME = "Heroes4K.dll"
# Fixed game-side data layout. Changes to the DLL or helper sizes must not
# move a previous executable's parameters.
PARAMETERS = {
    "active_width": BASE + 0x800,
    "skin_width": BASE + 0x804,
    "skin_height": BASE + 0x808,
    "resource_name": BASE + 0x80C,
}


def compile_runtime(tmp):
    obj = tmp / "runtime.o"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-m32",
            "-march=i386",
            "-Os",
            "-ffreestanding",
            "-fno-stack-protector",
            "-fno-pic",
            "-fno-pie",
            "-fno-exceptions",
            "-fno-rtti",
            "-fno-asynchronous-unwind-tables",
            "-fno-unwind-tables",
            "-fcf-protection=none",
            "-fno-ident",
            "-mpreferred-stack-boundary=2",
            "-mincoming-stack-boundary=2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-c",
            ROOT / "src/runtime.cpp",
            "-o",
            obj,
        ],
        check=True,
    )
    if subprocess.check_output(["nm", "-u", obj]).strip():
        raise ValueError("Unexpected C++ runtime dependency")
    return obj


def assemble(obj, linked):
    flags = ["--defsym", "LINKED=1"] if linked else []
    for symbol, address in PARAMETERS.items():
        flags.extend(["--defsym", f"{symbol}={address:#x}"])
    subprocess.run(["as", "--32", *flags, "-o", obj, ROOT / "src/hooks.s"], check=True)


def link_dll(tmp, runtime, exports):
    """Use the Windows PE linker for exports and base relocations."""
    obj = tmp / "linked.o"
    definitions = tmp / "Heroes4K.def"
    dll = tmp / DLL_NAME
    definitions.write_text(
        f"LIBRARY {DLL_NAME}\nEXPORTS\n" + "".join(f"    {name}\n" for name in exports),
        encoding="ascii",
    )
    assemble(obj, True)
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
            runtime,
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
        runtime = compile_runtime(Path(tmp))
        assemble(obj, False)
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
                runtime,
            ],
            check=True,
        )
        symbols = subprocess.check_output(["nm", "-gn", obj], text=True)
        addresses = {}
        for line in symbols.splitlines():
            fields = line.split()
            if len(fields) == 2 and fields[0] == "U" and fields[1].startswith("h4_"):
                continue  # C++ calls are resolved by both link steps.
            offset, kind, name = fields
            if kind != "T":
                raise ValueError(f"Unresolved symbol or data in hooks: {line}")
            addresses[name] = BASE + int(offset, 16)
        body = binary.read_bytes()
        if len(body) > PARAMETERS["active_width"] - BASE:
            raise ValueError("Standalone code overlaps display parameters")
        exports = sorted(addresses)
        addresses.update(PARAMETERS)
        linked = link_dll(Path(tmp), runtime, exports)
    result = [
        '"""Generated from src/hooks.s and src/runtime.cpp by tools/assemble.py. Do not edit."""',
        f"BASE = {BASE:#x}",
        "ENTRY = {",
    ]
    result.extend(f'    "{name}": {addr:#x},' for name, addr in addresses.items())
    result.extend(["}", *python_bytes("CODE", body)])
    result.extend([f'DLL_NAME = "{DLL_NAME}"', "EXPORTS = ("])
    result.extend(f'    "{name}",' for name in exports)
    notice = (ROOT / "src/shared/LICENSE").read_text(encoding="ascii")
    result.extend([")", *python_bytes("DLL", linked)])
    result.extend(['GEOMETRY_NOTICE = b"""' + notice + '"""', ""])
    return "\n".join(result)


if __name__ == "__main__":
    (ROOT / "h4k/hooks.py").write_bytes(generate().encode("ascii"))
