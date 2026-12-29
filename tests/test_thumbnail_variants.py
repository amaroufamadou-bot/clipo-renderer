import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.thumbnail_variants import compose_thumbnail, fit_title


class ThumbnailVariantTests(unittest.TestCase):
    def make_assets(self, folder):
        frame = folder / "frame.jpg"
        Image.new("RGB", (640, 360), (55, 75, 95)).save(frame, quality=90)
        mascot = folder / "mascot.webp"
        sprite = Image.new("RGBA", (180, 360), (0, 0, 0, 0))
        draw = ImageDraw.Draw(sprite)
        draw.ellipse((35, 10, 145, 120), fill=(240, 150, 70, 255))
        draw.rectangle((25, 115, 155, 350), fill=(20, 45, 70, 255))
        sprite.save(mascot, format="WEBP", lossless=True)
        return frame, mascot

    def test_creates_branded_1280x720_thumbnail(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            frame, mascot = self.make_assets(folder)
            output = folder / "thumbnail.jpg"
            compose_thumbnail(frame, mascot, "Construis ton filet de sécurité", output, 1)
            with Image.open(output) as result:
                self.assertEqual(result.size, (1280, 720))
                self.assertEqual(result.format, "JPEG")
                self.assertGreater(output.stat().st_size, 10_000)

    def test_rejects_mascot_without_transparency(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            frame = folder / "frame.jpg"
            Image.new("RGB", (640, 360), (30, 40, 50)).save(frame)
            mascot = folder / "opaque.webp"
            Image.new("RGB", (180, 360), (200, 80, 30)).save(mascot, format="WEBP")
            with self.assertRaisesRegex(ValueError, "transparent approved WebP"):
                compose_thumbnail(frame, mascot, "Finance", folder / "out.jpg", 2)

    def test_fit_title_rejects_unbreakable_overflow(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            frame, _ = self.make_assets(folder)
            with Image.open(frame) as image:
                draw = ImageDraw.Draw(image)
                with self.assertRaisesRegex(ValueError, "too long"):
                    fit_title(draw, "W" * 120, 400, 200)


if __name__ == "__main__":
    unittest.main()
