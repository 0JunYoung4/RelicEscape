"""Exercise gallery depth in SDL while preserving the first relic's gameplay."""

import ctypes
import gc
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from lower_caves import (AIR_PLATFORM, GALLERY_CEILING_Y, GALLERY_TERRAIN,
                         GALLERY_WIDTH, PICKUP_TIME, PILLAR, RELIC_X, RELIC_Y,
                         LowerCaves)
from main import Camera
from moss_art import MossCaveArt
from player import Player
from relic_shrine import RelicShrine


class RelicGalleryDepthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)
        cls.art = MossCaveArt(960, 540)
        cls.shrine = RelicShrine(540)

    @classmethod
    def tearDownClass(cls):
        del cls.art, cls.shrine
        gc.collect()
        pico.close_canvas()

    def setUp(self):
        pico.SDL_RenderSetClipRect(pico.renderer, None)
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        self.room = LowerCaves.__new__(LowerCaves)
        self.room.room, self.room.has_relic = "gallery", False
        self.room.art, self.room.shrine = self.art, self.shrine
        self.room.cave = SimpleNamespace(width=960, height=540)
        self.room.pillbugs = []
        self.room.passage_time = self.room.pickup_time = None
        self.room.gallery_elapsed = 1.25
        self.scenery = self.art.gallery_scenery(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X)
        self.camera = Camera(960, GALLERY_WIDTH, zoom=.5, y=-216)
        # Freeze the legacy motes and shrine pulse as well as the new atmosphere.
        for target, clock in (("moss_art.perf_counter", self.art.started + 1.25),
                              ("relic_shrine.perf_counter", self.shrine.started + 1.25)):
            mocked_clock = patch(target, return_value=clock)
            mocked_clock.start()
            self.addCleanup(mocked_clock.stop)

    def tearDown(self):
        pico.SDL_RenderSetClipRect(pico.renderer, None)
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        del self.room, self.scenery, self.camera

    def set_view(self, left, zoom=.5):
        self.camera.x, self.camera.zoom = left, zoom
        self.camera.y = -108 / zoom

    def clear(self, color=(0, 0, 0)):
        pico.SDL_SetRenderDrawColor(pico.renderer, *color, 255)
        pico.SDL_RenderClear(pico.renderer)

    def pixels(self, rect=None):
        width, height = (960, 540) if rect is None else rect[2:]
        pixels = (ctypes.c_ubyte * (width * height * 4))()
        source = None if rect is None else pico.SDL_Rect(*rect)
        result = pico.SDL_RenderReadPixels(
            pico.renderer, source, pico.SDL_PIXELFORMAT_RGBA32, pixels, width * 4,
        )
        self.assertEqual(result, 0, pico.SDL_GetError())
        return bytes(pixels)

    def render_room(self):
        self.clear()
        pico.SDL_ClearError()
        self.room.draw(self.camera)
        self.room.draw_foreground(self.camera)
        self.assertEqual(pico.SDL_GetError(), b"")
        return self.pixels()

    def test_camera_round_trip_and_zoom_preserve_the_gallery_composition(self):
        self.set_view(0)
        before = (self.camera.x, self.camera.y, self.camera.zoom)
        entry = self.render_room()
        self.assertEqual((self.camera.x, self.camera.y, self.camera.zoom), before)
        for left, zoom in ((2280, .5), (4560, .5), (3500, .8), (0, .4)):
            self.set_view(left, zoom)
            self.render_room()
        self.set_view(0)
        self.assertEqual(self.render_room(), entry)

    def test_far_layer_has_no_exposed_edges_across_the_gallery_and_zoom_range(self):
        for zoom in (.4, .5, .8):
            last = GALLERY_WIDTH - 960 / zoom
            for left in (0, last / 2, last):
                with self.subTest(left=left, zoom=zoom):
                    self.set_view(left, zoom)
                    self.clear()
                    self.scenery.draw_far(self.camera)
                    for x in (1, 240, 480, 720, 958):
                        self.assertGreater(sum(self.pixels((x, 300, 1, 1))[:3]), 0)

    def test_gallery_passes_preserve_the_callers_clip_and_blend(self):
        self.set_view(4400)
        expected_camera = (self.camera.x, self.camera.y, self.camera.zoom)
        clip = pico.SDL_Rect(170, 90, 480, 360)
        for draw in (
            lambda: self.scenery.draw_far(self.camera),
            lambda: self.scenery.draw_backlight(self.camera, elapsed=1.25),
            lambda: self.scenery.draw_midground(self.camera, elapsed=1.25),
            lambda: self.scenery.draw_foreground(self.camera),
            lambda: self.scenery.draw_background(self.camera, elapsed=1.25),
        ):
            pico.SDL_RenderSetClipRect(pico.renderer, ctypes.byref(clip))
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
            draw()
            actual, blend = pico.SDL_Rect(), pico.SDL_BlendMode()
            pico.SDL_RenderGetClipRect(pico.renderer, ctypes.byref(actual))
            pico.SDL_GetRenderDrawBlendMode(pico.renderer, ctypes.byref(blend))
            self.assertTrue(pico.SDL_RenderIsClipEnabled(pico.renderer))
            self.assertEqual((actual.x, actual.y, actual.w, actual.h), (170, 90, 480, 360))
            self.assertEqual(blend.value, pico.SDL_BLENDMODE_ADD)
            self.assertEqual((self.camera.x, self.camera.y, self.camera.zoom), expected_camera)

    def test_foreground_remains_readable_and_shaded_in_the_rear_light(self):
        self.set_view(4400)

        def foreground_over(color):
            self.clear(color)
            self.scenery.draw_foreground(self.camera)
            return self.pixels()

        dark = foreground_over((0, 0, 0))
        white = foreground_over((255, 255, 255))
        body = [index for index in range(0, len(dark), 4)
                if max(dark[index:index + 3]) > 0
                and max(abs(white[index + channel] - dark[index + channel])
                        for channel in range(3)) <= 3]
        self.assertGreater(len(body), 200)
        values = sorted(max(dark[index:index + 3]) for index in body)
        self.assertGreaterEqual(values[len(values) * 95 // 100], 10)
        self.assertLess(values[len(values) // 2], 60)
        self.clear()
        self.scenery.draw_background(self.camera, elapsed=1.25)
        self.scenery.draw_foreground(self.camera)
        backlit = self.pixels()
        self.assertLessEqual(max(abs(backlit[index + channel] - dark[index + channel])
                                 for index in body for channel in range(3)), 4)

    def test_collected_backlight_quiets_down_without_disappearing(self):
        self.set_view(GALLERY_WIDTH - self.camera.view_width)
        energies = []
        for collected in (False, True):
            self.clear()
            self.scenery.draw_backlight(self.camera, collected=collected, elapsed=1.25)
            data = self.pixels()
            energies.append(sum(value for index, value in enumerate(data) if index % 4 != 3))
        before, after = energies
        self.assertGreater(before, 0)
        self.assertLess(after, before * .85)
        self.assertGreater(after, before * .25)

    def test_relic_pickup_preserves_its_position_timing_and_collision_contract(self):
        self.assertEqual((RELIC_X, RELIC_Y), (5346, 100))
        self.assertEqual(PILLAR, (3240, 0, 3380, 242))
        self.assertEqual(AIR_PLATFORM, (3488, 274, 3744, 364))
        # Room entry resets real enemy/effect state as well as the physics bounds;
        # use the complete room for this gameplay contract rather than the render fixture.
        self.room = LowerCaves(SimpleNamespace(width=960, height=540,
                                              shaft=SimpleNamespace(w=4096)))
        self.room.room = "gallery"
        player = Player(RELIC_X, 0, GALLERY_WIDTH, terrain=GALLERY_TERRAIN)
        self.room.enter(player, self.camera)
        player.recover_at(RELIC_X - 136, 0, 0)
        self.assertIsNone(self.room.target(player))
        player.recover_at(RELIC_X - 135, 0, 0)
        self.assertEqual(self.room.target(player), RELIC_X)
        player.recover_at(RELIC_X - 80, 60, 0)
        self.assertIsNone(self.room.target(player))
        player.recover_at(RELIC_X - 80, 0, 0)
        self.assertEqual(self.room.relic_position(player), (RELIC_X, RELIC_Y))
        geometry = (player.ground_y, player.terrain)
        self.assertEqual(PICKUP_TIME, .32)
        command = dict(direction=1, running=True, jump_pressed=True,
                       jump_held=True, crouching=False, attack_pressed=True)
        self.room.update(player, self.camera, .16, interact=True, **command)
        self.assertFalse(self.room.has_relic)
        self.assertIsNone(self.room.target(player))
        self.assertEqual((player.x, player.y), (RELIC_X - 80, 0))
        self.assertEqual(self.room.relic_position(player), (RELIC_X - 40, 87))
        self.room.update(player, self.camera, .16, interact=False, **command)
        self.assertTrue(self.room.has_relic)
        self.assertIsNone(self.room.relic_position(player))
        self.assertIsNone(self.room.target(player))
        self.assertEqual((player.ground_y, player.terrain), geometry)


if __name__ == "__main__":
    unittest.main()
