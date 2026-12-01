"""Keep repeat attacks behind recovery without interrupting movement or hit timing."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from player import (ATTACK_BUFFER_WINDOW, ATTACK_RECOVERY_DURATION,
                    STANDING_HITBOX_WIDTH, Player)


class AttackRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        pico.close_canvas()

    def start_attack(self, style="attack"):
        airborne = style != "attack"
        player = Player(600, 0, 4800, spawn_y=500 if airborne else 0)
        player.update(0, False, 0, attack_pressed=True, crouch_held=style == "air_down_attack")
        self.assertEqual(player.attack_animation_key, style)
        self.assertEqual(player.attack_time, 0)
        return player

    def test_ground_air_and_down_attacks_keep_their_animation_length_and_block_recovery_presses(self):
        for style in ("attack", "air_attack", "air_down_attack"):
            with self.subTest(style=style):
                player = self.start_attack(style)
                duration = player.animations[style].duration
                player.update(0, False, duration)
                self.assertIsNone(player.attack_time)
                self.assertIsNone(player.get_attack_hitbox())
                self.assertAlmostEqual(player.attack_cooldown_remaining, ATTACK_RECOVERY_DURATION)
                # A press at the start of recovery must not silently become a later swing.
                player.update(0, False, 0, attack_pressed=True)
                self.assertIsNone(player.attack_time)
                player.update(0, False, ATTACK_RECOVERY_DURATION - .001)
                self.assertIsNone(player.attack_time)
                player.update(0, False, .002)
                self.assertIsNone(player.attack_time)
                self.assertIsNone(player.buffered_attack_down)
                player.update(0, False, 0, attack_pressed=True)
                self.assertEqual(player.attack_time, 0)

    def test_late_animation_buffer_waits_once_and_preserves_downward_choice_and_current_facing(self):
        player = self.start_attack("air_attack")
        duration = player.animations["air_attack"].duration
        tail = ATTACK_BUFFER_WINDOW / 2
        player.update(0, False, duration - tail, attack_pressed=True, crouch_held=True)
        self.assertEqual(player.buffered_attack_down, True)
        self.assertEqual(player.attack_facing, 1)
        player.update(-1, False, tail)
        self.assertIsNone(player.attack_time)
        self.assertEqual(player.buffered_attack_down, True)
        player.update(-1, False, ATTACK_RECOVERY_DURATION - .001)
        self.assertIsNone(player.attack_time)
        player.update(-1, False, .002)
        self.assertEqual(player.attack_time, 0)
        self.assertEqual(player.attack_animation_key, "air_down_attack")
        self.assertEqual(player.attack_facing, -1)
        self.assertIsNone(player.buffered_attack_down)
        player.update(0, False, player.animations["air_down_attack"].duration + ATTACK_RECOVERY_DURATION + .01)
        self.assertIsNone(player.attack_time)
        self.assertIsNone(player.buffered_attack_down)

    def test_late_recovery_input_is_buffered_and_consumed_at_the_ready_time(self):
        player = self.start_attack()
        player.update(0, False, player.animations["attack"].duration)
        tail = ATTACK_BUFFER_WINDOW / 2
        player.update(0, False, ATTACK_RECOVERY_DURATION - tail, attack_pressed=True)
        self.assertIsNone(player.attack_time)
        self.assertEqual(player.buffered_attack_down, False)
        player.update(0, False, tail + .001)
        self.assertEqual(player.attack_time, 0)
        self.assertIsNone(player.buffered_attack_down)

    def test_early_animation_input_does_not_survive_until_recovery_ends(self):
        player = self.start_attack()
        duration = player.animations["attack"].duration
        player.update(0, False, duration / 4, attack_pressed=True)
        self.assertIsNone(player.buffered_attack_down)
        player.update(0, False, duration + ATTACK_RECOVERY_DURATION)
        self.assertIsNone(player.attack_time)
        self.assertIsNone(player.buffered_attack_down)

    def test_repeated_inputs_respect_the_minimum_interval_at_each_frame_rate(self):
        for style in ("attack", "air_attack", "air_down_attack"):
            for fps in (30, 60, 120):
                with self.subTest(style=style, fps=fps):
                    player = self.start_attack(style)
                    interval = player.animations[style].duration + ATTACK_RECOVERY_DURATION
                    starts = [0.0]
                    elapsed = 0.0
                    while len(starts) < 3 and elapsed < 1:
                        player.update(0, False, 1 / fps, attack_pressed=True,
                                      crouch_held=style == "air_down_attack")
                        elapsed += 1 / fps
                        if player.attack_time == 0:
                            starts.append(elapsed)
                    self.assertEqual(len(starts), 3)
                    for previous, current in zip(starts, starts[1:]):
                        self.assertGreaterEqual(current - previous + 1e-6, interval)
                        self.assertLessEqual(current - previous, interval + 1 / fps + 1e-6)

    def test_recovery_keeps_movement_and_jump_physics_running(self):
        player = self.start_attack()
        player.update(0, False, player.animations["attack"].duration)
        control = Player(player.x, 0, 4800)
        for body in (player, control):
            body.update(1, False, .03, jump_pressed=True)
        self.assertAlmostEqual(player.x, control.x)
        self.assertAlmostEqual(player.y, control.y)
        self.assertAlmostEqual(player.vertical_speed, control.vertical_speed)
        self.assertIsNone(player.attack_time)
        self.assertGreater(player.attack_cooldown_remaining, 0)

    def test_teleport_preserves_recovery_and_full_recovery_resets_it(self):
        player = self.start_attack()
        player.update(0, False, player.animations["attack"].duration)
        remaining = player.attack_cooldown_remaining
        self.assertTrue(player.teleport_to(1000, 0, 0))
        self.assertEqual(player.attack_cooldown_remaining, remaining)
        player.update(0, False, 0, attack_pressed=True)
        self.assertIsNone(player.attack_time)
        self.assertTrue(player.recover_at(1200, 0, 0))
        self.assertEqual(player.attack_cooldown_remaining, 0)
        self.assertIsNone(player.buffered_attack_down)
        player.update(0, False, 0, attack_pressed=True)
        self.assertEqual(player.attack_time, 0)

    def test_crouch_cancel_cannot_bypass_the_attack_interval(self):
        player = self.start_attack()
        player.update(0, False, .02, crouch_held=True)
        self.assertIsNone(player.attack_time)
        self.assertIsNone(player.buffered_attack_down)
        player.update(0, False, .02)
        self.assertEqual(player.crouch_time, 0)
        self.assertGreater(player.attack_cooldown_remaining, 0)
        player.update(0, False, 0, attack_pressed=True)
        self.assertIsNone(player.attack_time)
        player.update(0, False, player.attack_cooldown_remaining + .01)
        player.update(0, False, 0, attack_pressed=True)
        self.assertEqual(player.attack_time, 0)

    def test_wall_slide_cancel_cannot_bypass_the_attack_interval(self):
        wall = (650, 0, 700, 700)
        player = Player(wall[0] - STANDING_HITBOX_WIDTH / 2, 0, 4800,
                        terrain=(wall,), spawn_y=200)
        player.update(1, False, .02, attack_pressed=True)
        self.assertEqual(player.state, "wall_slide")
        self.assertIsNone(player.attack_time)
        self.assertGreater(player.attack_cooldown_remaining, 0)
        player.update(-1, False, .02)
        self.assertEqual(player.state, "jump")
        player.update(-1, False, 0, attack_pressed=True)
        self.assertIsNone(player.attack_time)
        self.assertIsNone(player.buffered_attack_down)

    def test_damage_clears_attack_recovery_with_the_cancelled_swing(self):
        player = self.start_attack()
        player.update(0, False, player.animations["attack"].duration)
        self.assertGreater(player.attack_cooldown_remaining, 0)
        player.take_hit(-1)
        self.assertEqual(player.attack_cooldown_remaining, 0)
        self.assertIsNone(player.buffered_attack_down)
        self.assertIsNone(player.attack_time)


if __name__ == "__main__":
    unittest.main()
