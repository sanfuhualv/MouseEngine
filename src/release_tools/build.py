"""Build in an isolated environment, stage an allowlist, validate, then archive."""
import argparse
from datetime import datetime
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import uuid
import zipfile

from .manifest import ENTRY_POINTS, SOURCE_ROOT, external_resources
from .validate import check_source, inventory, validate_release


def run(command, **kwargs):
    subprocess.run([str(arg) for arg in command], check=True, **kwargs)


def check_errors(errors):
    if errors:
        raise RuntimeError("\n".join(errors))


def check_environment():
    def normalized(name):
        return re.sub(r"[-_.]+", "-", name).lower()
    expected = {}
    for line in (SOURCE_ROOT / "release_tools" / "requirements.lock").read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, version = line.split("==", 1)
        expected[normalized(name)] = version
    installed = {normalized(item.metadata["Name"]): item.version for item in importlib.metadata.distributions()}
    unexpected = sorted(set(installed) - set(expected) - {"pip"})
    mismatched = [name for name, version in expected.items() if installed.get(name) != version]
    if unexpected or mismatched:
        raise RuntimeError(f"Build environment differs from lock; extra={unexpected}, mismatched={mismatched}. "
                           "Move src/.build-venv aside and rebuild.")
    for line in (SOURCE_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, version = line.split("==", 1)
        if expected.get(normalized(name)) != version:
            raise RuntimeError(f"Runtime requirement {name} differs from requirements.lock; regenerate the lock")


def write_archive(destination, archive):
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(destination.rglob("*")):
            if path.is_file():
                bundle.write(path, Path(destination.name) / path.relative_to(destination))
    with zipfile.ZipFile(archive) as bundle:
        expected = {f"{destination.name}/{item['path']}" for item in inventory(destination)}
        expected.add(f"{destination.name}/release-manifest.json")
        if set(bundle.namelist()) != expected:
            raise RuntimeError("Archive directory layout differs from the release directory")
        if bundle.testzip():
            raise RuntimeError("Archive CRC check failed")


def _read_version_metadata(version_toml_path):
    import tomllib
    data = tomllib.loads(version_toml_path.read_text(encoding="utf-8"))
    version = data["__version__"]
    if not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version):
        raise RuntimeError("version.toml __version__ must be a safe non-empty release name")
    major = int(data.get("MAJOR", 1))
    minor = int(data.get("MINOR", 0))
    patch = int(data.get("PATCH", 0))
    numeric_version = f"{major}.{minor}.{patch}.0"
    return version, numeric_version


def find_iscc():
    candidates = []
    env_iscc = os.environ.get("INNO_SETUP_ISCC", "").strip()
    if env_iscc:
        candidates.append(Path(env_iscc))
    which_iscc = shutil.which("ISCC.exe") or shutil.which("iscc")
    if which_iscc:
        candidates.append(Path(which_iscc))
    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates.extend([
        Path(program_files_x86) / "Inno Setup 6" / "ISCC.exe",
        Path(program_files) / "Inno Setup 6" / "ISCC.exe",
    ])
    if local_app_data:
        candidates.append(Path(local_app_data) / "Programs" / "Inno Setup 6" / "ISCC.exe")
    for path in candidates:
        if path.is_file():
            return path.resolve()
    return None


def build_installer(release_dir, *, output_dir=None, iscc_path=None):
    release_dir = Path(release_dir).resolve()
    check_errors(validate_release(release_dir, compare_source=False))
    iscc = Path(iscc_path).resolve() if iscc_path else find_iscc()
    if not iscc or not iscc.is_file():
        raise RuntimeError(
            "Inno Setup 6 (ISCC.exe) not found. Install Inno Setup 6 "
            "(e.g. `winget install JRSoftware.InnoSetup`) or set INNO_SETUP_ISCC."
        )
    iss_path = SOURCE_ROOT / "release_tools" / "MouseEngine.iss"
    if not iss_path.is_file():
        raise RuntimeError(f"Installer script not found: {iss_path}")
    version, numeric_version = _read_version_metadata(release_dir / "version.toml")
    out_dir = Path(output_dir).resolve() if output_dir else release_dir.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"{release_dir.name}-Setup"
    installer_exe = out_dir / f"{base_name}.exe"
    if installer_exe.exists():
        raise RuntimeError(f"Installer already exists; move it aside or change version.toml: {installer_exe}")
    print(f"Building Inno Setup installer via {iscc}...", flush=True)
    run([
        iscc,
        f"/DMyAppVersion={version}",
        f"/DMyAppNumericVersion={numeric_version}",
        f"/DMySourceDir={release_dir}",
        f"/DMyOutputDir={out_dir}",
        f"/DMyOutputBaseFilename={base_name}",
        iss_path,
    ])
    if not installer_exe.is_file():
        raise RuntimeError(f"ISCC completed but installer was not created: {installer_exe}")
    size_mb = installer_exe.stat().st_size / 1024**2
    print(f"Installer: {installer_exe} ({size_mb:.1f} MiB)", flush=True)
    return installer_exe


