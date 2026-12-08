"""Keep the decorated entrance clear and seated on the existing summit geometry."""

from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pico2d import pico2d as pico

from main import Camera
from map2_layout import load_ascent
from map2_summit_art import ENTRANCE_SHOULDER, Map2SummitArt
from player import STANDING_HITBOX_HEIGHT, STANDING_HITBOX_WIDTH


class SummitEntranceArtTests(unittest.TestCase):
    def test_recessed_arch_and_map1_columns_leave_a_readable_unchanged_entrance(self):
        section = load_ascent()
        before = deepcopy(section)
        images = {
            "checkpoint-plinth": SimpleNamespace(w=160, h=140, texture=object()),
            "door-frame": SimpleNamespace(w=396, h=524, texture=object()),
            "ruins-carved-pillar-v1": SimpleNamespace(w=160, h=617, texture=object()),
        }
        terrain = SimpleNamespace(
            wall_face=SimpleNamespace(w=240, h=320),
            stone_collar=SimpleNamespace(w=128, h=52),
            draw_platform=Mock(), draw_ceiling=Mock(),
        )
        with (patch("map2_summit_art.load_image", side_effect=lambda path: images[path.stem]),
              patch.object(pico, "SDL_SetTextureBlendMode")):
            art = Map2SummitArt(section, terrain=terrain)
        camera = Camera(960, 1120, zoom=.5, y=2500)
        camera.x = -400
        bounds = section["boss_door"]["bounds"]
        with (patch("map2_summit_art.draw_layer") as draw,
              patch("map2_summit_art.draw_soft_light") as light,
              patch("map2_summit_art._draw_passage_backdrop"),
              patch("map2_summit_art._draw_entrance_shadow") as shadow,
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_doorway(camera, bounds, False)

        frames = [item.args[2] for item in draw.call_args_list if item.args[0] is art.frame]
        self.assertEqual(len(frames), 2)
        rear, front = frames
        self.assertLess(rear[2], front[2])
        self.assertEqual(front[1], bounds[1])
        self.assertEqual(front[2], bounds[2])
        self.assertAlmostEqual((front[2] - front[0]) / (front[3] - front[1]), 396 / 524)
        for frame in frames:
            self.assertGreaterEqual(frame[1] + (frame[3] - frame[1]) * ENTRANCE_SHOULDER, bounds[3])
        upper_wall_top = max(obj["position"][1] + obj["collision"]["size"][1]
                             for obj in section["objects"] if obj.get("role") == "wall")
        self.assertLessEqual(front[3], upper_wall_top)
        columns = [item.args[2] for item in draw.call_args_list if item.args[0] is art.column]
        self.assertEqual(len(columns), 2)
        self.assertGreaterEqual(columns[1][0] - columns[0][2], STANDING_HITBOX_WIDTH * 2)
        for column in columns:
            self.assertEqual(column[1], bounds[1])
            self.assertGreaterEqual(column[3] - column[1], STANDING_HITBOX_HEIGHT)
            self.assertLessEqual(column[2], bounds[2])
        light.assert_not_called()
        shadow.assert_called_once_with(camera, bounds)
        self.assertEqual(section, before)


if __name__ == "__main__":
    unittest.main()
