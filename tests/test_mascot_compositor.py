import unittest
from PIL import Image, ImageDraw

from motion_scene import DRAW_SCALE, HiResDraw, composite_mascot


class MascotCompositorTests(unittest.TestCase):
    def test_composites_transparent_hd_pose_at_scene_coordinates(self):
        canvas = Image.new("RGBA", (540 * DRAW_SCALE, 960 * DRAW_SCALE), (0, 0, 0, 0))
        sprite = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
        ImageDraw.Draw(sprite).rounded_rectangle((30, 10, 170, 390), radius=25, fill=(20, 80, 140, 255))
        draw = HiResDraw(canvas)

        composite_mascot(draw, sprite, 420, 700, 1.2, scale=1.0, pose=1)

        self.assertIsNotNone(canvas.getchannel("A").getbbox())
        self.assertGreater(canvas.getchannel("A").getbbox()[2], 420 * DRAW_SCALE - 100 * DRAW_SCALE)

    def test_approved_mascot_has_subtle_idle_motion_without_changing_identity(self):
        sprite = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
        ImageDraw.Draw(sprite).rounded_rectangle((30, 10, 170, 390), radius=25, fill=(20, 80, 140, 255))
        frames = []
        for moment in (0.0, 0.8, 1.6):
            canvas = Image.new("RGBA", (540 * DRAW_SCALE, 960 * DRAW_SCALE), (0, 0, 0, 0))
            composite_mascot(HiResDraw(canvas), sprite, 270, 700, moment, scale=1.0, pose=0)
            frames.append(canvas)
        self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes())
        for frame in frames:
            bbox = frame.getchannel("A").getbbox()
            self.assertIsNotNone(bbox)
            self.assertGreater(bbox[0], 0)
            self.assertLess(bbox[2], frame.width)

    def test_rejects_empty_transparent_sprite(self):
        canvas = Image.new("RGBA", (540 * DRAW_SCALE, 960 * DRAW_SCALE), (0, 0, 0, 0))
        sprite = Image.new("RGBA", (100, 200), (0, 0, 0, 0))
        with self.assertRaisesRegex(ValueError, "non-transparent"):
            composite_mascot(HiResDraw(canvas), sprite, 420, 700, 0.0)


if __name__ == "__main__":
    unittest.main()
