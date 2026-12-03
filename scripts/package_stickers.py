#!/usr/bin/env python3
"""Build the Lapdex plaza sticker ZIP, or check an existing copy without FFmpeg."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from package_lapdex import (
    REPO_ROOT, check_plaza_members, is_link, publish_build_files, safe_relative, validate_entry, zip_info,
)

SLUG = "laoshifu-stickers"
VERSION = "0.1.0"
SOURCE = REPO_ROOT / "skills" / SLUG
CATALOG = "references/catalog.md"
ARCHIVE = f"{SLUG}-plaza-{VERSION}.zip"


def catalog_files(catalog: str) -> set[str]:
    files = set()
    for row in catalog.splitlines():
        if not row.startswith("|") or "`" not in row:
            continue
        columns = [cell.strip() for cell in row.strip("|").split("|")]
        if len(columns) != 4 or not re.fullmatch(r"`[^`/\\]+`", columns[2]):
            raise ValueError(f"Invalid sticker catalog row: {row}")
        preferred = safe_relative(columns[2][1:-1])
        names = [preferred]
        if columns[3]:
            base = re.fullmatch(r"(.+)-[0-9]{2}(\.[a-z]+)", preferred)
            versions = columns[3].split("、")
            if not base or any(not re.fullmatch(r"[0-9]{2}", v) for v in versions):
                raise ValueError(f"Invalid sticker variants: {row}")
            names.extend(f"{base[1]}-{v}{base[2]}" for v in versions)
        for name in names:
            if name in files:
                raise ValueError(f"Duplicate sticker in catalog: {name}")
            files.add(name)
    if not files:
        raise ValueError("The sticker catalog contains no entries")
    return files


def check_archive(path: Path) -> int:
    with zipfile.ZipFile(path) as archive:
        check_plaza_members(path, archive)
        validate_entry(archive.read("SKILL.md"), VERSION, slug=SLUG)
        files = catalog_files(archive.read(CATALOG).decode("utf-8"))
        expected = {"SKILL.md", CATALOG} | {f"assets/{name}" for name in files}
        if expected != set(archive.namelist()):
            raise ValueError("Sticker archive files disagree with the catalog")
        for name in files:
            header = archive.read(f"assets/{name}")[:12]
            if name.endswith(".webp") and header[:4] == b"RIFF" and header[8:] == b"WEBP":
                continue
            if name.endswith(".gif") and header[:6] in (b"GIF87a", b"GIF89a"):
                continue
            raise ValueError(f"Unsupported sticker image: {name}")
    return len(files)


def build_archive(output: Path, *, force=False) -> Path:
    output = output.expanduser().resolve()
    if output.is_relative_to(SOURCE):
        raise ValueError("Build outside the sticker source directory")
    archive = output / ARCHIVE
    if not force and (archive.exists() or archive.with_suffix(".zip.sha256").exists()):
        raise FileExistsError(f"Output already exists; use --force to rebuild: {archive}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("Building requires FFmpeg with the libwebp encoder")
    catalog = (SOURCE / CATALOG).read_text(encoding="utf-8")
    files = catalog_files(catalog)
    assets = SOURCE / "assets"
    if files != {item.name for item in assets.iterdir() if item.is_file() and not is_link(item)}:
        raise ValueError("Source sticker files disagree with the catalog")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stickers-build-", dir=output) as temporary:
        stage = Path(temporary) / ARCHIVE
        with zipfile.ZipFile(stage, "w") as package:
            package.writestr(zip_info("SKILL.md"), (SOURCE / "SKILL.md").read_bytes())
            package.writestr(zip_info(CATALOG), catalog.replace(".png`", ".webp`").encode("utf-8"))
            for name in sorted(files):
                source = assets / name
                if source.suffix == ".gif":
                    data = source.read_bytes()
                elif source.suffix == ".png":
                    data = subprocess.run(
                        [ffmpeg, "-nostdin", "-v", "error", "-i", str(source), "-frames:v", "1",
                         "-c:v", "libwebp", "-quality", "82", "-compression_level", "5",
                         "-f", "webp", "pipe:1"], stdout=subprocess.PIPE, check=True,
                    ).stdout
                    name = source.with_suffix(".webp").name
                else:
                    raise ValueError(f"Unsupported source sticker: {name}")
                package.writestr(zip_info(f"assets/{name}"), data)
        check_archive(stage)
        publish_build_files(stage, archive, force=force)
    return archive


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, metavar="ZIP")
    parser.add_argument("--output", type=Path, help="output directory (default: repo/dist)")
    parser.add_argument("--force", action="store_true", help="replace this version's local outputs")
    args = parser.parse_args()
    if args.check and (args.output or args.force):
        parser.error("--output and --force apply only when building")
    try:
        if args.check:
            print(f"Verified {check_archive(args.check)} stickers in {args.check}")
        else:
            print(f"Built {build_archive(args.output or REPO_ROOT / 'dist', force=args.force)}")
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
