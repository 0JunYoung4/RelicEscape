import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from footsteps import crossed_contact
from player import Player


class FootstepTests(unittest.TestCase):
    def test_contact_crosses_without_repeating_and_wraps(self):
        contacts = (0, .4)
        self.assertTrue(crossed_contact(None, 0, .8, contacts))
        self.assertFalse(crossed_contact(.4, .4, .8, contacts))
        self.assertTrue(crossed_contact(.38, .42, .8, contacts))
        self.assertFalse(crossed_contact(.42, .47, .8, contacts))
        self.assertTrue(crossed_contact(.79, .81, .8, contacts))

    def test_actual_player_plays_quiet_walk_only(self):
        pico.open_canvas(960, 540)
        try:
            player = Player(240, 0, 2400)
            self.assertEqual([sound.get_volume() for sound in player.footsteps.sounds], [56] * 3)
            for _ in range(60):
                player.update(1, False, 1 / 60)
            self.assertGreater(pico.Mix_Playing(-1), 0)
            self.assertEqual(player.footsteps.index, 0)  # Three contacts, cycling all three files.
            player.footsteps = Mock()

            for _ in range(45):
                player.update(0, False, 1 / 60)
            for _ in range(60):
                player.update(1, True, 1 / 60)
            player.update(1, False, 1 / 60, jump_pressed=True)
            self.assertFalse(player.grounded)
            for _ in range(8):
                player.update(1, False, 1 / 60)
            player.recover_at(0, 0, 0)
            player._move_horizontal(-300)
            stopped = player.x
            for _ in range(85):
                player.update(-1, False, 1 / 60)
            self.assertEqual(player.x, stopped)
            player.footsteps.play.assert_not_called()
            player.footsteps = None
        finally:
            pico.close_canvas()
