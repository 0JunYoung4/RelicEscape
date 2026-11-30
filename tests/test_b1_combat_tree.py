"""Exercise occasional roar insertion without SDL or random player damage."""

from random import Random
from types import SimpleNamespace
import unittest

from tools.b1_combat_tree import Attack, B1CombatTree, OPENING, SECOND_PHASE, Status


class _Stage:
    def __init__(self, phase="first"):
        self.health = SimpleNamespace(current=100)
        self.boss_hp = 192
        self.phase = phase
        self.shell_event_active = self.half_health_reached = False
        self.player_in_claw_range = True
        self.started = []
        self.ended = None

    def start_attack(self, attack):
        self.started.append(attack)

    def advance_attack(self, dt):
        return Status.SUCCESS

    def start_shell_event(self):
        self.shell_event_active = True

    def end_combat(self, *, victory=False):
        self.ended = victory


class B1CombatTreeTests(unittest.TestCase):
    def test_roars_follow_three_to_five_regular_attacks_and_never_repeat(self):
        tree, stage = B1CombatTree(Random(12)), _Stage()
        for _ in range(50):
            tree.tick(stage, 0)
            tree.tick(stage, .1)
        self.assertEqual(tuple(stage.started[:2]), OPENING)
        regular, roars = 0, 0
        for attack in stage.started:
            if attack is Attack.ROAR:
                self.assertIn(regular, (3, 4, 5))
                regular = 0
                roars += 1
            else:
                regular += 1
        self.assertGreater(roars, 5)
        tree.reset()
        self.assertIsNone(tree.attack)
        self.assertEqual(tree.completed, 0)
        self.assertIn(tree.next_roar_at, (3, 4, 5))

    def test_shell_transition_has_priority_and_second_phase_order_survives_roar(self):
        tree, stage = B1CombatTree(Random(3)), _Stage()
        tree.completed = tree.next_roar_at = 3
        stage.half_health_reached = True
        tree.tick(stage, 0)
        self.assertTrue(stage.shell_event_active)
        self.assertEqual(stage.started, [])
        tree, stage = B1CombatTree(Random(3)), _Stage("second")
        for _ in range(12):
            tree.tick(stage, 0)
            tree.tick(stage, .1)
        normal = [a for a in stage.started if a is not Attack.ROAR]
        self.assertEqual(normal, [SECOND_PHASE[i % 4] for i in range(len(normal))])
        self.assertIn(Attack.ROAR, stage.started)

    def test_death_and_victory_interrupt_an_active_roar(self):
        for victory in (False, True):
            tree, stage = B1CombatTree(), _Stage()
            tree.attack = Attack.ROAR
            if victory:
                stage.boss_hp = 0
            else:
                stage.health.current = 0
            tree.tick(stage, .1)
            self.assertIsNone(tree.attack)
            self.assertEqual(stage.ended, victory)
