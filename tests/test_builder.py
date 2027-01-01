"""Installation and format tests using synthetic data, with no game dependency."""

import argparse
import io
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from h4k import hooks, resources
from h4k.patch import Image, checksum
from heroes4k import install, main, resolution, stem
from .linkage import dll_sections


class Builder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "Data").mkdir()
        self.files = {"Data/Example.h4r": b"demo", "Example.exe": b"test"}

    def test_sizes_and_names(self):
        self.assertEqual(stem(resolution("3840x2160")), "Heroes4K")
        self.assertEqual(stem(resolution("2560X1440")), "Heroes4K-2560x1440")
        self.assertEqual(resolution("1280x720"), (1280, 720))
        self.assertEqual(resolution("1366x768"), (1366, 768))
        for value in (
            "1280x718",
            "1280x721",
            "1024x768",
            "1921x1080",
            "3840x2161",
            "4096x2160",
            "../4k",
            "1920x1080x4",
        ):
            with self.assertRaises(argparse.ArgumentTypeError):
                resolution(value)

    def test_dll_exports_and_relocation(self):
        normal, (_, at_link) = dll_sections(0x1200000)
        shifted, (_, at_load) = dll_sections()
        self.assertEqual(len(normal), 22)
        self.assertIn("display_surface", normal)
        self.assertIn("resize_client", normal)
        self.assertIn("load_stat", normal)
        self.assertIn("overlay", normal)
        self.assertEqual({name: addr + 0x300000 for name, addr in normal.items()}, shifted)
        self.assertNotEqual(at_link, at_load)
        self.assertEqual(stem((3840, 2160), directdraw4=True), "Heroes4K-DDraw4")
        self.assertEqual(stem((3840, 2160), False), "Heroes4K-Standalone")
        self.assertEqual(stem((1920, 1080), False), "Heroes4K-1920x1080-Standalone")

    def test_wrong_game(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            Image(b"not the target build")

    def test_missing_or_different_dll(self):
        files = {hooks.DLL_NAME: hooks.DLL, **self.files}
        library = self.root / hooks.DLL_NAME
        with self.assertRaisesRegex(ValueError, "Missing output: .*Heroes4K.dll"):
            install(self.root, files, check=True)
        for wrong in (b"truncated", bytes(len(hooks.DLL))):
            library.write_bytes(wrong)
            with self.assertRaisesRegex(ValueError, "differs"):
                install(self.root, files)
            self.assertEqual(library.read_bytes(), wrong)
            self.assertFalse((self.root / "Example.exe").exists())
            self.assertFalse((self.root / "Data/Example.h4r").exists())
        library.unlink()
        install(self.root, files)
        install(self.root, files, check=True)
        self.assertEqual(library.read_bytes(), hooks.DLL)

    def test_preflight(self):
        (self.root / "Example.exe").write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "differs"):
            install(self.root, self.files)
        self.assertEqual((self.root / "Example.exe").read_bytes(), b"keep")
        self.assertFalse((self.root / "Data/Example.h4r").exists())
        self.assertFalse((self.root / "h4ksv").exists())

    def test_preserve_saves_and_existing_results(self):
        install(self.root, self.files, dry_run=True)
        self.assertFalse((self.root / "Example.exe").exists())
        with self.assertRaisesRegex(ValueError, "Missing"):
            install(self.root, self.files, check=True)
        install(self.root, self.files)
        save = self.root / "h4ksv" / "manual.h4s"
        save.write_bytes(b"saved game")
        before = (self.root / "Example.exe").stat()
        install(self.root, self.files)
        install(self.root, self.files, check=True)
        self.assertEqual(save.read_bytes(), b"saved game")
        self.assertEqual((self.root / "Example.exe").stat().st_mtime_ns, before.st_mtime_ns)

    def test_exclusive_create_race(self):
        original = Path.open

        def fail(path, mode="r", *args, **kwargs):
            if path.name == "Example.exe" and mode == "xb":
                path.write_bytes(b"arrived during install")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", fail), self.assertRaises(FileExistsError):
            install(self.root, self.files)
        self.assertFalse((self.root / "Data/Example.h4r").exists())
        self.assertEqual((self.root / "Example.exe").read_bytes(), b"arrived during install")
        self.assertFalse((self.root / "h4ksv").exists())

    def test_preserve_save_during_rollback(self):
        save = self.root / "h4ksv" / "manual.h4s"
        original = Path.open

        def fail(path, mode="r", *args, **kwargs):
            if path.name == "Example.exe" and mode == "xb":
                save.write_bytes(b"keep")
                raise OSError("write failed")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", fail), self.assertRaisesRegex(OSError, "write failed"):
            install(self.root, self.files)
        self.assertFalse((self.root / "Data/Example.h4r").exists())
        self.assertEqual(save.read_bytes(), b"keep")

        save.unlink()
        with patch.object(Path, "open", fail), patch.object(Path, "write_bytes"), self.assertRaises(
            OSError
        ):
            install(self.root, self.files)
        self.assertTrue(save.parent.is_dir())

    def test_launcher_preflight_and_verification(self):
        args = ["--game", str(self.root), "--launcher"]
        with patch("heroes4k.prepare", side_effect=lambda *a, **kw: self.files.copy()), patch(
            "sys.stdout", new_callable=io.StringIO
        ), patch("sys.stderr", new_callable=io.StringIO):
            script = self.root / "Heroes4K.cmd"
            app = self.root / "Heroes4K.pyzw"
            self.assertEqual(main(args + ["--dry-run"]), 0)
            self.assertFalse(app.exists())
            self.assertEqual(main(args), 0)
            self.assertTrue(app.is_file())
            self.assertEqual(main(args + ["--verify"]), 0)
            script.write_bytes(b"local script")
            self.assertEqual(main(args + ["--verify"]), 1)
            self.assertEqual(main(args), 1)
            self.assertEqual(script.read_bytes(), b"local script")

    @unittest.skipIf(os.name == "nt", "Symlink creation depends on Windows privileges")
    def test_dangling_output_link(self):
        (self.root / "Example.exe").symlink_to(self.root / "other")
        with self.assertRaisesRegex(ValueError, "redirected"):
            install(self.root, self.files)
        self.assertFalse((self.root / "other").exists())

    def test_checksum(self):
        self.assertEqual(checksum(b"\xff\xff\x02\x00"), 6)
        self.assertEqual(checksum(b"\0\0\0\0"), 4)

    @unittest.skipUnless(
        os.name == "posix" and all(shutil.which(x) for x in ("as", "ld", "nm", "g++")),
        "GNU binutils and g++ required to rebuild",
    )
    def test_assembly_is_current(self):
        from tools.assemble import generate

        self.assertEqual(Path(hooks.__file__).read_text(encoding="ascii"), generate())
        self.assertLessEqual(len(hooks.CODE), hooks.ENTRY["active_width"] - hooks.BASE)


class Resources(unittest.TestCase):
    def test_archive_round_trip(self):
        items = {"layers.test.h4d": b"123" * 19000, "table.demo.h4d": bytes(range(256))}
        packed = resources.archive(items)
        src = io.BytesIO(packed)
        index = resources.directory(src)
        self.assertEqual({k: resources.member(src, index, k) for k in index}, items)
        self.assertEqual(packed, resources.archive(dict(reversed(list(items.items())))))

    def test_table_index_preserved(self):
        rows = [[b"A", b"\x81", b"alpha"], [b"Z", b"", b"\x00"]]
        suffix = struct.pack("<III", 2, 1, 0)
        data = resources.encode_table(rows, suffix)
        self.assertEqual(resources.decode_table(data), (rows, suffix))

    def test_bad_archive(self):
        for bad in (b"H4R\x05", b"not a game file", b"H4R\x05" + struct.pack("<II", 8, 99999)):
            with self.assertRaises(ValueError):
                resources.directory(io.BytesIO(bad))
        with self.assertRaises(ValueError):
            resources.member(io.BytesIO(b"short"), {"x": (0, 60, 60, 0)}, "x")


if __name__ == "__main__":
    unittest.main()
