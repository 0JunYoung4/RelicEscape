"""Damage-only flashes preserve attack state, alpha cutouts, and shared sprites."""

import gc
import os
from ctypes import c_ubyte
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from PIL import Image, ImageChops
from pico2d import pico2d as pico

from crystal_golem import CrystalGolem
from enemy_hit_feedback import FLASH_DURATION, flash_strength
from pillbug import Pillbug
from player import Animation
from shield_soldier import ShieldSoldier


class EnemyHitFeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(320, 200)

    @classmethod
    def tearDownClass(cls):
        gc.collect()
        pico.close_canvas()

    def test_golem_flash_refreshes_only_for_new_hits_without_interrupting_attack(self):
        golem = CrystalGolem(400, 600)
        golem.attack_time, golem.attack_target = .60, (100, 70)
        direction = golem.direction
        strike = (450, 0, 550, 100)
        self.assertTrue(golem.check_strike(strike, 1, 1, 1))
        self.assertEqual(golem.hit_flash_remaining, FLASH_DURATION)
        golem.update(.02, (), (), 1920)
        self.assertAlmostEqual(golem.attack_time, .62)
        self.assertEqual((golem.attack_target, golem.direction), ((100, 70), direction))
        remaining = golem.hit_flash_remaining
        self.assertFalse(golem.check_strike(strike, 1, 1, 1))
        self.assertEqual(golem.hit_flash_remaining, remaining)
        self.assertTrue(golem.check_strike(strike, 1, 1, 2))
        self.assertEqual(golem.hit_flash_remaining, FLASH_DURATION)
        golem.update(FLASH_DURATION, (), (), 1920)
        self.assertEqual(flash_strength(golem), 0)

    def test_miss_spawn_and_dead_target_do_not_flash_but_lethal_hit_does(self):
        bug = Pillbug(500, 700, 0)
        strike = (bug.x - 40, 0, bug.x + 40, 60)
        self.assertFalse(bug.check_strike((0, 0, 20, 60), 1, 12, 1))
        self.assertEqual(bug.hit_flash_remaining, 0)
        bug.begin_emergence()
        self.assertFalse(bug.check_strike(strike, 1, 12, 2))
        self.assertEqual(bug.hit_flash_remaining, 0)
        bug.phase = "crawl"
        self.assertTrue(bug.check_strike(strike, 1, 30, 3))
        self.assertEqual(bug.hit_flash_remaining, FLASH_DURATION)
        self.assertFalse(bug.check_strike(strike, 1, 12, 4))
        bug.update(FLASH_DURATION, (), (), 1920)
        self.assertEqual(flash_strength(bug), 0)

    def test_shield_block_has_no_damage_flash_and_rear_hit_does(self):
        guard = ShieldSoldier(600, 0, 400, 900)
        strike = (570, 0, 630, 100)
        self.assertFalse(guard.check_strike(strike, 700, 12, 1))
        self.assertEqual(guard.hit_flash_remaining, 0)
        self.assertTrue(guard.check_strike(strike, 500, 12, 2))
        self.assertEqual(guard.hit_flash_remaining, FLASH_DURATION)
        del guard
        gc.collect()

    def test_rendered_flash_is_cut_out_and_does_not_bleed_to_shared_animation(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "sprite.png"
            sprite = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
            sprite.paste((22, 30, 42, 255), (2, 2, 8, 10))
            sprite.paste((40, 50, 60, 100), (8, 4, 10, 8))
            sprite.save(path)
            animation = Animation(path, [{"x": 0, "y": 0, "width": 12, "height": 12}],
                                  (6, 12), 4, 0)
            camera = SimpleNamespace(zoom=1, world_to_screen=lambda x, y: (x, y + 40))

            def render(strength):
                pico.SDL_SetRenderDrawColor(pico.renderer, 10, 16, 24, 255)
                pico.SDL_RenderClear(pico.renderer)
                animation.draw(70, 0, -1, 0, camera, flash=strength)
                animation.draw(170, 0, 1, 0, camera)
                pixels = (c_ubyte * (320 * 200 * 4))()
                self.assertEqual(pico.SDL_RenderReadPixels(pico.renderer, None,
                                 pico.SDL_PIXELFORMAT_RGBA32, pixels, 320 * 4), 0)
                return Image.frombytes("RGBA", (320, 200), bytes(pixels))

            normal = render(0)
            flashed = render(1)
            difference = ImageChops.difference(normal, flashed).convert("RGB")
            self.assertIsNotNone(difference.getbbox())
            self.assertEqual(normal.crop((140, 0, 210, 200)).tobytes(),
                             flashed.crop((140, 0, 210, 200)).tobytes())
            # Every unchanged-alpha background texel remains untouched: no rectangle.
            bg = (10, 16, 24, 255)
            before, after = normal.tobytes(), flashed.tobytes()
            for offset in range(0, len(before), 4):
                if before[offset:offset + 4] == bytes(bg):
                    self.assertEqual(after[offset:offset + 4], bytes(bg))
            self.assertEqual(normal.tobytes(), render(0).tobytes())
            self.assertEqual(animation.image._hit_flash_source, path)
            del animation
            gc.collect()


if __name__ == "__main__":
    unittest.main()
