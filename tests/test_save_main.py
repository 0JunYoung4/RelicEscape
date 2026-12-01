"""Exercise default startup and final saves through the actual game loop."""

import gc
from itertools import count
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
from autosave import AutosaveSession
from save_game import SaveStore
from save_menu import MenuResult
from save_state import new_state
from lower_caves import RELIC_X
import opening_cave


def keydown(key):
    event = pico.Event(pico.SDL_KEYDOWN)
    event.key = key
    return event


class SaveMainTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SaveStore(self.directory.name)
        self.addCleanup(gc.collect)

    def test_default_title_selects_a_slot_and_starts_at_the_very_beginning(self):
        calls = []

        def title(fullscreen):
            calls.append("title")
            return False

        def menu(fullscreen, store, **kwargs):
            calls.append("slots")
            self.assertTrue(all(slot["status"] == "empty" for slot in store.list_slots()))
            return MenuResult("new", 2, fullscreen)

        with patch.dict(os.environ, {"RELIC_ESCAPE_SAVE_DIR": self.directory.name}), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", side_effect=title), \
                patch.object(main, "run_save_menu", side_effect=menu), \
                patch.object(main, "show_loading_progress", return_value=True), \
                patch.object(main, "prepare_main_rooms", return_value=(None, None)) as prepare, \
                patch.object(main, "poll_events", return_value=[pico.Event(pico.SDL_QUIT)]), \
                patch.object(main, "LowerCaves", side_effect=AssertionError("Must begin before the lower rooms")):
            main.main()
        state = self.store.read(2)
        self.assertEqual(calls, ["title", "slots"])
        prepare.assert_called_once()
        self.assertEqual(state["room"], "opening")
        self.assertEqual(state["player"]["pose"], list(opening_cave.SPAWN))
        self.assertFalse(state["progress"]["has_relic"])
        self.assertEqual(self.store.list_slots()[0]["status"], "empty")

    def test_close_and_escape_save_the_last_position_and_load_it_next_session(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        state = new_state()
        state["player"]["pose"][0] = 810
        state["player"]["health"] = 63
        state["play_seconds"] = 42
        self.store.write(1, state)
        for exit_event in (pico.Event(pico.SDL_QUIT), keydown(pico.SDLK_ESCAPE)):
            players = []
            player_type = main.Player
            ticks = count()

            def make_player(*args, **kwargs):
                players.append(player_type(*args, **kwargs))
                return players[-1]

            def events():
                tick = next(ticks)
                if tick == 0:
                    return []
                players[0].recover_at(1170, opening_cave.GROUND_Y, 0)
                return [exit_event]

            session = AutosaveSession(self.store, 1, play_seconds=42)
            with patch.object(main, "Player", side_effect=make_player), \
                    patch.object(main, "poll_events", side_effect=events), \
                    patch.object(main, "read_movement", return_value=(0, False, False)), \
                    patch.object(pico, "SDL_GetKeyboardFocus", return_value=True), \
                    patch.object(main, "sleep"):
                result = main.run_opening_cave(False, initial_state=state, save_session=session)
            self.assertIsNone(result) if exit_event.type == pico.SDL_QUIT else self.assertFalse(result)
            saved = self.store.read(1)
            self.assertEqual(saved["player"]["pose"][0], 1170)
            self.assertEqual(saved["player"]["health"], 63)
            self.assertGreater(saved["play_seconds"], 42)
            self.assertTrue(self.store.path(1).with_suffix(".bak").exists())
            del players[:]

    def test_unexpected_loop_exit_flushes_the_latest_snapshot(self):
        def fail_loop(fullscreen, *, save_session, **kwargs):
            state = new_state()
            state["player"]["pose"][0] = 1400
            save_session.latest_state = state
            raise RuntimeError("simulated interruption")

        with patch.dict(os.environ, {"RELIC_ESCAPE_SAVE_DIR": self.directory.name}), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", return_value=False), \
                patch.object(main, "run_save_menu", return_value=MenuResult("new", 3, False)), \
                patch.object(main, "run_opening_cave", side_effect=fail_loop), \
                self.assertRaisesRegex(RuntimeError, "simulated interruption"):
            main.main()
        self.assertEqual(self.store.read(3)["player"]["pose"][0], 1400)

    def test_load_menu_restores_relic_health_and_position_and_r_keeps_progress(self):
        state = new_state()
        state["room"] = "gallery"
        state["player"]["pose"] = [RELIC_X, 0, 0]
        state["player"]["health"] = 71
        state["progress"]["has_relic"] = True
        state["defeated"]["gallery"] = [True, True]
        state["play_seconds"] = 95
        self.store.write(1, state)
        with patch.dict(os.environ, {"RELIC_ESCAPE_SAVE_DIR": self.directory.name}), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", return_value=False), \
                patch.object(main, "run_save_menu", return_value=MenuResult("load", 1, False)), \
                patch.object(main, "read_movement", return_value=(0, False, False)), \
                patch.object(pico, "SDL_GetKeyboardFocus", return_value=True), \
                patch.object(main, "poll_events", side_effect=([keydown(pico.SDLK_r)], [pico.Event(pico.SDL_QUIT)])), \
                patch.object(main, "sleep"):
            main.main()
        saved = self.store.read(1)
        self.assertEqual(saved["room"], "gallery")
        self.assertEqual(saved["player"]["pose"], [RELIC_X, 0, 0])
        self.assertEqual(saved["player"]["health"], 71)
        self.assertTrue(saved["progress"]["has_relic"])
        self.assertEqual(saved["defeated"]["gallery"], [True, True])
        self.assertGreaterEqual(saved["play_seconds"], 95)

    def test_back_and_quit_from_slots_do_not_create_a_save(self):
        with patch.dict(os.environ, {"RELIC_ESCAPE_SAVE_DIR": self.directory.name}), \
                patch.object(main, "configure_display", return_value=False), \
                patch.object(main, "run_title", side_effect=(False, None)), \
                patch.object(main, "run_save_menu", return_value=MenuResult("back", None, False)), \
                patch.object(main, "run_opening_cave") as run:
            main.main()
            run.assert_not_called()
        self.assertFalse(list(Path(self.directory.name).glob("slot-*")))
