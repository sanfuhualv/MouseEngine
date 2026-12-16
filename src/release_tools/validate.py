"""Reject layout drift, personal data, and known optional dependency bloat."""
import hashlib
import json
from pathlib import Path
import re
import struct
from urllib.parse import unquote, urlsplit

from .manifest import (
    ENTRY_POINTS, EXCLUDES, LEGAL_FILES, NATIVE_DLLS, ROOT_FILES,
    SOURCE_ROOT, external_resources,
)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pe_machine(path):
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError(f"Not a PE binary: {path}")
        stream.seek(0x3C)
        offset = struct.unpack("<I", stream.read(4))[0]
        stream.seek(offset)
        if stream.read(4) != b"PE\0\0":
            raise ValueError(f"Invalid PE header: {path}")
        return struct.unpack("<H", stream.read(2))[0]


def check_source():
    errors = []
    for script in ENTRY_POINTS.values():
        if not (SOURCE_ROOT / script).is_file():
            errors.append(f"Missing entry point: {script}")
    for source, target in external_resources():
        if not source.is_file():
            errors.append(f"Missing resource: {target}")
    for name in NATIVE_DLLS:
        try:
            if pe_machine(SOURCE_ROOT / name) != 0x8664:
                errors.append(f"Native DLL is not x64: {name}")
        except (OSError, ValueError, struct.error) as exc:
            errors.append(str(exc))
    errors.extend(check_html_links(SOURCE_ROOT))
    return errors


def check_html_links(root):
    errors = []
    for html in (root / "html").rglob("*.html"):
        if "cache" in html.relative_to(root).parts:
            continue
        text = html.read_text(encoding="utf-8")
        for link in re.findall(r'''(?:src|href)\s*=\s*["']([^"']*)["']''', text, re.I):
            parsed = urlsplit(link)
            if not parsed.path or parsed.scheme or parsed.netloc or "${" in link:
                continue
            if not (html.parent / unquote(parsed.path)).is_file():
                errors.append(f"Broken HTML resource: {html.relative_to(root)} -> {link}")
    return errors


def validate_release(root, *, compare_source=True):
    root = Path(root).resolve()
    errors = []
    if not root.is_dir():
        return [f"Release directory does not exist: {root}"]
    required = {f"{name}.exe" for name in ENTRY_POINTS} | set(ROOT_FILES) | set(LEGAL_FILES)
    allowed = required | {"_internal", "html", "release-manifest.json"}
    for name in sorted(required):
        if not (root / name).is_file():
            errors.append(f"Missing root file: {name}")
    for child in root.iterdir():
        if child.name not in allowed:
            errors.append(f"Unexpected release root entry: {child.name}")
    internal = root / "_internal"
    if not (internal / "python312.dll").is_file():
        errors.append("Missing _internal/python312.dll (build requires Python 3.12 x64)")
    if not (internal / "base_library.zip").is_file():
        errors.append("Missing _internal/base_library.zip")
    # Third-party runtime JS/DLL/config assets under their own packages are valid.
    # App HTML, native DLLs, source files and user config are not.
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        parts = tuple(p.lower() for p in relative.parts)
        if path.is_symlink():
            errors.append(f"Symlink is not allowed in release: {relative}")
        if any(p in {"cache", "__pycache__", "mouses", ".vscode", ".git"} for p in parts):
            errors.append(f"Runtime/development data entered release: {relative}")
        if path.is_file() and path.suffix.lower() in {".py", ".pyc", ".spec", ".toml"}:
            if relative != Path("version.toml"):
                errors.append(f"Source/config file entered release: {relative}")
        if parts[0] == "_internal":
            if len(parts) > 1 and (parts[1] == "html" or parts[-1] in {n.lower() for n in (*NATIVE_DLLS, "icon300.ico", "version.toml")}):
                errors.append(f"App resource misplaced in _internal: {relative}")
            if any(p == e.lower() or p.startswith(e.lower() + ".") or p.startswith(e.lower() + "-")
                   for p in parts[1:] for e in EXCLUDES):
                errors.append(f"Excluded dependency entered release: {relative}")
    for name in (*NATIVE_DLLS, *(f"{n}.exe" for n in ENTRY_POINTS)):
        path = root / name
        if path.is_file():
            try:
                if pe_machine(path) != 0x8664:
                    errors.append(f"Binary is not x64: {name}")
            except (ValueError, OSError, struct.error) as exc:
                errors.append(str(exc))
    errors.extend(check_html_links(root))
    if compare_source:
        expected = {str(target).replace("\\", "/"): source for source, target in external_resources()}
        for target, source in expected.items():
            output = root / target
            if not output.is_file():
                errors.append(f"Missing external resource: {target}")
            elif sha256(output) != sha256(source):
                errors.append(f"Resource differs from source: {target}")
        for output in (root / "html").rglob("*"):
            if output.is_file() and output.relative_to(root).as_posix() not in expected:
                errors.append(f"Unlisted HTML resource: {output.relative_to(root)}")
    manifest = root / "release-manifest.json"
    if manifest.is_file():
        try:
            recorded = json.loads(manifest.read_text(encoding="utf-8"))["files"]
            actual = inventory(root)
            if recorded != actual:
                errors.append("Release files differ from release-manifest.json")
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(f"Invalid release manifest: {exc}")
    return sorted(set(errors))


def inventory(root):
    return [
        {"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size, "sha256": sha256(p)}
        for p in sorted(root.rglob("*"))
        if p.is_file() and p != root / "release-manifest.json"
    ]
