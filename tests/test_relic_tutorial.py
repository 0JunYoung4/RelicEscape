"""The acquisition card consumes early dismissals and fades over a frozen frame."""

from ctypes import byref, c_float, c_ubyte
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from game_config import ConfigError, GAMEPLAY_PATH, RelicTutorialTuning, load_gameplay, read_config
from relic_tutorial import RelicTutorial


class RelicTutorialStateTests(unittest.TestCase):
    def test_early_press_is_discarded_and_full_read_time_precedes_dismissal(self):
        tutorial = RelicTutorial()
        self.assertFalse(tutorial.active)
        self.assertTrue(tutorial.start())
        self.assertFalse(tutorial.start())
        self.assertEqual(tutorial.alpha, 0)
        tutorial.update(tutorial.config.fade_in_seconds / 2, dismiss_pressed=True)
        self.assertAlmostEqual(tutorial.alpha, .5)
        self.assertFalse(tutorial.can_dismiss)
        tutorial.update(tutorial.config.fade_in_seconds / 2)
        self.assertEqual(tutorial.phase, "reading")
        self.assertEqual(tutorial.alpha, 1)
        tutorial.update(tutorial.config.minimum_read_seconds, dismiss_pressed=True)
        self.assertTrue(tutorial.can_dismiss)
        tutorial.update(10)
        self.assertTrue(tutorial.can_dismiss, "an early X must not close the card later")
        tutorial.update(10, dismiss_pressed=True)
        self.assertEqual(tutorial.phase, "fade_out")
        self.assertEqual(tutorial.alpha, 1, "time before a fresh X must not skip its fade")
        tutorial.update(tutorial.config.fade_out_seconds / 2)
        self.assertAlmostEqual(tutorial.alpha, .5)
        self.assertTrue(tutorial.active)
        tutorial.update(tutorial.config.fade_out_seconds / 2)
        self.assertFalse(tutorial.active)
        self.assertEqual(tutorial.alpha, 0)

    def test_fade_and_minimum_read_timing_match_across_frame_rates(self):
        for fps in (30, 60, 144):
            with self.subTest(fps=fps):
                tutorial = RelicTutorial()
                tutorial.start()
                frames = 0
                while not tutorial.can_dismiss:
                    tutorial.update(1 / fps)
                    frames += 1
                expected = tutorial.config.fade_in_seconds + tutorial.config.minimum_read_seconds
                self.assertGreaterEqual(frames / fps + 1e-9, expected)
                self.assertLess(frames / fps, expected + 1 / fps)
                tutorial.update(0, dismiss_pressed=True)
                frames = 0
                while tutorial.active:
                    tutorial.update(1 / fps)
                    frames += 1
                self.assertGreaterEqual(frames / fps + 1e-9, tutorial.config.fade_out_seconds)
                self.assertLess(frames / fps, tutorial.config.fade_out_seconds + 1 / fps)

    def test_reset_drops_progress_and_art_is_not_loaded_until_drawing(self):
        tutorial = RelicTutorial()
        tutorial.start()
        tutorial.update(100, dismiss_pressed=True)
        self.assertTrue(tutorial.can_dismiss)
        self.assertIsNone(tutorial._image)
        self.assertIsNone(tutorial._hint)
        tutorial.reset()
        tutorial.update(100, dismiss_pressed=True)
        self.assertEqual((tutorial.phase, tutorial.alpha), ("hidden", 0))
        self.assertTrue(tutorial.start())
        self.assertEqual(tutorial.alpha, 0)


class RelicTutorialConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "gameplay.json"
        self.data = read_config(GAMEPLAY_PATH)

    def load(self):
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
        return load_gameplay(self.path).relic_tutorial

    def test_existing_and_partial_configs_keep_tutorial_defaults(self):
        del self.data["relic_tutorial"]
        self.assertEqual(self.load(), RelicTutorialTuning())
        self.data["relic_tutorial"] = {"minimum_read_seconds": 2.4}
        config = self.load()
        self.assertEqual(config.minimum_read_seconds, 2.4)
        self.assertEqual(config.fade_in_seconds, RelicTutorialTuning().fade_in_seconds)
        self.assertEqual(config.fade_out_seconds, RelicTutorialTuning().fade_out_seconds)

    def test_invalid_timing_or_misspelled_field_is_rejected(self):
        for field in ("fade_in_seconds", "minimum_read_seconds", "fade_out_seconds"):
            for value in (0, -1, True, "1", float("nan"), float("inf")):
                with self.subTest(field=field, value=value):
                    self.data["relic_tutorial"] = {field: value}
                    with self.assertRaisesRegex(ConfigError, "relic_tutorial"):
                        self.load()
        self.data["relic_tutorial"] = {"fadein_seconds": 1}
        with self.assertRaisesRegex(ConfigError, "fadein_seconds"):
            self.load()


