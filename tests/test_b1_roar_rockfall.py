"""Verify random spacing, ground-only impacts and falling/landing feedback."""

from random import Random
import unittest

from health import Health, MAX_HEALTH
from tools.b1_roar_rockfall import (RoarRockfall, FallingRock, ROCK_DAMAGE, SHAKE_TIME,
                                    ROAR_STUN_TIME, IMPACT_TIME, ROAR_SHAKE_TIME, roar_camera_shake)


class RoarRockfallTests(unittest.TestCase):
    def test_roar_shakes_after_stun_during_sustained_voice_and_fades_out(self):
        fall = RoarRockfall(Random(17))
        fall.start(.72, 0, 4820, 1360)
        for age in (1.10, 1.40, 2.10, 2.80, 3.10):
            dx, dy = roar_camera_shake(age, .72)
            self.assertNotEqual((dx, dy), (0, 0))
            self.assertNotEqual(fall.shake_offset(age), (0, 0))
        amplitudes = [max(map(abs, roar_camera_shake(1.1 + tick / 50, .72))) for tick in range(100)]
        self.assertGreater(sum(amplitudes) / len(amplitudes), 3)
        for tick in range(400):
            dx, dy = fall.shake_offset(tick / 100)
            self.assertLessEqual(abs(dx), 12)
            self.assertLessEqual(abs(dy), 9)
        near_end = roar_camera_shake(.72 + ROAR_SHAKE_TIME - .001, .72)
        self.assertLess(max(map(abs, near_end)), .05)
        self.assertEqual(fall.shake_offset(4.1), (0, 0))
        fall.clear()
        self.assertEqual(fall.shake_offset(1.4), (0, 0))

    def test_falling_rumble_and_landing_shake_are_bounded_and_settle(self):
        fall = RoarRockfall()
        rock = FallingRock(0, 500, 75, 0, 1300)
        fall.rocks = [rock]
        self.assertEqual(fall.shake_offset(rock.release - .01), (0, 0))
        rumble = fall.shake_offset(rock.release + .15)
        self.assertNotEqual(rumble, (0, 0))
        self.assertLessEqual(abs(rumble[0]), .65)
        self.assertLessEqual(abs(rumble[1]), .85)
        offset = fall.shake_offset(rock.impact + .03)
        self.assertNotEqual(offset, (0, 0))
        fall.rocks = [rock, FallingRock(0, 1000, 75, 0, 1300), FallingRock(0, 1500, 75, 0, 1300)]
        self.assertEqual(fall.shake_offset(rock.impact + .03), offset)
        for step in range(19):
            dx, dy = fall.shake_offset(rock.impact + step * .01)
            self.assertLessEqual(abs(dx), 1.54)
            self.assertLessEqual(abs(dy), 2.8)
        self.assertEqual(fall.shake_offset(rock.impact + SHAKE_TIME + .001), (0, 0))
        fall.clear()
        self.assertEqual(fall.shake_offset(rock.impact), (0, 0))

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

    def test_existing_invulnerability_is_respected(self):
        fall = RoarRockfall()
        health = Health((0, 0, 0))
        rock = FallingRock(0, 500, 50, 0, 1300)
        fall.rocks = [rock]
        body = (480, 0, 520, 140)
        health.take_enemy_hit((500, 0), 2, 10)
        self.assertFalse(fall.check_hit(rock.release, rock.impact, body, health, 2.1))
        self.assertEqual(health.current, MAX_HEALTH - 10)

    def test_whole_ceiling_rocks_have_independent_timing_after_stun(self):
        fall = RoarRockfall(Random(17))
        fall.start(.72, 0, 4820, 1360)
        first = [r.x for r in fall.rocks]
        self.assertEqual(len(first), 9)
        spatial = sorted(fall.rocks, key=lambda rock: rock.x)
        self.assertLess(spatial[0].x, 4820 * .15)
        self.assertGreater(spatial[-1].x, 4820 * .85)
        self.assertTrue(all(0 < r.x - r.half_width < r.x + r.half_width < 4820 for r in spatial))
        self.assertTrue(all(b.x - b.half_width - (a.x + a.half_width) > 100
                            for a, b in zip(spatial, spatial[1:])))
        releases = [r.release for r in fall.rocks]
        self.assertTrue(all(b - a > .05 for a, b in zip(releases, releases[1:])))
        self.assertTrue(all(r.birth >= .72 + ROAR_STUN_TIME for r in fall.rocks))
        self.assertLess(max(r.impact + IMPACT_TIME for r in fall.rocks), 4)
        self.assertEqual(fall.shake_offset(.71), (0, 0))
        self.assertNotEqual(fall.shake_offset(.80), (0, 0))
        self.assertNotEqual(fall.shake_offset(.72 + ROAR_STUN_TIME + .01), (0, 0))
        fall.start(.72, 0, 4820, 1360)
        self.assertNotEqual(first, [r.x for r in fall.rocks])
        fall.clear()
        self.assertEqual(fall.rocks, [])

    def test_rocks_continue_below_platform_height_and_land_on_lowest_floor(self):
        fall = RoarRockfall(Random(8))
        fall.start(.72, 100, 2300, 1360)
        for rock in fall.rocks:
            self.assertEqual(rock.surface, 0)
            self.assertEqual(rock.center_y(rock.release), rock.start_y)
            below_platform = rock.release + .90
            self.assertLess(rock.center_y(below_platform) + rock.height / 2, 500)
            self.assertAlmostEqual(rock.center_y(rock.impact) - rock.height / 2, 0)
            health = Health((0, 0, 0))
            self.assertTrue(fall.check_hit(below_platform, rock.impact,
                                          (rock.x - 20, 0, rock.x + 20, 140), health, 3))
            self.assertEqual(health.current, MAX_HEALTH - ROCK_DAMAGE)
