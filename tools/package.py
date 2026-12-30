"""Package only the GUI and builder as a deterministic, self-contained Python zipapp."""

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("__init__", "hooks", "layers", "modes", "panels", "patch", "resources", "screens")


def package():
    source = ["heroes4k.py", "launcher.py"] + [f"h4k/{m}.py" for m in MODULES]
    data = io.BytesIO()
    # Store this small source tree without compression. ZipInfo normally records
    # the host OS, and different zlib builds can produce different bitstreams.
    with zipfile.ZipFile(data, "w") as archive:
        for name in ["__main__.py", *source]:
            if name == "__main__.py":
                content = "from launcher import main\nmain()\n"
            else:
                content = (ROOT / name).read_text(encoding="utf-8")
            entry = zipfile.ZipInfo(name)
            entry.create_system = 0
            entry.external_attr = 0x20
            archive.writestr(entry, content.encode("utf-8"))
    return data.getvalue()


def launcher_files():
    """The batch entry point needs Windows line endings even on a Unix checkout."""
    script = (ROOT / "Heroes4K.cmd").read_text(encoding="ascii")
    return {
        "Heroes4K.pyzw": package(),
        "Heroes4K.cmd": script.replace("\n", "\r\n").encode("ascii"),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Run python3 tools/package.py <output directory>")
    sys.path.insert(0, str(ROOT))
    from heroes4k import install

    dest = Path(sys.argv[1])
    try:
        dest.mkdir(parents=True, exist_ok=True)
        files = launcher_files()
        install(dest, files, create_saves=False)
    except (OSError, ValueError) as error:
        sys.exit(f"Heroes4K: {error}")
    for name in files:
        print(dest / name)
