import unittest
from PIL import Image
from motion_scene import HiResDraw
from storybook_character import draw_pip

class StorybookMascotTests(unittest.TestCase):
    def test_pip_draws_without_external_assets(self):
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw_pip(HiResDraw(canvas), 1.25, "pointing")
        self.assertIsNotNone(canvas.getbbox())

if __name__ == "__main__":
    unittest.main()