class RelicTutorialRenderTests(unittest.TestCase):
    def test_physical_capture_keeps_all_corners_with_logical_scaling_and_letterboxes(self):
        colors = ((220, 30, 40), (40, 210, 50), (50, 60, 230), (210, 220, 40))
        for size, viewport in (((1280, 720), (0, 0, 1280, 720)),
                               ((1280, 800), (0, 40, 1280, 720))):
            with self.subTest(size=size):
                pico.open_canvas(960, 540)
                tutorial = RelicTutorial()
                try:
                    pico.SDL_RenderSetLogicalSize(pico.renderer, 960, 540)
                    pico.SDL_SetWindowSize(pico.window, *size)
                    pico.SDL_PumpEvents()

                    def clear():
                        pico.SDL_SetRenderDrawColor(pico.renderer, 25, 35, 45, 255)
                        pico.SDL_RenderClear(pico.renderer)

                    def corners(bounds):
                        x, y, w, h = bounds
                        result = []
                        for px, py in ((x + 8, y + 8), (x + w - 9, y + 8),
                                       (x + 8, y + h - 9), (x + w - 9, y + h - 9)):
                            pixel = (c_ubyte * 4)()
                            self.assertEqual(pico.SDL_RenderReadPixels(
                                pico.renderer, pico.SDL_Rect(px, py, 1, 1),
                                pico.SDL_PIXELFORMAT_RGBA32, pixel, 4), 0)
                            result.append(tuple(pixel[:3]))
                        return tuple(result)

                    clear()
                    for color, (x, y) in zip(colors, ((0, 0), (912, 0), (0, 492), (912, 492))):
                        pico.SDL_SetRenderDrawColor(pico.renderer, *color, 255)
                        pico.SDL_RenderFillRect(pico.renderer, pico.SDL_Rect(x, y, 48, 48))
                    self.assertEqual(corners(viewport), colors)
                    scale_x, scale_y = c_float(), c_float()
                    pico.SDL_RenderGetScale(pico.renderer, byref(scale_x), byref(scale_y))
                    tutorial.start()
                    tutorial.draw(960, 540)
                    self.assertEqual((tutorial._snapshot.w, tutorial._snapshot.h), (1280, 720))
                    restored_x, restored_y = c_float(), c_float()
                    pico.SDL_RenderGetScale(pico.renderer, byref(restored_x), byref(restored_y))
                    self.assertEqual((restored_x.value, restored_y.value), (scale_x.value, scale_y.value))
                    clear()
                    tutorial.draw(960, 540)
                    self.assertEqual(corners(viewport), colors)
                    # Changing window size while paused must retain the logical view.
                    pico.SDL_SetWindowSize(pico.window, 800, 600)
                    pico.SDL_PumpEvents()
                    clear()
                    tutorial.draw(960, 540)
                    self.assertEqual(corners((0, 75, 800, 450)), colors)
                finally:
                    tutorial.close()
                    pico.close_canvas()

    def test_card_fades_once_over_a_snapshot_and_restores_it_on_the_closing_frame(self):
        pico.open_canvas(960, 540)
        tutorial = RelicTutorial()
        try:
            def clear(color):
                pico.SDL_SetRenderDrawColor(pico.renderer, *color, 255)
                pico.SDL_RenderClear(pico.renderer)

            def corner():
                pixel = (c_ubyte * 4)()
                self.assertEqual(pico.SDL_RenderReadPixels(
                    pico.renderer, pico.SDL_Rect(0, 0, 1, 1), pico.SDL_PIXELFORMAT_RGBA32, pixel, 4), 0)
                return tuple(pixel[:3])

            original = (100, 160, 200)
            clear(original)
            tutorial.start()
            tutorial.draw(960, 540)
            self.assertEqual(corner(), original)
            tutorial.update(tutorial.config.fade_in_seconds / 2)
            clear((240, 20, 10))
            tutorial.draw(960, 540)
            self.assertEqual(corner(), (50, 80, 100))
            clear((20, 240, 10))
            tutorial.draw(960, 540)
            self.assertEqual(corner(), (50, 80, 100), "redrawing must not accumulate darkening")
            alpha = c_ubyte()
            pico.SDL_GetTextureAlphaMod(tutorial._image.texture, byref(alpha))
            self.assertEqual(alpha.value, 255)
            tutorial.update(tutorial.config.fade_in_seconds + tutorial.config.minimum_read_seconds)
            pico.SDL_ClearError()
            tutorial.draw(960, 540)
            self.assertEqual(corner(), (0, 0, 0))
            self.assertIsNotNone(tutorial._hint)
            self.assertFalse(pico.SDL_GetError())
            tutorial.update(0, dismiss_pressed=True)
            tutorial.update(tutorial.config.fade_out_seconds)
            clear((240, 20, 10))
            tutorial.draw(960, 540)
            self.assertEqual(corner(), original)
            self.assertIsNone(tutorial._snapshot)
            clear((20, 240, 10))
            tutorial.draw(960, 540)
            self.assertEqual(corner(), (20, 240, 10), "hidden cards must stop overwriting gameplay")
        finally:
            tutorial.close()
            pico.close_canvas()


if __name__ == "__main__":
    unittest.main()
