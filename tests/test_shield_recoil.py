"""Front shield blocks strengthen the player's existing collision-aware recoil."""

import os
from types import SimpleNamespace
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from lower_caves import LowerCaves
from hit_impact import HitImpact
from pillbug import Pillbug
from player import (ATTACK_RECOIL_DURATION, ATTACK_RECOIL_GROUND_FRICTION,
                    ATTACK_RECOIL_SPEED, STANDING_HITBOX_WIDTH, Player)
from shield_soldier import BLOCK_RECOIL_MULTIPLIER, ShieldSoldier
from shield_block_effect import ShieldBlockImpact


class ShieldRecoilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        pico.close_canvas()

    def room(self, player, shield, enemies=None):
        room = LowerCaves.__new__(LowerCaves)
        room.room = "route_b"
        room.route_a = room.route_c = None
        room.route_b = SimpleNamespace(
            shield=shield, enemies=tuple(enemies) if enemies is not None else (shield,),
            activate_enemies=lambda player: None,
            enemy_target=lambda enemy, player: player.get_hitbox(),
        )
        room.hit_impacts, room.projectiles = [], []
        room.pending_hitstop = 0.0
        return room

    def encounter(self, direction=1, *, airborne=False):
        shield = ShieldSoldier(1000, 0, 400, 1600)
        shield.direction = direction
        player = Player(shield.x + direction * 110, 0, 4800, spawn_y=80 if airborne else 0)
        player.facing = -direction
        player.swing_id = 1
        player.slash = (0, -direction, "air_attack" if airborne else "attack")
        return player, shield, self.room(player, shield)

    def test_front_block_distance_mirrors_and_preserves_ground_air_friction_at_each_frame_rate(self):
        for direction in (-1, 1):
            for airborne in (False, True):
                for fps in (30, 60, 120):
                    with self.subTest(direction=direction, airborne=airborne, fps=fps):
                        player, shield, room = self.encounter(direction, airborne=airborne)
                        hp, start = shield.hp, player.x
                        room.update_enemies(player, 0)
                        self.assertEqual(shield.hp, hp)
                        self.assertEqual(room.take_hitstop(), 0)
                        self.assertEqual(len(room.hit_impacts), 1)
                        self.assertIsInstance(room.hit_impacts[0], ShieldBlockImpact)
                        rate = 1 if airborne else ATTACK_RECOIL_GROUND_FRICTION
                        stop_time = ATTACK_RECOIL_DURATION / rate
                        elapsed = 0.0
                        while elapsed < stop_time:
                            step = min(1 / fps, stop_time - elapsed)
                            player.update(0, False, step)
                            elapsed += step
                        ordinary = ATTACK_RECOIL_SPEED * stop_time / 2
                        expected = ordinary * BLOCK_RECOIL_MULTIPLIER
                        self.assertGreater(expected, ordinary)
                        self.assertAlmostEqual((player.x - start) * direction, expected)
                        self.assertAlmostEqual(player.recoil_remaining, 0)
                        self.assertEqual(player.grounded, not airborne)

    def test_repeated_contact_cannot_refresh_recoil_but_a_new_swing_can(self):
        player, shield, room = self.encounter()
        room.update_enemies(player, 0)
        player.update(0, False, .02)
        remaining = player.recoil_remaining
        for _ in range(3):
            room.update_enemies(player, 0)
            self.assertEqual(player.recoil_remaining, remaining)
        player.swing_id += 1
        player.slash = (0, -shield.direction, "attack")
        room.update_enemies(player, 0)
        self.assertEqual(player.recoil_remaining, ATTACK_RECOIL_DURATION)
        self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)

    def test_whiffs_and_dead_shields_do_not_create_a_block_recoil(self):
        for dead in (False, True):
            with self.subTest(dead=dead):
                player, shield, room = self.encounter()
                if dead:
                    shield.hp = 0
                else:
                    player.x += 300
                room.update_enemies(player, 0)
                self.assertEqual(player.recoil_remaining, 0)
                self.assertIsNone(shield.last_swing)
                self.assertEqual(room.take_hitstop(), 0)

    def test_rear_damage_keeps_the_ordinary_recoil_strength(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                player, shield, room = self.encounter(direction)
                player.x = shield.x - direction * 110
                player.slash = (0, direction, "attack")
                hp, start = shield.hp, player.x
                room.update_enemies(player, 0)
                self.assertEqual(shield.hp, hp - player.attack_power)
                self.assertEqual(player.recoil_strength, 1)
                player.update(0, False, ATTACK_RECOIL_DURATION / ATTACK_RECOIL_GROUND_FRICTION)
                expected = ATTACK_RECOIL_SPEED * ATTACK_RECOIL_DURATION / (2 * ATTACK_RECOIL_GROUND_FRICTION)
                self.assertAlmostEqual((start - player.x) * direction, expected)

    def test_mixed_damage_and_block_choose_the_stronger_recoil_in_either_enemy_order(self):
        for block_first in (False, True):
            with self.subTest(block_first=block_first):
                player, shield, _ = self.encounter()
                bug = Pillbug(900, 1100, 0)
                bug.x = shield.x
                hp = bug.hp
                enemies = (shield, bug) if block_first else (bug, shield)
                room = self.room(player, shield, enemies)
                room.update_enemies(player, 0)
                self.assertEqual(bug.hp, hp - player.attack_power)
                self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)
                self.assertEqual(player.recoil_direction, shield.direction)
                self.assertEqual(player.recoil_remaining, ATTACK_RECOIL_DURATION)
                self.assertEqual(len(room.hit_impacts), 2)
                self.assertEqual(sum(isinstance(effect, ShieldBlockImpact) for effect in room.hit_impacts), 1)
                self.assertEqual(sum(isinstance(effect, HitImpact) for effect in room.hit_impacts), 1)
                self.assertGreater(room.take_hitstop(), 0)

    def test_later_block_upgrades_an_active_recoil_without_restarting_its_timer(self):
        player, shield, room = self.encounter()
        player.recoil_from_hit(-shield.direction, player.swing_id)
        player.update(0, False, .02)
        remaining = player.recoil_remaining
        room.update_enemies(player, 0)
        self.assertEqual(player.recoil_remaining, remaining)
        self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)
        player.recoil_from_hit(shield.direction, player.swing_id)
        self.assertEqual(player.recoil_direction, shield.direction)
        self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)
        self.assertEqual(player.recoil_remaining, remaining)

    def test_downward_block_pushes_away_from_the_shield_even_when_facing_away(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                player, shield, room = self.encounter(direction, airborne=True)
                player.x = shield.x + direction * 70
                player.facing = direction
                player.slash = (0, direction, "air_down_attack")
                start, hp = player.x, shield.hp
                room.update_enemies(player, 0)
                self.assertEqual(shield.hp, hp)
                self.assertEqual(player.recoil_direction, direction)
                self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)
                player.update(0, False, .01)
                self.assertGreater((player.x - start) * direction, 0)

    def test_a_block_during_shield_bash_also_recoils_without_cancelling_the_bash(self):
        player, shield, room = self.encounter()
        shield.bash_time = shield.bash_start
        before = shield.bash_time
        room.update_enemies(player, 0)
        self.assertEqual(shield.bash_time, before)
        self.assertIsNone(shield.block_time)
        self.assertEqual(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER)
        self.assertEqual(player.recoil_remaining, ATTACK_RECOIL_DURATION)

    def test_stronger_recoil_still_stops_at_a_wall_and_yields_to_damage(self):
        player, shield, room = self.encounter()
        wall = (player.x + STANDING_HITBOX_WIDTH / 2 + 5, 0, player.x + 100, 300)
        player.terrain = (wall,)
        room.update_enemies(player, 0)
        player.update(0, False, .02)
        self.assertEqual(player.get_hitbox()[2], wall[0])
        self.assertEqual(player.recoil_remaining, 0)
        self.assertFalse(player._overlaps_terrain())
        player.take_hit(-1)
        player.recoil_from_hit(-shield.direction, player.swing_id + 1,
                               strength=BLOCK_RECOIL_MULTIPLIER)
        self.assertEqual(player.recoil_remaining, 0)


if __name__ == "__main__":
    unittest.main()
