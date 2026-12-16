# -*- mode: python ; coding: utf-8 -*-
# Build through build_release.py: resources are staged and verified afterwards.
import json
import sys
from pathlib import Path
from PyInstaller.config import CONF

source_root = Path(SPECPATH).resolve()
sys.path.insert(0, str(source_root))
from release_tools.manifest import ENTRY_POINTS, EXCLUDES, NATIVE_DLLS

a = Analysis(
    [str(source_root / script) for script in ENTRY_POINTS.values()],
    pathex=[str(source_root)],
    binaries=[],
    datas=[],  # App resources belong beside the executables, never in _internal.
    hiddenimports=[
        "webview.platforms.winforms", "webview.platforms.edgechromium",
        "PIL._tkinter_finder", "release_tools.smoke_check",
    ],
    hookspath=[],
    runtime_hooks=[str(source_root / "release_tools" / "runtime_hook.py")],
    excludes=list(EXCLUDES),
    noarchive=False,
    optimize=0,
)

# ctypes analysis may discover our own DLLs; they are staged from the manifest.
a.binaries = [row for row in a.binaries if Path(row[0]).name.lower() not in {n.lower() for n in NATIVE_DLLS}]
modules = sorted(row[0] for row in a.pure)
unexpected = [m for m in modules if any(m == e or m.startswith(e + ".") for e in EXCLUDES)]
if unexpected:
    raise RuntimeError(f"Excluded modules entered the release: {unexpected}")
Path(CONF["workpath"], "analysis-modules.json").write_text(json.dumps(modules, indent=2), encoding="utf-8")

pyz = PYZ(a.pure)
entry_paths = {str((source_root / name).resolve()) for name in ENTRY_POINTS.values()}
hooks = [row for row in a.scripts if str(Path(row[1]).resolve()) not in entry_paths]
executables = []
for name, script in ENTRY_POINTS.items():
    entry = [row for row in a.scripts if Path(row[1]).resolve() == (source_root / script).resolve()]
    if len(entry) != 1:
        raise RuntimeError(f"Expected one entry script for {name}, found {entry}")
    executables.append(EXE(
        pyz, hooks + entry, [], exclude_binaries=True,
        name=name, console=False, debug=False, strip=False, upx=False,
        contents_directory="_internal", icon=str(source_root / "icon300.ico"),
    ))

# One analysis, one shared PYZ, five bootloaders, one dependency directory.
coll = COLLECT(
    *executables, a.binaries, a.datas,
    strip=False, upx=False, name="MouseEngine",
)
