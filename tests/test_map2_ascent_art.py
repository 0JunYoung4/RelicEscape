"""Verify the ascent scenery and masonry projections."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from PIL import Image
from pico2d import pico2d as pico

from main import Camera
from map2_ascent_art import (
    CITY_MIDGROUND_DIRECTORY, Map2AscentBackground, Map2LowerMidground, Map2TerrainArt,
    _grade_midground_pixels,
)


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


class AscentMidgroundArtTests(unittest.TestCase):
    def test_air_color_lifts_dark_pixels_without_changing_cutout_coverage(self):
        source = Image.new("RGBA", (3, 1))
        samples = [(0, 0, 0, 255), (255, 255, 255, 128), (100, 40, 200, 0)]
        source.putdata(samples)
        graded = _grade_midground_pixels(source, (30, 65, 76), .4)
        self.assertEqual([graded.getpixel((x, 0)) for x in range(3)], [
            (12, 26, 30, 255), (165, 179, 183, 128), (72, 50, 150, 0),
        ])
        self.assertEqual(source.getchannel("A").tobytes(), graded.getchannel("A").tobytes())
        self.assertEqual([source.getpixel((x, 0)) for x in range(3)], samples)

    def test_city_buildings_keep_full_opacity_and_use_middle_distance_motion(self):
        image = SimpleNamespace(w=200, h=400, texture=object())
        settings = {"anchor": [-400, -220], "parallax": [.60, .60], "placements": [
            {"asset": "tower", "position": [100, 40], "width": 100,
             "tint": [160, 180, 190], "opacity": 255, "mirror": False},
        ]}
        with (patch("map2_ascent_art.load_image", return_value=image) as load,
              patch.object(pico, "SDL_SetTextureBlendMode")):
            layer = Map2LowerMidground(settings, directory=CITY_MIDGROUND_DIRECTORY)
        self.assertEqual(load.call_args.args[0], CITY_MIDGROUND_DIRECTORY / "tower.png")
        camera = Camera(960, 1920, zoom=.5, y=-220)
        camera.x = -400
        with patch("map2_ascent_art.draw_layer") as draw:
            layer.draw(camera)
            camera.x += 100
            camera.y += 80
            layer.draw(camera)
        before, after = draw.call_args_list
        before_x, before_y = before.args[1].world_to_screen(100, 40)
        after_x, after_y = after.args[1].world_to_screen(100, 40)
        self.assertEqual((before_x - after_x, before_y - after_y), (30, 24))
        self.assertEqual(after.kwargs["opacity"], 255)
        self.assertEqual((camera.x, camera.y), (-300, -140))

    def test_layer_loads_unique_textures_and_preserves_the_entry_anchor(self):
        image = SimpleNamespace(w=200, h=400, texture=object())
        settings = {"anchor": [-400, -220], "parallax": [.60, .60], "placements": [
            {"asset": "broken-pillar", "position": [100, 40], "width": 100,
             "tint": [100, 130, 140], "opacity": 200, "mirror": False},
            {"asset": "broken-pillar", "position": [950, 20], "width": 80,
             "tint": [90, 120, 130], "opacity": 180, "mirror": True},
        ]}
        with (patch("map2_ascent_art.load_image", return_value=image) as load,
              patch.object(pico, "SDL_SetTextureBlendMode") as blend):
            layer = Map2LowerMidground(settings)
        load.assert_called_once()
        self.assertEqual(load.call_args.args[0].name, "broken-pillar.png")
        blend.assert_called_once_with(image.texture, pico.SDL_BLENDMODE_BLEND)

        camera = Camera(960, 1920, zoom=.5, y=-220)
        camera.x = -400
        with patch("map2_ascent_art.draw_layer") as draw:
            layer.draw(camera)
            camera.x, camera.y = -300, -100
            layer.draw(camera)

        self.assertEqual(draw.call_count, 4)
        first, mirrored, shifted, _ = draw.call_args_list
        first_view, shifted_view = first.args[1], shifted.args[1]
        self.assertEqual(first.args, (image, first_view, (50, 40, 150, 240)))
        self.assertEqual(first.kwargs, {"tint": [100, 130, 140], "opacity": 200, "crop": None})
        self.assertEqual(mirrored.kwargs["crop"], (1, 0, 0, 1))
        self.assertEqual((first_view.x, first_view.y), (-400, -220))
        self.assertEqual((shifted_view.x, shifted_view.y), (-340, -148))
        self.assertEqual((camera.x, camera.y, camera.zoom), (-300, -100, .5))
        self.assertEqual(shifted_view.world_to_screen(100, 40), (220, 94))


class AscentTerrainArtTests(unittest.TestCase):
    def setUp(self):
        dimensions = {
            "gallery": (384, 96),
            "step": (384, 96),
            "balcony": (384, 96),
            "wall-bracket": (384, 160),
            "wall-course": (240, 320),
            "shaft-wall": (896, 1280),
            "shaft-fracture": (240, 168),
            "ceiling-course": (256, 144),
            "wall-joint": (128, 192),
            "stone-collar": (128, 52),
        }
        self.images = {name: SimpleNamespace(w=width, h=height, texture=object())
                       for name, (width, height) in dimensions.items()}
        placements = {
            "entry-floor": {"form": "gallery"},
            "left-balcony": {"form": "balcony", "mirror": True, "support": {
                "asset": "wall-bracket", "span": [0, .6], "depth": 64, "wall": "left-wall",
            }},
        }
        with (patch("map2_ascent_art.load_image", side_effect=lambda path: self.images[path.stem]) as load,
              patch("map2_ascent_art.pico.SDL_SetTextureBlendMode") as blend):
            self.art = Map2TerrainArt(placements)
        self.assertCountEqual([item.args[0].stem for item in load.call_args_list], dimensions)
        self.assertCountEqual(blend.call_args_list, [call(image.texture, pico.SDL_BLENDMODE_BLEND)
                                                       for image in self.images.values()])
        self.camera = SimpleNamespace(x=-400, y=-220, zoom=.5, view_width=1920)
        self.camera.world_to_screen = lambda x, y: ((x - self.camera.x) * self.camera.zoom,
                                                   (y - self.camera.y) * self.camera.zoom)

    def test_wide_gallery_repeats_the_middle_with_no_gaps_in_the_collision_body(self):
        with (patch("map2_ascent_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_platform("entry-floor", self.camera, (-360, -144, 300, 0))
        tiles = [invocation.args[2] for invocation in draw.call_args_list]
        self.assertEqual(len(tiles), 7)
        self.assertEqual(tiles[0], (-360, -144, -328, 0))
        self.assertEqual(tiles[-1], (268, -144, 300, 0))
        self.assertTrue(all(tile[1::2] == (-144, 0) for tile in tiles))
        for left, right in zip(tiles, tiles[1:]):
            self.assertEqual(left[2], right[0])
        for invocation in draw.call_args_list[1:-1]:
            self.assertIs(invocation.args[0], self.images["gallery"])
            self.assertEqual(invocation.kwargs["crop"], (1 / 6, 0, 1 - 1 / 6, 1))
            self.assertLessEqual(invocation.args[2][2] - invocation.args[2][0], 128)

    def test_cover_gallery_shortens_from_its_foot_at_native_scale(self):
        self.art.cover_gallery = SimpleNamespace(w=1100, h=1432)
        bounds = (280, 2180, 830, 2850)
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_cover_gallery(self.camera, bounds)
        draw.assert_called_once_with(self.art.cover_gallery, self.camera, bounds,
                                     crop=(0, 0, 1, 1340 / 1432))

    def test_mirrored_balcony_keeps_its_right_join_and_support_on_the_left(self):
        bounds = (0, 626, 300, 692)
        with (patch("map2_ascent_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_platform("left-balcony", self.camera, bounds)
            self.art.draw_platform_support("left-balcony", self.camera, bounds)
        first, support = draw.call_args_list[0], draw.call_args_list[-1]
        self.assertIs(first.args[0], self.images["balcony"])
        self.assertEqual(first.kwargs["crop"], (1, 0, 1 - 1 / 6, 1))
        self.assertIs(support.args[0], self.images["wall-bracket"])
        self.assertEqual(support.args[2], (0, 562, 180, 630))
        self.assertEqual(support.kwargs["crop"], (1, 0, 0, 1))

    def test_unmapped_platform_uses_the_short_form_and_no_support(self):
        self.camera.y = 245
        with (patch("map2_ascent_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_platform("custom-floor", self.camera, (50, 150, 250, 260))
            self.art.draw_platform_support("custom-floor", self.camera, (50, 150, 250, 260))
            self.art.draw_platform("entry-floor", self.camera, (-360, -144, 300, 0))
        self.assertEqual(draw.call_count, 4)
        self.assertTrue(all(item.args[0] is self.images["step"] for item in draw.call_args_list))

    def test_wall_joint_clips_at_the_wall_and_support_connects_below_the_top(self):
        bounds = (365, 2772, 830, 2860)
        wall = (280, 2134, 364, 2780)
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_platform_support("left-balcony", self.camera, bounds, wall)
            self.art.draw_wall_joint("left-balcony", self.camera, bounds, wall, 120)
        support, joint, shadow, root = draw.call_args_list
        self.assertEqual(support.args[2], (364, 2708, 644, 2776))
        self.assertEqual(joint.args, (self.images["wall-joint"], self.camera, (300, 2708, 364, 2780)))
        self.assertIsNone(joint.kwargs["crop"])
        self.assertEqual(shadow.args[2], (332, 2744, 364, 2772))
        self.assertEqual(shadow.kwargs["fade_bottom"], 28)
        self.assertEqual(root.args, (self.images["balcony"], self.camera, (332, 2772, 364, 2780)))
        self.assertEqual(root.kwargs["crop"], (1 - 64 / 384, 80 / 88, 1, 1))

    def test_collar_stays_on_existing_masonry_of_the_right_lintel_joint(self):
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_stone_collar(self.camera, (1120, 2011, 1180, 2083), mirrored=True)
        draw.assert_called_once_with(self.images["stone-collar"], self.camera,
                                     (1120, 2057, 1180, 2083), crop=(1, 0, 0, 1))

    def test_wall_courses_align_across_segments_and_keep_the_door_open(self):
        with (patch("map2_ascent_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_wall_face(self.camera, (1120, -50, 1240, 20), mirrored=True)
            self.art.draw_wall_face(self.camera, (-120, -50, 0, -10), mirrored=False)
            self.art.draw_wall_face(self.camera, (-120, 12, 0, 90), mirrored=False)

        image = self.images["wall-course"]
        self.assertEqual(draw.call_args_list, [
            call(image, self.camera, (1120, -50, 1240, 0), crop=(1, 0, 0, 50 / 160)),
            call(image, self.camera, (1120, 0, 1240, 20), crop=(1, 140 / 160, 0, 1)),
            call(image, self.camera, (-120, -50, 0, -10), crop=(0, 10 / 160, 1, 50 / 160)),
            call(image, self.camera, (-120, 12, 0, 90), crop=(0, 70 / 160, 1, 148 / 160)),
        ])

    def test_shaft_wall_extends_its_own_dark_texels_and_preserves_openings(self):
        self.camera.x, self.camera.view_width = -600, 2320
        with (patch("map2_ascent_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_shaft_wall(self.camera, (-252, -50, 0, -10), mirrored=False)
            self.art.draw_shaft_wall(self.camera, (-252, 12, 0, 90), mirrored=False)
            self.art.draw_shaft_wall(self.camera, (1120, -50, 1372, 20), mirrored=True)

        image = self.images["shaft-wall"]
        self.assertEqual(draw.call_args_list, [
            call(image, self.camera, (-448, -50, 0, -10), crop=(0, 10 / 640, 1, 50 / 640)),
            call(image, self.camera, (-600, -50, -448, -10), crop=(0, 10 / 640, 0, 50 / 640)),
            call(image, self.camera, (-448, 12, 0, 90), crop=(0, 550 / 640, 1, 628 / 640)),
            call(image, self.camera, (-600, 12, -448, 90), crop=(0, 550 / 640, 0, 628 / 640)),
            call(image, self.camera, (1120, -50, 1568, 20), crop=(1, 220 / 640, 0, 290 / 640)),
            call(image, self.camera, (1568, -50, 1720, 20), crop=(0, 220 / 640, 0, 290 / 640)),
        ])

    def test_left_shaft_details_end_at_the_bottom_of_the_wall(self):
        fracture = (-136, 982, -24, 1060)
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_shaft_details(self.camera, (-252, 440, 0, 3038),
                                        {"foot": True, "fractures": [fracture]}, mirrored=False)
        chip, foot = draw.call_args_list
        self.assertEqual(chip.args, (self.images["shaft-fracture"], self.camera, fracture))
        self.assertEqual(foot.args, (self.images["ceiling-course"], self.camera, (-128, 440, 0, 484)))
        self.assertEqual(foot.kwargs["crop"], (0, 1 - 88 / 144, 1, 1))

    def test_roof_leaves_the_actual_wall_top_as_a_terrace_in_front_of_the_dome(self):
        self.art.exterior_roof_settings = {
            "width": 800, "height": 416, "tint": [192, 207, 216],
        }
        self.art.exterior_roof = SimpleNamespace(w=1712, h=890)
        bounds = (1120, -420, 1372, 2900)
        with (patch.object(self.art, "draw_shaft_wall") as wall,
              patch.object(self.art, "draw_ceiling") as terrace,
              patch("map2_ascent_art.draw_layer") as draw):
            layers = Mock()
            layers.attach_mock(draw, "dome")
            layers.attach_mock(wall, "wall")
            layers.attach_mock(terrace, "terrace")
            self.art.draw_exterior_roof_wall(self.camera, bounds)
        self.assertEqual(layers.mock_calls, [
            call.dome(self.art.exterior_roof, self.camera, (1372, 2900, 2172, 3316), tint=[192, 207, 216]),
            call.wall(self.camera, bounds, mirrored=True),
            call.terrace(self.camera, (1120, 2882, 1372, 2900), outside=False),
        ])

    def test_ceiling_course_keeps_exact_band_height_and_crops_the_pattern_at_ends(self):
        with patch("map2_ascent_art.draw_layer") as draw:
            self.art.draw_ceiling(self.camera, (108, 2011, 140, 2083), outside=False)
        image = self.images["ceiling-course"]
        self.assertEqual(draw.call_args_list, [
            call(image, self.camera, (108, 2011, 128, 2083), crop=(108 / 128, 0, 1, 1), tint=(255, 255, 255)),
            call(image, self.camera, (128, 2011, 140, 2083), crop=(0, 0, 12 / 128, 1), tint=(255, 255, 255)),
        ])
