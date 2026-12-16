"""The single release layout policy. Never copy the source tree wholesale."""
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[1]
ENTRY_POINTS = {
    "MouseEngine": "main.py",
    "NewUI": "NewUI.py",
    "Settings": "settingsUIWeb.py",
    "MouseGroupSettings": "mouseUI.py",
    "WallpaperListSettings": "mainUIWeb.py",
}
NATIVE_DLLS = ("mouse_probe.dll", "playliststate_reader.dll", "setMouse.dll")
ROOT_FILES = (*NATIVE_DLLS, "icon300.ico", "version.toml")
# Legal metadata is the only input outside src; never use the repository as pathex.
LEGAL_FILES = ("LICENSE.txt", "FINAL_THIRD_PARTY_NOTICES.txt")
HTML_SUFFIXES = {".html", ".js", ".css", ".png", ".jpg", ".jpeg", ".svg", ".ico", ".woff", ".woff2"}
IGNORED_DIRS = {"cache", "__pycache__", ".git", "node_modules"}
# These are optional imports of PyAutoGUI/Pillow/bottle, or unused GUI backends.
# Tk, pythonnet, clr_loader and webview ARE needed and must remain bundled.
EXCLUDES = (
    "cv2", "numpy", "scipy", "matplotlib", "pandas", "IPython", "pytest",
    "PyQt5", "PyQt6", "PySide2", "PySide6", "qtpy", "cefpython3",
    "webview.platforms.qt", "webview.platforms.gtk", "webview.platforms.cocoa",
    "webview.platforms.android", "gi", "kivy", "customtkinter", "tkinterdnd2", "lupa",
    "bjoern", "cherrypy", "cheroot", "diesel", "eventlet", "flup", "gae",
    "gevent", "gunicorn", "meinheld", "paste", "redis", "rocket", "tornado",
    "twisted", "waitress",
)


def html_resources(root=SOURCE_ROOT):
    """Return an allowlist, excluding previews and local development files."""
    html = root / "html"
    return sorted(
        p for p in html.rglob("*")
        if p.is_file() and p.suffix.lower() in HTML_SUFFIXES
        and not any(part.lower() in IGNORED_DIRS for part in p.relative_to(html).parts)
    )


def external_resources(root=SOURCE_ROOT):
    resources = [(root / name, Path(name)) for name in ROOT_FILES]
    resources += [(root.parent / name, Path(name)) for name in LEGAL_FILES]
    resources += [(p, p.relative_to(root)) for p in html_resources(root)]
    return resources
