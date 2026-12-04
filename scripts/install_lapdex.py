"""Install the extracted Lapdex skill locally with Python 3.10+."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile


SKILL_NAME = "laco-laoshifu"
MANIFEST_NAME = "bundle-manifest.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_relative(value: str) -> str:
    """Require portable file names before any extraction is considered."""
    if (not isinstance(value, str) or not value or "\\" in value
            or any(ord(char) < 32 for char in value)):
        raise ValueError(f"Invalid relative path: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value:
        raise ValueError(f"Non-canonical relative path: {value!r}")
    reserved = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                *(f"lpt{i}" for i in range(1, 10))}
    for part in path.parts:
        if (part in {".", ".."} or part.endswith((".", " "))
                or any(char in part for char in ':<>"|?*')
                or part.split(".", 1)[0].casefold() in reserved):
            raise ValueError(f"Unsafe relative path: {value!r}")
    return value


def is_link(path: Path) -> bool:
    # Junctions on Windows are reparse points, but are not symlinks on Python 3.10.
    attrs = getattr(path.lstat(), "st_file_attributes", 0)
    return path.is_symlink() or bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def manifest_version(manifest) -> str:
    if not isinstance(manifest, dict):
        raise ValueError("Invalid bundle manifest")
    version = manifest.get("version")
    if (manifest.get("schema_version") != 1
            or manifest.get("name") != SKILL_NAME
            or not isinstance(version, str)
            or not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", version)):
        raise ValueError("Unrecognized bundle manifest identity or version")
    return version


def verify_records(manifest, payload):
    records = manifest.get("files")
    if not isinstance(records, list):
        raise ValueError("Bundle manifest files must be an array")
    expected = set()
    expected_case = set()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Invalid bundle manifest record")
        relative = safe_relative(record.get("path"))
        if relative == MANIFEST_NAME or relative.casefold() in expected_case:
            raise ValueError(f"Duplicate or invalid manifest path: {relative}")
        expected.add(relative)
        expected_case.add(relative.casefold())
        data = payload.get(relative)
        size = record.get("bytes")
        digest = record.get("sha256")
        if (type(size) is not int or size < 0 or not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError(f"Invalid manifest checksum or size: {relative}")
        if data is None or len(data) != size or sha256(data) != digest:
            raise ValueError(f"Bundle payload checksum mismatch: {relative}")
    if payload.keys() != expected:
        raise ValueError("Bundle manifest does not enumerate every payload file")


def collect_unmanaged_files(target: Path) -> dict[str, bytes]:
    """Collect user-added files in an existing installation that are not managed by its manifest."""
    managed = {MANIFEST_NAME}
    manifest_path = target / MANIFEST_NAME
    if manifest_path.is_file() and not is_link(manifest_path):
        try:
            old_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for record in old_manifest.get("files", []):
                if isinstance(record, dict) and isinstance(record.get("path"), str):
                    managed.add(record["path"])
        except (OSError, ValueError):
            pass
    preserved: dict[str, bytes] = {}
    for current, dirs, files in os.walk(target, followlinks=False):
        parent = Path(current)
        dirs[:] = sorted(name for name in dirs if name != "__pycache__" and not is_link(parent / name))
        for name in sorted(files):
            path = parent / name
            if path.suffix in {".pyc", ".pyo"} or is_link(path) or not path.is_file():
                continue
            rel = path.relative_to(target).as_posix()
            if rel not in managed:
                preserved[rel] = path.read_bytes()
    return preserved


def install_payload(manifest, payload, skills_dir: Path, *, dry_run=False,
                    upgrade=False, keep_backup=False) -> Path:
    skills_dir = Path(skills_dir).expanduser().resolve()
    target = skills_dir / SKILL_NAME
    exists = target.exists() or target.is_symlink()
    if exists:
        if not upgrade:
            raise FileExistsError(f"Skill already exists; use --upgrade or choose a clean skills directory: {target}")
        if is_link(target) or not target.is_dir():
            raise ValueError(f"Refusing to upgrade non-directory or linked target: {target}")
    if dry_run:
        return target
    preserved = collect_unmanaged_files(target) if exists else {}
    skills_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lapdex-install-", dir=skills_dir) as temporary:
        stage = Path(temporary) / SKILL_NAME
        stage.mkdir()
        all_files = {**preserved, **payload, MANIFEST_NAME: json.dumps(
            manifest, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"}
        for relative, data in all_files.items():
            destination = stage / relative
            if not destination.resolve().is_relative_to(stage.resolve()):
                raise ValueError(f"Install path escapes staging directory: {relative}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        if exists:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            backup = skills_dir / f".{SKILL_NAME}.bak-{ts}"
            suffix = 1
            while backup.exists():
                backup = skills_dir / f".{SKILL_NAME}.bak-{ts}-{suffix}"
                suffix += 1
            target.rename(backup)
            try:
                stage.rename(target)
            except Exception:
                if backup.exists() and not target.exists():
                    backup.rename(target)
                raise
            if not keep_backup:
                shutil.rmtree(backup, ignore_errors=True)
        else:
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Skill appeared during install: {target}")
            # Same-parent staging avoids cross-volume moves and partial installations.
            stage.rename(target)
    return target


def default_skills_dir() -> Path:
    override = os.environ.get("LAPDEX_HOME", "").strip()
    if override:
        return Path(os.path.expandvars(override)).expanduser() / "skills"
    suffix = os.environ.get("LAPDEX_DATA_DIR_SUFFIX", "")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        return Path(base) / ("lapdex" + suffix) / "skills"
    return Path.home() / (".lapdex" + suffix) / "skills"


def install_extracted(root: Path, skills_dir: Path, *, dry_run=False) -> Path:
    root = root.resolve()
    if is_link(root / MANIFEST_NAME):
        raise ValueError("The installation manifest must be a regular file")
    manifest = json.loads((root / MANIFEST_NAME).read_bytes())
    manifest_version(manifest)
    if manifest.get("distribution") != "unified":
        raise ValueError("Expected a unified Lapdex installation")
    records = manifest.get("files")
    if not isinstance(records, list):
        raise ValueError("Expected a file manifest")
    payload = {}
    for record in records:
        relative = safe_relative(record.get("path") if isinstance(record, dict) else None)
        path = root / relative
        if path.resolve() != path or not path.is_file() or is_link(path):
            raise ValueError(f"Missing or linked installation file: {relative}")
        payload[relative] = path.read_bytes()
    verify_records(manifest, payload)
    if not {"SKILL.md", "references/kd/source/README.md", "install.py"} <= payload.keys():
        raise ValueError("Incomplete Lapdex installation")
    target = skills_dir.expanduser().resolve() / SKILL_NAME
    if target == root:
        return target
    if target.is_relative_to(root) or root.is_relative_to(target):
        raise ValueError("Unpack the ZIP outside the existing skill before installing")
    return install_payload(manifest, payload, skills_dir, dry_run=dry_run, upgrade=True, keep_backup=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, default=default_skills_dir())
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        target = install_extracted(Path(__file__).resolve().parent, args.skills_dir, dry_run=args.dry_run)
        print(("Would install: " if args.dry_run else "Installed: ") + str(target))
    except (OSError, ValueError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
