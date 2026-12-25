import unittest
from PIL import Image
from kinetic_motion import apply_camera_move, ease_out_cubic


class KineticMotionTests(unittest.TestCase):
    def test_easing_is_monotonic_and_clamped(self):
        values=[ease_out_cubic(x/10) for x in range(11)]
        self.assertEqual(values[0],0.0)
        self.assertEqual(values[-1],1.0)
        self.assertEqual(values,sorted(values))
        self.assertEqual(ease_out_cubic(-2),0.0)
        self.assertEqual(ease_out_cubic(2),1.0)

    def test_camera_move_preserves_frame_dimensions(self):
        frame=Image.new("RGB",(1080,1920),(18,28,44))
        moved=apply_camera_move(frame,0.8,2.4,3)
        self.assertEqual(moved.size,frame.size)
        self.assertEqual(moved.mode,"RGB")

    def test_camera_move_is_deterministic(self):
        frame=Image.new("RGB",(160,280),(30,40,50))
        a=apply_camera_move(frame,0.6,2.4,5)
        b=apply_camera_move(frame,0.6,2.4,5)
        self.assertEqual(list(a.getdata()),list(b.getdata()))


if __name__ == "__main__":
    unittest.main()
