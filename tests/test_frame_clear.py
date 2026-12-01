"""Keep physical letterboxes black in every production scene and menu."""

from ctypes import byref, c_float, c_ubyte
import gc
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
import opening_cave
from lower_caves import LowerCaves
from relic_tutorial import RelicTutorial
from save_menu import SaveMenuArt, SaveMenuController, run_save_menu


OUTPUTS = (
    ((1280, 800), ((640, 0), (640, 39), (640, 760), (640, 799))),
    ((800, 600), ((400, 0), (400, 74), (400, 525), (400, 599))),
    ((1440, 720), ((0, 360), (79, 360), (1360, 360), (1439, 360))),
)


class FrameClearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        cls.cave = opening_cave.OpeningCave(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        cls.rooms = LowerCaves(cls.cave)
        cls.player = main.Player(*opening_cave.SPAWN[:2], opening_cave.WORLD_WIDTH)
        cls.camera = main.Camera(main.SCREEN_WIDTH, opening_cave.WORLD_WIDTH)

    @classmethod
    def tearDownClass(cls):
        del cls.cave, cls.rooms, cls.player, cls.camera
        gc.collect()
        pico.close_canvas()

    def poison_output(self, size):
        pico.SDL_SetWindowSize(pico.window, *size)
        pico.SDL_PumpEvents()
        pico.SDL_RenderSetLogicalSize(pico.renderer, main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        pico.SDL_SetRenderDrawColor(pico.renderer, 255, 255, 255, 255)
        pico.SDL_RenderClear(pico.renderer)

    def assert_black_bars(self, samples):
        scale_x, scale_y = c_float(), c_float()
        pico.SDL_RenderGetScale(pico.renderer, byref(scale_x), byref(scale_y))
        viewport = pico.SDL_Rect()
        try:
            # ReadPixels is clipped to the viewport; read physical output coordinates.
            pico.SDL_RenderSetScale(pico.renderer, 1, 1)
            pico.SDL_RenderGetViewport(pico.renderer, byref(viewport))
            pico.SDL_RenderSetViewport(pico.renderer, None)
            for x, y in samples:
                pixel = (c_ubyte * 4)()
                self.assertEqual(pico.SDL_RenderReadPixels(
                    pico.renderer, pico.SDL_Rect(x, y, 1, 1),
                    pico.SDL_PIXELFORMAT_RGBA32, pixel, 4), 0, pico.SDL_GetError())
                self.assertEqual(tuple(pixel[:3]), (0, 0, 0), (x, y))
        finally:
            pico.SDL_RenderSetViewport(pico.renderer, viewport)
            pico.SDL_RenderSetScale(pico.renderer, scale_x.value, scale_y.value)

    def assert_scene_clears(self, draw):
        for size, samples in OUTPUTS:
            with self.subTest(size=size):
                self.poison_output(size)
                draw()
                self.assert_black_bars(samples)

    def test_opening_descent_and_test_room_clear_old_output(self):
        camera, player = self.camera, self.player
        camera.zoom = camera.normal_zoom
        camera.x = 0
        camera.y = opening_cave.GROUND_Y - main.CAVE_FLOOR_SCREEN_Y / camera.zoom
        self.assert_scene_clears(lambda: self.cave.draw(camera))
        player.y = opening_cave.SHAFT_TOP - 1500
        self.assert_scene_clears(lambda: self.cave.draw_descent(camera, player))
        self.assert_scene_clears(lambda: main.draw_scene(player, camera))

    def test_every_lower_room_clears_old_output(self):
        for room in ("landing", "gallery", "combat", "route_a", "route_b", "route_c",
                     "bridge_approach", "right_bridge"):
            with self.subTest(room=room):
                self.rooms.room = room
                self.rooms.enter(self.player, self.camera)

                def draw():
                    self.rooms.draw(self.camera)
                    self.rooms.draw_foreground(self.camera)

                self.assert_scene_clears(draw)

    def test_map2_ascent_clears_old_output(self):
        stage = self.rooms.prepare_ascent()
        stage.enter(self.player, self.camera)
        health, travel = main.Health(stage.spawn_pose), main.RelicTravel()
        relic = pico.load_image(str(main.RELIC_IMAGE))
        self.assert_scene_clears(lambda: stage.draw(
            self.player, self.camera, health, travel, relic, 0))

    def test_save_menu_and_confirmation_clear_old_output(self):
        art = SaveMenuArt()
        try:
            menu = SaveMenuController([{"slot": 1, "status": "ready"}])
            self.assert_scene_clears(lambda: art.draw(menu))
            menu.activate("new")
            self.assert_scene_clears(lambda: art.draw(menu))
        finally:
            art.close()

    def test_title_clears_old_output_before_presenting(self):
        for size, samples in OUTPUTS:
            with self.subTest(size=size):
                self.poison_output(size)
                with patch.object(main, "poll_events", side_effect=[[], [pico.Event(pico.SDL_QUIT)]]), \
                        patch.object(main, "sleep"), \
                        patch.object(pico, "update_canvas", side_effect=lambda: self.assert_black_bars(samples)) as present:
                    self.assertIsNone(main.run_title(False))
                    present.assert_called_once()

    def test_loading_progress_clears_old_output(self):
        with patch.object(main, "poll_events", return_value=[]), patch.object(pico, "update_canvas"):
            for completed in (0, 1, 5):
                with self.subTest(completed=completed):
                    self.assert_scene_clears(lambda: main.show_loading_progress(completed, 5))

    def test_save_menu_loop_clears_before_presenting(self):
        store = SimpleNamespace(list_slots=lambda: [])
        for size, samples in OUTPUTS:
            with self.subTest(size=size):
                self.poison_output(size)
                with patch("save_menu.poll_events", side_effect=[[], [pico.Event(pico.SDL_QUIT)]]), \
                        patch("save_menu.sleep"), \
                        patch.object(pico, "update_canvas", side_effect=lambda: self.assert_black_bars(samples)) as present:
                    self.assertEqual(run_save_menu(False, store).action, "quit")
                    present.assert_called_once()

    def test_hud_blackout_and_tutorial_preserve_bars_until_presentation(self):
        for size, samples in OUTPUTS:
            for state in ("hud", "blackout", "tutorial"):
                with self.subTest(size=size, state=state):
                    self.poison_output(size)
                    self.cave.draw(self.camera)
                    health = main.Health(opening_cave.SPAWN)
                    tutorial = RelicTutorial()
                    try:
                        if state == "blackout":
                            health.current, health.hit_at = 0, 0
                        elif state == "tutorial":
                            tutorial.start()
                            tutorial.update(tutorial.config.fade_in_seconds + 1)
                        with patch.object(main, "sleep"), \
                                patch.object(pico, "update_canvas", side_effect=lambda: self.assert_black_bars(samples)) as present:
                            main.present_cave_frame(health, None, 0, now=.5, overlay=tutorial)
                            present.assert_called_once()
                    finally:
                        tutorial.close()


if __name__ == "__main__":
    unittest.main()
