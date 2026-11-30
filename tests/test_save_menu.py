"""Save selection cannot overwrite a record without a separate confirmation."""

import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico
from save_menu import SaveMenuArt, SaveMenuController, run_save_menu


SLOTS = [
    {"slot": 1, "status": "ready", "location": "유물 통로", "play_seconds": 374,
     "saved_at": "2026-12-01T03:20:10+00:00"},
    {"slot": 2, "status": "empty"},
    {"slot": 3, "status": "corrupt"},
]


def key(value):
    return SimpleNamespace(type=pico.SDL_KEYDOWN, key=value)


class SaveMenuControllerTests(unittest.TestCase):
    def setUp(self):
        self.menu = SaveMenuController(SLOTS)

    def test_load_and_new_are_distinct_actions_and_empty_cannot_load(self):
        self.assertEqual(self.menu.on_event(key(pico.SDLK_RETURN)), ("load", 1))
        self.menu.on_event(key(pico.SDLK_DOWN))
        self.assertEqual(self.menu.selected, 1)
        self.assertEqual(self.menu.focus, "new")
        self.assertFalse(self.menu.can_load)
        self.assertIsNone(self.menu.activate("load"))
        self.assertIn("빈 기록", self.menu.notice)
        self.assertEqual(self.menu.activate("new"), ("new", 2))

    def test_new_on_used_slot_requires_confirmation_and_defaults_to_cancel(self):
        self.menu.on_event(key(pico.SDLK_RIGHT))
        self.assertIsNone(self.menu.on_event(key(pico.SDLK_RETURN)))
        self.assertTrue(self.menu.confirming)
        self.assertFalse(self.menu.confirm_overwrite)
        self.assertIsNone(self.menu.on_event(key(pico.SDLK_RETURN)))
        self.assertFalse(self.menu.confirming)
        self.assertIsNone(self.menu.activate("new"))
        self.menu.on_event(key(pico.SDLK_RIGHT))
        self.assertEqual(self.menu.on_event(key(pico.SDLK_RETURN)), ("new", 1))

    def test_corrupt_slot_is_not_loaded_but_recovered_backup_is(self):
        self.menu.choose_slot(2)
        self.assertIsNone(self.menu.activate("load"))
        self.assertIn("읽을 수 없습니다", self.menu.notice)
        self.assertIsNone(self.menu.activate("new"))
        self.assertEqual(self.menu.confirm_slot, 3)
        recovered = SaveMenuController([{"slot": 1, "status": "recovered"}])
        self.assertEqual(recovered.activate("load"), ("load", 1))

    def test_escape_cancels_confirmation_then_goes_back_but_close_quits(self):
        self.menu.activate("new")
        self.assertIsNone(self.menu.on_event(key(pico.SDLK_ESCAPE)))
        self.assertFalse(self.menu.confirming)
        self.assertEqual(self.menu.on_event(key(pico.SDLK_ESCAPE)), ("back", None))
        self.assertEqual(self.menu.on_event(SimpleNamespace(type=pico.SDL_QUIT)), ("quit", None))

    def test_mouse_selects_slot_then_only_the_clicked_action_runs(self):
        x, y = self.menu.layout["slot_centers"][1]
        self.menu.on_event(SimpleNamespace(type=pico.SDL_MOUSEBUTTONDOWN,
                                          button=pico.SDL_BUTTON_LEFT, x=x, y=540-y))
        self.assertEqual(self.menu.current["slot"], 2)
        x, y, _, _ = self.menu.layout["buttons"]["new"]
        self.assertEqual(self.menu.on_event(SimpleNamespace(type=pico.SDL_MOUSEBUTTONDOWN,
                         button=pico.SDL_BUTTON_LEFT, x=x, y=540-y)), ("new", 2))

    def test_double_clicking_new_cannot_click_through_to_overwrite(self):
        x, y, _, _ = self.menu.buttons["new"]
        event = SimpleNamespace(type=pico.SDL_MOUSEBUTTONDOWN, button=pico.SDL_BUTTON_LEFT, x=x, y=540-y)
        self.assertIsNone(self.menu.on_event(event))
        self.assertTrue(self.menu.confirming)
        self.assertIsNone(self.menu.on_event(event))
        self.assertFalse(self.menu.confirming)

    def test_loop_returns_the_action_and_restores_resources_after_display_toggle(self):
        store, toggle = Mock(), Mock(return_value=True)
        store.list_slots.return_value = SLOTS
        with patch("save_menu.SaveMenuArt") as art, patch("save_menu.poll_events", return_value=[
                key(pico.SDLK_F11), key(pico.SDLK_RETURN)]):
            result = run_save_menu(False, store, toggle_fullscreen=toggle)
        self.assertEqual((result.action, result.slot, result.fullscreen), ("load", 1, True))
        toggle.assert_called_once_with(True)
        art.return_value.close.assert_called_once()


class SaveMenuRenderTests(unittest.TestCase):
    def test_generated_controls_render_all_statuses_and_confirmation_without_sdl_errors(self):
        pico.open_canvas(960, 540)
        art = None
        try:
            art = SaveMenuArt()
            menu = SaveMenuController(SLOTS, notice="자동 저장된 기록을 선택하세요.")
            pico.SDL_ClearError()
            art.draw(menu)
            self.assertFalse(pico.SDL_GetError())
            menu.activate("new")
            art.draw(menu)
            self.assertFalse(pico.SDL_GetError())
            self.assertEqual(len(art.sprites), 5)
        finally:
            if art is not None:
                art.close()
                del art
            pico.close_canvas()


if __name__ == "__main__":
    unittest.main()
