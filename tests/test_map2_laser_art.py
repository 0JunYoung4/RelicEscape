"""Verify that the simultaneous laser art follows the exposed regions."""

import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from map2_laser_art import Map2LaserArt, _band_edges, _draw_flow, _draw_volume


FIELD = ((0, 2084, 1120, 2180), (364, 2180, 1120, 2738),
         (830, 2738, 1120, 2850), (0, 2850, 1120, 2886))
IMPACTS = tuple((x, bottom, top) for x, bottom, _, top in FIELD)


class Map2LaserArtTests(unittest.TestCase):
    def test_each_phase_renders_all_exposed_bands_and_keeps_the_cover_in_shadow(self):
        camera = object()
        for draw in (Map2LaserArt._draw_warning, Map2LaserArt._draw_beam):
            with self.subTest(draw=draw.__name__):
                with patch("map2_laser_art._draw_mesh") as mesh:
                    draw(camera, FIELD, .5)
                spans = []
                for view, columns, rows, _ in (call.args for call in mesh.call_args_list):
                    left, right, bottom, top = columns[0], columns[-1], rows[0], rows[-1]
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
        with (patch("map2_laser_art.draw_layer") as emitter,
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
                        self.assertEqual(warning.call_args.kwargs["now"], now)
                    else:
                        warning.assert_not_called()
                    if phase == "active" and beam:
                        active.assert_called_once()
                        self.assertEqual(active.call_args.args[:2], (camera, FIELD))
                        self.assertEqual(active.call_args.kwargs["field_span"], (2084, 2886))
                        self.assertEqual(active.call_args.kwargs["now"], now)
                        impacts.assert_called_once()
                        self.assertEqual(impacts.call_args.args[:4], (camera, FIELD, IMPACTS, now))
                    else:
                        active.assert_not_called()
                        impacts.assert_not_called()
                    lenses = [call.args[1] for call in light.call_args_list]
                    self.assertEqual(len(lenses), 0 if phase == "off" else 9)
                    self.assertTrue(all(x == 1154 and 2084 < y < 2886 for x, y in lenses))
                    self.assertEqual([y for _, y in lenses], sorted({y for _, y in lenses}))
                    for mock in (emitter, warning, active, impacts, light):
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
            self.assertTrue(any(face <= left < right <= 1120 and bottom <= low < high <= top
                                for face, bottom, top in clipped), (left, low, right, high))
            contacts.update(span for span in clipped if (left, low, high) == span)
            embers |= (left, low, high) not in clipped
        self.assertEqual(contacts, set(clipped))
        self.assertTrue(embers)

    def test_disconnected_windows_fade_to_clear_at_each_exposed_edge(self):
        camera = object()
        windows = ((10, 20, 100, 30), (20, 34, 100, 50))
        samples = []

        def sample(view, columns, rows, color_at):
            center = ((columns[0] + columns[-1]) / 2, (rows[0] + rows[-1]) / 2)
            samples.append((color_at(center[0], rows[0])[3], color_at(*center)[3],
                            color_at(center[0], rows[-1])[3]))

        with patch("map2_laser_art._draw_mesh", side_effect=sample):
            _draw_volume(camera, tuple(_band_edges(windows)), 4.5, 40, charging=True)
        self.assertEqual(len(samples), 2)
        for low, middle, high in samples:
            self.assertEqual((low, high), (0, 0))
            self.assertGreater(middle, 0)

    def test_volume_agrees_on_both_sides_of_a_shared_edge(self):
        camera = object()
        windows = ((10, 20, 100, 70), (40, 70, 100, 130))
        samples = []

        def sample(view, columns, rows, color_at):
            samples.append([color_at(x, 70)[3] for x in (40, 45, 52, 64, 80)])

        with patch("map2_laser_art._draw_mesh", side_effect=sample):
            _draw_volume(camera, tuple(_band_edges(windows)), 4.5, 80, charging=False)
        self.assertEqual(samples[0], samples[1])
        self.assertLess(samples[0][0], samples[0][-1])

    def test_stream_motion_progresses_from_the_emitter_toward_the_wall(self):
        camera = object()
        bands = tuple(_band_edges(((0, 0, 1120, 802),)))
        coordinates = []
        for now in (.25, .27):
            with patch("map2_laser_art._draw_mesh") as mesh:
                _draw_flow(camera, bands, (0, 802), now, 150, charging=False)
            coordinates.append(mesh.call_args_list[0].args[1])
        self.assertLess(coordinates[1][0], coordinates[0][0])
        self.assertLess(coordinates[1][-1], coordinates[0][-1])
