"""Verify random spacing and solid landing surfaces independently of rendering."""

from random import Random
import unittest

from health import Health, MAX_HEALTH
from tools.b1_roar_rockfall import RoarRockfall, FallingRock, ROCK_DAMAGE


class RoarRockfallTests(unittest.TestCase):
    def test_falling_sweep_hits_once_but_shadow_and_landed_rock_do_not(self):
        fall = RoarRockfall()
        health = Health((0, 0, 0))
        rock = FallingRock(0, 500, 50, 0, 1300)
        fall.rocks = [rock]
        body = (480, 0, 520, 140)
        self.assertFalse(fall.check_hit(0, rock.release, body, health, 1))
        self.assertTrue(fall.check_hit(rock.release, rock.impact + .1, body, health, 2))
        self.assertEqual(health.current, MAX_HEALTH - ROCK_DAMAGE)
        self.assertFalse(fall.check_hit(rock.release, rock.impact, body, health, 3))
        rock.spent = False
        self.assertFalse(fall.check_hit(rock.impact, rock.impact + .2, body, health, 4))

    def test_platform_shelters_player_and_existing_invulnerability_is_respected(self):
        fall = RoarRockfall()
        health = Health((0, 0, 0))
        rock = FallingRock(0, 500, 50, 500, 1300)
        fall.rocks = [rock]
        body = (480, 0, 520, 140)
        self.assertFalse(fall.check_hit(rock.release, rock.impact, body, health, 2))
        rock.surface = 0
        health.take_enemy_hit((500, 0), 2, 10)
        self.assertFalse(fall.check_hit(rock.release, rock.impact, body, health, 2.1))
        self.assertEqual(health.current, MAX_HEALTH - 10)

    def test_trials_change_positions_and_each_wave_leaves_gaps(self):
        fall = RoarRockfall(Random(17))
        fall.start(.72, 100, 2300, 1360, ())
        first = [r.x for r in fall.rocks]
        self.assertEqual(len(first), 9)
        for start in (0, 3, 6):
            wave = fall.rocks[start:start + 3]
            self.assertTrue(all(100 < r.x - r.half_width < r.x + r.half_width < 2300 for r in wave))
            self.assertTrue(all(b.x - b.half_width - (a.x + a.half_width) > 100
                                for a, b in zip(wave, wave[1:])))
        fall.start(.72, 100, 2300, 1360, ())
        self.assertNotEqual(first, [r.x for r in fall.rocks])
        fall.clear()
        self.assertEqual(fall.rocks, [])

    def test_rocks_land_on_highest_overlapping_platform(self):
        fall = RoarRockfall(Random(8))
        fall.start(.72, 100, 2300, 1360, ((0, 150, 2400, 200), (0, 400, 2400, 500)))
        for rock in fall.rocks:
            self.assertEqual(rock.surface, 500)
            self.assertEqual(rock.center_y(rock.release), rock.start_y)
            self.assertAlmostEqual(rock.center_y(rock.impact) - rock.height / 2, 500)
