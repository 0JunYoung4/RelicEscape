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

    def test_elevations_reject_wrong_faces_and_invalid_source_dimensions(self):
        cases = [
            {"other": {"walls": ["right-wall"]}},
            {"left": {"walls": ["right-wall"]}},
            {"left": {"walls": ["upper-cover"]}},
            {"right": {"walls": ["right-wall", "right-wall"]}},
            {"left": {"walls": ["left-wall-lower"], "asset": "../unknown"}},
            {"left": {"walls": ["left-wall-lower"], "width": 100}},
            {"right": {"walls": ["right-wall"], "return_width": 300}},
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
        self.images = {name: SimpleNamespace(w=1024, h=3072, texture=object())
                       for name in ("left-facade", "right-facade")}
        with (patch("map2_facade_art.load_image", side_effect=lambda path: self.images[path.stem]),
              patch.object(pico, "SDL_SetTextureBlendMode")):
            self.art = Map2FacadeArt(self.section)
        self.camera = SimpleNamespace(x=-400, y=-220, view_width=1920, zoom=.5)
        self.bounds = {obj["id"]: collision_bounds(obj) for obj in self.section["objects"]}

    def test_split_left_wall_and_entrance_share_one_unrepeated_vertical_source(self):
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
            self.art.draw_wall("left-wall-above-door", self.camera, self.bounds["left-wall-above-door"])
            self.art.draw_region("left", self.camera, *self.section["boss_door"]["bounds"][1::2])
        self.assertEqual(draw.call_count, 3)
        lower, upper, entrance = draw.call_args_list
        self.assertTrue(all(item.args[0] is self.images["left-facade"] for item in draw.call_args_list))
        self.assertEqual(upper.kwargs["crop"][3], entrance.kwargs["crop"][1])
        self.assertEqual(entrance.kwargs["crop"][3], lower.kwargs["crop"][1])
        self.assertEqual((upper.kwargs["crop"][1], lower.kwargs["crop"][3]), (0, 1))
        self.assertTrue(all(item.args[2][2] == self.section["corridor"][0] for item in draw.call_args_list))

    def test_solid_mass_stays_outside_the_gap_and_preserves_the_original_frame_state(self):
        before_camera = vars(self.camera).copy()
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
            self.art.draw_wall("right-wall", self.camera, self.bounds["right-wall"])
        left, right = (item.args[2] for item in draw.call_args_list)
        self.assertEqual(left[2], self.section["corridor"][0])
        self.assertEqual(right[0], self.section["corridor"][1])
        jump_head = self.section["spawn"][1] + STANDING_HITBOX_HEIGHT + JUMP_SPEED ** 2 / (2 * GRAVITY)
        self.assertGreater(left[1], jump_head)
        self.assertEqual(right[1::2], self.bounds["right-wall"][1::2])
        source = self.art.surfaces["left"]["bounds"]
        self.assertAlmostEqual((source[2] - source[0]) / (source[3] - source[1]), 1024 / 3072)
        self.assertEqual(self.art.return_width("left"), 96)
        self.assertEqual(self.section, self.before)
        self.assertEqual(vars(self.camera), before_camera)

    def test_entrance_foreground_crops_the_original_front_face_without_stretching(self):
        source_left, source_bottom, source_right, source_top = self.art.surfaces["left"]["bounds"]
        opening_left = self.section["boss_door"]["bounds"][0] - self.art.return_width("left")
        bottom, top = self.section["boss_door"]["bounds"][1::2]
        with patch("map2_facade_art.draw_layer") as draw:
            self.art.draw_region("left", self.camera, bottom, top, right=opening_left)
        draw.assert_called_once()
        self.assertEqual(draw.call_args.args[2], (source_left, bottom, opening_left, top))
        self.assertEqual(draw.call_args.kwargs["crop"], (
            0, (source_top - top) / (source_top - source_bottom),
            (opening_left - source_left) / (source_right - source_left),
            (source_top - bottom) / (source_top - source_bottom),
        ))


if __name__ == "__main__":
    unittest.main()
