"""Build Heroes4K from a matching, locally installed game. Python 3.9+."""

import argparse
import hashlib
import os
import re
import sys
import zlib
from contextlib import suppress
from pathlib import Path

from h4k import hooks
from h4k.modes import MAX_SIZE, layout_for
from h4k.patch import Image
from h4k.resources import archive, corrected_readme, help_resources
from h4k.screens import originals, reshape


def resolution(value):
    match = re.fullmatch(r"([0-9]{4})[xX]([0-9]{3,4})", value)
    if match:
        size = tuple(int(x) for x in match.groups())
        try:
            layout_for(*size)
            return size
        except ValueError:
            pass
    raise argparse.ArgumentTypeError("Use an even WIDTHxHEIGHT from 1280x720 to 3840x2160")


def stem(size, linked=True, directdraw4=False):
    name = "Heroes4K" if size == MAX_SIZE else f"Heroes4K-{size[0]}x{size[1]}"
    if directdraw4:
        name += "-DDraw4"
    return name if linked else name + "-Standalone"


def build(executable, help_tables, layouts, size, *, linked=True, directdraw4=False):
    image = Image(executable, linked=linked)
    image.gameplay()
    image.display(*size)
    if directdraw4:
        image.directdraw4()
    tables = help_tables.copy()
    selected = layout_for(*size)
    for key, layout in layouts.items():
        if selected.matches(key):
            tables[key] = reshape(key, layout, *size)
    result = {hooks.DLL_NAME: hooks.DLL} if linked else {}
    resource = stem(size) + ".h4r"
    result[f"Data/{resource}"] = archive(tables)
    result[stem(size, linked, directdraw4) + ".exe"] = image.finish(resource)
    return result


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def check_path(path, root):
    if path.is_symlink() or path.resolve() != root / path.relative_to(root):
        raise ValueError(f"Refusing a redirected output: {path}")


def install(root, artifacts, check=False, dry_run=False, *, create_saves=True):
    """Check all destinations before creating anything. Never replace a file."""
    root = root.resolve(strict=True)
    saves = root / "h4ksv"
    if create_saves:
        check_path(saves, root)
        if saves.exists() and not saves.is_dir():
            raise ValueError(f"Save path is not a directory: {saves}")
    pending = {}
    for relative, content in artifacts.items():
        target = root / relative
        check_path(target, root)
        if target.exists():
            if (
                not target.is_file()
                or target.stat().st_size != len(content)
                or target.read_bytes() != content
            ):
                raise ValueError(f"Existing output differs. Move it aside first: {target}")
        else:
            pending[target] = content
    if check:
        missing = [str(p) for p in pending]
        if create_saves and not saves.exists():
            missing.append(str(saves))
        if missing:
            raise ValueError("Missing output: " + ", ".join(missing))
    if dry_run or check:
        return

    # Install each archive before its executable. Roll back only our own new
    # files on failure, leaving pre-existing outputs and save directories alone.
    created = []
    new_saves = None
    try:
        if create_saves and not saves.exists():
            saves.mkdir()
            new_saves = saves.stat()
        for target, content in pending.items():
            with target.open("xb") as out:
                created.append((target, os.fstat(out.fileno())))
                out.write(content)
            if target.read_bytes() != content:
                raise OSError(f"Could not verify {target} after writing")
    except BaseException:
        for target, original in reversed(created):
            with suppress(OSError):
                if (
                    not target.is_symlink()
                    and target.is_file()
                    and os.path.samestat(target.stat(), original)
                ):
                    target.unlink()
        # A concurrent save or a replacement directory must survive rollback.
        if new_saves is not None:
            with suppress(OSError):
                if not saves.is_symlink() and os.path.samestat(saves.stat(), new_saves):
                    saves.rmdir()
        raise


def prepare(root, sizes, *, linked=True, directdraw4=False):
    exe = (root / "heroes4.exe").read_bytes()
    Image(exe)  # fail on the wrong build before accessing its archives
    data = root / "Data"
    help_tables = help_resources(data / "text.h4r")
    layouts = originals(data, {layout_for(*size) for size in sizes})
    result = {
        "Heroes4K-Readme.txt": corrected_readme(root / "Readme.txt"),
        "Heroes4K-LICENSE.txt": hooks.GEOMETRY_NOTICE,
    }
    for size in dict.fromkeys(sizes):
        result.update(
            build(exe, help_tables, layouts, size, linked=linked, directdraw4=directdraw4)
        )
    return result


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game",
        type=Path,
        default=Path.cwd(),
        help="Directory containing heroes4.exe (default: current directory)",
    )
    parser.add_argument(
        "-r",
        "--resolution",
        action="append",
        type=resolution,
        help="Output mode, e.g. 1920x1080. Repeat for more. Default: 3840x2160",
    )
    parser.add_argument(
        "--launcher",
        action="store_true",
        help="Include the portable Windows launcher beside the game copies",
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Build a separate -Standalone.exe with the fixes built in instead of loading Heroes4K.dll",
    )
    parser.add_argument(
        "--directdraw4",
        action="store_true",
        help="Experimental -DDraw4.exe for systems that lack DirectDrawCreateEx",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--verify", action="store_true", help="Compare installed outputs without writing"
    )
    group.add_argument("--dry-run", action="store_true", help="Build and check in memory only")
    opt = parser.parse_args(args)
    sizes = opt.resolution or [MAX_SIZE]
    try:
        root = opt.game.resolve(strict=True)
        files = prepare(root, sizes, linked=not opt.standalone, directdraw4=opt.directdraw4)
        if opt.launcher:
            from tools.package import launcher_files

            files.update(launcher_files())
        install(root, files, opt.verify, opt.dry_run)
    except (OSError, EOFError, ValueError, zlib.error) as error:
        print(f"Heroes4K: {error}", file=sys.stderr)
        return 1
    for name, payload in files.items():
        print(f"{digest(payload)}  {name}")
    if opt.dry_run:
        print("Dry run complete. No files written.")
    elif opt.verify:
        print("Installed files match.")
    else:
        print(f"Ready in {root}")
        for size in dict.fromkeys(sizes):
            print(
                f"  Launch {stem(size, not opt.standalone, opt.directdraw4)}.exe for {size[0]}x{size[1]}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
