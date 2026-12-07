"""Verify that the simultaneous laser art follows the exposed regions."""

import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from map2_laser_art import Map2LaserArt


FIELD = ((0, 2084, 1120, 2134), (364, 2134, 1120, 2738),
         (830, 2738, 1120, 2850), (0, 2850, 1120, 2886))


class Map2LaserArtTests(unittest.TestCase):
    def test_each_phase_renders_all_exposed_bands_and_keeps_the_cover_in_shadow(self):
        camera = object()
        for draw in (Map2LaserArt._draw_warning, Map2LaserArt._draw_beam):
            with self.subTest(draw=draw.__name__):
                with patch("map2_laser_art._fill_strip") as strip:
                    draw(camera, FIELD, .5)
                spans = []
                for view, left, right, rows in (call.args for call in strip.call_args_list):
                    bottom, top = rows[0][0], rows[-1][0]
                    self.assertIs(view, camera)
                    self.assertLess(left, right)
                    self.assertLess(bottom, top)
                    self.assertTrue(any(x1 <= left < right <= x2 and y1 <= bottom < top <= y2
                                        for x1, y1, x2, y2 in FIELD), (left, bottom, right, top))
                    spans.append((left, bottom, right, top))
                self.assertTrue(all(bounds in spans for bounds in FIELD))

    def test_fixed_emitter_covers_the_same_height_in_all_phases(self):
        laser = {"bounds": (0, 2084, 1120, 2886), "timing": {"off": 3.6, "warning": .8, "active": .6}}
        art = object.__new__(Map2LaserArt)
        art.emitter = object()
        camera = object()
        phases = (("off", (), 1.0), ("warning", FIELD, 3.9), ("active", FIELD, 4.6))
        with (patch("map2_laser_art._fill") as lip, patch("map2_laser_art.draw_layer") as emitter,
              patch("map2_laser_art.draw_soft_light") as light,
              patch.object(Map2LaserArt, "_draw_warning") as warning,
              patch.object(Map2LaserArt, "_draw_beam") as active,
              patch.object(pico, "renderer", None, create=True),
              patch.object(pico, "SDL_GetRenderDrawBlendMode"),
              patch.object(pico, "SDL_SetRenderDrawBlendMode")):
            for phase, beam, now in phases:
                with self.subTest(phase=phase):
                    art.draw(camera, laser, phase, beam, now)
                    emitter.assert_called_once_with(art.emitter, camera, (1120, 2084, 1300, 2886))
                    if phase == "warning":
                        warning.assert_called_once()
                        self.assertEqual(warning.call_args.args[:2], (camera, FIELD))
                    else:
                        warning.assert_not_called()
                    if phase == "active":
                        active.assert_called_once()
                        self.assertEqual(active.call_args.args[:2], (camera, FIELD))
                        lip.assert_called_once()
                        self.assertEqual(lip.call_args.args[:5], (camera, 1120, 2084, 1126, 2886))
                    else:
                        active.assert_not_called()
                        lip.assert_not_called()
                    lenses = [call.args[1] for call in light.call_args_list]
                    self.assertEqual(len(lenses), 0 if phase == "off" else 9)
                    self.assertTrue(all(x == 1154 and 2084 < y < 2886 for x, y in lenses))
                    self.assertEqual([y for _, y in lenses], sorted({y for _, y in lenses}))
                    for mock in (emitter, warning, active, lip, light):
                        mock.reset_mock()
