"""Exercise durable ascent checkpoint compatibility."""

from contextlib import ExitStack
from itertools import count
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from health import Health
from autosave import AutosaveSession
from pico2d import pico2d as pico
import main
from main import Camera
from map2_ascent import Map2Ascent
from player import CROUCH_DURATION, CROUCH_HITBOX_WIDTH, STANDING_HITBOX_WIDTH
from save_game import SaveStore
from save_state import capture_state, new_state, restore_state, validate_state
from section_layout import collision_bounds
from tools.verify_map2_ascent import AscentDriver, DT


class PositionPlayer:
    def __init__(self):
        self.world_left, self.world_width = 0, 1120
        self.facing, self.attack_power, self.hurt_remaining = 1, 12, 0
        self.recover_at(140, 0)

    def recover_at(self, x, y, crouch_time=0):
        self.x, self.y, self.crouch_time = x, y, crouch_time
        self.grounded = True
        return True


class AscentIntegrationTests(unittest.TestCase):
    def test_debug_start_delegates_input_and_retry_without_replacing_stage(self):
        player, cave = PositionPlayer(), SimpleNamespace(width=960, height=540)
        stage = Mock()
        stage.update.return_value = None
        lower = Mock(ascent=stage)
        lower.take_hitstop.return_value = 0
        lower.enter.side_effect = lambda actor, view: actor.recover_at(140, 0)
        tutorial = SimpleNamespace(active=False, close=Mock())
        travel = Mock(anchor=None)
        restart = pico.Event(pico.SDL_KEYDOWN)
        restart.key = pico.SDLK_r
        ticks = count(10, .02)
        replacements = (
            patch.object(main.opening_cave, "OpeningCave", return_value=cave),
            patch.object(main, "SigilApproach", return_value=Mock()),
            patch.object(main, "Player", return_value=player),
            patch.object(main, "RelicTravel", return_value=travel),
            patch.object(main, "RelicTutorial", return_value=tutorial),
            patch.object(main, "LowerCaves", return_value=lower),
            patch.object(main, "poll_events", side_effect=([], [restart], [pico.Event(pico.SDL_QUIT)])),
            patch.object(main, "read_movement", return_value=(1, True, False)),
            patch.object(main, "update_hitbox_visibility", return_value=False),
            patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
            patch.object(main, "present_cave_frame"),
            patch.object(pico, "load_image"),
            patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
            patch.object(pico, "SDL_GetKeyboardState", return_value=[0] * 512),
        )
        with ExitStack() as patches:
            for replacement in replacements:
                patches.enter_context(replacement)
            self.assertIsNone(main.run_opening_cave(False, start_in_map2=True))
        self.assertEqual(lower.enter.call_count, 2)
        self.assertEqual(stage.draw.call_count, 2)
        stage.update.assert_called_once()
        self.assertEqual(stage.update.call_args.kwargs["direction"], 1)
        self.assertTrue(stage.update.call_args.kwargs["running"])
        travel.reset.assert_called_once()

    def test_legacy_save_defaults_checkpoint_and_rejects_invalid_new_flag(self):
        state = new_state()
        del state["progress"]["map2_checkpoint"]
        del state["progress"]["map2_gate_completed"]
        self.assertFalse(validate_state(state)["progress"]["map2_checkpoint"])
        self.assertFalse(validate_state(state)["progress"]["map2_gate_completed"])
        self.assertNotIn("map2_checkpoint", state["progress"])
        state["progress"]["map2_checkpoint"] = True
        self.assertTrue(validate_state(state)["progress"]["map2_gate_completed"])
        state["progress"]["map2_gate_completed"] = "yes"
        with self.assertRaises(ValueError):
            validate_state(state)
        del state["progress"]["map2_gate_completed"]
        state["progress"]["map2_checkpoint"] = "yes"
        with self.assertRaises(ValueError):
            validate_state(state)

    def test_moving_device_resumes_at_checkpoint_before_restoring_pose(self):
        player, camera = PositionPlayer(), Camera(960, 1120)
        ascent = SimpleNamespace(checkpoint_reached=True, gate_completed=True, in_chamber=False,
                                 carriage=SimpleNamespace(relic_mounted=True),
                                 crossbow=SimpleNamespace(flight=None))
        lower = SimpleNamespace(ascent=ascent, route=None, route_a=None, route_b=None, route_c=None,
                                room="map2_ascent", has_relic=True, combat_phase="cleared", b1_cleared=True,
                                bridge_release_seen=True, approach_return_room="route_a", pillbugs=(),
                                combat_pillbugs=(), golems=(), in_bridge_span=False, follow_camera=Mock())
        lower.prepare_ascent = Mock(return_value=ascent)
        state = capture_state(player, Health((140, 0, 0)), lower, SimpleNamespace())
        self.assertEqual(state["room"], "map2_ascent")
        self.assertTrue(state["progress"]["map2_checkpoint"])
        self.assertFalse(state["resume_safe"])
        ascent.checkpoint_reached = False

        def enter(actor, view, **kwargs):
            self.assertTrue(ascent.checkpoint_reached)
            actor.recover_at(560, 2800)

        lower.enter = Mock(side_effect=enter)
        restored, health = restore_state(
            state, player, camera, SimpleNamespace(height=540), SimpleNamespace(reset=Mock()),
            lower_factory=lambda: lower,
        )
        self.assertIs(restored, lower)
        self.assertEqual(health.spawn_pose, (560, 2800, 0))
        self.assertEqual((player.x, player.y), health.spawn_pose[:2])

    def test_legacy_grounded_saves_resume_on_corresponding_platforms(self):
        pico.open_canvas(960, 540)
        self.addCleanup(pico.close_canvas)
        cave = main.opening_cave.OpeningCave(960, 540)
        lower = main.LowerCaves(cave)
        stage = lower.ascent = Map2Ascent(art=Mock())
        player, camera, approach = main.Player(0, -420, 1120), Camera(960, 1120), main.SigilApproach()
        platforms = {obj["id"]: collision_bounds(obj) for obj in stage.section["objects"]}
        step = platforms["lower-step-a"]
        second_step = platforms["lower-step-b"]
        cover = platforms["lower-cover-platform"]
        ledge = platforms["lower-landing"]
        gallery_left, _, _, gallery_top = stage.cover_gallery_bounds
        half_standing = STANDING_HITBOX_WIDTH / 2
        half_crouched = (STANDING_HITBOX_WIDTH + CROUCH_HITBOX_WIDTH) / 4
        crouching = CROUCH_DURATION / 2
        start = (*stage.section["spawn"], 0)
        cases = (
            ((700, 558, 0), False, (step[2] - half_standing, step[3], 0)),
            ((800, 918, 0), False, (platforms["lower-cover"][0] - half_standing, cover[3], 0)),
            ((646, 880, 0), False, (platforms["lower-cover"][0] - half_standing, cover[3], 0)),
            ((350, 1098, crouching), False, (ledge[0] + half_crouched, ledge[3], crouching)),
            # Version 1 saves from the later, alternating lower course.
            ((480, 524, 0), False, (480, step[3], 0)),
            ((970, 704, 0), False, (second_step[2] - half_standing, second_step[3], 0)),
            ((890, 1064, 0), False, (890, ledge[3], 0)),
            ((344.5, 2780, 0), True, (344.5, gallery_top, 0)),
            ((314.5, 2780, CROUCH_DURATION), True, (gallery_left + CROUCH_HITBOX_WIDTH / 2, gallery_top, CROUCH_DURATION)),
            ((390, 2846, 0), True, (390, gallery_top, 0)),
            ((600, 2860, 0), True, (600, gallery_top, 0)),
            ((390, 2846, 0), False, start),
            ((550, 333, 0), False, start),
            ((900, 378, 0), False, (900, 378, 0)),
        )
        for pose, gate_completed, expected in cases:
            with self.subTest(pose=pose, gate_completed=gate_completed):
                state = new_state()
                state.update(room="map2_ascent", resume_safe=True)
                state["player"].update(pose=pose, health=45, facing=-1)
                state["progress"].update(has_relic=True, map2_gate_completed=gate_completed)
                _, health = restore_state(state, player, camera, cave, approach, lower_factory=lambda: lower)
                self.assertTrue(player.grounded)
                self.assertFalse(player._overlaps_terrain())
                self.assertEqual((player.x, player.y, player.crouch_time), expected)
                self.assertEqual((health.current, player.facing), (45, -1))
                self.assertEqual(stage.gate_open, gate_completed)

    def test_only_relic_return_survives_save_and_restart_before_summit(self):
        pico.open_canvas(960, 540)
        self.addCleanup(pico.close_canvas)
        driver = AscentDriver()
        driver.reach_dock()
        driver.ride_rail()
        driver.place_relic()
        driver.drop_to_device()
        driver.open_gate()
        cave = main.opening_cave.OpeningCave(960, 540)
        lower = main.LowerCaves(cave)
        lower.room, lower.has_relic, lower.ascent = "map2_ascent", True, driver.stage
        approach = main.SigilApproach()

        with TemporaryDirectory() as directory:
            store = SaveStore(directory)
            pending = capture_state(driver.player, driver.health, lower, approach)
            self.assertFalse(pending["progress"]["map2_gate_completed"])
            self.assertEqual(pending["player"]["pose"], list(driver.stage.gate["recovery_spawn"]))
            actor = main.Player(0, -420, 1120)
            view = Camera(960, 1120)
            resumed, _ = restore_state(pending, actor, view, cave, main.SigilApproach())
            self.assertFalse(resumed.ascent.gate_open)
            self.assertEqual((actor.x, actor.y), tuple(driver.stage.gate["recovery_spawn"][:2]))

            driver.return_to_relic()
            completed = capture_state(driver.player, driver.health, lower, approach)
            self.assertTrue(completed["progress"]["map2_gate_completed"])
            self.assertFalse(completed["progress"]["map2_checkpoint"])
            store.write(1, completed)
            restart = pico.Event(pico.SDL_KEYDOWN)
            restart.key = pico.SDLK_r
            ticks = count(0, DT)
            states = []
            art = []

            def observe(stage, player, *_args, **_kwargs):
                states.append((stage.gate_open, player.x, player.y))
                art.append(stage.art)

            with (patch.object(main, "poll_events", side_effect=([], [restart], [pico.Event(pico.SDL_QUIT)])),
                  patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
                  patch.object(main, "present_cave_frame"), patch.object(Map2Ascent, "draw", observe)):
                main.run_opening_cave(False, initial_state=store.read(1), save_session=AutosaveSession(store, 1))
            self.assertEqual(states, [(True, *driver.pose), (True, *driver.stage.gate["recovery_spawn"][:2])])
            self.assertIs(art[0], art[1])
            self.assertTrue(store.read(1)["progress"]["map2_gate_completed"])

            # Start an exposed save at one hit of health and let the normal loop retry on death.
            left, _, right, top = driver.stage.laser_cover
            completed["player"].update(pose=[(left + right) / 2, top, 0], health=driver.stage.laser["damage"])
            store.write(1, completed)
            ticks = count(0, DT)
            states = []

            def observe_death(stage, player, camera, health, *_args, **_kwargs):
                states.append((stage.gate_open, player.x, player.y, health.current))

            events = (*([[]] * 540), [pico.Event(pico.SDL_QUIT)])
            with (patch.object(main, "poll_events", side_effect=events),
                  patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
                  patch.object(main, "present_cave_frame"), patch.object(Map2Ascent, "draw", observe_death)):
                main.run_opening_cave(False, initial_state=store.read(1), save_session=AutosaveSession(store, 1))
            self.assertTrue(any(health == 0 for _, _, _, health in states))
            self.assertEqual(states[-1][:3], (True, *driver.stage.gate["recovery_spawn"][:2]))
            self.assertGreater(states[-1][3], 0)
