"""Keep full building images continuous without changing the playable geometry."""

from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from map2_facade_art import Map2FacadeArt
from map2_layout import load_ascent, validate_ascent
from player import GRAVITY, JUMP_SPEED, STANDING_HITBOX_HEIGHT
from section_layout import collision_bounds


class FacadeValidationTests(unittest.TestCase):
    def test_optional_elevations_leave_the_original_collision_objects_unchanged(self):
        section = load_ascent()
        objects = deepcopy(section["objects"])
        section.pop("facade_architecture")
        validate_ascent(section)
        self.assertEqual(section["facade_architecture"], {"buildings": {}})
        self.assertEqual(section["objects"], objects)
        with patch("map2_facade_art.load_image") as load:
            art = Map2FacadeArt(section)
        load.assert_not_called()
        self.assertIsNone(art.return_width("left"))
        self.assertFalse(art.draw_region("left", None, 3038, 3300))

    def test_legacy_source_asset_remains_valid_and_the_new_source_width_has_a_default(self):
        section = load_ascent()
        settings = section["facade_architecture"]["buildings"]["left"]
        settings["asset"] = "left-facade"
        settings.pop("source_return_width")
        validate_ascent(section)
        self.assertEqual(section["facade_architecture"]["buildings"]["left"]["asset"], "left-facade")
        self.assertEqual(section["facade_architecture"]["buildings"]["left"]["source_return_width"], 96)

    def test_elevations_reject_wrong_faces_and_invalid_source_dimensions(self):
        cases = [
            {"other": {"walls": ["right-wall"]}},
            {"left": {"walls": ["right-wall"]}},
            {"left": {"walls": ["upper-cover"]}},
            {"right": {"walls": ["right-wall", "right-wall"]}},
            {"left": {"walls": ["left-wall-lower"], "asset": "../unknown"}},
            {"left": {"walls": ["left-wall-lower"], "width": 100}},
            {"right": {"walls": ["right-wall"], "return_width": 300}},
            {"left": {"walls": ["left-wall-lower"], "source_return_width": 0}},
            {"right": {"walls": ["right-wall"], "source_return_width": 300}},
            {"left": {"walls": ["left-wall-lower"], "source_return_width": 20,
                      "return_width": 24}},
            {"left": {"walls": ["left-wall-lower"], "base_depth": float("nan")}},
        ]
        for buildings in cases:
            section = load_ascent()
            section["facade_architecture"] = {"buildings": buildings}
            with self.subTest(buildings=buildings), self.assertRaisesRegex(ValueError, "facade_architecture"):
                validate_ascent(section)


