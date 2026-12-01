"""Accepted player damage synchronises health, recoil, feedback, and world pause."""

import gc
from copy import copy
from itertools import count
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

import main
from health import CONTACT_DAMAGE, CONTACT_INVULNERABILITY, Health
from hit_stop import HitStopClock
from lower_caves import LowerCaves
from pillbug import Pillbug
from player import HURT, Player
from return_effect import ReturnEffect


class PlayerDamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        gc.collect()
        pico.close_canvas()

    @staticmethod
    def touching_enemy(player, side):
        return SimpleNamespace(
            hp=10, phase="crawl",
            body_bounds=lambda: (player.x + side * 35, player.y, 60, 100),
        )

    def test_left_and_right_contact_apply_damage_motion_and_one_pause_together(self):
        for side in (-1, 1):
            with self.subTest(side=side):
                player = Player(600, 0, 2400)
                health = Health((600, 0, 0))
                self.assertTrue(health.check_contact(player, (self.touching_enemy(player, side),), 0))
                self.assertEqual(health.current, 100 - CONTACT_DAMAGE)
                self.assertEqual((player.state, player.hurt_direction), ("hurt", -side))
                self.assertEqual(health.feedback.direction, -side)
                self.assertEqual(health.contact_hit_at, 0)
                self.assertEqual(health.body_flash(0), 1)
                self.assertEqual(health.take_hitstop(), HURT.hitstop_duration)
                self.assertEqual(health.take_hitstop(), 0)
                self.assertFalse(health.apply_hit_reaction(player))
                player.update(side, True, .04)
                self.assertGreater((player.x - 600) * -side, 0)

    def test_projectile_event_uses_source_direction_and_is_consumed_once(self):
        player = Player(600, 0, 2400)
        player.update(1, False, 0, attack_pressed=True)
        health = Health((600, 0, 0))
        # A projectile can land at the body centre while its source is to the right.
        self.assertTrue(health.take_enemy_hit((600, 70), 0, 17, source_x=850))
        self.assertIsNotNone(player.attack_time)
        self.assertTrue(health.apply_hit_reaction(player))
        self.assertEqual((health.current, player.hurt_direction), (83, -1))
        self.assertIsNone(player.attack_time)
        player.update(0, False, .04)
        pose = player.x, player.y, player.vertical_speed, player.hurt_remaining
        self.assertFalse(health.apply_hit_reaction(player))
        self.assertEqual((player.x, player.y, player.vertical_speed, player.hurt_remaining), pose)
        self.assertEqual(health.take_hitstop(), HURT.hitstop_duration)
        self.assertEqual(health.take_hitstop(), 0)

    def test_immunity_does_not_refresh_hp_pose_timestamp_feedback_or_hitstop(self):
        player = Player(600, 0, 2400)
        health = Health((600, 0, 0))
        self.assertTrue(health.check_contact(player, (self.touching_enemy(player, 1),), 0))
        health.take_hitstop()
        feedback = health.feedback
        for now in (.04, .12, .20, CONTACT_INVULNERABILITY - 1e-6):
            with self.subTest(now=now):
                player.update(0, False, .01)
                pose = player.x, player.y, player.vertical_speed, player.hurt_remaining, player.hurt_direction
                self.assertFalse(health.check_contact(player, (self.touching_enemy(player, -1),), now))
                self.assertFalse(health.take_enemy_hit((player.x - 10, player.y + 70), now, 30))
                self.assertFalse(health.apply_hit_reaction(player))
                self.assertEqual((player.x, player.y, player.vertical_speed,
                                  player.hurt_remaining, player.hurt_direction), pose)
                self.assertEqual(health.current, 100 - CONTACT_DAMAGE)
                self.assertEqual(health.contact_hit_at, 0)
                self.assertIs(health.feedback, feedback)
                self.assertEqual(health.take_hitstop(), 0)

    def test_contact_at_immunity_boundary_starts_a_new_reaction_from_the_new_side(self):
        player = Player(600, 0, 2400)
        health = Health((600, 0, 0))
        self.assertTrue(health.check_contact(player, (self.touching_enemy(player, 1),), 0))
        first = health.feedback
        health.take_hitstop()
        player.update(0, False, HURT.hurt_duration)
        self.assertEqual(player.hurt_remaining, 0)
        self.assertFalse(health.check_contact(
            player, (self.touching_enemy(player, -1),), CONTACT_INVULNERABILITY - 1e-6,
        ))
        self.assertTrue(health.check_contact(
            player, (self.touching_enemy(player, -1),), CONTACT_INVULNERABILITY,
        ))
        self.assertEqual(health.current, 100 - 2 * CONTACT_DAMAGE)
        self.assertEqual(health.contact_hit_at, CONTACT_INVULNERABILITY)
        self.assertEqual((player.hurt_remaining, player.hurt_direction), (HURT.hurt_duration, 1))
        self.assertIsNot(health.feedback, first)
        self.assertEqual(health.body_flash(CONTACT_INVULNERABILITY), 1)
        self.assertEqual(health.take_hitstop(), HURT.hitstop_duration)

    def test_body_flash_shake_and_blink_follow_separate_recovery_times(self):
        player = Player(600, 0, 2400)
        health = Health((600, 0, 0))
        health.check_contact(player, (self.touching_enemy(player, 1),), 0)
        self.assertEqual(health.player_opacity(0), 1)
        self.assertNotEqual(health.shake_offset(0), (0, 0))
        player.update(0, False, HURT.hurt_duration)
        self.assertEqual(player.hurt_remaining, 0)
        self.assertEqual(health.body_flash(HURT.hurt_duration), 0)
        self.assertEqual(health.shake_offset(HURT.hurt_duration), (0, 0))
        samples = [HURT.hurt_duration + .001 + index * HURT.blink_period / 4 for index in range(5)]
        self.assertTrue(all(now < CONTACT_INVULNERABILITY for now in samples))
        self.assertEqual({health.player_opacity(now) for now in samples}, {1, HURT.blink_opacity})
        self.assertGreater(HURT.blink_opacity, 0)
        for now in samples:
            options = health.player_draw_options(now)
            self.assertEqual(options["opacity"], health.player_opacity(now))
            self.assertEqual(options["flash"], 0)
        self.assertEqual(health.player_opacity(CONTACT_INVULNERABILITY), 1)

    def test_hitstop_keeps_player_and_rendered_feedback_at_the_accepted_hit_time(self):
        player = Player(600, 0, 2400)
        health = Health((600, 0, 0))
        clock = HitStopClock()
        health.check_contact(player, (self.touching_enemy(player, 1),), clock.now)
        clock.request(health.take_hitstop())
        camera = SimpleNamespace(zoom=.5, world_to_screen=lambda x, y: (x / 2, y / 2 + 50))
        health.draw_hit(camera, clock.now)
        frozen = player.x, player.y, player.hurt_remaining, health.feedback.age, health.body_flash(clock.now)
        for _ in range(3):
            active_dt = clock.advance(HURT.hitstop_duration / 4)
            player.update(1, True, active_dt, jump_pressed=True, attack_pressed=True)
            health.draw_hit(camera, clock.now)
            self.assertEqual(active_dt, 0)
            self.assertEqual(clock.now, 0)
            self.assertEqual((player.x, player.y, player.hurt_remaining,
                              health.feedback.age, health.body_flash(clock.now)), frozen)
        active_dt = clock.advance(HURT.hitstop_duration / 4 + .01)
        player.update(0, False, active_dt)
        health.draw_hit(camera, clock.now)
        self.assertAlmostEqual(active_dt, .01)
        self.assertAlmostEqual(clock.now, .01)
        self.assertLess(player.x, frozen[0])
        self.assertGreater(player.y, frozen[1])
        self.assertAlmostEqual(health.feedback.age, .01)
        self.assertLess(player.hurt_remaining, frozen[2])

    def test_relic_arrival_yields_to_the_hurt_body_and_flash(self):
        player = Player(600, 0, 2400)
        departure = copy(player)
        departure.x -= 100
        camera = SimpleNamespace(zoom=.5, world_to_screen=lambda x, y: (x / 2, y / 2 + 50))
        effect = ReturnEffect()
        effect.start(departure, player, camera, 0)
        self.assertIsNotNone(effect.started_at)
        self.assertTrue(effect.draw(player, camera, .01, None))
        health = Health((600, 0, 0))
        self.assertTrue(health.check_contact(player, (self.touching_enemy(player, 1),), .01))
        with patch.object(player, "draw_body", wraps=player.draw_body) as draw:
            if not effect.draw(player, camera, .01, None):
                player.draw(camera, **health.player_draw_options(.01))
            draw.assert_called_once()
            self.assertEqual(draw.call_args.kwargs["flash"], 1)
        self.assertIsNone(effect.started_at)

    def test_main_loop_consumes_player_damage_pause_and_resumes_the_same_recoil(self):
        state = SimpleNamespace(player=None)
        frames, times = count(1), count(10, .01)
        presented = []
        frozen_frames = 1 + int(HURT.hitstop_duration / .01)

        def start_gallery(room, player, camera):
            room.room, room.has_relic = "gallery", True
            room.enter(player, camera)
            player.recover_at(600, 0, 0)
            enemy = Pillbug(500, 620, 0)
            enemy.x = 610
            room.pillbugs = [enemy]
            state.player = player

        def events():
            return [pico.Event(pico.SDL_QUIT)] if next(frames) > frozen_frames + 2 else []

        def present(health, relic_center, frame_start, *, now, **kwargs):
            player = state.player
            self.assertIsNotNone(health.feedback)
            presented.append((now, player.x, player.y, player.hurt_remaining,
                              health.feedback.age, health.current))

        with patch.object(LowerCaves, "start_after_relic", new=start_gallery), \
                patch.object(LowerCaves, "draw"), \
                patch.object(main, "poll_events", side_effect=events), \
                patch.object(main, "read_movement", return_value=(0, False, False)), \
                patch.object(main, "perf_counter", side_effect=lambda: next(times)), \
                patch.object(main, "present_cave_frame", side_effect=present), \
                patch.object(pico, "SDL_GetKeyboardFocus", return_value=True):
            main.run_opening_cave(False, after_relic=True)
        self.assertEqual(len(presented), frozen_frames + 2)
        self.assertTrue(all(frame == presented[0] for frame in presented[:frozen_frames]))
        self.assertEqual(presented[0][3:], (HURT.hurt_duration, 0, 100 - CONTACT_DAMAGE))
        resumed = presented[frozen_frames]
        self.assertGreater(resumed[0], presented[0][0])
        self.assertLess(resumed[1], presented[0][1])
        self.assertGreater(resumed[2], presented[0][2])
        self.assertLess(resumed[3], presented[0][3])
        self.assertGreater(resumed[4], presented[0][4])
        self.assertEqual(resumed[5], 100 - CONTACT_DAMAGE)
        state.player = None
        gc.collect()


if __name__ == "__main__":
    unittest.main()
