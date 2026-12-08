"""Keep exterior ornament clear of movement and the working laser face."""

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
    def test_optional_relief_defaults_do_not_modify_collision_objects(self):
        section = load_ascent()
        objects = deepcopy(section["objects"])
        section.pop("facade_architecture")
        validate_ascent(section)
        self.assertEqual(section["facade_architecture"], {"walls": {}})
        self.assertEqual(section["objects"], objects)

    def test_relief_rejects_false_contact_faces_and_laser_obstruction(self):
        cases = [
            {"walls": {"missing": {}}},
            {"walls": {"upper-cover": {}}},
            {"walls": {"right-wall": {"projection": 21}}},
            {"walls": {"right-wall": {"moldings": [
                {"y": 2400, "width": 180, "depth": 30, "support_depth": 50}]}}},
            {"walls": {"left-wall-lower": {"windows": [
                {"y": 1000, "width": 90, "height": 200, "inset": 20}]}}},
            {"walls": {"left-wall-lower": {"foundation": {"width": 300, "depth": -1}}}},
        ]
        for settings in cases:
            section = load_ascent()
            section["facade_architecture"] = settings
            with self.subTest(settings=settings), self.assertRaisesRegex(ValueError, "facade_architecture"):
                validate_ascent(section)


class FacadeProjectionTests(unittest.TestCase):
    def setUp(self):
        self.section = load_ascent()
        self.objects = deepcopy(self.section["objects"])
        dimensions = {"ruins-carved-pillar-v1": (160, 617), "facade": (724, 2172),
                      "gallery-band": (384, 96), "wall-bracket": (384, 160),
                      "gallery-arches": (384, 110), "broken-piers": (384, 106),
                      "broken-corbels": (384, 100)}
        images = {name: SimpleNamespace(w=w, h=h, texture=object())
                  for name, (w, h) in dimensions.items()}
        terrain = SimpleNamespace(wall_face=SimpleNamespace(w=240, h=320))
        with (patch("map2_facade_art.load_image", side_effect=lambda p: images[p.stem]),
              patch.object(pico, "SDL_SetTextureBlendMode")):
            self.art = Map2FacadeArt(self.section, terrain=terrain)
        self.camera = SimpleNamespace(x=-400, y=-220, view_width=1920, zoom=.5)
        self.bounds = {obj["id"]: collision_bounds(obj) for obj in self.objects}

    def test_left_foundation_keeps_the_entry_clear_and_drawing_never_changes_the_world(self):
        before_camera = vars(self.camera).copy()
        with (patch("map2_facade_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_wall("left-wall-lower", self.camera, self.bounds["left-wall-lower"])
        rectangles = [item.args[2] for item in draw.call_args_list]
        foundation = self.section["facade_architecture"]["walls"]["left-wall-lower"]["foundation"]
        self.assertEqual(min(bounds[1] for bounds in rectangles),
                         self.bounds["left-wall-lower"][1] - foundation["depth"])
        jump_head = self.section["spawn"][1] + STANDING_HITBOX_HEIGHT + JUMP_SPEED ** 2 / (2 * GRAVITY)
        self.assertGreater(min(bounds[1] for bounds in rectangles), jump_head)
        self.assertEqual(self.section["objects"], self.objects)
        self.assertEqual(vars(self.camera), before_camera)

    def test_right_relief_stays_out_of_the_projecting_laser_face(self):
        with (patch("map2_facade_art.draw_layer") as draw,
              patch.object(pico, "canvas_height", 540, create=True)):
            self.art.draw_wall("right-wall", self.camera, self.bounds["right-wall"])
        beam = next(marker["bounds"] for marker in self.section["markers"] if marker["id"] == "upper-laser")
        edge = self.bounds["right-wall"][0]
        self.assertFalse(any(call.args[2][0] < edge and call.args[2][1] < beam[3]
                             and beam[1] < call.args[2][3] for call in draw.call_args_list))


if __name__ == "__main__":
    unittest.main()
