"""Check catalog variants and the offline sticker release from the actual source media."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import package_stickers as stickers
import sticker


class StickerTests(unittest.TestCase):
    def test_all_indexed_variants_exist(self):
        catalog = (stickers.SOURCE / stickers.CATALOG).read_text(encoding="utf-8")
        names = stickers.catalog_files(catalog)
        self.assertEqual(len(names), 100)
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
            images = sticker.read_images(payload[stickers.PACK])
            self.assertIn("28-懂-06.webp", images)
            (source / stickers.PACK).write_bytes(payload[stickers.PACK])
            with patch.object(sticker, "ROOT", source), patch.object(Path, "home", return_value=Path(temp)):
                target = sticker.resolve("28-懂-06.webp")
                self.assertEqual(target.read_bytes(), images[target.name])
                self.assertEqual(len(list(target.parent.glob("*.webp"))), 2)
                with patch.object(sticker, "read_images", side_effect=AssertionError("unnecessary unpack")):
                    self.assertEqual(sticker.resolve(target.name), target)
                target.unlink()
                self.assertEqual(sticker.resolve(target.name).read_bytes(), images[target.name])
                with self.assertRaises(ValueError):
                    sticker.resolve("../bad.webp")
            gif = "assets/24-你是拉普的骄傲.gif"
            self.assertEqual(images[Path(gif).name], (source / gif).read_bytes())
            payload["assets/unlisted.webp"] = b""
            with self.assertRaisesRegex(ValueError, "disagree"):
                stickers.validate_stickers(payload)


if __name__ == "__main__":
    unittest.main()
