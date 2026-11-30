"""Verify random spacing and solid landing surfaces independently of rendering."""

from random import Random
import unittest

from tools.b1_roar_rockfall import RoarRockfall


class RoarRockfallTests(unittest.TestCase):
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
