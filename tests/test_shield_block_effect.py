"""Shield contact sparks are single events with their own exported lifetime."""

from ctypes import byref, c_ubyte
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from hit_impact import HitImpact
from lower_caves import LowerCaves
from main import Camera
from player import Player
from shield_block_effect import ShieldBlockImpact, load_block_sparks
from shield_soldier import ShieldSoldier


class ShieldBlockEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        pico.close_canvas()

    def encounter(self, direction=1):
        shield = ShieldSoldier(1000, 0, 400, 1600)
        shield.direction = direction
        player = Player(shield.x + direction * 110, 0, 4800)
        player.swing_id = 1
        player.slash = (0, -direction, "attack")
        room = LowerCaves.__new__(LowerCaves)
        room.room = "route_b"
        room.route_a = room.route_c = None
        room.route_b = SimpleNamespace(
            shield=shield, enemies=(shield,), activate_enemies=lambda player: None,
            enemy_target=lambda enemy, player: player.get_hitbox(),
        )
        room.hit_impacts, room.projectiles = [], []
        room.pending_hitstop = 0.0
        return player, shield, room

    def test_one_accepted_block_creates_one_spark_without_damage_flash_or_hitstop(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                player, shield, room = self.encounter(direction)
                hp = shield.hp
                with patch("shield_block_effect.load_block_sparks", side_effect=AssertionError("block reloaded sparks")), \
                        patch("player.load_image", side_effect=AssertionError("block loaded an image")):
                    room.update_enemies(player, 0)
                effect, = room.hit_impacts
                self.assertIsInstance(effect, ShieldBlockImpact)
                self.assertIs(effect.animation, shield.block_sparks)
                self.assertEqual(shield.hp, hp)
                self.assertEqual(shield.hit_flash_remaining, 0)
                self.assertEqual(shield.knockback_remaining, 0)
                self.assertEqual(room.take_hitstop(), 0)
                self.assertEqual(effect.age, 0)
                for _ in range(3):
                    room.update_enemies(player, 0)
                    self.assertEqual(room.hit_impacts, [effect])
                player.swing_id += 1
                room.update_enemies(player, 0)
                self.assertEqual(len(room.hit_impacts), 2)
                self.assertIsNot(room.hit_impacts[1], effect)

    def test_whiff_rear_damage_and_dead_guard_do_not_emit_block_sparks(self):
        for contact in ("whiff", "rear", "dead"):
            with self.subTest(contact=contact):
                player, shield, room = self.encounter()
                if contact == "whiff":
                    player.x += 300
                elif contact == "rear":
                    player.x = shield.x - 110
                    player.slash = (0, 1, "attack")
                else:
                    shield.hp = 0
                room.update_enemies(player, 0)
                self.assertFalse(any(isinstance(effect, ShieldBlockImpact) for effect in room.hit_impacts))
                self.assertEqual(len(room.hit_impacts), 1 if contact == "rear" else 0)

    def test_bashing_guard_still_emits_a_single_block_spark(self):
        player, shield, room = self.encounter()
        shield.bash_time = shield.bash_start
        room.update_enemies(player, 0)
        effect, = room.hit_impacts
        self.assertIsInstance(effect, ShieldBlockImpact)
        self.assertIsNone(shield.block_time)
        room.update_enemies(player, 0)
        self.assertEqual(room.hit_impacts, [effect])

    def test_contact_uses_each_shield_face_and_vertical_overlap_and_remains_in_world_space(self):
        animation = load_block_sparks()
        body = (1000, 100, 96, 120)
        for direction in (-1, 1):
            for bottom, top, expected_y in ((120, 180, 150), (50, 130, 115), (200, 270, 210)):
                with self.subTest(direction=direction, bottom=bottom, top=top):
                    strike = (900, bottom, 1100, top)
                    effect = ShieldBlockImpact.from_strike(strike, body, direction, animation)
                    self.assertEqual((effect.x, effect.y, effect.facing),
                                     (1000 + direction * 48, expected_y, direction))
        player, shield, room = self.encounter()
        room.update_enemies(player, 0)
        effect, = room.hit_impacts
        contact = effect.x, effect.y
        shield.x += 200
        player.update(0, False, .02)
        self.assertEqual((effect.x, effect.y), contact)

    def test_exported_lifetime_expires_independently_of_damage_sparks_and_enter_clears_it(self):
        cave = SimpleNamespace(width=960, height=540, shaft=SimpleNamespace(w=4096))
        room = LowerCaves(cave)
        room.room = "gallery"
        player = Player(600, 0, 4800)
        animation = load_block_sparks()
        block = ShieldBlockImpact(1000, 60, 1, animation)
        damage = HitImpact(1000, 60, 0, 1)
        self.assertAlmostEqual(block.duration, .221)
        self.assertLess(block.duration, damage.duration)
        room.hit_impacts = [block, damage]
        room.update_effects((block.duration + damage.duration) / 2, player)
        self.assertEqual(room.hit_impacts, [damage])
        room.update_effects(damage.duration, player)
        self.assertEqual(room.hit_impacts, [])
        room.hit_impacts.append(ShieldBlockImpact(1000, 60, 1, animation))
        room.enter(player, Camera(960, 4800))
        self.assertEqual(room.hit_impacts, [])

    def test_render_selects_the_exported_frame_mirrors_and_preserves_texture_and_renderer_state(self):
        animation = load_block_sparks()
        camera = SimpleNamespace(zoom=.45, world_to_screen=lambda x, y: ((x - 900) * .45 + 80, y * .45 + 100))
        texture = animation.image.texture
        original_alpha = c_ubyte()
        original_color = [c_ubyte() for _ in range(3)]
        original_blend = pico.SDL_BlendMode()
        pico.SDL_GetTextureAlphaMod(texture, byref(original_alpha))
        pico.SDL_GetTextureColorMod(texture, *(byref(channel) for channel in original_color))
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(original_blend))
        try:
            pico.SDL_SetTextureAlphaMod(texture, 173)
            pico.SDL_SetTextureColorMod(texture, 153, 187, 211)
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
            for direction in (-1, 1):
                effect = ShieldBlockImpact(1048, 60, direction, animation, age=.034)
                frame = animation.frames[animation.frame_at(effect.age)]
                with self.subTest(direction=direction), \
                        patch.object(animation.image, "clip_composite_draw", wraps=animation.image.clip_composite_draw) as draw:
                    pico.SDL_ClearError()
                    effect.draw(camera)
                    self.assertFalse(pico.SDL_GetError())
                    draw.assert_called_once()
                    self.assertEqual(draw.call_args.args[0], frame["x"])
                    self.assertEqual(draw.call_args.args[5], "h" if direction < 0 else "")
            alpha, blend = c_ubyte(), pico.SDL_BlendMode()
            color = [c_ubyte() for _ in range(3)]
            pico.SDL_GetTextureAlphaMod(texture, byref(alpha))
            pico.SDL_GetTextureColorMod(texture, *(byref(channel) for channel in color))
            pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend))
            self.assertEqual(alpha.value, 173)
            self.assertEqual([channel.value for channel in color], [153, 187, 211])
            self.assertEqual(blend.value, pico.SDL_BLENDMODE_ADD)
            effect.age = effect.duration
            with patch.object(animation, "draw") as draw:
                effect.draw(camera)
                draw.assert_not_called()
        finally:
            pico.SDL_SetTextureAlphaMod(texture, original_alpha.value)
            pico.SDL_SetTextureColorMod(texture, *(channel.value for channel in original_color))
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, original_blend)


if __name__ == "__main__":
    unittest.main()
