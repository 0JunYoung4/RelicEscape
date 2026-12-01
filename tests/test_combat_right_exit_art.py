"""Keep the combat right wall solid when the central descent opens."""

import gc
import os
import unittest
from ctypes import byref, c_ubyte

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico
from combat_scenery import CombatScenery
from lower_caves import COMBAT_CEILING_Y, COMBAT_EXIT_LEFT, COMBAT_EXIT_RIGHT, COMBAT_PLATFORMS
from main import Camera


class CombatRightExitArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)
        cls.scenery = CombatScenery(960, 540)

    @classmethod
    def tearDownClass(cls):
        del cls.scenery
        gc.collect()
        pico.close_canvas()

    def setUp(self):
        pico.SDL_RenderSetClipRect(pico.renderer, None)
        self.camera = Camera(960, 1920, zoom=.8, y=-180)
        self.camera.follow(1800)

    def pixels(self):
        raw = (c_ubyte * (960 * 540 * 4))()
        self.assertEqual(pico.SDL_RenderReadPixels(pico.renderer, None,
                         pico.SDL_PIXELFORMAT_RGBA32, raw, 960 * 4), 0)
        return bytes(raw)

    def draw_terrain(self, broken):
        self.scenery.draw_terrain(self.camera, COMBAT_PLATFORMS, COMBAT_EXIT_LEFT,
                                  COMBAT_EXIT_RIGHT, COMBAT_CEILING_Y, broken=broken)

    def test_opening_the_central_floor_keeps_the_solid_right_wall(self):
        def render(opened):
            pico.SDL_SetRenderDrawColor(pico.renderer, 25, 45, 55, 255)
            pico.SDL_RenderClear(pico.renderer)
            self.draw_terrain(opened)
            return self.pixels()

        closed, opened = render(False), render(True)
        for y in range(310, 350):
            start = (y * 960 + 880) * 4
            self.assertEqual(closed[start:start + 60 * 4], opened[start:start + 60 * 4])
        offset = (330 * 960 + 900) * 4
        self.assertNotEqual(opened[offset:offset + 3], bytes((25, 45, 55)))

    def test_terrain_keeps_the_existing_renderer_clip(self):
        before = pico.SDL_Rect(60, 30, 860, 450)
        pico.SDL_RenderSetClipRect(pico.renderer, byref(before))
        self.draw_terrain(True)
        after = pico.SDL_Rect()
        pico.SDL_RenderGetClipRect(pico.renderer, byref(after))
        self.assertTrue(pico.SDL_RenderIsClipEnabled(pico.renderer))
        self.assertEqual((after.x, after.y, after.w, after.h),
                         (before.x, before.y, before.w, before.h))


if __name__ == "__main__":
    unittest.main()
