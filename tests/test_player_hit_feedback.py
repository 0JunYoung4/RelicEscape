"""Damage geometry stays anchored, deterministic, and valid through its life."""

from ctypes import cast, POINTER
from math import isfinite
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pico2d import pico2d as pico

from player_hit_feedback import PlayerHitFeedback, TUNING


class PlayerHitFeedbackTests(unittest.TestCase):
    def setUp(self):
        dimensions = patch.object(pico, "canvas_height", 540, create=True)
        dimensions.start()
        self.addCleanup(dimensions.stop)
        renderer = patch.object(pico, "renderer", None, create=True)
        renderer.start()
        self.addCleanup(renderer.stop)

    def camera(self, *, x=0, y=0, zoom=.5):
        return SimpleNamespace(zoom=zoom, world_to_screen=lambda wx, wy: ((wx - x) * zoom, (wy - y) * zoom))

    def test_mesh_is_finite_indexed_and_fades_out_without_negative_alpha(self):
        for age in (0, .001, TUNING.effect_duration * .249, TUNING.effect_duration * .5,
                    TUNING.effect_duration - .00001):
            with self.subTest(age=age):
                vertices, indices = PlayerHitFeedback(30, 40, 1, age).build_geometry(self.camera())
                if not vertices:
                    # Rounded near-zero alpha may finish before the final tick.
                    self.assertGreater(age, TUNING.effect_duration * .99)
                    continue
                self.assertEqual(len(indices) % 3, 0)
                self.assertTrue(all(0 <= index < len(vertices) for index in indices))
                self.assertTrue(all(isfinite(vertex.position.x) and isfinite(vertex.position.y)
                                    for vertex in vertices))
                self.assertTrue(all(0 < vertex.color.a <= 255 for vertex in vertices))
        for age in (-.001, TUNING.effect_duration, TUNING.effect_duration * 2):
            self.assertEqual(PlayerHitFeedback(0, 0, 1, age).build_geometry(self.camera()), ([], []))

    def test_recoil_direction_mirrors_the_effect_around_the_world_contact(self):
        camera = self.camera(x=15, y=-50)
        origin_x, origin_y = 300, 70
        left, left_indices = PlayerHitFeedback(origin_x, origin_y, -1, .04).build_geometry(camera)
        right, right_indices = PlayerHitFeedback(origin_x, origin_y, 1, .04).build_geometry(camera)
        self.assertEqual(left_indices, right_indices)
        screen_x, _ = camera.world_to_screen(origin_x, origin_y)
        for first, second in zip(left, right):
            self.assertAlmostEqual(first.position.x + second.position.x, screen_x * 2, places=4)
            self.assertEqual(first.position.y, second.position.y)
            self.assertEqual(bytes(first.color), bytes(second.color))

    def test_camera_motion_and_zoom_use_world_coordinates_and_repeated_frames_match(self):
        effect = PlayerHitFeedback(300, 70, 1, .03)
        first, indices = effect.build_geometry(self.camera())
        repeated, repeated_indices = effect.build_geometry(self.camera())
        self.assertEqual(indices, repeated_indices)
        self.assertEqual(b"".join(bytes(vertex) for vertex in first),
                         b"".join(bytes(vertex) for vertex in repeated))
        moved, _ = effect.build_geometry(self.camera(x=20, y=40))
        zoomed, _ = effect.build_geometry(self.camera(zoom=1))
        for original, shifted, bigger in zip(first, moved, zoomed):
            self.assertAlmostEqual(shifted.position.x, original.position.x - 10, places=4)
            self.assertAlmostEqual(shifted.position.y, original.position.y + 20, places=4)
            self.assertAlmostEqual(bigger.position.x, original.position.x * 2, places=4)
            self.assertAlmostEqual(bigger.position.y - pico.canvas_height,
                                   (original.position.y - pico.canvas_height) * 2, delta=.0001)

    def test_draw_restores_blend_mode_even_if_geometry_submission_raises(self):
        def read_blend(renderer, result):
            cast(result, POINTER(pico.SDL_BlendMode))[0] = pico.SDL_BLENDMODE_ADD

        with patch.object(pico, "SDL_GetRenderDrawBlendMode", side_effect=read_blend), \
             patch.object(pico, "SDL_SetRenderDrawBlendMode") as set_blend, \
             patch.object(pico, "SDL_RenderGeometry", side_effect=RuntimeError("submit failed")):
            with self.assertRaisesRegex(RuntimeError, "submit failed"):
                PlayerHitFeedback(0, 0, 1).draw(self.camera())
        self.assertEqual(set_blend.call_count, 2)
        self.assertEqual(set_blend.call_args_list[0].args[1], pico.SDL_BLENDMODE_BLEND)
        self.assertEqual(set_blend.call_args_list[1].args[1].value, pico.SDL_BLENDMODE_ADD)


if __name__ == "__main__":
    unittest.main()
