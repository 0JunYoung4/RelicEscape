"""Keep the B1 scene's letterboxes dark across display aspect ratios."""

from ctypes import byref, c_float, c_ubyte
import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import B1EncounterStage
from tools.preview_b1_intro import SIZE


class B1DisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(*SIZE)
        cls.addClassCleanup(pico.close_canvas)
        pico.SDL_RenderSetLogicalSize(pico.renderer, *SIZE)
        cls.stage = B1EncounterStage()
        cls.addClassCleanup(cls.stage.close)

    def test_entry_and_roar_clear_letterboxes_on_tall_and_wide_outputs(self):
        for size, samples in (
            ((1280, 800), ((640, 0), (640, 39), (640, 760), (640, 799))),
            ((800, 600), ((400, 0), (400, 74), (400, 525), (400, 599))),
            ((1440, 720), ((0, 360), (79, 360), (1360, 360), (1439, 360))),
        ):
            pico.SDL_SetWindowSize(pico.window, *size)
            pico.SDL_PumpEvents()
            self.stage.reset()
            for state in ("waiting", "roar"):
                with self.subTest(size=size, state=state):
                    if state == "roar":
                        self.stage.start_attack(Attack.ROAR)
                    self.stage.age = 1.4 if state == "roar" else 0
                    pico.SDL_SetRenderDrawColor(pico.renderer, 255, 255, 255, 255)
                    pico.SDL_RenderClear(pico.renderer)
                    self.stage.draw(show_hud=False)
                    scale_x, scale_y = c_float(), c_float()
                    pico.SDL_RenderGetScale(pico.renderer, byref(scale_x), byref(scale_y))
                    viewport = pico.SDL_Rect()
                    try:
                        # ReadPixels clips to the viewport; include the physical bars.
                        pico.SDL_RenderSetScale(pico.renderer, 1, 1)
                        pico.SDL_RenderGetViewport(pico.renderer, byref(viewport))
                        pico.SDL_RenderSetViewport(pico.renderer, None)
                        for x, y in samples:
                            pixel = (c_ubyte * 4)()
                            self.assertEqual(pico.SDL_RenderReadPixels(
                                pico.renderer, pico.SDL_Rect(x, y, 1, 1),
                                pico.SDL_PIXELFORMAT_RGBA32, pixel, 4), 0, pico.SDL_GetError())
                            self.assertEqual(tuple(pixel[:3]), (0, 0, 0), (state, size, x, y))
                    finally:
                        pico.SDL_RenderSetViewport(pico.renderer, viewport)
                        pico.SDL_RenderSetScale(pico.renderer, scale_x.value, scale_y.value)


if __name__ == "__main__":
    unittest.main()
