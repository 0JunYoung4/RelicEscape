import os
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
from menu_audio import MenuAudio


class MenuAudioTests(TestCase):
    def test_main_starts_title_loop_confirms_and_leaves_no_music(self):
        class Observed(MenuAudio):
            accepts = 0

            def accept(self):
                super().accept()
                type(self).accepts += 1
                self.case.assertTrue(pico.Mix_Playing(-1))

        Observed.case = self

        def at_title(fullscreen):
            self.assertTrue(pico.Mix_PlayingMusic())
            return fullscreen

        def in_game(fullscreen, **kwargs):
            self.assertTrue(pico.Mix_FadingMusic())
            pico.delay(.3)
            self.assertFalse(pico.Mix_PlayingMusic())
            return None

        with patch.object(main, "MenuAudio", Observed), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", side_effect=at_title), \
                patch.object(main, "run_opening_cave", side_effect=in_game):
            main.main(opening=True)
        self.assertEqual(Observed.accepts, 1)

    def test_accept_is_silent_on_title_cancel(self):
        with patch.object(main, "MenuAudio") as audio, \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", return_value=None):
            main.main(opening=True)
        audio.return_value.enter_title.assert_called_once()
        audio.return_value.leave_title.assert_called_once()
        audio.return_value.accept.assert_not_called()
        audio.return_value.close.assert_called_once()
