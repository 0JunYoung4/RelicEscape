"""Keep the cleared side doorway readable without disturbing the room or SDL clip."""

import gc
import os
import unittest
from ctypes import byref, c_ubyte

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico
from combat_scenery import COMBAT_ART, CombatScenery
from main import Camera


class CombatRightExitArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)
        cls.scenery = CombatScenery(960, 540)
        cls.bounds = next(tuple(box) for box in COMBAT_ART["wall_colliders"]
                          if box[0] > cls.scenery.room_width / 2 and box[1] == 0)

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

    def test_open_doorway_reveals_the_passage_and_keeps_the_upper_wall(self):
        def render(opened):
            pico.SDL_SetRenderDrawColor(pico.renderer, 25, 45, 55, 255)
            pico.SDL_RenderClear(pico.renderer)
            if opened:
                self.scenery.draw_right_exit(self.camera, self.bounds)
            else:
                self.scenery.draw_sprite("right-wall", self.camera,
                                          *COMBAT_ART["terrain_origins"]["right-wall"])
            return self.pixels()

        closed, opened = render(False), render(True)
        def pixel(data, x, y):
            offset = (y * 960 + x) * 4
            return data[offset:offset + 3]

        self.assertGreater(max(pixel(opened, 900, 330)), max(pixel(closed, 900, 330)) + 10)
        self.assertEqual(pixel(opened, 900, 100), pixel(closed, 900, 100))

    def test_side_doorway_restores_the_existing_renderer_clip(self):
        before = pico.SDL_Rect(60, 30, 860, 450)
        pico.SDL_RenderSetClipRect(pico.renderer, byref(before))
        self.scenery.draw_right_exit(self.camera, self.bounds)
        after = pico.SDL_Rect()
        pico.SDL_RenderGetClipRect(pico.renderer, byref(after))
        self.assertTrue(pico.SDL_RenderIsClipEnabled(pico.renderer))
        self.assertEqual((after.x, after.y, after.w, after.h),
                         (before.x, before.y, before.w, before.h))


if __name__ == "__main__":
    unittest.main()
