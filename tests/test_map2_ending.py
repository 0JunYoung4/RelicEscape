"""Walk from the summit through the separate room and back to the opening cave."""

from itertools import count
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
import opening_cave
import opening_return
from autosave import AutosaveSession
from map2_ascent import Map2Ascent
from map2_ending import Map2Ending, load_ending
from map2_layout import load_ascent
from opening_return import OpeningReturn
from player import WORLD_MARGIN
from save_game import SaveStore
from save_state import new_state


class EndingRoomTests(unittest.TestCase):
    def test_main_crosses_both_boundaries_and_ends_at_the_opening_cave_exit(self):
        connector_spawn = load_ascent()["summit_passage"]["return_spawn"]
        hall_spawn = load_ending()["spawn"]
        state = new_state()
        state.update(room="map2_ascent", resume_safe=True)
        state["player"]["pose"] = list(connector_spawn)
        state["progress"].update(has_relic=True, b1_cleared=True, bridge_release_seen=True,
                                 map2_checkpoint=True, map2_gate_completed=True)
        visits = []
        return_frames = []
        at_sigil = False
        frames = count(1)
        ticks = count(0, 1 / 60)

        def observe_ascent(stage, player, camera, *_args, **_kwargs):
            if not visits or visits[-1][0] != "map2_ascent":
                visits.append(("map2_ascent", (player.x, player.y)))

        def observe_hall(stage, player, camera, *_args, **_kwargs):
            nonlocal at_sigil
            if visits[-1][0] != "map2_ending":
                visits.append(("map2_ending", (player.x, player.y)))
            at_sigil = stage.at_marker(player)

        def observe_return(stage, player, camera, *_args, **_kwargs):
            if visits[-1][0] != "opening_return":
                visits.append(("opening_return", (player.x, player.y)))
            return_frames.append((stage.collapse_elapsed, stage.collapse_active, camera.x, player.x))

        def move():
            returning = len(visits) == 2
            running = bool(visits and visits[-1][0] == "opening_return")
            return (1 if returning else -1), running, False

        def poll():
            self.assertLess(next(frames), 2400, visits)
            if at_sigil and visits[-1][0] == "map2_ending":
                event = pico.Event(pico.SDL_KEYDOWN)
                event.key = pico.SDLK_e
                return [event]
            return []

        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        with TemporaryDirectory() as directory:
            session = AutosaveSession(SaveStore(directory), 1)
            with (patch.object(main, "poll_events", poll),
                  patch.object(main, "read_movement", move),
                  patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
                  patch.object(main, "present_cave_frame"),
                  patch.object(main, "sync_gameplay_audio"),
                  patch.object(main, "run_ending", return_value=False) as ending,
                  patch.object(opening_return.SFX, "play") as sounds,
                  patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
                  patch.object(pico, "SDL_GetKeyboardState", return_value=[0] * 512),
                  patch.object(Map2Ascent, "draw", observe_ascent),
                  patch.object(Map2Ending, "draw", observe_hall),
                  patch.object(OpeningReturn, "draw", observe_return)):
                self.assertFalse(main.run_opening_cave(False, initial_state=state, save_session=session))
            ending.assert_called_once_with(False)
            saved = session.store.read(1)

        self.assertEqual([room for room, _ in visits],
                         ["map2_ascent", "map2_ending", "map2_ascent", "map2_ending", "opening_return"])
        self.assertEqual(visits[1][1], tuple(hall_spawn))
        self.assertEqual(visits[2][1], tuple(connector_spawn[:2]))
        self.assertEqual(visits[3][1], tuple(hall_spawn))
        self.assertGreater(visits[4][1][0], opening_cave.WORLD_WIDTH / 2)
        self.assertEqual(visits[4][1][1], opening_cave.GROUND_Y)
        tuning = opening_return.TUNING
        tremor_frames = [sample for sample in return_frames if -tuning.tremor_duration <= sample[0] < 0]
        self.assertTrue(tremor_frames)
        self.assertAlmostEqual(tremor_frames[0][2] - return_frames[0][2], tuning.pan_distance)
        self.assertTrue(all(sample[3] == visits[4][1][0] for sample in return_frames if sample[0] < 0))
        self.assertTrue(any(active and age >= tuning.emerge_delay for age, active, *_ in return_frames))
        self.assertFalse(return_frames[-1][1])
        self.assertEqual([call.args[0] for call in sounds.call_args_list
                          if call.args[0] in ("opening_tremor", "opening_quake")],
                         ["opening_tremor", "opening_quake"])
        self.assertEqual(saved["room"], "opening_return")
        self.assertTrue(saved["progress"]["map2_gate_completed"])
        self.assertEqual(saved["player"]["pose"][:2], [WORLD_MARGIN, opening_cave.GROUND_Y])
