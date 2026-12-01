"""Verify the test room's damage and restart through its normal frame loop."""

import os
import unittest
from ctypes import byref, c_uint32
from itertools import count
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

import main
from crystal_projectile import DAMAGE as CRYSTAL_DAMAGE
from game_config import GAMEPLAY
from health import CONTACT_DAMAGE, HIT_FLASH_DURATION, PLAYER_HIT, SPIKE_HEIGHT, Health, SpikeBed
from launcher import FLIGHT_RADIUS, RelicFlight
from pico2d import pico2d as pico
from player import Player


class HealthTests(unittest.TestCase):
    def test_hud_keeps_ten_slots_and_empties_them_from_the_right(self):
        for damage, lost_cells in (
            (0, 0),
            (CONTACT_DAMAGE, 1),
            (CRYSTAL_DAMAGE, 1),
            (GAMEPLAY.shield.bash_damage, 1),
            (GAMEPLAY.boss.claw_damage, 2),
            (GAMEPLAY.boss.jump_damage, 2),
            (GAMEPLAY.rockfall.rock_damage, 2),
        ):
            with self.subTest(damage=damage, lost_cells=lost_cells):
                health = Health(main.TEST_SPAWN, relic_fragments=1)
                if damage:
                    self.assertTrue(health.take_enemy_hit((0, 0), 0, damage))
                with patch.object(pico, "load_image") as load_image:
                    health.draw_hud(main.SCREEN_HEIGHT, 0)
                vessel, *cells = load_image.return_value.clip_draw.call_args_list
                self.assertGreater(vessel.args[0], 0)
                self.assertEqual(len(cells), 10)
                self.assertEqual([cell.args[0] != 0 for cell in cells],
                                 [False] * (10 - lost_cells) + [True] * lost_cells)

    def test_spike_feedback_uses_the_overlap_and_fades_independently_of_recovery(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        spike = SpikeBed(100, 260, main.GROUND_Y)
        camera = main.Camera(main.SCREEN_WIDTH, main.WORLD_WIDTH, 1)
        player = Mock()

        for left, right, contact_x in ((65, 105, 102.5), (255, 295, 257.5)):
            with self.subTest(contact_x=contact_x):
                health = Health(main.TEST_SPAWN)
                player.get_hitbox.return_value = left, spike.y, right, spike.y + 140
                self.assertTrue(health.check_spikes(player, (spike,), 0))
                self.assertEqual(health.hit_position, (contact_x, spike.y + SPIKE_HEIGHT))

                with patch.object(pico, "SDL_RenderGeometry") as draw:
                    health.draw_hit(camera, HIT_FLASH_DURATION / 2)
                    draw.assert_called_once()
                    self.assertIsNotNone(health.hit_tint(HIT_FLASH_DURATION / 2))
                    draw.reset_mock()
                    health.draw_hit(camera, PLAYER_HIT.effect_duration)
                    draw.assert_not_called()
                    self.assertIsNone(health.hit_tint(HIT_FLASH_DURATION))

    def test_player_and_relic_land_on_the_lowered_spike_floor(self):
        spike = main.TEST_SPIKE_BED
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        player = Player(
            main.TEST_SPAWN[0], spike.y, main.WORLD_WIDTH, main.TEST_TERRAIN, spawn_y=main.GROUND_Y,
        )
        for x, floor_y in (
            (spike.left - FLIGHT_RADIUS, main.GROUND_Y),
            ((spike.left + spike.right) / 2, spike.y),
            (spike.right + FLIGHT_RADIUS, main.GROUND_Y),
        ):
            with self.subTest(x=x):
                self.assertTrue(player.teleport_to(x, main.GROUND_Y + 80, 0))
                flight = RelicFlight(x, main.GROUND_Y + 80, 0, 0)
                for _ in range(60):
                    player.update(0, False, 1 / 60)
                    flight.update(1 / 60, player.terrain, player.ground_y, main.WORLD_WIDTH)
                self.assertTrue(player.grounded)
                self.assertEqual(player.y, floor_y)
                self.assertTrue(flight.landed)
                self.assertEqual(flight.y, floor_y + FLIGHT_RADIUS)

    def test_spike_return_and_restart_happen_under_a_black_screen(self):
        spike = main.TEST_SPIKES[0]
        safe_x = spike.left - 150
        player = None
        frames = []
        visible = {}
        event_frame = count()

        def create_player(*args, **kwargs):
            nonlocal player
            player = Player(*args, **kwargs)
            return player

        def read_events():
            frame = next(event_frame)
            if frame == 201:
                return [pico.Event(pico.SDL_QUIT)]
            if frame == 0:
                player.teleport_to(safe_x, main.GROUND_Y, 0.0)
            if frame in (1, 37, 73, 109, 196):
                player.teleport_to(spike.left + 30, main.GROUND_Y, 0.0)
            key = {
                0: pico.SDLK_e, 195: pico.SDLK_e, 199: pico.SDLK_r,
            }.get(frame)
            if key is None:
                return []
            event = pico.Event(pico.SDL_KEYDOWN)
            event.key = key
            return [event]

        def record_scene(player, camera, *args, **kwargs):
            health = kwargs["health"]
            frames.append((health.current, player.x, player.y, kwargs["relic_center"]))
            pico.SDL_SetRenderDrawColor(pico.renderer, 255, 255, 255, 255)
            pico.SDL_RenderClear(pico.renderer)

        def record_visible_pixels():
            frame = len(frames) - 1
            if frame not in (0, 5, 12, 22, 33, 48, 84, 124, 160, 170, 178, 190, 199):
                return
            pixels = []
            for x, y in ((60, 29), (main.SCREEN_WIDTH - 1, main.SCREEN_HEIGHT - 1)):
                pixel = c_uint32()
                self.assertEqual(pico.SDL_RenderReadPixels(
                    pico.renderer, pico.SDL_Rect(x, y, 1, 1), pico.SDL_PIXELFORMAT_ARGB8888,
                    byref(pixel), 4,
                ), 0)
                pixels.append(pixel.value & 0xFFFFFF)
            visible[frame] = pixels

        with patch.object(main, "Player", side_effect=create_player), \
                patch.object(Health, "take_hitstop", return_value=0), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", return_value=False), \
                patch.object(main, "poll_events", side_effect=read_events), \
                patch.object(pico, "SDL_GetKeyboardFocus", return_value=True), \
                patch.object(pico, "update_canvas", side_effect=record_visible_pixels), \
                patch.object(main, "read_movement", return_value=(0, False, False)), \
                patch.object(main, "perf_counter", side_effect=count(step=1 / 120)), \
                patch.object(main, "sleep"), \
                patch.object(main, "draw_scene", side_effect=record_scene):
            main.main(test_room=True)

        self.assertEqual([frames[i][0] for i in (0, 1, 36, 37, 73, 109)], [100, 75, 75, 50, 25, 0])
        for hit, returned in ((1, 12), (37, 48), (73, 84)):
            self.assertEqual(frames[hit][1], spike.left + 30)
            self.assertEqual(frames[returned - 1][1], spike.left + 30)
            self.assertEqual(frames[returned][1:3], (safe_x, main.GROUND_Y))
            self.assertIsNotNone(frames[returned][3])
            self.assertEqual(visible[returned], [0, 0])
        self.assertTrue(0 < visible[5][1] < visible[0][1])
        self.assertTrue(0 < visible[22][1] < visible[33][1])

        self.assertEqual(frames[124][:2], (0, spike.left + 30))
        self.assertEqual(visible[124][1], 0xFFFFFF)
        self.assertTrue(0 < visible[160][1] < 0xFFFFFF)
        self.assertEqual(frames[170], (100, *main.TEST_SPAWN[:2], None))
        self.assertEqual(visible[170], [0, 0])
        self.assertTrue(0 < visible[178][1] < visible[190][1])

        self.assertEqual(frames[196][0], 75)
        self.assertIsNotNone(frames[196][3])
        self.assertEqual(frames[199], (100, *main.TEST_SPAWN[:2], None))
        self.assertEqual(visible[199][1], 0xFFFFFF)

    def test_low_passage_accepts_crawling_from_either_side(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        try:
            player = Player(main.TEST_SPAWN[0], main.GROUND_Y, main.WORLD_WIDTH, main.TEST_TERRAIN)
            left, _, right, _ = main.TEST_LOW_PASSAGE
            for start, end, direction in ((left, right, 1), (right, left, -1)):
                with self.subTest(direction=direction):
                    self.assertTrue(player.teleport_to(start - 80 * direction, main.GROUND_Y, 0))
                    for _ in range(40):
                        player.update(direction, False, 1 / 60)
                    self.assertLess((player.x - start) * direction, 0)

                    self.assertTrue(player.teleport_to(start - 80 * direction, main.GROUND_Y, 0))
                    for _ in range(280):
                        player.update(direction, False, 1 / 60, crouch_held=True)
                    self.assertGreater((player.x - end) * direction, 50)
                    for _ in range(15):
                        player.update(0, False, 1 / 60)
                    self.assertEqual(player.crouch_time, 0)
        finally:
            pico.close_canvas()
