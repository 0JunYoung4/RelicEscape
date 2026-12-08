"""Keep the building cut connected, readable and outside the original head clearance."""

from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pico2d import pico2d as pico

from main import Camera
from map2_facade_art import Map2FacadeArt
from map2_layout import load_ascent, validate_ascent
from map2_summit_art import Map2SummitArt, _entrance_faces, _passage_aperture, _passage_shade


class SummitEntranceArtTests(unittest.TestCase):
    def test_passage_reuses_facade_material_without_a_detached_door_or_columns(self):
        section = load_ascent()
        before = deepcopy(section)
        image = SimpleNamespace(w=160, h=140, texture=object())
        terrain = SimpleNamespace(
            wall_face=SimpleNamespace(w=240, h=320),
            ceiling_face=SimpleNamespace(w=256, h=144),
            draw_platform=Mock(), draw_ceiling=Mock(),
        )
        facade = SimpleNamespace(draw_region=Mock(), return_width=Mock(return_value=96))
        with (patch("map2_summit_art.load_image", return_value=image) as load,
              patch.object(pico, "SDL_SetTextureBlendMode")):
            art = Map2SummitArt(section, terrain=terrain, facade=facade)
        self.assertEqual([call.args[0].name for call in load.call_args_list], ["checkpoint-plinth.png"])

        camera = Camera(960, 1120, zoom=.5, y=2500)
        camera.x = -400
        bounds = section["boss_door"]["bounds"]
        with (patch("map2_summit_art.draw_soft_light") as light,
              patch("map2_summit_art._draw_passage_backdrop") as backdrop,
              patch("map2_summit_art._draw_material_quad") as face,
              patch.object(art, "_draw_passage_wall"),
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_doorway(camera, bounds, False)

        self.assertEqual(face.call_count, 2)
        self.assertTrue(all(call.args[0] is terrain.ceiling_face for call in face.call_args_list))
        facade.draw_region.assert_called_once()
        self.assertTrue(all(call.args == ("left",) for call in facade.return_width.call_args_list))
        self.assertEqual(backdrop.call_args.args[1], _passage_aperture(bounds, 96))
        floor = terrain.draw_platform.call_args.args[2]
        ceiling = terrain.draw_ceiling.call_args.args[1]
        self.assertEqual(floor[3], bounds[1])
        self.assertEqual(ceiling[1], bounds[3])
        self.assertEqual(floor[2], bounds[2])
        self.assertEqual(ceiling[2], bounds[2])
        self.assertEqual(floor[0], bounds[0] - 96)
        facade.draw_region.reset_mock()
        art.draw_passage_foreground(camera, bounds)
        self.assertEqual(facade.draw_region.call_args.kwargs, {"right": bounds[0] - 96})
        light.assert_not_called()
        self.assertEqual(section, before)

    def test_cut_faces_preserve_the_entire_collision_clearance_and_fade_into_the_building(self):
        bounds = load_ascent()["boss_door"]["bounds"]
        faces = _entrance_faces(bounds, 96)
        self.assertGreaterEqual(min(y for _, y in faces["ceiling"]), bounds[3])
        self.assertLessEqual(max(y for _, y in faces["floor"]), bounds[1])
        self.assertTrue(all(x <= bounds[2] for points in faces.values() for x, _ in points))
        tint = (86, 107, 119)
        colors = [_passage_shade(x, bounds[2], bounds[3] - bounds[1], tint)
                  for x in (-400, -200, -96, 0)]
        self.assertTrue(all(sum(a) < sum(b) for a, b in zip(colors, colors[1:])))
        self.assertEqual(colors[-1], tint)

    def test_missing_facade_keeps_the_existing_corridor_and_uses_the_wall_depth(self):
        section = load_ascent()
        section.pop("facade_architecture")
        validate_ascent(section)
        facade = Map2FacadeArt(section)
        terrain = SimpleNamespace(
            wall_face=SimpleNamespace(w=240, h=320),
            ceiling_face=SimpleNamespace(w=256, h=144),
            draw_platform=Mock(), draw_ceiling=Mock(),
        )
        with (patch("map2_summit_art.load_image", return_value=SimpleNamespace(texture=object())),
              patch.object(pico, "SDL_SetTextureBlendMode")):
            art = Map2SummitArt(section, terrain=terrain, facade=facade)
        camera = Camera(960, 1120, zoom=.5, y=2500)
        camera.x = -400
        bounds = section["boss_door"]["bounds"]
        expected_depth = min(section["wall_face_width"], bounds[2] - bounds[0])
        with (patch("map2_summit_art._draw_passage_backdrop") as backdrop,
              patch("map2_summit_art._draw_material_quad") as face,
              patch.object(art, "_draw_passage_wall"),
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_doorway(camera, bounds, False)
            art.draw_passage_foreground(camera, bounds)
        self.assertEqual(art._return_depth(bounds), expected_depth)
        self.assertEqual(backdrop.call_args.args[1], (camera.x, bounds[1], bounds[2], bounds[3]))
        self.assertEqual(terrain.draw_platform.call_args.args[2][0], camera.x)
        self.assertEqual(terrain.draw_ceiling.call_args.args[1][0], camera.x)
        self.assertEqual(face.call_count, 2)
        for call in face.call_args_list:
            points = call.args[2]
            self.assertEqual(max(x for x, _ in points) - min(x for x, _ in points), expected_depth)


if __name__ == "__main__":
    unittest.main()
