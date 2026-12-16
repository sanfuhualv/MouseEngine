"""Read-only frozen smoke test. Does not start the app, tray, or statistics."""
import ctypes
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import traceback


def run(report_path):
    report = {"executable": Path(sys.executable).name, "ok": False}
    try:
        from path_utils import get_project_root, resolve_path
        root = Path(sys.executable).resolve().parent
        assert Path(get_project_root()) == root, "Frozen resource root differs from exe directory"
        assert Path(resolve_path("html/NewUI.html")) == root / "html/NewUI.html"
        for name in ("toml", "PIL.Image", "PIL.ImageTk", "tkinter", "portalocker",
                     "psutil", "pyautogui", "screeninfo", "pystray", "win32api",
                     "win32gui", "win32process", "win32com.client", "pythonnet", "clr_loader"):
            importlib.import_module(name)
        import toml
        assert toml.load(root / "version.toml")["__version__"]
        from PIL import Image
        with Image.open(root / "icon300.ico") as icon:
            icon.load()
        for name, exports in {
            "setMouse.dll": (
                "me_apply_system_cursors",
                "me_sync_cursor_registry",
                "me_sanitize_cursor_registry",
            ),
            "mouse_probe.dll": ("get_mouse_at_cursor", "get_fg_windows", "get_windows_at_mouse"),
            "playliststate_reader.dll": ("we_get_monitor_details_json", "we_get_monitor_current_ids_json", "we_free_string"),
        }.items():
            dll = ctypes.WinDLL(str(root / name))
            for export in exports:
                getattr(dll, export)
        # Load .NET, WinForms and WebView2 interop without opening a window.
        from webview.guilib import initialize
        backend = initialize("edgechromium")
        assert backend.renderer == "edgechromium", "WebView2 runtime is not available"
        import webview
        js_root = Path(webview.__file__).parent / "js"
        assert (js_root / "api.js").is_file(), "pywebview bridge JavaScript is missing"
        # Import the actual UI APIs too; do not import main (it initializes config).
        for name in ("mainUIWeb", "settingsUIWeb", "mouseUI", "WelcomeUI", "debugUI"):
            importlib.import_module(name)
        for name in ("cv2", "numpy", "redis", "twisted", "PyQt5", "PySide6"):
            assert importlib.util.find_spec(name) is None, f"Unexpected optional package: {name}"
        report.update(ok=True, root=str(root), renderer=backend.renderer)
    except Exception:
        report["error"] = traceback.format_exc()
    Path(report_path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1
