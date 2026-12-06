"""Verify that the laser art follows the collision slices and phase."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from map2_laser_art import Map2LaserArt


class Map2LaserArtTests(unittest.TestCase):
    def test_active_profile_remains_continuous_when_the_cover_splits_the_beam(self):
        camera = object()
        beam = ((0, 2128, 1120, 2134), (348, 2134, 1120, 2140))
        with patch("map2_laser_art._fill_strip") as strip:
            Map2LaserArt._draw_beam(camera, beam, 2128, 2140)
        spans = [call.args for call in strip.call_args_list]
        self.assertEqual([(view, left, right, rows[0][0], rows[-1][0])
                          for view, left, right, rows in spans],
                         [(camera, left, right, bottom, top) for left, bottom, right, top in beam])
        self.assertEqual(spans[0][3][-1], spans[1][3][0])
        self.assertGreater(spans[0][3][-1][1][1], spans[0][3][0][1][1])

    def test_emitter_follows_active_sweep_and_parks_for_warning(self):
        laser = {"bounds": (0, 2084, 1120, 2816), "beam_height": 12}
        art = object.__new__(Map2LaserArt)
        art.emitter = SimpleNamespace()
        camera = object()
        phases = (
            ("active", ((348, 2500, 1120, 2512),), 2506),
            ("warning", ((0, 2084, 1120, 2096), (0, 2804, 1120, 2816)), 2090),
            ("off", (), 2090),
        )
        with (patch("map2_laser_art._fill"), patch("map2_laser_art.draw_layer") as draw,
              patch("map2_laser_art.draw_soft_light") as light,
              patch.object(Map2LaserArt, "_draw_warning") as warning,
              patch.object(Map2LaserArt, "_draw_beam") as active,
              patch.object(pico, "renderer", None, create=True),
              patch.object(pico, "SDL_GetRenderDrawBlendMode"),
              patch.object(pico, "SDL_SetRenderDrawBlendMode")):
            for phase, beam, emitter_y in phases:
                with self.subTest(phase=phase):
                    art.draw(camera, laser, phase, beam, now=4)
                    draw.assert_called_once_with(art.emitter, camera,
                                                 (1120, emitter_y - 21.5, 1176, emitter_y + 21.5))
                    self.assertEqual(warning.call_count, int(phase == "warning"))
                    self.assertEqual(active.call_count, int(phase == "active"))
                    self.assertEqual(light.call_count, int(phase != "off"))
                    draw.reset_mock()
                    warning.reset_mock()
                    active.reset_mock()
                    light.reset_mock()
