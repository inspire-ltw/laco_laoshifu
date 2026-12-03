"""Check catalog variants and the offline sticker release from the actual source media."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package_stickers as stickers


class StickerTests(unittest.TestCase):
    def test_all_indexed_variants_exist(self):
        catalog = (stickers.SOURCE / stickers.CATALOG).read_text(encoding="utf-8")
        names = stickers.catalog_files(catalog)
        self.assertEqual(len(names), 75)
        self.assertEqual(names, {p.name for p in (stickers.SOURCE / "assets").iterdir() if p.is_file()})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            stickers.catalog_files("| 懂 | 理解 | `28-懂-02.png` | 02 |")

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is a build-time dependency")
    def test_build_preserves_gif_and_resolves_webp_variants(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / stickers.SLUG
            (source / "assets").mkdir(parents=True)
            (source / "references").mkdir()
            shutil.copyfile(stickers.SOURCE / "SKILL.md", source / "SKILL.md")
            catalog = "| 懂 | 理解 | `28-懂-02.png` | 06 |\n| 骄傲 | 高兴 | `24-你是拉普的骄傲.gif` | |\n"
            (source / stickers.CATALOG).write_text(catalog, encoding="utf-8")
            for name in stickers.catalog_files(catalog):
                shutil.copyfile(stickers.SOURCE / "assets" / name, source / "assets" / name)
            with patch.object(stickers, "SOURCE", source):
                result = stickers.build_archive(Path(temp) / "dist")
            self.assertEqual(stickers.check_archive(result), 3)
            with zipfile.ZipFile(result) as package:
                self.assertIn("assets/28-懂-06.webp", package.namelist())
                gif = "assets/24-你是拉普的骄傲.gif"
                self.assertEqual(package.read(gif), (source / gif).read_bytes())
            with zipfile.ZipFile(result, "a") as package:
                package.writestr("assets/unlisted.webp", b"")
            with self.assertRaisesRegex(ValueError, "disagree"):
                stickers.check_archive(result)
