"""Keep the building cut connected, readable and outside the original head clearance."""

from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pico2d import pico2d as pico

from main import Camera
from map2_facade_art import Map2FacadeArt
from map2_layout import load_ascent, validate_ascent
from map2_summit_art import Map2SummitArt, _entrance_faces, _passage_shade


def entrance_bounds(section):
    return section["ending_passage"]["entrance_bounds"]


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
        self.assertEqual([call.args[0].name for call in load.call_args_list], [
            "checkpoint-plinth.png", "opening-cave-backdrop-rune-v7.png", "opening-sigil-emission.png",
        ])

        camera = Camera(960, 1120, zoom=.5, y=2500)
        camera.x = -400
        passage = section["ending_passage"]
        bounds = passage["entrance_bounds"]
        with (patch("map2_summit_art.draw_soft_light") as light,
              patch("map2_summit_art._draw_passage_backdrop") as backdrop,
              patch("map2_summit_art._draw_floor_rim") as rim,
              patch("map2_summit_art._draw_material_quad") as face,
              patch.object(art, "_draw_passage_wall"),
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_ending_passage(camera, bounds, passage["bounds"], passage["marker_bounds"])

        self.assertEqual(face.call_count, 2)
        self.assertTrue(all(call.args[0] is terrain.ceiling_face for call in face.call_args_list))
        facade.draw_region.assert_called_once_with(
            "left", camera, bounds[1] - art.passage_floor_depth, bounds[3] + art.wall_course_width)
        self.assertTrue(all(call.args == ("left",) for call in facade.return_width.call_args_list))
        self.assertEqual(backdrop.call_args.args[1], passage["bounds"])
        floor = terrain.draw_platform.call_args.args[2]
        ceiling = terrain.draw_ceiling.call_args.args[1]
        self.assertEqual(floor[3], bounds[1])
        self.assertEqual(ceiling[1], bounds[3])
        self.assertEqual(floor[2], bounds[2])
        self.assertEqual(ceiling[2], bounds[2])
        self.assertEqual(floor[0], passage["bounds"][0])
        rim.assert_called_once_with(camera, passage["bounds"][0], bounds[0] - 96, bounds[1])
        facade.draw_region.reset_mock()
        art.draw_passage_foreground(camera, bounds)
        self.assertEqual(facade.draw_region.call_args.args[2:4], (bounds[1], bounds[3]))
        self.assertEqual(facade.draw_region.call_args.kwargs, {"right": bounds[0] - 96, "opacity": 255})
        light.assert_not_called()
        self.assertEqual(section, before)

    def test_cut_faces_preserve_the_entire_collision_clearance_and_fade_into_the_building(self):
        bounds = entrance_bounds(load_ascent())
        faces = _entrance_faces(bounds, 96)
        self.assertGreaterEqual(min(y for _, y in faces["ceiling"]), bounds[3])
        self.assertLessEqual(max(y for _, y in faces["floor"]), bounds[1])
        self.assertTrue(all(x <= bounds[2] for points in faces.values() for x, _ in points))
        tint = (86, 107, 119)
        colors = [_passage_shade(x, bounds[2], bounds[3] - bounds[1], tint)
                  for x in (-400, -200, -96, 0)]
        self.assertTrue(all(sum(a) < sum(b) for a, b in zip(colors, colors[1:])))
        self.assertEqual(colors[-1], tint)

    def test_cover_fade_leaves_the_opaque_interior_and_fixed_shell_unchanged(self):
        facade = SimpleNamespace(draw_region=Mock(), return_width=Mock(return_value=96))
        art = Map2SummitArt.__new__(Map2SummitArt)
        art.facade, art.passage_floor_name = facade, "summit-platform"
        camera = SimpleNamespace(x=-800)
        bounds = [-150, 3038, 0, 3300]
        for opacity, alpha in ((1.0, 255), (.5, 128), (2.0, 255)):
            facade.draw_region.reset_mock()
            art.draw_passage_foreground(camera, bounds, opacity)
            facade.draw_region.assert_called_once_with(
                "left", camera, 3038, 3300, right=-246, opacity=alpha)
        facade.draw_region.reset_mock()
        art.draw_passage_foreground(camera, bounds, .5, corridor_bounds=[-720, 3038, 0, 3300])
        facade.draw_region.assert_called_once_with(
            "left", camera, 3038, 3300, left=-720, right=-246, opacity=128)
        for opacity in (0, -.5):
            facade.draw_region.reset_mock()
            art.draw_passage_foreground(camera, bounds, opacity)
            facade.draw_region.assert_not_called()

    def test_missing_facade_keeps_the_existing_corridor_and_default_depth(self):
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
        passage = section["ending_passage"]
        bounds = passage["entrance_bounds"]
        expected_depth = passage.get(
            "depth", min(section["wall_face_width"], bounds[2] - bounds[0]))
        with (patch("map2_summit_art._draw_passage_backdrop") as backdrop,
              patch("map2_summit_art._draw_material_quad") as face,
              patch.object(art, "_draw_passage_wall"),
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_ending_passage(camera, bounds, passage["bounds"], passage["marker_bounds"])
            art.draw_passage_foreground(camera, bounds)
        self.assertEqual(art._return_depth(bounds), expected_depth)
        self.assertEqual(backdrop.call_args.args[1], passage["bounds"])
        self.assertEqual(terrain.draw_platform.call_args.args[2][0], passage["bounds"][0])
        self.assertEqual(terrain.draw_ceiling.call_args.args[1][0], passage["bounds"][0])
        self.assertEqual(face.call_count, 2)
        for call in face.call_args_list:
            points = call.args[2]
            self.assertEqual(max(x for x, _ in points) - min(x for x, _ in points), expected_depth)

        camera.x = passage["bounds"][0] - 160
        with (patch("map2_summit_art._draw_passage_backdrop") as backdrop,
              patch("map2_summit_art._draw_material_quad"),
              patch.object(art, "_draw_passage_wall"),
              patch.object(art, "_draw_ending_sigil") as sigil,
              patch.object(pico, "canvas_height", 540, create=True)):
            art.draw_ending_passage(camera, bounds, passage["bounds"], passage["marker_bounds"])
        self.assertEqual(backdrop.call_args.args[1], passage["bounds"])
        self.assertEqual(terrain.draw_platform.call_args.args[2][0], passage["bounds"][0])
        self.assertEqual(terrain.draw_ceiling.call_args.args[1][0], passage["bounds"][0])
        sigil.assert_called_once_with(camera, passage["marker_bounds"])

    def test_passage_depth_is_independent_of_the_exterior_shade_width(self):
        art = Map2SummitArt.__new__(Map2SummitArt)
        art.passage_depth = 96
        art.facade = SimpleNamespace(return_width=Mock(return_value=24))
        self.assertEqual(art._return_depth([-150, 3038, 0, 3300]), 96)


if __name__ == "__main__":
    unittest.main()
