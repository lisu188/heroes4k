"""Resolution defaults, packaging and launch behavior without a display or installed game."""

import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import launcher
from heroes4k import resolution
from tools.package import ROOT, launcher_files, package


class Launcher(unittest.TestCase):
    def test_select_size(self):
        for screen, expected in (
            ((1366, 768), "1366x768"),
            ((1920, 1080), "1920x1080"),
            ((2560, 1080), "2560x1080"),
            ((3840, 2160), "3840x2160"),
            ((2560, 1800), "2560x1800"),
            ((4096, 2160), "3840x2160"),
            ((1919, 1080), "1680x1050"),
            ((1024, 768), "1280x720"),
        ):
            sizes = launcher.choices(screen)
            self.assertEqual(sizes[0], expected)
            self.assertEqual(len(sizes), len(set(sizes)))
            for n in sizes:
                self.assertEqual(launcher.size_text(resolution(n)), n)

    def test_invalid_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in (tmp, ""):
                with self.assertRaisesRegex(ValueError, "heroes4.exe"):
                    launcher.process(folder, (1920, 1080), "play")

    def test_launch_only_after_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp).resolve()
            (game / "Data").mkdir()
            (game / "heroes4.exe").write_bytes(b"fixture")
            exe = game / "Heroes4K.exe"
            size = (3840, 2160)
            with patch.object(
                launcher, "prepare", return_value={"Heroes4K.exe": b"demo"}
            ), patch.object(launcher.subprocess, "Popen") as run:
                with self.assertRaisesRegex(ValueError, "Missing output"):
                    launcher.process(game, size, "verify")
                launcher.process(game, size, "build")
                launcher.process(game, size, "verify")
                run.assert_not_called()
                self.assertEqual(launcher.process(game, size, "play"), exe.name)
                run.assert_called_once_with([str(exe)], cwd=game)
                exe.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "differs"):
                    launcher.process(game, size, "play")
                self.assertEqual(run.call_count, 1)
                self.assertEqual(exe.read_bytes(), b"changed")

    def test_standalone_launch_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp).resolve()
            (game / "heroes4.exe").write_bytes(b"fixture")
            exe = game / "Heroes4K-Standalone.exe"
            size = (3840, 2160)
            with patch.object(
                launcher, "prepare", return_value={exe.name: b"test"}
            ) as build, patch.object(launcher.subprocess, "Popen") as run:
                self.assertEqual(launcher.process(game, size, "play", linked=False), exe.name)
                build.assert_called_once_with(game, [size], linked=False)
                run.assert_called_once_with([str(exe)], cwd=game)

    def test_standalone_package_is_all_or_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "portable launcher"
            dest.mkdir()
            cmd = dest / "Heroes4K.cmd"
            cmd.write_bytes(b"keep")

            def run():
                return subprocess.run(
                    [sys.executable, "-I", "-B", str(ROOT / "tools/package.py"), str(dest)],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                )

            self.assertEqual(run().returncode, 1)
            self.assertEqual(list(dest.iterdir()), [cmd])
            self.assertEqual(cmd.read_bytes(), b"keep")
            cmd.unlink()
            self.assertEqual(run().returncode, 0)
            self.assertEqual(run().returncode, 0)
            self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()}, launcher_files())
            self.assertIn(b"\r\n", cmd.read_bytes())
            self.assertNotIn(b"\n", cmd.read_bytes().replace(b"\r\n", b""))

    def test_portable_package(self):
        data = package()
        self.assertEqual(package(), data)
        with zipfile.ZipFile(io.BytesIO(data)) as app:
            self.assertIn("h4k/hooks.py", app.namelist())
            self.assertIn("launcher.py", app.namelist())
            self.assertTrue(all(name.endswith(".py") for name in app.namelist()))
            for entry in app.infolist():
                self.assertEqual(entry.create_system, 0)
                self.assertEqual(entry.compress_type, zipfile.ZIP_STORED)
                self.assertNotIn(b"\r\n", app.read(entry))
            self.assertIsNone(app.testzip())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Heroes4K.pyzw"
            path.write_bytes(data)
            # -I excludes the source checkout from the subprocess import path.
            proc = subprocess.run(
                [sys.executable, "-I", str(path), "--help"], capture_output=True, text=True
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--game", proc.stdout)
