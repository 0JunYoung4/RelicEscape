"""Verify the independent B1 encounter with the real SDL assets and player."""

import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from health import MAX_HEALTH
from tools.b1_combat_tree import Attack
from tools.b1_combat_terrain import GATE_LEFT
from tools.b1_encounter_stage import (B1EncounterStage, BOSS_MAX_HP, CLAW_DAMAGE, CLAW_HOLD, JUMP_DAMAGE,
                                     JUMP_RECOVERY, JUMP_TELL, JUMP_WAIT, JUMP_WALL_MARGIN, SCALE, SPAWN)
from tools.preview_b1_intro import LAST_TREMOR, SIZE
from tools.b1_opening import ROCK_IMPACT, RISE_START, OPENING_END, wake_pose
from tools.b1_roar_rockfall import FallingRock, FALL_TIME, ROCK_DAMAGE, ROAR_STUN_TIME


DT = 1 / 60


class B1EncounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(*SIZE)
        cls.addClassCleanup(pico.close_canvas)
        cls.stage = B1EncounterStage()
        cls.addClassCleanup(cls.stage.close)

    def setUp(self):
        self.stage.reset()

    def advance_until(self, condition, **controls):
        for _ in range(900):  # Includes impact/writhe/rise and the extended roar.
            if condition():
                return
            self.stage.advance(DT, **controls)
        self.fail(f"Timed out in {self.stage.state}")

    def start_intro(self):
        self.advance_until(lambda: self.stage.can_inspect, direction=-1, running=True)
        self.stage.advance(DT, inspect_pressed=True)

    def start_claw(self):
        self.start_intro()
        self.advance_until(lambda: self.stage.state == "roar")
        self.stage.roar_rocks.clear()  # Isolate attack tests from the random opening hazard.
        self.advance_until(lambda: self.stage.state == "claw")

    def finish_attack(self, **controls):
        completed = self.stage.combat.completed
        self.advance_until(lambda: self.stage.combat.completed == completed + 1, **controls)

    def test_only_grounded_inspection_starts_a_single_tremor_and_roar(self):
        stage = self.stage
        stage.advance(DT, inspect_pressed=True)
        self.assertEqual(stage.state, "waiting")
        self.advance_until(lambda: stage.can_inspect, direction=-1, running=True)
        stage.advance(.10, jump_pressed=True, jump_held=True)
        self.assertGreater(stage.player.y, 0)
        stage.advance(DT, inspect_pressed=True)
        self.assertEqual(stage.state, "waiting")
        self.advance_until(lambda: stage.can_inspect)
        stage.advance(DT, inspect_pressed=True)
        position = stage.player.x
        self.assertEqual(stage.state, "tremor")
        first_view = stage._view()
        stage.advance(.60, direction=1, jump_pressed=True, inspect_pressed=True)
        self.assertEqual(stage.age, .60)
        self.assertNotEqual(first_view, stage._view())
        self.assertEqual(stage.player.x, position)

        self.advance_until(lambda: stage.state == "roar", inspect_pressed=True)
        self.assertEqual(stage.gate_progress, 1)
        self.assertGreaterEqual(stage.time, LAST_TREMOR)
        stage.roar_rocks.clear()  # Damage and evasion are covered separately below.
        self.advance_until(lambda: stage.state == "approach", inspect_pressed=True)
        self.assertEqual(stage.player.x, position)
        self.assertEqual(stage.health.current, MAX_HEALTH)
        self.assertEqual(len(stage.player.terrain), len(stage.ledges) + 1)
        stage.advance(.10, direction=1)
        self.assertGreater(stage.player.x, position)

    def test_roar_unlocks_evasion_and_preserves_jump_into_first_attack(self):
        self.start_intro()
        stage = self.stage
        self.advance_until(lambda: stage.state == "roar")
        stage.roar_rocks.clear()
        position = stage.player.x
        stage.advance(.3, direction=-1, jump_pressed=True)
        self.assertEqual(stage.player.x, position)
        self.assertEqual(stage.player.y, 0)
        self.advance_until(lambda: stage.accepts_player_input)
        stage.advance(.10, direction=-1, jump_pressed=True, jump_held=True)
        self.assertLess(stage.player.x, position)
        self.assertGreater(stage.player.y, 0)
        stage.age = stage.duration_ms / 1000 - DT / 2
        stage.advance(DT, jump_held=True)
        self.assertEqual(stage.state, "approach")
        self.assertGreater(stage.player.y, 0)
        self.assertEqual(stage.roar_rocks.rocks, [])

    def test_roar_rock_damages_player_and_death_reset_clears_hazard(self):
        self.start_intro()
        stage = self.stage
        self.advance_until(lambda: stage.state == "roar")
        rock = FallingRock(stage.apex_ms / 1000, stage.player.x, 50, 0, 1000)
        stage.roar_rocks.rocks = [rock]
        stage.age = rock.release - .10
        stage.advance(.05)
        self.assertEqual(stage.health.current, MAX_HEALTH)
        stage.age = rock.release
        stage.advance(FALL_TIME * .99)
        self.assertEqual(stage.health.current, MAX_HEALTH - ROCK_DAMAGE)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
        stage.health.current = ROCK_DAMAGE
        stage.health.contact_hit_at = None
        rock.spent = False
        stage.age = rock.release
        stage.advance(FALL_TIME * .99)
        self.assertEqual(stage.health.current, 0)
        self.assertEqual(stage.roar_rocks.rocks, [])
        stage.advance(2)
        self.assertEqual(stage.state, "roar")
        stage.reset()
        self.assertEqual(stage.state, "waiting")
        self.assertEqual(stage.health.current, MAX_HEALTH)
        self.assertEqual(stage.roar_rocks.rocks, [])

    def prepare_combat_roar(self):
        stage = self.stage
        stage.player.world_left = 0
        stage.player.recover_at(2400, 0, 0)
        stage.boss_x = 1800
        stage.combat_left = 380
        stage.state = "ready"
        stage.combat.completed = stage.combat.next_roar_at = 3
        stage.advance(DT)
        self.assertEqual(stage.state, "combat_roar")
        self.assertIs(stage.combat.attack, Attack.ROAR)
        return stage

    def test_combat_roar_causes_damage_and_returns_to_regular_attacks(self):
        stage = self.prepare_combat_roar()
        self.assertTrue(stage.accepts_player_input)
        self.assertEqual(len(stage.roar_rocks.rocks), 9)
        self.assertTrue(all(r.surface == 0 for r in stage.roar_rocks.rocks))
        position = stage.player.x
        stage.advance(.10, direction=1, jump_pressed=True, jump_held=True)
        self.assertGreater(stage.player.x, position)
        self.assertGreater(stage.player.y, 0)
        rock = FallingRock(0, stage.player.x, 75, 0, 1300)
        stage.roar_rocks.rocks = [rock]
        stage.player.recover_at(rock.x, 0, 0)
        stage.age = rock.release
        stage.advance(.99)
        self.assertEqual(stage.health.current, MAX_HEALTH - ROCK_DAMAGE)
        self.assertEqual(stage.state, "combat_roar")
        stage.draw(show_hud=False)
        stage.age = stage.duration_ms / 1000 - DT / 2
        stage.advance(DT)
        self.assertEqual(stage.state, "ready")
        self.assertEqual(stage.combat.completed, 4)
        self.assertIsNone(stage.combat.attack)
        self.assertEqual(stage.roar_rocks.rocks, [])
        self.assertIn(stage.combat.next_roar_at - stage.combat.completed, (3, 4, 5))
        stage.advance(DT)
        self.assertIsNot(stage.combat.attack, Attack.ROAR)

    def test_roar_stun_blocks_actions_then_unlocks_before_any_rocks_fall(self):
        for opening in (True, False):
            with self.subTest(opening=opening):
                self.stage.reset()
                if opening:
                    self.start_intro()
                    self.advance_until(lambda: self.stage.state == "roar")
                    stage = self.stage
                else:
                    stage = self.prepare_combat_roar()
                self.assertLess(min(r.x for r in stage.roar_rocks.rocks), 4820 * .15)
                self.assertGreater(max(r.x for r in stage.roar_rocks.rocks), 4820 * .85)
                stage.age = stage.apex_ms / 1000 + .02
                position = stage.player.x
                stage.player.buffered_attack_down = True
                stage.player.jump_buffer_remaining = .1
                stage.advance(.12, direction=1, jump_pressed=True, attack_pressed=True)
                self.assertFalse(stage.accepts_player_input)
                self.assertEqual((stage.player.x, stage.player.y), (position, 0))
                self.assertIsNone(stage.player.attack_time)
                self.assertIsNone(stage.player.slash)
                self.assertIsNone(stage.player.buffered_attack_down)
                self.assertEqual(stage.player.jump_buffer_remaining, 0)
                self.assertTrue(all(stage.age < r.birth for r in stage.roar_rocks.rocks))
                stage.age = stage.apex_ms / 1000 + ROAR_STUN_TIME + .001
                stage.advance(DT, direction=-1)
                self.assertTrue(stage.accepts_player_input)
                self.assertLess(stage.player.x, position)
                self.assertEqual(stage.player.y, 0)
                self.assertIsNone(stage.player.attack_time)
                self.assertTrue(all(stage.age < r.release for r in stage.roar_rocks.rocks))
                stage.advance(DT, jump_pressed=True)
                self.assertGreater(stage.player.y, 0)

    def test_roar_stun_preserves_airborne_gravity(self):
        stage = self.prepare_combat_roar()
        stage.player.recover_at(2400, 200, 0)
        stage.age = stage.apex_ms / 1000 + .02
        stage.advance(.10, direction=1, attack_pressed=True, jump_pressed=True)
        self.assertEqual(stage.player.x, 2400)
        self.assertLess(stage.player.y, 200)
        self.assertGreater(stage.player.y, 0)

    def test_combat_roar_finishes_before_half_health_transition_and_cleans_up_on_death(self):
        stage = self.prepare_combat_roar()
        stage.roar_rocks.clear()
        stage.boss_hp = BOSS_MAX_HP // 2
        stage.advance(.2)
        self.assertEqual(stage.state, "combat_roar")
        stage.age = stage.duration_ms / 1000 - DT / 2
        stage.advance(DT)
        stage.advance(DT)
        self.assertEqual((stage.phase, stage.state), ("shell", "return_center"))
        for victory, expected in ((False, "defeated"), (True, "dying")):
            stage.reset()
            self.prepare_combat_roar()
            if victory:
                stage.boss_hp = 0
            else:
                stage.health.current = 0
            stage.advance(DT)
            self.assertEqual(stage.state, expected)
            self.assertEqual(stage.roar_rocks.rocks, [])

    def test_opening_rocks_cover_ceiling_and_hit_reacts_before_continuous_rise(self):
        self.start_intro()
        stage = self.stage
        self.assertGreater(max(p.x for p in stage.particles) - min(p.x for p in stage.particles), 2100)
        self.assertGreater(sum(p.is_stone for p in stage.particles), 100)
        position = stage.player.x, stage.player.y
        stage.advance(ROCK_IMPACT + .10, direction=1, jump_pressed=True, attack_pressed=True)
        self.assertEqual(stage.state, "tremor")
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
        self.assertEqual((stage.player.x, stage.player.y), position)
        with patch.object(stage.boss, "draw") as standing, patch.object(stage.retract, "draw") as tucked:
            stage.draw(show_hud=False)
            standing.assert_not_called()
            tucked.assert_called_once()
        duration = stage.retract.ends[-1]
        closed, _ = wake_pose(ROCK_IMPACT + .1, duration)
        self.assertEqual(closed, duration)
        poses = [wake_pose(RISE_START + step * (OPENING_END - RISE_START), duration)[0]
                 for step in (0, .25, .5, .75, 1)]
        self.assertEqual(poses[0], duration)
        self.assertAlmostEqual(poses[-1], 0)
        self.assertTrue(all(a > b for a, b in zip(poses, poses[1:])))
        self.advance_until(lambda: stage.state == "roar")
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
        self.assertTrue(all(rock.surface == 0 for rock in stage.roar_rocks.rocks))
        self.assertTrue(any(x1 < rock.x < x2 for rock in stage.roar_rocks.rocks
                            for x1, _, x2, _ in stage.ledges))

    def test_first_claw_warns_then_costs_health_exactly_once(self):
        self.start_claw()
        stage = self.stage
        self.assertAlmostEqual(stage.claw.ends[22] - stage.claw.tell, CLAW_HOLD)
        self.advance_until(lambda: stage.age >= stage.claw.tell)
        self.assertIsNone(stage.hit_landed)
        self.assertEqual(stage.health.current, MAX_HEALTH)
        self.advance_until(lambda: stage.hit_landed is not None)
        self.assertTrue(stage.hit_landed)
        self.finish_attack()
        self.assertEqual(stage.health.current, MAX_HEALTH - CLAW_DAMAGE)
        self.assertEqual(stage.state, "ready")
        stage.advance(DT, inspect_pressed=True)
        self.assertIs(stage.combat.attack, Attack.JUMP)

    def test_claw_target_stays_fixed_while_player_dodges_and_reset_reopens_gate(self):
        self.start_claw()
        stage = self.stage
        self.advance_until(lambda: stage.age >= stage.claw.tell)
        center, facing = stage.claw_center, stage.boss_facing
        self.finish_attack(direction=facing, running=True)
        self.assertEqual(stage.claw_center, center)
        self.assertEqual(stage.boss_facing, facing)
        self.assertFalse(stage.hit_landed)
        self.assertEqual(stage.health.current, MAX_HEALTH)

        stage.reset()
        self.assertEqual(stage.state, "waiting")
        self.assertEqual(stage.player.x, SPAWN[0])
        self.assertEqual(stage.gate_progress, 0)
        self.assertEqual(stage.player.terrain, stage.ledges)
        self.assertIsNone(stage.hit_landed)
        self.assertFalse(stage.can_inspect)
        self.assertEqual(stage.combat.completed, 0)
        self.assertIsNone(stage.combat.attack)

    def test_closed_gate_blocks_repeated_wall_jumps(self):
        self.start_claw()
        for index in range(900):
            self.stage.advance(DT, direction=1, running=True, jump_pressed=index % 40 == 0,
                               jump_held=True)
            self.assertLessEqual(self.stage.player.get_hitbox()[2], GATE_LEFT * SCALE + 1e-6)

    def test_player_crossing_the_boss_locks_claw_onto_the_left(self):
        self.start_intro()
        stage = self.stage
        self.advance_until(lambda: stage.state == "approach")
        self.assertTrue(stage.player.recover_at(stage.boss_x - 250 * SCALE, 0, 0))
        stage.advance(DT)
        self.assertEqual(stage.state, "claw")
        self.assertEqual(stage.boss_facing, -1)
        self.assertLess(stage.claw_center, stage.boss_x)
        self.advance_until(lambda: stage.hit_landed is not None)
        self.assertTrue(stage.hit_landed)

    def test_jump_target_locks_after_wait_and_player_can_walk_clear_at_the_gate(self):
        self.start_claw()
        self.finish_attack()
        stage = self.stage
        stage.advance(DT)
        self.assertEqual(stage.state, "jump")
        self.assertTrue(stage.player.recover_at(GATE_LEFT * SCALE - 22, 0, 0))
        self.advance_until(lambda: stage.age >= stage.jump.offscreen)
        self.assertIsNone(stage.jump_target)
        self.assertTrue(stage.airborne)
        self.advance_until(lambda: stage.jump_target is not None)
        target = stage.jump_target
        self.assertEqual(target, GATE_LEFT * SCALE - JUMP_WALL_MARGIN)
        self.assertAlmostEqual(stage.jump.tell - stage.jump.offscreen, JUMP_WAIT)
        self.assertAlmostEqual(stage.jump.drop - stage.jump.tell, JUMP_TELL)
        health_before = stage.health.current
        self.advance_until(lambda: stage.hit_landed is not None, direction=-1)
        self.assertEqual(stage.jump_target, target)
        self.assertEqual(stage.boss_x, target)
        self.assertFalse(stage.hit_landed)
        self.assertEqual(stage.health.current, health_before)

    def test_jump_hits_once_and_finishes_its_full_recovery(self):
        self.start_claw()
        self.finish_attack()
        stage = self.stage
        stage.advance(DT)
        health_before = stage.health.current
        self.advance_until(lambda: stage.jump_target is not None)
        self.assertIsNone(stage.hit_landed)
        self.advance_until(lambda: stage.hit_landed is not None)
        self.assertTrue(stage.hit_landed)
        self.assertEqual(stage.health.current, health_before - JUMP_DAMAGE)
        self.advance_until(lambda: stage.age >= stage.jump.impact + JUMP_RECOVERY - .04)
        self.assertEqual(stage.combat.completed, 1)
        self.finish_attack()
        self.assertEqual(stage.combat.completed, 2)
        self.assertEqual(stage.health.current, health_before - JUMP_DAMAGE)

    def test_tree_uses_distance_after_opening_and_switches_after_two_repeats(self):
        stage = self.stage
        for position, expected in (
            ("near", (Attack.CLAW, Attack.CLAW, Attack.JUMP)),
            ("far", (Attack.JUMP, Attack.CLAW)),
        ):
            with self.subTest(position=position):
                stage.reset()
                self.start_claw()
                stage.combat.next_roar_at = 100  # Isolate distance/repetition selection.
                self.assertIs(stage.combat.attack, Attack.CLAW)
                self.finish_attack()
                stage.advance(DT)
                self.assertIs(stage.combat.attack, Attack.JUMP)
                self.finish_attack()
                for index, attack in enumerate(expected):
                    x = stage.boss_x - 90 * SCALE if position == "near" else 120 * SCALE
                    self.assertTrue(stage.player.recover_at(x, 0, 0))
                    stage.advance(DT)
                    self.assertIs(stage.combat.attack, attack)
                    if index < len(expected) - 1:
                        self.finish_attack()

    def test_defeat_stops_selection_and_reset_restarts_opening(self):
        self.start_claw()
        stage = self.stage
        stage.health.current = 1
        self.advance_until(lambda: stage.state == "defeated")
        self.assertEqual(stage.health.current, 0)
        self.assertEqual(stage.combat.completed, 0)
        for _ in range(360):
            stage.advance(DT, direction=1, inspect_pressed=True)
        self.assertEqual(stage.state, "defeated")
        self.assertIsNone(stage.combat.attack)
        stage.draw()
        stage.reset()
        self.start_claw()
        self.assertIs(stage.combat.attack, Attack.CLAW)
