"""Verify that the simultaneous laser art follows the exposed regions."""

import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from map2_laser_art import Map2LaserArt


FIELD = ((0, 2084, 1120, 2180), (364, 2180, 1120, 2738),
         (830, 2738, 1120, 2850), (0, 2850, 1120, 2886))
IMPACTS = tuple((x, bottom, top) for x, bottom, _, top in FIELD)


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
        phases = (("off", (), 1.0), ("warning", FIELD, 3.9), ("active", FIELD, 4.6),
                  ("warning", (), 3.9), ("active", (), 4.6))
        with (patch("map2_laser_art._fill") as lip, patch("map2_laser_art.draw_layer") as emitter,
              patch("map2_laser_art.draw_soft_light") as light,
              patch.object(Map2LaserArt, "_draw_warning") as warning,
              patch.object(Map2LaserArt, "_draw_beam") as active,
              patch.object(Map2LaserArt, "_draw_impacts") as impacts,
              patch.object(pico, "renderer", None, create=True),
              patch.object(pico, "SDL_GetRenderDrawBlendMode"),
              patch.object(pico, "SDL_SetRenderDrawBlendMode")):
            for phase, beam, now in phases:
                with self.subTest(phase=phase, exposed=bool(beam)):
                    art.draw(camera, laser, phase, beam, now, impacts=IMPACTS)
                    emitter.assert_called_once_with(art.emitter, camera, (1120, 2084, 1300, 2886))
                    if phase == "warning":
                        warning.assert_called_once()
                        self.assertEqual(warning.call_args.args[:2], (camera, beam))
                    else:
                        warning.assert_not_called()
                    if phase == "active" and beam:
                        active.assert_called_once()
                        self.assertEqual(active.call_args.args[:2], (camera, FIELD))
                        self.assertEqual(active.call_args.kwargs["field_span"], (2084, 2886))
                        impacts.assert_called_once()
                        self.assertEqual(impacts.call_args.args[:4], (camera, FIELD, IMPACTS, now))
                        lip.assert_called_once()
                        self.assertEqual(lip.call_args.args[:5], (camera, 1120, 2084, 1126, 2886))
                    else:
                        active.assert_not_called()
                        impacts.assert_not_called()
                        lip.assert_not_called()
                    lenses = [call.args[1] for call in light.call_args_list]
                    self.assertEqual(len(lenses), 0 if phase == "off" else 9)
                    self.assertTrue(all(x == 1154 and 2084 < y < 2886 for x, y in lenses))
                    self.assertEqual([y for _, y in lenses], sorted({y for _, y in lenses}))
                    for mock in (emitter, warning, active, impacts, lip, light):
                        mock.reset_mock()

    def test_impacts_stay_on_the_exposed_side_of_the_facing_wall(self):
        camera = object()
        partial = ((364, 2140, 2320), (830, 2738, 2750), (0, 2830, 2895),
                   (100, 2180, 2320))
        clipped = ((364, 2180, 2320), (830, 2738, 2750), (0, 2850, 2886))
        contacts = set()
        embers = False
        with patch("map2_laser_art._fill_strip") as strip:
            Map2LaserArt._draw_impacts(camera, FIELD, partial, 4.5, .5)
        for call in strip.call_args_list:
            view, left, right, rows = call.args
            low, high = rows[0][0], rows[-1][0]
            self.assertIs(view, camera)
            self.assertTrue(call.kwargs["fade_right"])
            self.assertTrue(any(face <= left < right <= 1120 and bottom <= low < high <= top
                                for face, bottom, top in clipped), (left, low, right, high))
            contacts.update(span for span in clipped if (left, low, high) == span)
            embers |= (left, low, high) not in clipped
        self.assertEqual(contacts, set(clipped))
        self.assertTrue(embers)

    def test_disconnected_windows_have_separate_limits(self):
        camera = object()
        windows = ((10, 20, 100, 30), (20, 34, 100, 50))
        color = (255, 210, 140, 160)
        for outline_stops in (False, True):
            with self.subTest(outline_stops=outline_stops):
                with patch("map2_laser_art._fill") as fill:
                    Map2LaserArt._draw_limits(camera, windows, color, outline_stops=outline_stops)
                bounds = {call.args[1:5] for call in fill.call_args_list}
                self.assertTrue({(10, 20, 100, 23), (10, 27, 100, 30),
                                 (20, 34, 100, 37), (20, 47, 100, 50)} <= bounds)
                self.assertTrue(all(any(x1 <= x < right <= x2 and y1 <= y < top <= y2
                                        for x1, y1, x2, y2 in windows)
                                    for x, y, right, top in bounds))
