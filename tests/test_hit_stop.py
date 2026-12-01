"""Successful damage pauses world simulation and preserves short action presses."""

from itertools import count
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
from crystal_golem import ATTACK_RELEASE, CrystalGolem
from crystal_projectile import CrystalProjectile
from hit_stop import HITSTOP_DURATION, HitStopClock
from health import Health
from lower_caves import GALLERY_WIDTH, LowerCaves
from pillbug import Pillbug
from player import Player
from shield_soldier import ShieldSoldier
from tools.b1_encounter_stage import B1EncounterStage, BOSS_HALF_HP, BOSS_MAX_HP


class HitStopClockTests(unittest.TestCase):
    def test_pause_uses_real_time_once_without_catchup_at_different_frame_rates(self):
        for fps in (30, 60, 120):
            with self.subTest(fps=fps):
                clock = HitStopClock(10)
                clock.request()
                clock.request()
                active = [clock.advance(1 / fps) for _ in range(fps)]
                self.assertAlmostEqual(sum(active), 1 - HITSTOP_DURATION)
                self.assertAlmostEqual(clock.now, 11 - HITSTOP_DURATION)
                self.assertAlmostEqual(clock.advance(1 / fps), 1 / fps)
                self.assertEqual(clock.remaining, 0)

    def test_action_taps_survive_pause_but_focus_or_restart_can_discard_them(self):
        clock = HitStopClock()
        clock.request()
        clock.buffer_keys({"jump"})
        self.assertEqual(clock.advance(.02), 0)
        clock.buffer_keys({"attack", "interact"})
        self.assertEqual(clock.advance(.02), 0)
        self.assertEqual(clock.now, 0)
        self.assertEqual(clock.advance(.01), .01)
        self.assertEqual(clock.take_keys(), {"jump", "attack", "interact"})
        self.assertEqual(clock.take_keys(), set())
        clock.buffer_keys({"attack"})
        clock.clear_keys()
        self.assertEqual(clock.take_keys(), set())
        clock.request()
        clock.buffer_keys({"interact"})
        clock.reset()
        self.assertEqual((clock.remaining, clock.take_keys()), (0, set()))


class HitStopDamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)
        cls.addClassCleanup(pico.close_canvas)

    def gallery(self, *enemies):
        room = LowerCaves.__new__(LowerCaves)
        room.room, room.pillbugs = "gallery", list(enemies)
        room.hit_impacts, room.projectiles = [], []
        return room

    def test_only_new_successful_damage_requests_one_pause_for_multiple_targets(self):
        player = Player(600, 0, GALLERY_WIDTH)
        first, second = Pillbug(700, 750, 0), Pillbug(720, 780, 0)
        room = self.gallery(first, second)
        self.assertEqual(room.take_hitstop(), 0)
        room.update_enemies(player, 0)
        self.assertEqual(room.take_hitstop(), 0)
        player.slash = (0, 1, "attack")
        room.update_enemies(player, 0)
        self.assertEqual((first.hp, second.hp), (18, 18))
        self.assertEqual(room.take_hitstop(), HITSTOP_DURATION)
        self.assertEqual(room.take_hitstop(), 0)
        room.update_enemies(player, 0)
        self.assertEqual(room.take_hitstop(), 0)
        player.swing_id += 1
        player.recover_at(1700, 0, 0)
        player.slash = (0, 1, "attack")
        room.update_enemies(player, 0)
        self.assertEqual(room.take_hitstop(), 0)

    def test_shield_front_block_does_not_pause_but_rear_damage_does(self):
        player = Player(860, 0, GALLERY_WIDTH)
        shield = ShieldSoldier(750, 0, 400, 1000)
        room = self.gallery()
        room.room, room.route_a, room.route_c = "route_b", None, None
        room.route_b = SimpleNamespace(enemies=(shield,), shield=shield,
                                       activate_enemies=lambda player: None,
                                       enemy_target=lambda enemy, player: player.get_hitbox())
        player.slash = (0, -1, "attack")
        room.update_enemies(player, 0)
        self.assertEqual(room.take_hitstop(), 0)
        self.assertEqual(shield.hp, 65)
        player.recover_at(640, 0, 0)
        player.swing_id += 1
        player.slash = (0, 1, "attack")
        room.update_enemies(player, 0)
        self.assertEqual(shield.hp, 53)
        self.assertEqual(room.take_hitstop(), HITSTOP_DURATION)

    def test_boss_body_invulnerability_and_phase_floor_do_not_trigger_damage_pause(self):
        stage = B1EncounterStage.__new__(B1EncounterStage)
        stage.health = Health((0, 0, 0))
        stage.player = Player(600, 0, GALLERY_WIDTH)
        stage.boss_x, stage.boss_hp = 750, BOSS_MAX_HP
        stage.phase, stage.state = "first", "ready"
        stage._claw_hitboxes = lambda: ()  # Isolate the unchanged face/phase-floor rules.
        stage.last_player_swing = stage.sword_impact = None
        stage.pending_hitstop, stage.hit_flash_remaining = 0, 0
        stage.player.slash = (0, 1, "attack")
        stage.player.attack_time = stage.player.slash_starts["attack"]
        stage._check_player_strike()
        self.assertEqual(stage.take_hitstop(), 0)
        stage.state = "face_open"
        stage._check_player_strike()
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - stage.player.attack_power)
        self.assertEqual(stage.take_hitstop(), HITSTOP_DURATION)
        self.assertGreater(stage.player.recoil_remaining, 0)
        stage._check_player_strike()
        self.assertEqual(stage.take_hitstop(), 0)
        stage.boss_hp = BOSS_HALF_HP
        stage.player.swing_id += 1
        stage._check_player_strike()
        self.assertEqual(stage.boss_hp, BOSS_HALF_HP)
        self.assertEqual(stage.take_hitstop(), 0)
        stage.state = "hidden"
        stage.player.swing_id += 1
        with patch.object(stage, "_boulder_bounds", return_value=(650, 0, 850, 140)):
            stage._check_player_strike()
        self.assertEqual(stage.state, "boulder_fall")
        self.assertEqual(stage.take_hitstop(), 0)

    def test_golem_attack_resumes_from_same_charge_and_releases_after_pause(self):
        golem = CrystalGolem(400, 600)
        golem.attack_time, golem.attack_target = ATTACK_RELEASE - .01, (900, 70)
        before = golem.attack_time, golem.attack_target, golem.direction
        self.assertTrue(golem.check_strike((450, 0, 550, 100), 1, 12, 1))
        clock = HitStopClock()
        clock.request()
        for _ in range(4):
            dt = clock.advance(.01)
            self.assertEqual(dt, 0)
            self.assertIsNone(golem.update(dt, (1000, 0, 1040, 140), (), 1920))
            self.assertEqual((golem.attack_time, golem.attack_target, golem.direction), before)
        dt = clock.advance(.02)
        self.assertIsInstance(golem.update(dt, (1000, 0, 1040, 140), (), 1920), CrystalProjectile)
        self.assertTrue(golem.fired)
        self.assertEqual(golem.attack_target, before[1])

    def test_main_loop_keeps_drawing_but_freezes_world_and_buffers_jump(self):
        state = SimpleNamespace(frame=0, room=None, snapshot=None)
        times = count(10, .01)
        presented = []

        def start_gallery(room, player, camera):
            golem = CrystalGolem(650, 750)
            room.room, room.combat_phase = "combat", "golems"
            room.golems, room.combat_pillbugs = [golem], []
            room.enter(player, camera)
            golem.attack_time, golem.attack_target = .30, (1300, 70)
            player.recover_at(580, 0, 0)
            player.attack_cooldown_remaining = .2
            player.slash, player.swing_id = (0, 1, "attack"), 1
            room.projectiles.append(CrystalProjectile.aimed((1300, 300), (1500, 0)))
            state.room, state.player, state.golem = room, player, golem

        def world_state():
            player, golem, room = state.player, state.golem, state.room
            shot = room.projectiles[0]
            return (player.x, player.y, player.animation_time, player.recoil_remaining,
                    golem.x, golem.attack_time, golem.attack_target, golem.hit_flash_remaining,
                    shot.x, shot.y, room.hit_impacts[0].age, player.attack_cooldown_remaining)

        def events():
            state.frame += 1
            if state.frame == 2:
                self.assertEqual(state.golem.hp, 33)
                state.snapshot = world_state()
            if 3 <= state.frame <= 6:
                self.assertEqual(world_state(), state.snapshot)
            if state.frame == 3:
                event = pico.Event(pico.SDL_KEYDOWN)
                event.key = pico.SDLK_SPACE
                return [event]
            if state.frame == 7:
                self.assertGreater(state.player.y, 0)
                self.assertGreater(state.golem.attack_time, state.snapshot[5])
                self.assertLess(state.player.attack_cooldown_remaining, state.snapshot[-1])
                self.assertNotEqual(world_state()[8:10], state.snapshot[8:10])
                return [pico.Event(pico.SDL_QUIT)]
            return []

        with patch.object(LowerCaves, "start_after_relic", new=start_gallery), \
                patch.object(LowerCaves, "draw"), \
                patch.object(main, "poll_events", side_effect=events), \
                patch.object(main, "read_movement", return_value=(0, False, False)), \
                patch.object(main, "perf_counter", side_effect=lambda: next(times)), \
                patch.object(main, "present_cave_frame", side_effect=lambda *args, **kwargs: presented.append(kwargs["now"])), \
                patch.object(pico, "SDL_GetKeyboardFocus", return_value=True):
            main.run_opening_cave(False, after_relic=True)
        self.assertEqual(len(presented), 6)
        self.assertEqual(len(set(presented[:5])), 1)
        self.assertGreater(presented[-1], presented[0])


if __name__ == "__main__":
    unittest.main()
