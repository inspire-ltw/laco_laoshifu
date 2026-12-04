"""Check catalog variants and the offline sticker release from the actual source media."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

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
            payload = stickers.sticker_payload(source)
            self.assertEqual(stickers.validate_stickers(payload), 3)
            self.assertIn("assets/28-懂-06.webp", payload)
            gif = "assets/24-你是拉普的骄傲.gif"
            self.assertEqual(payload[gif], (source / gif).read_bytes())
            payload["assets/unlisted.webp"] = b""
            with self.assertRaisesRegex(ValueError, "disagree"):
                stickers.validate_stickers(payload)


if __name__ == "__main__":
    unittest.main()
