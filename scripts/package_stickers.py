#!/usr/bin/env python3
"""Build and verify the sticker resources included in the Lapdex release."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
import zlib

from install_lapdex import is_link, safe_relative

REPO_ROOT = Path(__file__).resolve().parents[1]
SLUG = "laoshifu-stickers"
VERSION = "0.1.0"
SOURCE = REPO_ROOT / "skills" / SLUG
CATALOG = "references/catalog.md"
PACK = "assets/stickers.bin"
RESOLVER = "scripts/sticker.py"
sys.path.insert(0, str(SOURCE / "scripts"))
from sticker import digest, read_images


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
            base = re.fullmatch(r"(.+?)(?:-[0-9]{2})?(\.[a-z]+)", preferred)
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


def validate_stickers(payload: dict[str, bytes]) -> int:
    files = catalog_files(payload[CATALOG].decode("utf-8"))
    if PACK in payload:
        expected = {"SKILL.md", CATALOG, PACK, RESOLVER}
        images = read_images(payload[PACK])
        if images.keys() != files:
            raise ValueError("Sticker image files disagree with the catalog")
    else:
        expected = {"SKILL.md", CATALOG} | {f"assets/{name}" for name in files}
        images = {n: payload.get("assets/" + n, b"") for n in files}
    if expected != payload.keys():
        raise ValueError("Sticker image files disagree with the catalog")
    for name in files:
        header = images[name][:12]
        if name.endswith(".webp") and header[:4] == b"RIFF" and header[8:] == b"WEBP":
            continue
        if name.endswith(".gif") and header[:6] in (b"GIF87a", b"GIF89a"):
            continue
        raise ValueError(f"Unsupported sticker image: {name}")
    return len(files)


def sticker_payload(source: Path) -> dict[str, bytes]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("Building requires FFmpeg with the libwebp encoder")
    catalog = (source / CATALOG).read_text(encoding="utf-8")
    files = catalog_files(catalog)
    assets = source / "assets"
    if files != {p.name for p in assets.iterdir() if p.is_file() and not is_link(p)}:
        raise ValueError("Source sticker files disagree with the catalog")
    payload = {"SKILL.md": (source / "SKILL.md").read_bytes(),
               CATALOG: catalog.replace(".png`", ".webp`").encode("utf-8")}
    records = []
    blocks = []
    for name in sorted(files):
        path = assets / name
        if path.suffix == ".gif":
            data = path.read_bytes()
        elif path.suffix == ".png":
            data = subprocess.run(
                [ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-frames:v", "1",
                 "-c:v", "libwebp", "-quality", "82", "-compression_level", "5", "-f", "webp", "pipe:1"],
                stdout=subprocess.PIPE, check=True,
            ).stdout
            name = path.with_suffix(".webp").name
        else:
            raise ValueError(f"Unsupported source sticker: {name}")
        block = zlib.compress(data)
        records.append((name, len(block), digest(data)))
        blocks.append(block)
    payload[PACK] = json.dumps(records, ensure_ascii=False).encode("utf-8") + b"\n" + b"".join(blocks)
    payload[RESOLVER] = (SOURCE / RESOLVER).read_bytes()
    validate_stickers(payload)
    return payload


def main() -> int:
    from package_lapdex import build_archive, check_plaza_members, read_archive, validate_entry

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, metavar="ZIP")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.check and (args.output or args.force):
        parser.error("--output and --force apply only when building")
    try:
        if not args.check:
            print(f"Built unified release: {build_archive(args.output or REPO_ROOT / 'dist', force=args.force)}")
            return 0
        with zipfile.ZipFile(args.check) as archive:
            if CATALOG in archive.namelist():  # Historical standalone sticker archive.
                check_plaza_members(args.check, archive)
                validate_entry(archive.read("SKILL.md"), VERSION, slug=SLUG)
                count = validate_stickers({n: archive.read(n) for n in archive.namelist()})
            else:
                from package_lapdex import STICKER_ROOT
                _, payload = read_archive(args.check)
                count = validate_stickers({n.removeprefix(STICKER_ROOT + "/"): data for n, data in payload.items()
                                           if n.startswith(STICKER_ROOT + "/")})
        print(f"Verified {count} stickers in {args.check}")
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
