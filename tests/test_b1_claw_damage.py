"""Real sword swings hit visible pincers rather than an enclosing boss rectangle."""

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from hit_stop import HITSTOP_DURATION
from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import B1EncounterStage, BOSS_HALF_HP, BOSS_MAX_HP
from tools.preview_b1_intro import SIZE


DT = 1 / 60
BOSS_X = 1800


class B1ClawDamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(*SIZE)
        cls.addClassCleanup(pico.close_canvas)
        cls.stage = B1EncounterStage()
        cls.addClassCleanup(cls.stage.close)

    def prepare(self, *, state="ready", phase="first", facing=1, age=0):
        stage = self.stage
        stage.reset()
        stage.state, stage.phase, stage.boss_facing = state, phase, facing
        stage.boss_x, stage.age = BOSS_X, age
        stage.boss_hp = BOSS_MAX_HP if phase == "first" else BOSS_HALF_HP
        stage.player.world_left = 0
        stage.player.terrain = ()
        stage.combat.attack = Attack.CLAW if state == "claw" else None
        return stage

    def fixed_pose_swing(self, x, y, facing, *, downward=False):
        """Advance the real weapon while holding the reviewed enemy art pose fixed."""
        stage, player = self.stage, self.stage.player
        self.assertTrue(player.recover_at(x, y, 0))
        player.facing = facing
        swing_before = player.swing_id
        kinds = set()
        for tick in range(90):
            player.update(0, False, DT, crouch_held=downward, attack_pressed=tick == 0)
            if player.slash is not None:
                kinds.add(player.slash[2])
            stage._check_player_strike()
            if player.swing_id > swing_before and player.attack_time is None and player.slash is None:
                break
        else:
            self.fail("The real player sword animation did not complete")
        self.assertGreater(player.swing_id, swing_before)
        return kinds

    def test_standing_hits_both_idle_and_walking_pincers_in_either_facing(self):
        # Independently reviewed idle/scuttle art places pincers near boss +/-400.
        # These player positions are not derived from the runtime hitbox helper.
        for state in ("ready", "approach"):
            for phase in ("first", "second"):
                for facing in (-1, 1):
                    for side in (-1, 1):
                        with self.subTest(state=state, phase=phase, facing=facing, side=side):
                            stage = self.prepare(state=state, phase=phase, facing=facing)
                            hp = stage.boss_hp
                            self.fixed_pose_swing(BOSS_X + side * 600, 0, -side)
                            self.assertEqual(stage.boss_hp, hp - stage.player.attack_power)
                            self.assertGreater(stage.hit_flash_remaining, 0)
                            self.assertEqual(stage.take_hitstop(), HITSTOP_DURATION)

    def test_centered_torso_swing_misses_between_the_pincers(self):
        for y in (0, 220):
            with self.subTest(y=y):
                stage = self.prepare()
                self.fixed_pose_swing(BOSS_X - 40, y, 1)
                self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
                self.assertIsNone(stage.sword_impact)
                self.assertEqual(stage.take_hitstop(), 0)

    def test_floor_jump_can_hit_nonattacking_claw_during_windup_without_cancel(self):
        stage = self.prepare(state="claw", age=.60)
        player = stage.player
        self.assertTrue(player.recover_at(1200, 0, 0))
        player.facing = 1
        stage.advance(DT, jump_pressed=True, jump_held=True)
        attacked = False
        for _ in range(45):
            pressed = not attacked and player.y >= 80
            attacked = attacked or pressed
            stage.advance(DT, jump_held=True, attack_pressed=pressed)
            if stage.boss_hp < BOSS_MAX_HP:
                break
        else:
            self.fail("A real jump and horizontal sword never reached the exposed left pincer")
        self.assertGreater(player.y, 0)
        self.assertFalse(player.grounded)
        self.assertEqual(player.attack_animation_key, "air_attack")
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - player.attack_power)
        self.assertEqual((stage.state, stage.boss_facing, stage.combat.attack),
                         ("claw", 1, Attack.CLAW))
        self.assertLess(stage.age, stage.claw.impact)
        before = stage.age
        stage.advance(DT, jump_held=True)
        self.assertGreater(stage.age, before)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - player.attack_power)
        self.assertEqual(stage.health.current, 100)

    def test_raised_pincer_requires_matching_height_and_keeps_attack_state(self):
        stage = self.prepare(state="claw", age=.70)
        # The right pincer has moved from its idle floor pose to raw y66..204.
        self.fixed_pose_swing(2400, 0, -1)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
        before = stage.state, stage.age, stage.boss_facing, stage.combat.attack
        kinds = self.fixed_pose_swing(2520, 650, -1)
        self.assertIn("air_attack", kinds)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - stage.player.attack_power)
        self.assertEqual((stage.state, stage.age, stage.boss_facing, stage.combat.attack), before)

    def test_combat_roar_exposes_pincers_and_flash_without_interrupting_the_pattern(self):
        stage = self.prepare(state="combat_roar", age=self.stage.apex_ms / 1000 + .2)
        stage.combat.attack = Attack.ROAR
        left, bottom, right, top = stage._claw_hitboxes()[0]
        before = stage.state, stage.age, stage.boss_x
        kinds = self.fixed_pose_swing(left - 70, bottom + 20, 1)
        self.assertIn("air_attack", kinds)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - stage.player.attack_power)
        self.assertEqual((stage.state, stage.age, stage.boss_x), before)
        self.assertIs(stage.combat.attack, Attack.ROAR)
        self.assertGreater(stage.hit_flash_remaining, 0)
        self.assertEqual(stage.take_hitstop(), HITSTOP_DURATION)
        stage.draw(show_hitboxes=True)  # Exercises the lit roar atlas's flash texture as well.

    def test_air_downward_sword_hits_a_pincer_once_per_swing(self):
        stage = self.prepare()
        kinds = self.fixed_pose_swing(2180, 380, -1, downward=True)
        self.assertIn("air_down_attack", kinds)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - stage.player.attack_power)
        self.fixed_pose_swing(2180, 380, -1, downward=True)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - 2 * stage.player.attack_power)

    def test_visible_airborne_boss_pincer_can_be_hit_before_landing(self):
        stage = self.prepare(state="jump")
        stage.age = stage.jump.ends[69] + .001
        self.assertLess(stage.age, stage.jump.impact)
        self.fixed_pose_swing(1200, 180, 1)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP - stage.player.attack_power)

    def test_shell_states_and_empty_jump_frame_do_not_leave_ghost_pincers(self):
        for state in ("withdraw", "hidden", "boulder_fall", "reveal", "wait_floor"):
            with self.subTest(state=state):
                stage = self.prepare(state=state, phase="shell")
                self.fixed_pose_swing(2400, 0, -1)
                self.assertEqual(stage.boss_hp, BOSS_HALF_HP)
                self.assertIsNone(stage.sword_impact)
                self.assertEqual(stage.take_hitstop(), 0)
        stage = self.prepare(state="jump")
        stage.age = stage.jump.offscreen + .01
        self.fixed_pose_swing(2400, 0, -1)
        self.assertEqual(stage.boss_hp, BOSS_MAX_HP)
        self.assertIsNone(stage.sword_impact)
        self.assertEqual(stage.take_hitstop(), 0)


if __name__ == "__main__":
    unittest.main()
