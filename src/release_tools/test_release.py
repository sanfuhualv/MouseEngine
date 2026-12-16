"""Regression checks for release contamination and resource path policy."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from .manifest import ENTRY_POINTS, LEGAL_FILES, NATIVE_DLLS, ROOT_FILES, html_resources
from .validate import validate_release
from .build import _read_version_metadata, write_archive
from path_utils import get_project_root, resolve_path


class ReleasePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        # Small PE headers let the policy tests run without building an exe.
        pe = bytearray(70)
        pe[:2] = b"MZ"
        struct.pack_into("<I", pe, 0x3C, 64)
        pe[64:68] = b"PE\0\0"
        struct.pack_into("<H", pe, 68, 0x8664)
        for name in (*ROOT_FILES, *LEGAL_FILES, *(f"{n}.exe" for n in ENTRY_POINTS)):
            (self.root / name).write_bytes(pe if name.endswith((".dll", ".exe")) else b"")
        internal = self.root / "_internal"
        internal.mkdir()
        (internal / "python312.dll").touch()
        (internal / "base_library.zip").touch()
        (self.root / "html").mkdir()

    def errors(self):
        return validate_release(self.root, compare_source=False)

    def test_accepts_third_party_runtime_assets(self):
        package = self.root / "_internal" / "webview"
        package.mkdir()
        (package / "Microsoft.Web.WebView2.Core.dll.config").touch()
        (package / "api.js").touch()
        self.assertEqual(self.errors(), [])

    def test_rejects_old_release_contamination(self):
        for relative in ("_internal/html/NewUI.html", "_internal/setMouse.dll",
                         "_internal/config.toml", "_internal/numpy.libs/blas.dll",
                         "_internal/cv2/cv2.pyd", "config.toml", "html/cache/preview.png",
                         "_internal/Tlog.py"):
            with self.subTest(relative=relative):
                output = self.root / relative
                output.parent.mkdir(parents=True, exist_ok=True)
                output.touch()
                self.assertTrue(any(str(Path(relative)) in item for item in self.errors()), relative)
                output.unlink()

    def test_detects_missing_html_dependency(self):
        (self.root / "html" / "index.html").write_text('<script src="js/missing.js"></script>', encoding="utf-8")
        self.assertTrue(any("Broken HTML resource" in item for item in self.errors()))

    def test_resource_selection_excludes_local_data(self):
        for name in ("html/index.html", "html/js/app.js", "html/cache/personal.png", "html/config.toml", "html/debug.py"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.assertEqual({p.relative_to(self.root).as_posix() for p in html_resources(self.root)},
                         {"html/index.html", "html/js/app.js"})

    def test_frozen_paths_ignore_working_directory(self):
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(self.root / "MouseEngine.exe")):
            self.assertEqual(get_project_root(), str(self.root))
            self.assertEqual(resolve_path("html/NewUI.html"), str(self.root / "html" / "NewUI.html"))

    def test_source_path_does_not_guess_from_parent_name(self):
        with patch("path_utils.__file__", str(self.root / "_internal_backup" / "src" / "path_utils.py")):
            self.assertEqual(get_project_root(), str(self.root / "_internal_backup" / "src"))

    def test_zip_preserves_release_directory_and_relative_paths(self):
        (self.root / "release-manifest.json").write_text("{}", encoding="utf-8")
        script = self.root / "html" / "js" / "app.js"
        script.parent.mkdir()
        script.write_text("window.test = true", encoding="utf-8")
        with tempfile.TemporaryDirectory() as output:
            archive = Path(output) / "release.zip"
            write_archive(self.root, archive)
            with zipfile.ZipFile(archive) as bundle:
                self.assertIn(f"{self.root.name}/MouseEngine.exe", bundle.namelist())
                self.assertEqual(bundle.read(f"{self.root.name}/html/js/app.js"), b"window.test = true")
                self.assertTrue(all(name.startswith(self.root.name + "/") for name in bundle.namelist()))

    def test_version_metadata_and_inno_script_present(self):
        version_file = self.root / "version.toml"
        version_file.write_text('__version__ = "V1.2_BETA"\nMAJOR = 1\nMINOR = 2\nPATCH = 3\n', encoding="utf-8")
        version, numeric = _read_version_metadata(version_file)
        self.assertEqual(version, "V1.2_BETA")
        self.assertEqual(numeric, "1.2.3.0")
        iss_path = Path(__file__).resolve().parent / "MouseEngine.iss"
        self.assertTrue(iss_path.is_file())
        iss_text = iss_path.read_text(encoding="utf-8-sig")
        self.assertIn("Local\\MouseEngine_SingleInstance", iss_text)
        self.assertIn("RestoreSystemCursorsOnUninstall", iss_text)


if __name__ == "__main__":
    unittest.main()