class FacadeProjectionTests(unittest.TestCase):
    def setUp(self):
        self.section = load_ascent()
        self.before = deepcopy(self.section)
        self.settings = self.section["facade_architecture"]["buildings"]
        self.images = {settings["asset"]: SimpleNamespace(w=1024, h=3072, texture=object())
                       for settings in self.settings.values()}
        with (patch("map2_facade_art.load_image", side_effect=lambda path: self.images[path.stem]),
              patch.object(pico, "SDL_SetTextureBlendMode")):
            self.art = Map2FacadeArt(self.section)
        self.camera = SimpleNamespace(x=-400, y=-220, view_width=1920, zoom=.5)
        self.bounds = {obj["id"]: collision_bounds(obj) for obj in self.section["objects"]}

    def test_split_left_wall_and_entrance_share_one_unrepeated_vertical_source(self):
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
            self.art.draw_wall("left-wall-above-door", self.camera, self.bounds["left-wall-above-door"])
            self.art.draw_region("left", self.camera, *self.section["boss_passage"]["entrance_bounds"][1::2])
        self.assertEqual(draw.call_count, 6)
        lower, upper, entrance = (draw.call_args_list[index:index + 2] for index in (0, 2, 4))
        self.assertTrue(all(item.args[0] is self.images[self.settings["left"]["asset"]]
                            for item in draw.call_args_list))
        for index in (0, 1):
            self.assertEqual(upper[index].kwargs["crop"][3], entrance[index].kwargs["crop"][1])
            self.assertEqual(entrance[index].kwargs["crop"][3], lower[index].kwargs["crop"][1])
            self.assertEqual((upper[index].kwargs["crop"][1], lower[index].kwargs["crop"][3]), (0, 1))
        self.assertTrue(all(segment[-1].args[2][2] == self.section["corridor"][0]
                            for segment in (lower, upper, entrance)))

    def test_solid_mass_stays_outside_the_gap_and_preserves_the_original_frame_state(self):
        before_camera = vars(self.camera).copy()
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
            self.art.draw_wall("right-wall", self.camera, self.bounds["right-wall"])
        left_front, left_return, right_return, right_front = (item.args[2] for item in draw.call_args_list)
        self.assertEqual(left_return[2], self.section["corridor"][0])
        self.assertEqual(right_return[0], self.section["corridor"][1])
        jump_head = self.section["spawn"][1] + STANDING_HITBOX_HEIGHT + JUMP_SPEED ** 2 / (2 * GRAVITY)
        self.assertGreater(left_front[1], jump_head)
        self.assertEqual(right_front[1::2], self.bounds["right-wall"][1::2])
        self.assertEqual(left_front[2], left_return[0])
        self.assertEqual(right_return[2], right_front[0])
        self.assertEqual(self.art.return_width("left"), 24)
        self.assertEqual(self.section["boss_passage"]["depth"], 96)
        self.assertEqual(self.section, self.before)
        self.assertEqual(vars(self.camera), before_camera)

    def test_narrow_returns_keep_stone_scale_and_crop_only_the_deep_side(self):
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
            self.art.draw_wall("right-wall", self.camera, self.bounds["right-wall"])
        left_front, left_return, right_return, right_front = draw.call_args_list
        for name, calls in (("left", (left_front, left_return)), ("right", (right_return, right_front))):
            _, bottom, _, top = self.art.surfaces[name]["bounds"]
            image = self.images[self.settings[name]["asset"]]
            native_width = (top - bottom) * image.w / image.h
            for part in calls:
                bounds, crop = part.args[2], part.kwargs["crop"]
                self.assertAlmostEqual((bounds[2] - bounds[0]) / (crop[2] - crop[0]), native_width)
            front = calls[0] if name == "left" else calls[1]
            self.assertAlmostEqual(front.args[2][2] - front.args[2][0], native_width - 96)
        self.assertEqual(left_return.args[2][::2], (-24, 0))
        self.assertEqual(right_return.args[2][::2], (1120, 1144))
        self.assertEqual(left_front.kwargs["crop"][2], left_return.kwargs["crop"][0])
        self.assertEqual(right_return.kwargs["crop"][2], right_front.kwargs["crop"][0])
        self.assertLess(left_return.kwargs["crop"][2], 1)
        self.assertGreater(right_return.kwargs["crop"][0], 0)

    def test_entrance_foreground_crops_the_original_front_face_without_stretching(self):
        source_left, source_bottom, source_right, source_top = self.art.surfaces["left"]["bounds"]
        opening_left = self.section["boss_passage"]["entrance_bounds"][0] - self.section["boss_passage"]["depth"]
        bottom, top = self.section["boss_passage"]["entrance_bounds"][1::2]
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_region("left", self.camera, bottom, top, right=opening_left, opacity=127)
        draw.assert_called_once()
        self.assertEqual(draw.call_args.args[2], (source_left, bottom, opening_left, top))
        expected_crop = (
            0, (source_top - top) / (source_top - source_bottom),
            (opening_left - source_left) / ((source_top - source_bottom) * 1024 / 3072),
            (source_top - bottom) / (source_top - source_bottom),
        )
        for actual, expected in zip(draw.call_args.kwargs["crop"], expected_crop):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(draw.call_args.kwargs["opacity"], 127)

    def test_opacity_reaches_both_planes_and_the_outward_edge_extension(self):
        camera = SimpleNamespace(x=-1500, y=-220, view_width=1920, zoom=.5)
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_region("left", camera, 3000, 3350, opacity=91)
        self.assertEqual(draw.call_count, 3)
        self.assertTrue(all(part.kwargs["opacity"] == 91 for part in draw.call_args_list))
        self.assertTrue(all(part.args[1] is camera for part in draw.call_args_list))

    def test_a_ceiling_embedded_in_the_elevation_restores_only_its_original_wall_texels(self):
        bounds = (-360, 2011, -192, 2083)
        with patch.object(self.art, "draw_region", return_value=True) as draw:
            self.assertTrue(self.art.restore_solid_face(self.camera, bounds))
        draw.assert_called_once_with("left", self.camera, 2011, 2083, left=-360, right=-192)

    def test_elevation_restoration_preserves_the_open_passage_and_exposed_ceiling_edges(self):
        lower, upper = (self.bounds[name] for name in ("left-wall-lower", "left-wall-above-door"))
        cases = ((-360, lower[3], -192, upper[1]),
                 (-360, upper[1] - 10, -192, upper[1] + 10),
                 (-10, 2011, 10, 2083),
                 (-1500, 2011, -192, 2083))
        with patch.object(self.art, "draw_region") as draw:
            for bounds in cases:
                with self.subTest(bounds=bounds):
                    self.assertFalse(self.art.restore_solid_face(self.camera, bounds))
        draw.assert_not_called()


if __name__ == "__main__":
    unittest.main()
