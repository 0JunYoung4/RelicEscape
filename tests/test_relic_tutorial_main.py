"""Acquire the real relic and exercise the paused overlay in the main SDL loop."""

import gc
import os
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
from autosave import AutosaveSession
from lower_caves import LowerCaves, RELIC_X
from save_game import SaveStore
from save_state import new_state


def keydown(key):
    event = pico.Event(pico.SDL_KEYDOWN)
    event.key = key
    return event


class RelicTutorialMainTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        self.addCleanup(gc.collect)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SaveStore(directory.name)
        self.state = new_state()
        self.state["room"] = "gallery"
        self.state["player"]["pose"] = [RELIC_X, 0, 0]
        self.state["defeated"]["gallery"] = [True, True]

    def drive(self, decide, *, state=None):
        state = self.state if state is None else state
        context = SimpleNamespace(frame=0, time=10.0, focused=True, moving=False,
                                  tutorial=None, room=None, player=None, travel=None,
                                  frames=[], updates=0, effects=0, enemy_updates=0)
        session = AutosaveSession(self.store, 1)
        capture, present = main.capture_state, main.present_cave_frame
        tutorial_type, travel_type = main.RelicTutorial, main.RelicTravel
        update, effects, enemies = LowerCaves.update, LowerCaves.update_effects, LowerCaves.update_enemies

        def make_tutorial():
            context.tutorial = tutorial_type()
            return context.tutorial

        def make_travel():
            context.travel = travel_type()
            return context.travel

        def capture_state(player, health, lower, approach):
            context.player, context.room = player, lower
            return capture(player, health, lower, approach)

        def record_update(room, *args, **kwargs):
            context.updates += 1
            return update(room, *args, **kwargs)

        def record_effects(room, *args, **kwargs):
            context.effects += 1
            return effects(room, *args, **kwargs)

        def record_enemies(room, *args, **kwargs):
            context.enemy_updates += 1
            return enemies(room, *args, **kwargs)

        def events():
            self.assertLess(context.frame, 70, "tutorial did not finish")
            context.time += .25
            result = decide(context)
            context.frame += 1
            return result

        def record_frame(health, relic_center, frame_start, **kwargs):
            present(health, relic_center, frame_start, **kwargs)
            tutorial, player = context.tutorial, context.player
            context.frames.append({
                "active": tutorial.active, "phase": tutorial.phase, "alpha": tutorial.alpha,
                "ready": tutorial.can_dismiss, "now": kwargs["now"],
                "play_seconds": session.play_seconds, "pose": (player.x, player.y),
                "animation": player.animation_time, "attack": player.attack_time,
                "room_id": id(context.room), "anchor": context.travel.anchor,
                "updates": (context.updates, context.effects, context.enemy_updates),
            })

        with patch.object(main, "RelicTutorial", side_effect=make_tutorial), \
                patch.object(main, "RelicTravel", side_effect=make_travel), \
                patch.object(main, "capture_state", side_effect=capture_state), \
                patch.object(main, "present_cave_frame", side_effect=record_frame), \
                patch.object(main, "poll_events", side_effect=events), \
                patch.object(main, "perf_counter", side_effect=lambda: context.time), \
                patch.object(main, "sleep"), \
                patch.object(main, "read_movement", side_effect=lambda: (int(context.moving), False, False)), \
                patch.object(pico, "SDL_GetKeyboardFocus", side_effect=lambda: context.focused), \
                patch.object(LowerCaves, "update", new=record_update), \
                patch.object(LowerCaves, "update_effects", new=record_effects), \
                patch.object(LowerCaves, "update_enemies", new=record_enemies):
            main.run_opening_cave(False, initial_state=state, save_session=session)
        return context

    def test_pickup_pauses_until_a_fresh_x_and_close_never_attacks_or_buffers_actions(self):
        progress = SimpleNamespace(early=False, ready_frames=0, closed_at=None)

        def events(ctx):
            if ctx.frame == 0:
                return [keydown(pico.SDLK_e)]
            tutorial = ctx.tutorial
            if tutorial.active:
                ctx.moving = True
                if not progress.early:
                    progress.early = True
                    self.assertTrue(self.store.read(1)["progress"]["has_relic"])
                    return [keydown(key) for key in
                            (pico.SDLK_x, pico.SDLK_e, pico.SDLK_q, pico.SDLK_SPACE, pico.SDLK_r)]
                if tutorial.can_dismiss:
                    progress.ready_frames += 1
                    if progress.ready_frames == 3:
                        return [keydown(pico.SDLK_x)]
            elif progress.early:
                if progress.closed_at is None:
                    progress.closed_at = ctx.frame
                if ctx.frame >= progress.closed_at + 2:
                    return [pico.Event(pico.SDL_QUIT)]
            return []

        ctx = self.drive(events)
        self.assertGreaterEqual(progress.ready_frames, 3)
        first = next(i for i, frame in enumerate(ctx.frames) if frame["active"])
        closed = next(i for i in range(first + 1, len(ctx.frames)) if not ctx.frames[i]["active"])
        frozen = ctx.frames[first:closed + 1]
        for key in ("now", "play_seconds", "pose", "animation", "room_id", "updates"):
            self.assertEqual(len({frame[key] for frame in frozen}), 1, key)
        self.assertTrue(any(0 < frame["alpha"] < 1 for frame in frozen))
        self.assertTrue(any(frame["phase"] == "fade_out" for frame in frozen))
        self.assertTrue(all(frame["anchor"] is None and frame["attack"] is None for frame in ctx.frames))
        self.assertGreater(ctx.frames[-1]["now"], frozen[-1]["now"])
        self.assertGreater(ctx.frames[-1]["pose"][0], frozen[-1]["pose"][0])

    def test_focus_loss_freezes_read_delay_and_quitting_keeps_the_relic_without_replaying(self):
        progress = SimpleNamespace(paused=0)

        def lose_focus(ctx):
            if ctx.frame == 0:
                return [keydown(pico.SDLK_e)]
            if ctx.tutorial.active:
                progress.paused += 1
                ctx.focused = False
                if progress.paused == 5:
                    return [pico.Event(pico.SDL_QUIT)]
                return [keydown(pico.SDLK_x)]
            return []

        ctx = self.drive(lose_focus)
        frozen = [frame for frame in ctx.frames if frame["active"]]
        self.assertGreaterEqual(len(frozen), 4)
        self.assertTrue(all(frame["phase"] == "fade_in" and frame["alpha"] == 0 for frame in frozen))
        saved = self.store.read(1)
        self.assertTrue(saved["progress"]["has_relic"])
        loaded = self.drive(lambda ctx: [pico.Event(pico.SDL_QUIT)] if ctx.frame == 2 else [], state=saved)
        self.assertTrue(all(not frame["active"] for frame in loaded.frames))
