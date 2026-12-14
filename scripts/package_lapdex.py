#!/usr/bin/env python3
"""Build, verify, or install the self-contained Lapdex skill. Python 3.10+."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

from install_lapdex import (MANIFEST_NAME, SKILL_NAME, default_skills_dir, install_payload, is_link,
                            manifest_version, safe_relative, sha256, verify_records)
from package_stickers import SLUG as STICKER_NAME, sticker_payload, validate_stickers


REPO_ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.4.1"
ARCHIVE_NAME = f"{SKILL_NAME}-lapdex-{VERSION}.zip"
RESOURCE_ROOT = "references/kd"
INSTALL_FILES = {"install.bat", "install.ps1"}
# Desktop launchers from legacy releases are excluded from the unified archive.
WINDOWS_EXECUTABLE_SUFFIXES = {".ps1", ".psm1", ".bat", ".cmd", ".exe", ".dll", ".com", ".msi"}
STICKER_ROOT = f"{RESOURCE_ROOT}/skills/{STICKER_NAME}"
OFFICE_VENDOR = f"{RESOURCE_ROOT}/skills/laplace-office-standardize/vendor"
OFFICE_SCRIPT = f"{RESOURCE_ROOT}/skills/laplace-office-standardize/scripts/office.py"
OFFICE_WORKER = f"{RESOURCE_ROOT}/skills/laplace-office-standardize/scripts/office_com.py"
OFFICE_LIBRARY = f"{OFFICE_VENDOR}/comtypes-1.5.0-py3-none-any.whl"
WHEEL_SHA256 = "c648ed3b243b1eb3b7cb893a873d1b35104ca1c8922061f4b1efafeb255bacb5"
LEGACY_OFFICE_WORKER = f"{RESOURCE_ROOT}/skills/laplace-office-standardize/scripts/office_worker.ps1"
MIB = 1024 * 1024
SKILL_NAMES = (
    "kd-context", "kd-data-analysis", "kd-document-writing",
    "kd-knowledge-maintenance", "kd-software-development",
    "laplace-office-standardize", "laplace-learning", STICKER_NAME,
)
REQUIRED_FILES = {
    "SKILL.md", f"{RESOURCE_ROOT}/AGENTS.md", f"{RESOURCE_ROOT}/source/README.md",
    f"{RESOURCE_ROOT}/source/catalog.json", f"{RESOURCE_ROOT}/source/glossary.json",
    f"{RESOURCE_ROOT}/source/manifest.json", f"{RESOURCE_ROOT}/source/tools/kb.py",
    *(f"{RESOURCE_ROOT}/skills/{name}/SKILL.md" for name in SKILL_NAMES if name != STICKER_NAME),
}


def source_files(directory: Path):
    if not directory.is_dir() or is_link(directory):
        raise ValueError(f"Expected a real source directory: {directory}")
    for current, dirs, files in os.walk(directory, followlinks=False):
        parent = Path(current)
        dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                         and name not in {"__pycache__", "node_modules", "venv", "private-memory"}
                         and not is_link(parent / name))
        for name in sorted(files):
            path = parent / name
            if name.startswith(".") or path.suffix in {".pyc", ".pyo"} or is_link(path):
                continue
            if not path.is_file():
                raise ValueError(f"Expected a regular source file: {path}")
            yield path


def office_client_sources(wheel: Path) -> dict[str, bytes]:
    """Ship the upstream Python COM client and its license as ordinary, inspectable files."""
    if sha256(wheel.read_bytes()) != WHEEL_SHA256:
        raise ValueError("Unexpected upstream comtypes wheel checksum")
    extras = {"clear_cache", "git", "logutil", "malloc", "messageloop", "persist", "shelllink", "stream", "util", "viewobject"}
    payload = {}
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            path = PurePosixPath(name)
            if (path.suffix == ".py" and path.parts[0] == "comtypes"
                    and path.parts[1] not in {"test", "server"} and path.stem not in extras):
                payload[f"{OFFICE_VENDOR}/{name}"] = archive.read(name)
        payload[f"{OFFICE_VENDOR}/LICENSE-comtypes.txt"] = archive.read("comtypes-1.5.0.dist-info/licenses/LICENSE.txt")
    # Pre-create the standard namespace so a read-only doctor never writes a cache into the package.
    payload[f"{OFFICE_VENDOR}/comtypes/gen/__init__.py"] = b""
    return payload


def collect_payload(repo_root: Path) -> dict[str, bytes]:
    repo_root = Path(repo_root).resolve()
    entry = repo_root / "integrations/lapdex"
    payload = {"SKILL.md": (entry / "SKILL.md").read_bytes(),
               "install.py": (repo_root / "scripts/install_lapdex.py").read_bytes(),
               f"{RESOURCE_ROOT}/AGENTS.md": (entry / "AGENTS.md").read_bytes()}
    directories = [repo_root / "source", *(repo_root / "skills" / n for n in SKILL_NAMES if n != STICKER_NAME)]
    for directory in directories:
        for path in source_files(directory):
            relative = safe_relative(f"{RESOURCE_ROOT}/" + path.relative_to(repo_root).as_posix())
            if (path.suffix.casefold() in WINDOWS_EXECUTABLE_SUFFIXES or relative == OFFICE_LIBRARY
                    or path.parent.name == "agents" and path.name == "openai.yaml"
                    or path.name == "test_office.py"):
                continue
            payload[relative] = path.read_bytes()
    payload.update(office_client_sources(repo_root / OFFICE_LIBRARY.removeprefix(RESOURCE_ROOT + "/")))
    stickers = sticker_payload(repo_root / "skills" / STICKER_NAME)
    payload.update({f"{STICKER_ROOT}/{name}": data for name, data in stickers.items()})
    validate_entry(payload["SKILL.md"], VERSION)
    validate_payload(payload, plaza=True)
    return payload


def validate_entry(data: bytes, version: str, *, slug=SKILL_NAME) -> None:
    # These are scalar fields in our own entry template. Lapdex parses the final YAML.
    text = data.decode("utf-8").replace("\r\n", "\n")
    head, separator, body = text.partition("\n---\n")
    if not head.startswith("---\n") or not separator or not body.strip():
        raise ValueError("Expected SKILL.md frontmatter at byte zero and a nonempty body")
    fields = dict(re.findall(r"^(name|version|description):[ \t]*(.+)$", head, re.M))
    if fields.get("name") != slug or fields.get("version") != version:
        raise ValueError("SKILL.md name/version must match the bundle slug/version")
    description = fields.get("description", "")
    if not 0 < len(description) <= 60 or not description.endswith((".", "。")):
        raise ValueError("Use a one-sentence skill description of up to 60 characters")


def release_number(version: str) -> tuple[int, ...]:
    core = re.split(r"[-+]", version, maxsplit=1)[0]
    return tuple(map(int, core.split(".")))


def validate_payload(payload: dict[str, bytes], *, plaza=False, version=VERSION) -> int:
    required = REQUIRED_FILES | {OFFICE_SCRIPT}
    if release_number(version) >= (0, 4, 0):
        required |= {"install.py", OFFICE_WORKER, f"{OFFICE_VENDOR}/comtypes/__init__.py",
                     f"{OFFICE_VENDOR}/LICENSE-comtypes.txt", f"{STICKER_ROOT}/SKILL.md", f"{STICKER_ROOT}/references/catalog.md"}
        stickers = {n.removeprefix(STICKER_ROOT + "/"): v for n, v in payload.items() if n.startswith(STICKER_ROOT + "/")}
        if "references/catalog.md" in stickers:
            if release_number(version) >= (0, 4, 1) and "assets/stickers.bin" not in stickers:
                raise ValueError("Missing compressed sticker collection")
            validate_stickers(stickers)
    elif not plaza:
        native = {OFFICE_WORKER, OFFICE_LIBRARY} if release_number(version) >= (0, 3, 2) else {LEGACY_OFFICE_WORKER}
        required |= INSTALL_FILES | native
    elif OFFICE_WORKER in payload:
        raise ValueError("Legacy plaza bundles only support read-only Office")
    missing = required - payload.keys()
    if missing:
        raise ValueError(f"Required payload files missing: {', '.join(sorted(missing))}")
    case_names = set()
    for name in payload:
        safe_relative(name)
        if name.casefold() in case_names:
            raise ValueError(f"Case-insensitive path collision: {name}")
        case_names.add(name.casefold())
    entry = payload["SKILL.md"].decode("utf-8-sig")
    if not re.search(r"(?m)^name:\s*laco-laoshifu\s*$", entry):
        raise ValueError("The Lapdex entry must declare name: laco-laoshifu")
    original_manifest = json.loads(payload[f"{RESOURCE_ROOT}/source/manifest.json"].decode("utf-8-sig"))
    snapshots = original_manifest.get("files")
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("The original source manifest contains no snapshot files")
    seen = set()
    for record in snapshots:
        relative = safe_relative(record["path"])
        if not relative.startswith("references/kd/") or relative.casefold() in seen:
            raise ValueError(f"Invalid or duplicate original snapshot path: {relative}")
        seen.add(relative.casefold())
        name = f"{RESOURCE_ROOT}/source/" + relative
        data = payload.get(name)
        if (data is None or len(data) != record["bytes"]
                or sha256(data) != record["sha256"]):
            raise ValueError(f"Original snapshot checksum mismatch: {name}")
    return len(snapshots)


def source_commit(repo_root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"], cwd=repo_root,
            capture_output=True, text=True, timeout=5, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = result.stdout.strip()
    return commit if re.fullmatch(r"[0-9a-f]{40,64}", commit) else None


def zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def check_plaza_members(path: Path, archive: zipfile.ZipFile) -> None:
    infos = [entry for entry in archive.infolist() if not entry.is_dir()]
    if (path.stat().st_size > 10 * MIB or len(infos) > 200
            or sum(entry.file_size for entry in infos) > 30 * MIB):
        raise ValueError("Plaza limit exceeded (10 MiB ZIP, 30 MiB unpacked, 200 files)")
    if "SKILL.md" not in archive.namelist():
        raise ValueError("Plaza ZIP needs SKILL.md at its root")
    seen = set()
    for entry in infos:
        name = PurePosixPath(safe_relative(entry.filename))
        mode = stat.S_IFMT(entry.external_attr >> 16)
        if name.suffix.casefold() in WINDOWS_EXECUTABLE_SUFFIXES:
            raise ValueError(f"Windows executable is not allowed in a plaza package: {name}")
        if (entry.file_size > 8 * MIB or any(part.startswith(".") for part in name.parts)
                or name.suffix.lower() in {".7z", ".gz", ".rar", ".tar", ".tgz", ".zip", ".whl"}
                or mode not in {0, stat.S_IFREG} or entry.flag_bits & 1):
            raise ValueError(f"Unsupported plaza entry or file size: {name}")
        key = name.as_posix().casefold()
        if key in seen:
            raise ValueError(f"Duplicate plaza entry: {name}")
        seen.add(key)


def read_archive(archive: Path) -> tuple[dict, dict[str, bytes]]:
    """Return verified bytes; callers must not use ZipFile.extractall()."""
    payload = {}
    seen = set()
    manifest_data = None
    try:
        with zipfile.ZipFile(archive) as package:
            plaza = "SKILL.md" in package.namelist()
            prefix = "" if plaza else SKILL_NAME + "/"
            if plaza:
                check_plaza_members(archive, package)
            for info in package.infolist():
                name = safe_relative(info.filename)
                if info.is_dir() or not name.startswith(prefix):
                    raise ValueError(f"Unexpected archive entry: {name}")
                relative = safe_relative(name[len(prefix):])
                if name.casefold() in seen:
                    raise ValueError(f"Duplicate or case-conflicting archive entry: {name}")
                seen.add(name.casefold())
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_IFMT(mode) not in {0, stat.S_IFREG}:
                    raise ValueError(f"Archive links or special files are not allowed: {name}")
                if info.flag_bits & 1:
                    raise ValueError("Encrypted archive entries are not supported")
                data = package.read(info)
                if relative == MANIFEST_NAME:
                    manifest_data = data
                else:
                    payload[relative] = data
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise ValueError(f"Cannot read skill archive: {error}") from error
    if manifest_data is None:
        raise ValueError(f"Archive is missing {MANIFEST_NAME}")
    manifest = json.loads(manifest_data.decode("utf-8"))
    version = manifest_version(manifest)
    if release_number(version) >= (0, 4, 0):
        if not plaza:
            raise ValueError("Unified releases require SKILL.md at the ZIP root")
        expected_distribution = "unified"
    else:
        expected_distribution = "plaza" if plaza else "full"
    needs_distribution = release_number(version) >= (0, 3, 1) or "distribution" in manifest
    if needs_distribution and manifest.get("distribution") != expected_distribution:
        raise ValueError("Bundle distribution does not match its archive layout")
    verify_records(manifest, payload)
    validate_payload(payload, plaza=plaza, version=version)
    if plaza:
        validate_entry(payload["SKILL.md"], version)
    return manifest, payload


def build_archive(output: Path, *, repo_root: Path = REPO_ROOT, force=False) -> Path:
    repo_root = Path(repo_root).resolve()
    output = Path(output).expanduser().resolve()
    if any(output.is_relative_to(repo_root / name) for name in ("source", "skills")):
        raise ValueError("Build output must be outside the source and skills trees")
    archive = output / ARCHIVE_NAME
    if not force and archive.exists():
        raise FileExistsError(f"Output already exists; use --force to rebuild: {archive}")
    if archive.is_symlink():
        raise ValueError("Refusing to replace a linked output file")
    payload = collect_payload(repo_root)
    manifest = {
        "schema_version": 1, "name": SKILL_NAME, "version": VERSION,
        "source_commit": source_commit(repo_root), "distribution": "unified",
        "files": [{"path": name, "bytes": len(data), "sha256": sha256(data)}
                  for name, data in sorted(payload.items())],
    }
    output.mkdir(parents=True, exist_ok=True)
    # All temporary files live below the explicitly selected output directory.
    with tempfile.TemporaryDirectory(prefix=".lapdex-build-", dir=output) as temporary:
        stage = Path(temporary) / archive.name
        with zipfile.ZipFile(stage, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
            for name, data in sorted(payload.items()):
                package.writestr(zip_info(name), data)
            package.writestr(zip_info(MANIFEST_NAME),
                             json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
        read_archive(stage)
        if force:
            os.replace(stage, archive)
        elif os.name == "nt":
            stage.rename(archive)  # Windows rename refuses an existing destination.
        else:
            os.link(stage, archive)  # Atomically publish without overwriting a concurrent build.
    return archive


def install_archive(archive: Path, skills_dir: Path, *, dry_run=False, upgrade=False, keep_backup=False) -> Path:
    manifest, payload = read_archive(archive)
    return install_payload(manifest, payload, skills_dir, dry_run=dry_run, upgrade=upgrade, keep_backup=keep_backup)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", type=Path, metavar="ZIP", help="verify an existing bundle")
    action.add_argument("--install", type=Path, metavar="ZIP", help="install a verified bundle")
    parser.add_argument("--output", type=Path, help="build output directory (default: repo/dist)")
    parser.add_argument("--plaza", action="store_true",
                        help="compatibility alias for the standard unified package")
    parser.add_argument("--force", action="store_true", help="replace this version's ZIP")
    parser.add_argument("--skills-dir", type=Path,
                        help="explicit skills directory (default: LAPDEX_HOME or Lapdex platform default)")
    parser.add_argument("--dry-run", action="store_true", help="validate installation without writing")
    parser.add_argument("--upgrade", action="store_true",
                        help="in-place atomic upgrade preserving unmanaged user files")
    parser.add_argument("--keep-backup", action="store_true",
                        help="retain pre-upgrade backup directory alongside skills-dir")
    args = parser.parse_args(argv)
    if (args.check or args.install) and (args.output or args.force or args.plaza):
        parser.error("--output, --force and --plaza apply only when building")
    if not args.install and (args.skills_dir or args.dry_run or args.upgrade or args.keep_backup):
        parser.error("--skills-dir, --dry-run, --upgrade, and --keep-backup require --install")
    if args.keep_backup and not args.upgrade:
        parser.error("--keep-backup requires --upgrade")
    try:
        if args.check:
            manifest, payload = read_archive(args.check)
            print(f"Verified {manifest['name']} {manifest['version']}: "
                  f"{len(payload)} payload files; original snapshot checksums match.")
        elif args.install:
            skills_dir = args.skills_dir or default_skills_dir()
            existed = (skills_dir.expanduser().resolve() / SKILL_NAME).exists()
            target = install_archive(args.install, skills_dir,
                                     dry_run=args.dry_run, upgrade=args.upgrade,
                                     keep_backup=args.keep_backup)
            verb = ("Would upgrade" if existed else "Would install") if args.dry_run else (
                "Upgraded" if existed else "Installed")
            print(f"{verb}: {target}")
        else:
            archive = build_archive(args.output or REPO_ROOT / "dist", force=args.force)
            print(f"Built: {archive}")
            print(f"SHA-256: {sha256(archive.read_bytes())}")
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
