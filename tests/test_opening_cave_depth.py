"""Check opening-cave depth passes in the real SDL software renderer."""

import ctypes
import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

import main
import opening_cave as cave


class OpeningCaveDepthTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        self.scene = cave.OpeningCave(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.camera = main.Camera(main.SCREEN_WIDTH, cave.WORLD_WIDTH)
        self.set_view(0)

    def set_view(self, left, zoom=main.EXPLORATION_CAMERA_ZOOM):
        self.camera.x = left
        self.camera.zoom = zoom
        self.camera.y = cave.GROUND_Y - main.CAVE_FLOOR_SCREEN_Y / zoom

    def pixels(self, rect=None):
        width = main.SCREEN_WIDTH if rect is None else rect[2]
        height = main.SCREEN_HEIGHT if rect is None else rect[3]
        buffer = (ctypes.c_ubyte * (width * height * 4))()
        source = None if rect is None else pico.SDL_Rect(*rect)
        result = pico.SDL_RenderReadPixels(
            pico.renderer, source, pico.SDL_PIXELFORMAT_RGBA32, buffer, width * 4,
        )
        self.assertEqual(result, 0, pico.SDL_GetError())
        return bytes(buffer)

    def render(self, **kwargs):
        pico.SDL_ClearError()
        self.scene.draw(self.camera, **kwargs)
        self.scene.draw_foreground(self.camera)
        self.assertEqual(pico.SDL_GetError(), b"")
        return self.pixels()

    def test_camera_round_trip_preserves_composition_and_camera_state(self):
        # A different camera/zoom must not accumulate offsets or leave texture state
        # that changes the same stationary view when it is visited again.
        before = (self.camera.x, self.camera.y, self.camera.zoom)
        entry = self.render(elapsed=1.25)
        self.assertEqual((self.camera.x, self.camera.y, self.camera.zoom), before)
        for left, zoom in ((2040, .5), (4080, .5), (0, .65), (3600, .4)):
            self.set_view(left, zoom)
            self.render(elapsed=1.25)
        self.set_view(0)
        self.assertEqual(self.render(elapsed=1.25), entry)

    def test_far_layer_covers_both_camera_limits_at_supported_zooms(self):
        # Inspect the background on its own so terrain cannot hide exposed image
        # edges. The row lies behind the walkable corridor at every tested zoom.
        for zoom in (.4, .5, .65):
            last = cave.WORLD_WIDTH - main.SCREEN_WIDTH / zoom
            for left in (0, last / 2, last):
                with self.subTest(left=left, zoom=zoom):
                    self.set_view(left, zoom)
                    pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, 255)
                    pico.SDL_RenderClear(pico.renderer)
                    self.scene.depth_art.draw_far(self.camera)
                    for x in (1, 240, 480, 720, 958):
                        sample = self.pixels((x, 300, 1, 1))
                        self.assertGreater(sum(sample[:3]), 0)

    def test_fog_motion_stays_behind_solid_floor_and_ceiling(self):
        for left in (0, 2040, 4080):
            with self.subTest(left=left):
                self.set_view(left)
                self.render(elapsed=0)
                floor = self.pixels((0, 440, main.SCREEN_WIDTH, 70))
                ceiling = self.pixels((0, 0, main.SCREEN_WIDTH, 20))
                self.render(elapsed=7.0)
                self.assertEqual(self.pixels((0, 440, main.SCREEN_WIDTH, 70)), floor)
                self.assertEqual(self.pixels((0, 0, main.SCREEN_WIDTH, 20)), ceiling)

    def test_entry_composite_keeps_far_wall_visible_beneath_faded_rune_backdrop(self):
        # The old opaque panorama shares a texture with the anchored rune wall.
        # Its zero-alpha entrance vertices must reveal the new depth layers rather
        # than overwrite them: a standalone far-layer check cannot catch this.
        self.set_view(0)
        self.render(elapsed=1.0)
        shaded = self.pixels((470, 280, 20, 20))
        self.scene.depth_art.far_tint = (255, 255, 255)
        self.render(elapsed=1.0)
        unshaded = self.pixels((470, 280, 20, 20))
        shaded_rgb = sum(value for index, value in enumerate(shaded) if index % 4 != 3)
        unshaded_rgb = sum(value for index, value in enumerate(unshaded) if index % 4 != 3)
        self.assertGreater(unshaded_rgb, shaded_rgb)

    def test_depth_passes_restore_draw_blending_and_leave_camera_untouched(self):
        self.set_view(640)
        before = (self.camera.x, self.camera.y, self.camera.zoom)
        for operation in (
            lambda: self.scene.depth_art.draw_far(self.camera),
            lambda: self.scene.depth_art.draw_fog(self.camera, elapsed=2.0),
            lambda: self.scene.depth_art.draw_midground(self.camera, elapsed=2.0),
            lambda: self.scene.depth_art.draw_near(self.camera),
        ):
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
            operation()
            blend = pico.SDL_BlendMode()
            pico.SDL_GetRenderDrawBlendMode(pico.renderer, ctypes.byref(blend))
            self.assertEqual(blend.value, pico.SDL_BLENDMODE_ADD)
            self.assertEqual((self.camera.x, self.camera.y, self.camera.zoom), before)

    def test_sigil_still_brightens_in_place_during_the_collapse(self):
        self.set_view(4080)
        self.render(elapsed=2.0, collapse_time=.25)
        unlit = self.pixels((790, 170, 160, 240))
        self.render(elapsed=2.0, collapse_time=.25, sigil_light=3.0)
        lit = self.pixels((790, 170, 160, 240))
        unlit_rgb = sum(value for index, value in enumerate(unlit) if index % 4 != 3)
        lit_rgb = sum(value for index, value in enumerate(lit) if index % 4 != 3)
        self.assertGreater(lit_rgb, unlit_rgb)


if __name__ == "__main__":
    unittest.main()
