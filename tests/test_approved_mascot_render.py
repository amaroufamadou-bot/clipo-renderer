import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

import render


class ApprovedMascotRenderTests(unittest.TestCase):
    def make_sprite(self, path):
        image = Image.new("RGBA", (1000, 1200), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((250, 80, 750, 1150), radius=80, fill=(20, 40, 60, 255))
        image.save(path, format="WEBP", lossless=True)


    def test_explainer_card_uses_official_mascot_pose_and_deep_navy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "explainer.png"
            with patch.object(render, "draw_person") as draw:
                render.make_explainer_card(
                    output, "Construire son filet de sécurité", 2, 8,
                    "Construire son filet de sécurité", "EXPLICATION"
                )
            draw.assert_called_once()
            self.assertEqual(draw.call_args.args[1:3], (270, 1310))
            self.assertEqual(draw.call_args.args[-1], 1)
            with Image.open(output) as image:
                red, green, blue = image.convert("RGB").getpixel((10, 10))
            self.assertLess(red, 35)
            self.assertLess(green, 50)
            self.assertLess(blue, 65)

    def test_draw_person_composites_approved_pose(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            assets = root / "assets"
            assets.mkdir()
            self.make_sprite(assets / "student-hustler-standing-hd.webp")
            canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            with patch.object(render, "ROOT", root):
                render.draw_person(ImageDraw.Draw(canvas), 540, 900, 0.8, (247, 143, 54), 0)
            self.assertIsNotNone(canvas.getchannel("A").getbbox())

    def test_missing_approved_pose_fails_without_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(render, "ROOT", Path(temp)):
                canvas = Image.new("RGBA", (1080, 1920))
                with self.assertRaisesRegex(RuntimeError, "No legacy fallback"):
                    render.draw_person(ImageDraw.Draw(canvas), 540, 900, 0.8, (247, 143, 54), 0)

    def test_documentary_card_has_persistent_orange_brand_accent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            assets = root / "assets"
            assets.mkdir()
            self.make_sprite(assets / "student-hustler-pointing-hd.webp")
            self.make_sprite(assets / "student-hustler-standing-hd.webp")
            output = root / "documentary.jpg"
            with patch.object(render, "ROOT", root):
                render.make_card(output, "Les frais réduisent le rendement net", 2, 8,
                                 "Le rendement affiché n'est pas ce que tu gardes",
                                 "navy-gold", "EXPLICATION")
            with Image.open(output) as image:
                red, green, blue = image.convert("RGB").getpixel((120, 1875))
            self.assertGreater(red, 220)
            self.assertGreater(green, 80)
            self.assertLess(green, 180)
            self.assertLess(blue, 110)


if __name__ == "__main__":
    unittest.main()
