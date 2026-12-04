"""Verify the ascent background and entry stonework projections."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from map2_ascent_art import Map2AscentBackground, Map2EntryTerrain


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


class EntryTerrainArtTests(unittest.TestCase):
    def setUp(self):
        dimensions = {
            "entry-floor-top": (1480, 56),
            "first-landing-top": (924, 56),
            "entry-floor-back": (1480, 190),
            "first-landing-back": (924, 178),
            "wall-face": (96, 1280),
        }
        self.images = {name: SimpleNamespace(w=width, h=height, texture=object())
                       for name, (width, height) in dimensions.items()}
        with (patch("map2_ascent_art.load_image", side_effect=lambda path: self.images[path.stem]) as load,
              patch("map2_ascent_art.pico.SDL_SetTextureBlendMode") as blend):
            self.art = Map2EntryTerrain()
        self.assertCountEqual([item.args[0].stem for item in load.call_args_list], dimensions)
        self.assertEqual(blend.call_count, len(dimensions))
        self.camera = object()

    def test_platforms_draw_full_silhouettes_with_fronts_on_the_collision_boxes(self):
        entry_bounds = (-360, -28, 380, 0)
        landing_bounds = (658, 350, 1120, 378)
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_platform_back("entry-floor", self.camera, entry_bounds)
            self.art.draw_platform_back("first-landing", self.camera, landing_bounds)
            self.art.draw_platform_top("entry-floor", self.camera, entry_bounds)
            self.art.draw_platform_top("first-landing", self.camera, landing_bounds)

        self.assertEqual(draw.call_args_list, [
            call(self.images["entry-floor-back"], self.camera, (-360, -116, 380, -21)),
            call(self.images["first-landing-back"], self.camera, (658, 268, 1120, 357)),
            call(self.images["entry-floor-top"], self.camera, entry_bounds),
            call(self.images["first-landing-top"], self.camera, landing_bounds),
        ])

    def test_wall_faces_mirror_only_horizontally_and_respect_the_entry_opening(self):
        span = (-420, 530)
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_wall_face(self.camera, (1120, -420, 1190, 3580), span, mirrored=False)
            self.art.draw_wall_face(self.camera, (-70, 440, 0, 3038), span, mirrored=True)
            self.art.draw_wall_face(self.camera, (-70, 3300, 0, 3580), span, mirrored=True)

        self.assertEqual(draw.call_args_list, [
            call(self.images["wall-face"], self.camera, (1120, -420, 1190, 530), crop=(0, 0, 1, 1)),
            call(self.images["wall-face"], self.camera, (-70, 440, 0, 530), crop=(1, 0, 0, 90 / 950)),
        ])
