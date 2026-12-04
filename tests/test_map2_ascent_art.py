"""Verify the shared projection of the three background textures."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from map2_ascent_art import Map2AscentBackground


class AscentBackgroundTests(unittest.TestCase):
    def setUp(self):
        sizes = (472, 539, 525)
        self.images = [SimpleNamespace(w=1024, h=height, draw_to_origin=Mock())
                       for height in sizes]
        with patch("map2_ascent_art.load_image", side_effect=self.images) as load_image:
            self.background = Map2AscentBackground()
        self.assertEqual([call.args[0].name for call in load_image.call_args_list],
                         ["lower.png", "middle.png", "upper.png"])
        self.bounds = (-400, -220, 1920, 3800)

    def visible_rectangles(self, camera, width, height):
        for image in self.images:
            image.draw_to_origin.reset_mock()
        self.background.draw(camera, width, height, self.bounds)
        return [image.draw_to_origin.call_args.args for image in self.images
                if image.draw_to_origin.called]

    def test_slices_cover_the_view_with_shared_edges(self):
        for width, height, camera_x in ((960, 540, -400), (800, 600, -80),
                                         (1080, 540, -520), (1080, 540, -400)):
            top = self.bounds[1] + self.bounds[3] - height * 2
            for camera_y in (self.bounds[1], 973.25, top):
                with self.subTest(size=(width, height), camera=(camera_x, camera_y)):
                    camera = SimpleNamespace(x=camera_x, y=camera_y, zoom=.5)
                    rectangles = self.visible_rectangles(camera, width, height)
                    self.assertLessEqual(rectangles[0][1], 0)
                    self.assertGreaterEqual(rectangles[-1][1] + rectangles[-1][3], height)
                    for x, _, slice_width, _ in rectangles:
                        self.assertLessEqual(x, 0)
                        self.assertGreaterEqual(x + slice_width, width)
                    for below, above in zip(rectangles, rectangles[1:]):
                        self.assertEqual(below[1] + below[3], above[1])

    def test_visible_slices_move_at_one_quarter_of_camera_motion(self):
        camera = SimpleNamespace(x=-240, y=950, zoom=.5)
        before = self.visible_rectangles(camera, 800, 600)
        camera.x += 96
        camera.y += 80
        after = self.visible_rectangles(camera, 800, 600)
        self.assertGreaterEqual(len(before), 2)
        self.assertEqual(len(before), len(after))
        for rect_before, rect_after in zip(before, after):
            self.assertEqual(rect_before[0] - rect_after[0], 12)
            self.assertEqual(rect_before[1] - rect_after[1], 10)
            self.assertEqual(rect_before[2:], rect_after[2:])
