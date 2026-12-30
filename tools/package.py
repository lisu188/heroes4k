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
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(zipfile.ZipInfo("__main__.py"), b"from launcher import main\nmain()\n")
        for name in source:
            content = (ROOT / name).read_text(encoding="utf-8").encode("utf-8")
            archive.writestr(zipfile.ZipInfo(name), content, compress_type=zipfile.ZIP_DEFLATED)
    return data.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Run python3 tools/package.py <output directory>")
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        ("Heroes4K.pyzw", package()),
        ("Heroes4K.cmd", (ROOT / "Heroes4K.cmd").read_bytes()),
    ):
        path = dest / name
        with path.open("xb") as out:
            out.write(payload)
        print(path)
