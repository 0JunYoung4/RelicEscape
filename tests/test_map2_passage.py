"""Exercise the walk to the ending sigil, local reveal, and save/retry paths."""

from copy import deepcopy
from itertools import count
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from autosave import AutosaveSession
from game_config import GAMEPLAY
from health import Health
import main
from main import Camera, RelicTravel
from map2_ascent import Map2Ascent
from map2_layout import load_ascent
from map2_passage import PassageReveal
from pico2d import pico2d as pico
from player import Player, WORLD_MARGIN
from save_game import SaveStore
from save_state import capture_state, restore_state
from section_layout import collision_bounds


DT = 1 / 60
PASSAGE_SAVE_X = -1500


class PassageRevealTests(unittest.TestCase):
    def setUp(self):
        self.settings = deepcopy(load_ascent()["ending_passage"])
        self.mouth = self.settings["bounds"][2]
        self.floor = self.settings["bounds"][1]

    def box(self, left, *, bottom=None):
        bottom = self.floor if bottom is None else bottom
        return left, bottom, left + 24, bottom + 60

    def test_fades_in_point_three_seconds_independent_of_frame_partition(self):
        self.assertEqual(GAMEPLAY.map2_passage.fade_duration, .3)
        inside, outside = self.box(self.mouth - 80), self.box(self.mouth + 100)
        for steps in ((.15,), (DT,) * 9, (.04, .07, .04)):
            with self.subTest(steps=steps):
                reveal = PassageReveal(self.settings)
                reveal.reset(outside)
                for dt in steps:
                    reveal.update(inside, dt)
                self.assertAlmostEqual(reveal.opacity, .5)
                reveal.update(inside, .15)
                self.assertAlmostEqual(reveal.opacity, 0)
                reveal.update(inside, 1)
                self.assertEqual(reveal.opacity, 0)

    def test_boundary_hysteresis_prevents_cover_flicker(self):
        reveal = PassageReveal(self.settings)
        enter = self.mouth + self.settings["reveal_margin"]
        leave = self.mouth + self.settings["reset_margin"]
        between = (enter + leave) / 2
        reveal.reset(self.box(between))
        self.assertFalse(reveal.inside)
        reveal.update(self.box(enter - 1), .1)
        self.assertTrue(reveal.inside)
        for left in (between, enter + 1, leave - 1, between):
            reveal.update(self.box(left), DT)
            self.assertTrue(reveal.inside)
        reveal.update(self.box(leave + 1), DT)
        self.assertFalse(reveal.inside)
        reveal.update(self.box(between), DT)
        self.assertFalse(reveal.inside)

    def test_reversing_direction_reverses_fade_without_an_opacity_jump(self):
        reveal = PassageReveal(self.settings)
        inside, outside = self.box(self.mouth - 80), self.box(self.mouth + 100)
        reveal.update(inside, .12)
        self.assertAlmostEqual(reveal.opacity, .6)
        reveal.update(outside, .06)
        self.assertAlmostEqual(reveal.opacity, .8)
        reveal.update(inside, .06)
        self.assertAlmostEqual(reveal.opacity, .6)
        reveal.update(inside, -.5)
        self.assertAlmostEqual(reveal.opacity, .6)
        reveal.update(outside, .3)
        self.assertEqual(reveal.opacity, 1)

    def test_reset_opens_loaded_interior_and_closes_outside_the_passage(self):
        reveal = PassageReveal(self.settings)
        inside = self.box(self.mouth - 300)
        reveal.reset(inside)
        self.assertTrue(reveal.inside)
        self.assertEqual(reveal.opacity, 0)
        for box in (self.box(self.mouth + 100),
                    self.box(self.mouth - 300, bottom=self.floor - 100),
                    self.box(self.mouth - 300, bottom=self.settings["bounds"][3])):
            with self.subTest(box=box):
                reveal.reset(box)
                self.assertFalse(reveal.inside)
                self.assertEqual(reveal.opacity, 1)
        disabled = PassageReveal(None)
        disabled.reset(inside)
        disabled.update(inside, .3)
        self.assertFalse(disabled.inside)
        self.assertEqual(disabled.opacity, 1)


class PassageRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        pico.close_canvas()

    def setUp(self):
        self.stage = Map2Ascent(art=Mock())
        self.player = Player(0, -420, 1120)
        self.camera = Camera(960, 1120)
        self.stage.enter(self.player, self.camera)
        self.health = Health(self.stage.spawn_pose)
        self.travel = RelicTravel()
        self.now = 0

    def step(self, direction=0, *, keys=()):
        self.now += DT
        return self.stage.update(
            self.player, self.camera, DT, self.now, self.health, self.travel,
            pressed_keys=set(keys), direction=direction, running=False,
            crouching=False, jump_held=False,
        )

    def enter_checkpoint(self):
        self.stage.checkpoint_reached = self.stage.gate_completed = True
        self.stage.enter(self.player, self.camera)
        self.health = Health(self.stage.spawn_pose)

    def lower_fixture(self):
        """Keep real ascent/restore behavior without loading unrelated map-one artwork."""
        stage = self.stage
        lower = SimpleNamespace(
            ascent=stage, room="map2_ascent", route=None,
            route_a=None, route_b=None, route_c=None, has_relic=True,
            combat_phase="cleared", b1_cleared=True, bridge_release_seen=True,
            approach_return_room="route_a", pillbugs=(), combat_pillbugs=(),
            golems=(), in_bridge_span=False, relic_fragments=0,
            take_hitstop=lambda: 0, prepare_ascent=lambda: stage,
            enter=lambda actor, view, **kwargs: stage.enter(actor, view),
            follow_camera=lambda actor, view: stage.follow_camera(actor, view),
        )
        return lower

    def interior_state(self):
        self.enter_checkpoint()
        self.assertTrue(self.player.recover_at(PASSAGE_SAVE_X, self.stage.passage["bounds"][1], 0))
        self.stage.follow_camera(self.player, self.camera)
        lower = self.lower_fixture()
        state = capture_state(self.player, self.health, lower, SimpleNamespace())
        return lower, state

    def test_walk_to_end_and_back_keeps_solid_floor_and_restores_front_cover(self):
        self.enter_checkpoint()
        floor = self.stage.passage["bounds"][1]
        end = next(obj for obj in self.stage.section["objects"]
                   if obj["id"] == self.stage.passage["end_wall"])
        end_face = collision_bounds(end)[2]
        for _ in range(600):
            self.assertIsNone(self.step(-1))
            self.assertTrue(self.player.grounded)
            self.assertFalse(self.player._overlaps_terrain())
            self.assertEqual(self.player.y, floor)
            if -800 < self.player.x < -700:
                self.assertFalse(self.stage.at_ending_marker(self.player))
        self.assertLess(self.player.x, -2000)
        self.assertAlmostEqual(self.player.get_hitbox()[0], end_face)
        self.assertTrue(self.stage.at_ending_marker(self.player))
        self.assertEqual(self.stage.passage_reveal.opacity, 0)
        self.assertLess(self.camera.x, -400)
        self.assertEqual(self.camera.zoom, .5)
        for _ in range(600):
            self.step(1 if self.player.x < 180 else 0)
        self.assertTrue(self.player.grounded)
        self.assertGreater(self.player.x, 160)
        self.assertFalse(self.stage.passage_reveal.inside)
        self.assertEqual(self.stage.passage_reveal.opacity, 1)
        self.assertEqual(self.player.world_left, -360)
        self.assertAlmostEqual(self.camera.x, -400)
        self.assertEqual(self.camera.zoom, .5)

    def test_ending_sigil_takes_priority_over_the_relic_for_grounded_players(self):
        self.enter_checkpoint()
        self.assertIsNone(self.step(keys=(pico.SDLK_e,)))
        self.assertIsNotNone(self.travel.anchor)

        left, floor, right, _ = self.stage.passage["marker_bounds"]
        x = (left + right) / 2
        self.assertTrue(self.player.recover_at(x, floor + 60, 0))
        self.assertFalse(self.stage.at_ending_marker(self.player))
        self.assertIsNone(self.step(keys=(pico.SDLK_e,)))
        self.assertIsNone(self.travel.anchor)

        self.assertTrue(self.player.recover_at(x, floor, 0))
        self.assertIsNone(self.step())
        self.assertTrue(self.stage.at_ending_marker(self.player))
        self.travel.place_or_recall(self.player, self.now)
        anchor = self.travel.anchor
        self.assertEqual(self.step(keys=(pico.SDLK_e,)), "ending")
        self.assertIs(self.travel.anchor, anchor)

    def test_lower_floor_retains_original_world_limit_and_camera(self):
        for _ in range(180):
            self.step(-1)
        self.assertEqual(self.player.world_left, -360)
        self.assertEqual(self.player.x, -360 + WORLD_MARGIN)
        self.assertTrue(self.player.grounded)
        self.assertEqual(self.camera.x, -400)
        self.assertEqual(self.camera.zoom, .5)
        self.assertEqual(self.stage.passage_reveal.opacity, 1)
        # Coordinates behind the lower building must not open its outside boundary.
        self.stage.apply_player_bounds(self.player, (-500, 2000, 0))
        self.assertEqual(self.player.world_left, -360)

    def test_save_restores_deep_interior_pose_with_cover_already_open(self):
        lower, state = self.interior_state()
        self.assertTrue(state["resume_safe"])
        self.assertEqual(state["player"]["pose"], [PASSAGE_SAVE_X, 3038, 0])
        self.assertTrue(state["progress"]["map2_checkpoint"])
        self.stage.enter(self.player, self.camera)
        self.assertEqual(self.stage.passage_reveal.opacity, 1)
        restored, health = restore_state(
            state, self.player, self.camera, SimpleNamespace(height=540),
            SimpleNamespace(reset=Mock()), lower_factory=lambda: lower,
        )
        self.assertIs(restored, lower)
        self.assertEqual((self.player.x, self.player.y, self.player.crouch_time), (PASSAGE_SAVE_X, 3038, 0))
        self.assertTrue(self.player.grounded)
        self.assertFalse(self.player._overlaps_terrain())
        self.assertEqual(health.safe_pose, (PASSAGE_SAVE_X, 3038, 0))
        self.assertEqual(self.stage.passage_reveal.opacity, 0)
        self.assertTrue(self.stage.passage_reveal.inside)
        self.assertLess(self.camera.x, -400)
        self.stage.enter(self.player, self.camera)
        self.assertEqual((self.player.x, self.player.y), (220, 3038))
        self.assertEqual(self.stage.passage_reveal.opacity, 1)
        self.assertFalse(self.stage.passage_reveal.inside)
        self.assertEqual(self.camera.x, -400)

    def test_main_restart_from_saved_interior_returns_to_opaque_checkpoint(self):
        lower, state = self.interior_state()
        restart = pico.Event(pico.SDL_KEYDOWN)
        restart.key = pico.SDLK_r
        ticks, frames = count(0, DT), []

        def observe(stage, player, camera, *_args, **_kwargs):
            frames.append((player.x, player.y, stage.passage_reveal.opacity,
                           stage.passage_reveal.inside, camera.x))

        with TemporaryDirectory() as directory:
            session = AutosaveSession(SaveStore(directory), 1)
            with (patch.object(main.opening_cave, "OpeningCave", return_value=SimpleNamespace(width=960, height=540)),
                  patch.object(main, "LowerCaves", return_value=lower),
                  patch.object(main, "RelicTutorial", return_value=SimpleNamespace(active=False, close=Mock())),
                  patch.object(main, "poll_events", side_effect=([], [restart], [pico.Event(pico.SDL_QUIT)])),
                  patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
                  patch.object(main, "read_movement", return_value=(0, False, False)),
                  patch.object(main, "sync_gameplay_audio"),
                  patch.object(main, "present_cave_frame"),
                  patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
                  patch.object(pico, "SDL_GetKeyboardState", return_value=[0] * 512),
                  patch.object(Map2Ascent, "draw", observe)):
                self.assertIsNone(main.run_opening_cave(False, initial_state=state, save_session=session))
            self.assertEqual(len(frames), 2)
            self.assertEqual(frames[0][:4], (PASSAGE_SAVE_X, 3038, 0, True))
            self.assertEqual(frames[1], (220, 3038, 1, False, -400))
            saved = session.store.read(1)
            self.assertEqual(saved["player"]["pose"], [220, 3038, 0])
            self.assertTrue(saved["progress"]["map2_checkpoint"])
            self.assertTrue(saved["progress"]["map2_gate_completed"])

    def test_main_loop_enters_the_ending_and_keeps_the_saved_sigil_position(self):
        lower, state = self.interior_state()
        left, floor, right, _ = self.stage.passage["marker_bounds"]
        pose = [(left + right) / 2, floor, 0]
        state["player"]["pose"] = pose.copy()
        interact = pico.Event(pico.SDL_KEYDOWN)
        interact.key = pico.SDLK_e
        ticks = count(0, DT)

        with TemporaryDirectory() as directory:
            session = AutosaveSession(SaveStore(directory), 1)
            with (patch.object(main.opening_cave, "OpeningCave", return_value=SimpleNamespace(width=960, height=540)),
                  patch.object(main, "LowerCaves", return_value=lower),
                  patch.object(main, "RelicTutorial", return_value=SimpleNamespace(active=False, close=Mock())),
                  patch.object(main, "poll_events", return_value=[interact]),
                  patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
                  patch.object(main, "read_movement", return_value=(0, False, False)),
                  patch.object(main, "sync_gameplay_audio"),
                  patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
                  patch.object(pico, "SDL_GetKeyboardState", return_value=[0] * 512),
                  patch.object(main, "run_ending", return_value=False) as ending):
                self.assertIs(main.run_opening_cave(False, initial_state=state, save_session=session), False)
            ending.assert_called_once_with(False)
            saved = session.store.read(1)
            self.assertEqual(saved["room"], "map2_ascent")
            self.assertEqual(saved["player"]["pose"], pose)


if __name__ == "__main__":
    unittest.main()