def build(*, with_installer=False):
    check_errors(check_source())
    if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8 or sys.platform != "win32":
        raise RuntimeError("Build requires Windows and Python 3.12 x64")
    check_environment()
    version, _ = _read_version_metadata(SOURCE_ROOT / "version.toml")
    name = f"MouseEngine-{version}-windows-x64"
    destination = SOURCE_ROOT / "dist" / name
    archive = destination.parent / (name + ".zip")
    installer = destination.parent / (name + "-Setup.exe")
    if destination.exists() or archive.exists() or (with_installer and installer.exists()):
        raise RuntimeError(f"Output already exists; move it aside or change version.toml: {destination}")
    run_dir = SOURCE_ROOT / "build" / "releases" / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    run_dir.mkdir(parents=True)
    log = run_dir / "pyinstaller.log"
    print(f"Building five executables; log: {log}", flush=True)
    # A fresh dist per run prevents stale files from entering the next release.
    try:
        with log.open("w", encoding="utf-8") as stream:
            run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                 "--distpath", run_dir / "dist", "--workpath", run_dir / "work",
                 SOURCE_ROOT / "MouseEngine.spec"],
                cwd=SOURCE_ROOT, stdout=stream, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as exc:
        tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-15:])
        raise RuntimeError(f"PyInstaller failed. Log: {log}\n{tail}") from exc
    staged = run_dir / "dist" / "MouseEngine"
    for source, target in external_resources():
        output = staged / target
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, output)
    check_errors(validate_release(staged))
    # Each exe is tested from an unrelated cwd. Hook exits before app side effects.
    print("Checking all frozen entry points, native DLLs and WebView2...", flush=True)
    with tempfile.TemporaryDirectory(prefix="mouseengine-check-") as unrelated_cwd:
        for name in ENTRY_POINTS:
            report = run_dir / f"self-check-{name}.json"
            result = subprocess.run([str(staged / f"{name}.exe"), "--self-check", str(report)],
                                    cwd=unrelated_cwd, timeout=90)
            if not report.is_file():
                raise RuntimeError(f"{name} did not produce its self-check report (exit {result.returncode})")
            data = json.loads(report.read_text(encoding="utf-8"))
            if result.returncode or not data.get("ok"):
                raise RuntimeError(f"{name} self-check failed: {data}")
    check_errors(validate_release(staged))  # Smoke checks must leave no user data behind.
    (run_dir / "installed-packages.txt").write_bytes(subprocess.check_output([sys.executable, "-m", "pip", "freeze"]))
    (staged / "release-manifest.json").write_text(json.dumps({
        "version": version, "python": sys.version.split()[0], "files": inventory(staged),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    check_errors(validate_release(staged))
    # Only validated artifacts reach src/dist. No previous output is deleted.
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(staged, destination)
    try:
        write_archive(destination, archive)
    except Exception:
        archive.unlink(missing_ok=True)
        raise
    size = sum(p.stat().st_size for p in destination.rglob("*") if p.is_file())
    print(f"Release: {destination}\nZIP: {archive}\nUncompressed: {size / 1024**2:.1f} MiB\nChecks/logs: {run_dir}")
    if with_installer:
        build_installer(destination, output_dir=destination.parent)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-source", action="store_true", help="Check inputs without building/installing")
    parser.add_argument("--audit", type=Path, help="Audit an existing release directory without changing it")
    parser.add_argument("--installer", action="store_true", help="Also build Inno Setup installer (-Setup.exe)")
    parser.add_argument("--installer-only", type=Path, help="Build Inno Setup installer from an existing validated release directory")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.check_source:
            check_errors(check_source())
            print("Source resources and x64 DLLs: OK")
            return 0
        if args.audit:
            check_errors(validate_release(args.audit, compare_source=False))
            print("Release layout: OK")
            return 0
        if args.installer_only:
            build_installer(args.installer_only)
            return 0
        if args.worker:
            if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (SOURCE_ROOT / ".build-venv").resolve():
                raise RuntimeError("Worker must run in src/.build-venv")
            return build(with_installer=args.installer)
        if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8 or sys.platform != "win32":
            raise RuntimeError("Run with Python 3.12 x64 on Windows (py -3.12 src/build_release.py)")
        check_errors(check_source())
        if args.installer and find_iscc() is None:
            raise RuntimeError(
                "Inno Setup 6 (ISCC.exe) not found. Install Inno Setup 6 "
                "(e.g. `winget install JRSoftware.InnoSetup`) or set INNO_SETUP_ISCC."
            )
        env_root = SOURCE_ROOT / ".build-venv"
        python = env_root / "Scripts" / "python.exe"
        if not python.is_file():
            run([sys.executable, "-m", "venv", env_root])
        # Ignore caller Python/pip path overrides; user site packages stay out.
        environment = os.environ.copy()
        for key in ("PYTHONPATH", "PYTHONHOME", "PIP_TARGET", "PIP_PREFIX", "PIP_USER"):
            environment.pop(key, None)
        environment["PYTHONNOUSERSITE"] = "1"
        run([python, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
             "-r", SOURCE_ROOT / "release_tools" / "requirements.lock"], env=environment)
        run([python, "-m", "pip", "check"], env=environment)
        worker_cmd = [python, SOURCE_ROOT / "build_release.py", "--worker"]
        if args.installer:
            worker_cmd.append("--installer")
        run(worker_cmd, env=environment, cwd=SOURCE_ROOT)
        return 0
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Release failed: {exc}", file=sys.stderr)
        return 1
