"""Damage recoil interrupts combat, respects solids, and restores held movement."""

import gc
import os
from ctypes import byref, c_ubyte
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from PIL import Image
from pico2d import pico2d as pico

from player import (
    Animation, CROUCH_DURATION, HURT, STANDING_HITBOX_HEIGHT, WALK_SPEED,
    WORLD_MARGIN, Player,
)


class PlayerHurtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(320, 240)

    @classmethod
    def tearDownClass(cls):
        gc.collect()
        pico.close_canvas()

    def test_damage_cancels_every_attack_and_movement_buffer(self):
        player = Player(600, 0, 2400)
        player.attack_time = .1
        player.buffered_attack_down = True
        player.slash = (0, 1, "attack")
        player.recoil_remaining = .1
        player.wall_jump_remaining = .1
        player.wall_jump_speed = 100
        player.jump_buffer_remaining = .1
        player.jump_origin_y = 0
        player.take_hit(-1)
        self.assertEqual((player.state, player.facing), ("hurt", 1))
        self.assertIsNone(player.attack_time)
        self.assertIsNone(player.buffered_attack_down)
        self.assertIsNone(player.slash)
        self.assertIsNone(player.get_attack_hitbox())
        self.assertIsNone(player.jump_origin_y)
        self.assertEqual((player.recoil_remaining, player.wall_jump_remaining,
                          player.jump_buffer_remaining, player.wall_jump_speed), (0, 0, 0, 0))
        player.update(1, True, .04, jump_pressed=True, crouch_held=True,
                      attack_pressed=True, jump_held=False)
        self.assertEqual(player.state, "hurt")
        self.assertLess(player.x, 600)
        self.assertGreater(player.y, 0)
        self.assertIsNone(player.attack_time)
        self.assertEqual(player.crouch_time, 0)

    def test_knockback_and_lift_do_not_depend_on_frame_rate_or_input_direction(self):
        for direction in (-1, 1):
            positions = []
            for steps in (1, 9, 36):
                with self.subTest(direction=direction, steps=steps):
                    player = Player(600, 0, 2400, spawn_y=200)
                    player.take_hit(direction)
                    for _ in range(steps):
                        player.update(-direction, True, HURT.hurt_duration / steps,
                                      jump_pressed=True, attack_pressed=True)
                    expected = HURT.knockback_speed * HURT.knockback_duration / 2
                    self.assertAlmostEqual(player.x, 600 + direction * expected)
                    self.assertEqual(player.hurt_remaining, 0)
                    self.assertEqual(player.state, "jump")
                    positions.append((player.x, player.y, player.vertical_speed))
            for position in positions[1:]:
                for actual, expected in zip(position, positions[0]):
                    self.assertAlmostEqual(actual, expected)

    def test_hurt_respects_walls_world_edges_low_ceilings_and_platforms(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                wall = (650, 0, 700, 400) if direction > 0 else (500, 0, 550, 400)
                player = Player(600, 0, 2400, terrain=(wall,))
                player.take_hit(direction)
                player.update(-direction, True, HURT.hurt_duration)
                self.assertFalse(player._overlaps_terrain())
                self.assertEqual(player.get_hitbox()[2 if direction > 0 else 0],
                                 wall[0 if direction > 0 else 2])
        player = Player(WORLD_MARGIN + 1, 0, 2400)
        player.take_hit(-1)
        player.update(0, False, HURT.hurt_duration)
        self.assertEqual(player.x, WORLD_MARGIN)
        ceiling = (0, STANDING_HITBOX_HEIGHT + 5, 2400, STANDING_HITBOX_HEIGHT + 50)
        platform = (0, 0, 2400, 100)
        player = Player(600, 100, 2400, terrain=(ceiling,), spawn_y=100)
        # Position this ceiling just above the supported player's head.
        player.terrain = ((0, 100 + ceiling[1], 2400, 100 + ceiling[3]), platform)
        player.take_hit(1)
        player.update(0, False, HURT.hurt_duration)
        self.assertFalse(player._overlaps_terrain())
        self.assertEqual((player.y, player.vertical_speed), (100, 0))

    def test_held_movement_resumes_and_stun_presses_do_not_queue_an_attack(self):
        player = Player(600, 0, 2400)
        player.take_hit(-1)
        player.update(1, False, HURT.hurt_duration + .1,
                      jump_pressed=True, attack_pressed=True)
        recoil = HURT.knockback_speed * HURT.knockback_duration / 2
        self.assertAlmostEqual(player.x, 600 - recoil + WALK_SPEED * .1)
        self.assertIsNone(player.attack_time)
        self.assertEqual(player.state, "walk")
        player.update(0, False, 0, attack_pressed=True)
        self.assertEqual(player.attack_time, 0)

    def test_hurt_can_stay_crouched_under_a_low_ceiling_and_recovery_clears_it(self):
        player = Player(600, 0, 2400, terrain=((0, 90, 2400, 180),))
        player.crouch_time = CROUCH_DURATION
        player.take_hit(1)
        self.assertEqual(player.crouch_time, CROUCH_DURATION)
        player.update(0, False, .04)
        self.assertEqual(player.state, "hurt")
        self.assertFalse(player._overlaps_terrain())
        self.assertTrue(player.recover_at(600, 0, CROUCH_DURATION))
        self.assertEqual((player.hurt_remaining, player.hurt_direction), (0, 0))
        self.assertEqual(player.state, "crouch")

    def test_hurt_pose_stays_visible_in_both_directions_and_restores_after_teleport(self):
        camera = SimpleNamespace(zoom=.5, world_to_screen=lambda x, y: (x - 450, y + 40))
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                player = Player(600, 0, 2400)
                player.take_hit(direction)
                before = player.get_hitbox()
                animation = player.animations["jump"]
                with patch.object(animation, "draw", wraps=animation.draw) as draw:
                    player.draw(camera, flash=1, opacity=.38)
                    draw.assert_called_once()
                    self.assertLess(draw.call_args.kwargs["rotation"] * direction, 0)
                self.assertEqual(player.get_hitbox(), before)
                self.assertTrue(player.teleport_to(600, 0, 0))
                self.assertEqual(player.hurt_remaining, 0)
                with patch.object(player.animations["idle"], "draw") as draw:
                    player.draw(camera)
                    draw.assert_called_once()

    def test_opacity_and_flash_preserve_shared_texture_modulation(self):
        camera = SimpleNamespace(zoom=1, world_to_screen=lambda x, y: (x, y + 40))
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "source.png"
            sprite = Image.new("RGBA", (12, 20), (0, 0, 0, 0))
            sprite.paste((30, 50, 70, 255), (2, 2, 10, 19))
            sprite.save(path)
            animation = Animation(path, [{"x": 0, "y": 0, "width": 12, "height": 20}],
                                  (6, 20), 4, 0)
            pico.SDL_SetTextureAlphaMod(animation.image.texture, 173)
            animation.draw(70, 0, 1, 0, camera, opacity=.38, flash=1, rotation=-.4)
            alpha = c_ubyte()
            pico.SDL_GetTextureAlphaMod(animation.image.texture, byref(alpha))
            self.assertEqual(alpha.value, 173)
            animation.draw(170, 0, -1, 0, camera)
            pico.SDL_GetTextureAlphaMod(animation.image.texture, byref(alpha))
            self.assertEqual(alpha.value, 173)
            del animation
            gc.collect()


if __name__ == "__main__":
    unittest.main()
