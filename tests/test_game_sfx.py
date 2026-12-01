"""Verify gameplay sounds reach the actual SDL mixer and follow room changes."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from game_sfx import CLIPS, SFX
from health import Health
from main import sync_gameplay_audio
from player import Player
import right_bridge


class GameplayAudioTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(320, 180)
        self.addCleanup(pico.close_canvas)
        SFX.preload()
        self.addCleanup(SFX.close)
        self.assertEqual(SFX.sounds.keys(), CLIPS.keys())
        self.assertIsNotNone(SFX.music)

    def test_music_follows_real_room_boundaries(self):
        player = SimpleNamespace(x=0)
        room = SimpleNamespace(room="route_c", in_bridge_span=False)
        sync_gameplay_audio(None, player)
        self.assertTrue(pico.Mix_PlayingMusic())
        with patch.object(pico, "Mix_FadeInMusic", wraps=pico.Mix_FadeInMusic) as fade:
            sync_gameplay_audio(room, player)
            fade.assert_not_called()
            room.room = "b1"
            sync_gameplay_audio(room, player)
            self.assertFalse(pico.Mix_PlayingMusic())
            room.room = "right_bridge"
            player.x = right_bridge.WORLD_WIDTH - 1
            sync_gameplay_audio(room, player)
            fade.assert_called_once()
            self.assertTrue(pico.Mix_PlayingMusic())
            player.x += 1
            sync_gameplay_audio(room, player)
            self.assertFalse(pico.Mix_PlayingMusic())
            room.room = "map2_ascent"
            sync_gameplay_audio(room, player)
            fade.assert_called_once()

    def test_barrier_one_loop_fades_and_stops(self):
        player = SimpleNamespace(x=right_bridge.BARRIER[0])
        room = SimpleNamespace(room="bridge_approach", in_bridge_span=True,
                               bridge_sealed=True, bridge_release_age=None)
        sync_gameplay_audio(room, player)
        channel = SFX.hum_channel
        self.assertGreaterEqual(channel, 0)
        self.assertTrue(pico.Mix_Playing(channel))
        room.bridge_release_age = right_bridge.RELEASE_DURATION / 2
        sync_gameplay_audio(room, player)
        self.assertEqual(SFX.hum_channel, channel)
        self.assertEqual(SFX.sounds["barrier_hum"].get_volume(), SFX.mix["barrier_hum"] // 2)
        room.bridge_sealed = False
        sync_gameplay_audio(room, player)
        self.assertEqual(SFX.hum_channel, -1)
        self.assertFalse(pico.Mix_Playing(channel))

    def test_swing_hit_and_accepted_damage_are_distinct_cues(self):
        player = Player(200, 0, 600)
        health = Health((200, 0, 0))
        with patch.object(SFX, "play", wraps=SFX.play) as play:
            player.update(0, False, 1 / 60, attack_pressed=True)
            for _ in range(16):
                player.update(0, False, 1 / 60)
            play.assert_called_once_with("sword_swing")
            player.play_confirmed_hit()
            player.play_confirmed_hit()
            self.assertTrue(health.take_enemy_hit((200, 0), 1, 1))
            self.assertFalse(health.take_enemy_hit((200, 0), 1.03, 1))
            self.assertEqual([call.args[0] for call in play.call_args_list],
                             ["sword_swing", "monster_hit", "player_hurt"])
            self.assertGreater(pico.Mix_Playing(-1), 0)
