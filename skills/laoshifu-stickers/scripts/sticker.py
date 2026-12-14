"""Resolve one indexed sticker, expanding the offline image collection on first use."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zlib


ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_images(data):
    header, separator, stream = data.partition(b"\n")
    if not separator:
        raise ValueError("Missing sticker index")
    records = json.loads(header)
    offset = 0
    images = {}
    for name, size, checksum in records:
        if (not name.endswith((".webp", ".gif")) or any(ch in name for ch in "/\\:")
                or name in images or not isinstance(size, int) or size <= 0):
            raise ValueError("Invalid sticker record")
        inflater = zlib.decompressobj()
        image = inflater.decompress(stream[offset:offset + size], 8 * 1024 * 1024)
        if not inflater.eof or inflater.unused_data or digest(image) != checksum:
            raise ValueError(f"Corrupt sticker: {name}")
        images[name] = image
        offset += size
    if offset != len(stream):
        raise ValueError("Incorrect image collection size")
    return images


def save(path, data):
    temporary = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temporary:
            temporary.write(data)
        os.replace(temporary.name, path)
    finally:
        Path(temporary.name).unlink(missing_ok=True)


def resolve(name):
    if not name or any(ch in name for ch in "/\\:") or not name.endswith((".webp", ".png", ".gif")):
        raise ValueError("Expected an indexed sticker filename")
    pack = ROOT / "assets/stickers.bin"
    if not pack.exists():
        source = ROOT / "assets" / name
        if not source.is_file():
            raise ValueError(f"Sticker unavailable: {name}")
        return source
    with pack.open("rb") as src:
        header = src.readline()
        records = json.loads(header)
        checksums = {n: sha for n, _, sha in records}
        if name not in checksums:
            raise ValueError(f"Unknown sticker: {name}")
        cache = Path.home() / ".laco-laoshifu" / "cache" / "stickers" / digest(header)[:20]
        target = cache / name
        ready = cache / ".ready"
        if ready.is_file() and target.is_file() and digest(target.read_bytes()) == checksums[name]:
            return target
        images = read_images(header + src.read())
    cache.mkdir(parents=True, exist_ok=True)
    if ready.is_file():
        save(target, images[name])
    else:
        for filename, image in images.items():
            save(cache / filename, image)
        save(ready, b"ok")
    return target


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: sticker.py FILENAME")
    sys.stdout.reconfigure(encoding="utf-8")
    print(resolve(sys.argv[1]))
