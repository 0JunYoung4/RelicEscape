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
from lower_route_atmosphere import draw_layer
from opening_cave_art import shade_midground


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

    def test_near_stalagmite_body_stays_dark_against_entrance_backlight(self):
        # Infer the solid silhouette from its actual occlusion of a white backing;
        # transparent edges may transmit light, while the rock body must not.
        def draw_over(color):
            pico.SDL_SetRenderDrawColor(pico.renderer, *color, 255)
            pico.SDL_RenderClear(pico.renderer)
            self.scene.depth_art.draw_near(self.camera)
            return self.pixels()

        dark = draw_over((0, 0, 0))
        bright = draw_over((255, 255, 255))
        body = [index for index in range(0, len(dark), 4)
                if 0 < max(dark[index:index + 3])
                and max(abs(bright[index + channel] - dark[index + channel])
                        for channel in range(3)) <= 3]
        self.assertGreater(len(body), 200)
        body_values = sorted(max(dark[index:index + 3]) for index in body)
        self.assertLessEqual(body_values[len(body_values) * 99 // 100], 32)

        pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, 255)
        pico.SDL_RenderClear(pico.renderer)
        self.scene.depth_art.draw_far(self.camera)
        self.scene.depth_art.draw_fog(self.camera, elapsed=2.0)
        self.scene.depth_art.draw_entrance_light(self.camera)
        self.scene.depth_art.draw_near(self.camera)
        backlit = self.pixels()
        self.assertLessEqual(max(abs(backlit[index + channel] - dark[index + channel])
                                 for index in body for channel in range(3)), 4)

    def test_same_midground_rock_receives_less_light_deeper_inside(self):
        # Keep size, UVs and framing identical so authored highlights cannot
        # explain the difference between an exposed and a sheltered rock face.
        def draw_at(world_x):
            self.set_view(world_x - 200)
            pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, 255)
            pico.SDL_RenderClear(pico.renderer)
            draw_layer(self.scene.depth_art.rock, self.camera,
                       (world_x, 380, world_x + 400, 980), shade=shade_midground)
            return self.pixels((100, 130, 200, 300))

        exposed = draw_at(240)
        sheltered = draw_at(3300)
        exposed_rgb = sum(value for index, value in enumerate(exposed) if index % 4 != 3)
        sheltered_rgb = sum(value for index, value in enumerate(sheltered) if index % 4 != 3)
        self.assertGreater(sheltered_rgb, 0)
        self.assertGreater(exposed_rgb, sheltered_rgb * 1.10)

    def test_sigil_still_brightens_in_place_during_the_collapse(self):
        self.set_view(4080)
        self.render(elapsed=2.0, collapse_time=.25)
        unlit = self.pixels((790, 170, 160, 240))
        self.render(elapsed=2.0, collapse_time=.25, sigil_light=3.0)
        lit = self.pixels((790, 170, 160, 240))
        unlit_rgb = sum(value for index, value in enumerate(unlit) if index % 4 != 3)
        lit_rgb = sum(value for index, value in enumerate(lit) if index % 4 != 3)
        self.assertGreater(lit_rgb, unlit_rgb)

    def test_collapsed_gap_is_not_covered_by_the_neighboring_floor_mesh(self):
        self.set_view(4080)
        center_x = (cave.PIT_LEFT + cave.END_WALL_X) / 2
        sx, sy = self.camera.world_to_screen(center_x, cave.GROUND_Y - 24)
        rect = (round(sx) - 8, main.SCREEN_HEIGHT - round(sy) - 8, 16, 16)
        self.render(elapsed=2.0)
        solid = self.pixels(rect)
        # At this point every breakaway slab has fallen below the camera. The
        # neighboring floor's clipped texture must not bridge the open shaft.
        self.render(elapsed=2.0, collapse_time=1.0)
        gap = self.pixels(rect)
        solid_rgb = sum(value for index, value in enumerate(solid) if index % 4 != 3)
        gap_rgb = sum(value for index, value in enumerate(gap) if index % 4 != 3)
        self.assertGreater(solid_rgb, 16 * 16 * 3)
        self.assertLess(gap_rgb, solid_rgb * .20)


if __name__ == "__main__":
    unittest.main()
