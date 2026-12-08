"""Keep first room entry and saved retries on already prepared resources."""

from contextlib import ExitStack
import gc
from itertools import count
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
import opening_cave
from health import Health
from lower_caves import GALLERY_CEILING_Y, GALLERY_WIDTH, RELIC_X
from player import STANDING_HITBOX_HEIGHT, STANDING_HITBOX_WIDTH
from save_state import new_state, restore_state


class _PlayerState:
    """Position-only actor for loading tests; never create sprite textures."""

    def __init__(self):
        self.world_left = 0
        self.world_width = opening_cave.WORLD_WIDTH
        self.ground_y = opening_cave.GROUND_Y
        self.terrain = opening_cave.TERRAIN
        self.facing = 1
        self.attack_power = 1
        self.hurt_remaining = 0
        self.recover_at(*opening_cave.SPAWN)

    def recover_at(self, x, y, crouch_time=0):
        self.x, self.y, self.crouch_time = x, y, crouch_time
        self.grounded = True
        return True

    def get_hitbox(self):
        half = STANDING_HITBOX_WIDTH / 2
        return self.x - half, self.y, self.x + half, self.y + STANDING_HITBOX_HEIGHT


class RegionPreparationTests(unittest.TestCase):
    def test_preparation_finishes_all_room_art_before_play(self):
        cave, lower, stage, progress = Mock(), Mock(), Mock(), Mock(return_value=True)
        with patch.object(main, "LowerCaves", return_value=lower) as make_lower, \
                patch("tools.b1_encounter_stage.B1EncounterStage", return_value=stage) as make_boss:
            result = main.prepare_main_rooms(cave, progress=progress)

        self.assertEqual(result, (lower, stage))
        make_lower.assert_called_once_with(cave)
        lower.landing_scenery.assert_called_once_with()
        lower.art.gallery_scenery.assert_called_once_with(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X)
        lower.art.combat_scenery.assert_called_once_with()
        lower.prepare_routes.assert_called_once_with()
        lower.prepare_bridge.return_value.prepare_placement_art.assert_called_once_with()
        cave.ascent_art.assert_called_once_with()
        # Preparation may not bind or reposition the live game player.
        make_boss.assert_called_once_with()
        stage.close.assert_not_called()
        self.assertEqual(progress.call_args_list,
                         [call(step, main.REGION_LOAD_STEPS)
                          for step in range(1, main.REGION_LOAD_STEPS + 1)])

    def test_cancel_at_any_loading_checkpoint_stops_and_closes_a_built_boss(self):
        for stop in range(1, main.REGION_LOAD_STEPS + 1):
            with self.subTest(stop=stop):
                lower, stage = Mock(), Mock()
                progress = Mock(side_effect=lambda step, total: step != stop)
                with patch.object(main, "LowerCaves", return_value=lower) as make_lower, \
                        patch("tools.b1_encounter_stage.B1EncounterStage", return_value=stage) as make_boss:
                    self.assertIsNone(main.prepare_main_rooms(Mock(), progress=progress))
                self.assertEqual(progress.call_args_list,
                                 [call(step, main.REGION_LOAD_STEPS) for step in range(1, stop + 1)])
                if stop == 1:
                    make_lower.assert_not_called()
                if stop < main.REGION_LOAD_STEPS:
                    make_boss.assert_not_called()
                    stage.close.assert_not_called()
                else:
                    make_boss.assert_called_once_with()
                    stage.close.assert_called_once_with()


class PreparedRestoreTests(unittest.TestCase):
    def setUp(self):
        self.player = _PlayerState()
        self.camera = main.Camera(main.SCREEN_WIDTH, opening_cave.WORLD_WIDTH)
        self.cave = SimpleNamespace(width=main.SCREEN_WIDTH, height=main.SCREEN_HEIGHT)
        self.approach = SimpleNamespace(reset=Mock(), phase=None)

    def test_saved_lower_room_uses_the_prepared_instance_without_constructing_another(self):
        lower = SimpleNamespace(room=None, pillbugs=(), in_bridge_span=False,
                                follow_camera=Mock())

        def enter(player, camera, **kwargs):
            player.world_left = camera.world_left = 0
            player.world_width = camera.world_width = GALLERY_WIDTH
            player.ground_y = 0
            player.terrain = ()
            player.recover_at(130, 0)

        lower.enter = Mock(side_effect=enter)
        factory = Mock(return_value=lower)
        state = new_state()
        state.update(room="gallery", resume_safe=False)
        with patch("lower_caves.LowerCaves", side_effect=AssertionError("Duplicate room allocation")):
            restored, health = restore_state(
                state, self.player, self.camera, self.cave, self.approach, lower_factory=factory)
        self.assertIs(restored, lower)
        factory.assert_called_once_with()
        lower.enter.assert_called_once_with(self.player, self.camera, seal_open=False)
        self.assertEqual(health.spawn_pose, (130, 0, 0))

    def test_opening_save_does_not_consume_the_prepared_lower_room(self):
        factory = Mock(side_effect=AssertionError("Opening may not consume the prepared lower room"))
        restored, health = restore_state(
            new_state(), self.player, self.camera, self.cave, self.approach, lower_factory=factory)
        self.assertIsNone(restored)
        factory.assert_not_called()
        self.assertEqual(health.spawn_pose, opening_cave.SPAWN)

    def test_saved_retry_keeps_prepared_boss_resources_and_rebinds_new_health(self):
        player = self.player
        prepared, retry, stage = Mock(), Mock(), Mock()
        for room in (prepared, retry):
            room.room, room.route = "route_c", None
            room.in_lower_route, room.has_relic = True, True
            room.in_bridge_span = False
            room.b1_cleared = False
            room.enemies = ()
            room.take_hitstop.return_value = 0
            room.allows_relic_destination.return_value = True
            room.can_enter_b1.return_value = True
            room.wall_effects.shake.return_value = (0, 0)
            room.relic_position.return_value = None
            room.target.return_value = None
        stage.take_hitstop.return_value = 0
        tutorial = SimpleNamespace(active=False, close=Mock())
        travel = Mock(anchor=None)
        travel.teleport.return_value = False
        travel.effect.draw.return_value = True
        session = Mock(slot=1)
        state = new_state()
        state["room"] = "route_c"
        session.store.read.return_value = state
        restores = []

        def restore(snapshot, actor, camera, cave, approach, *, lower_factory, **kwargs):
            room, health = lower_factory(), Health((actor.x, actor.y, actor.crouch_time))
            restores.append((room, health))
            return room, health

        restart = pico.Event(pico.SDL_KEYDOWN)
        restart.key = pico.SDLK_r
        ticks = count(10, .02)
        make_lower = Mock(return_value=retry)
        replacements = (
            patch.object(main.opening_cave, "OpeningCave", return_value=self.cave),
            patch.object(main, "SigilApproach", return_value=self.approach),
            patch.object(main, "Player", return_value=player),
            patch.object(main, "RelicTravel", return_value=travel),
            patch.object(main, "RelicTutorial", return_value=tutorial),
            patch.object(main, "show_loading_progress", return_value=True),
            patch.object(main, "prepare_main_rooms", return_value=(prepared, stage)),
            patch.object(main, "LowerCaves", new=make_lower),
            patch.object(main, "restore_state", side_effect=restore),
            patch.object(main, "capture_state", return_value=state),
            patch.object(main, "poll_events", side_effect=([restart], [], [pico.Event(pico.SDL_QUIT)])),
            patch.object(main, "read_movement", return_value=(-1, False, False)),
            patch.object(main, "perf_counter", side_effect=lambda: next(ticks)),
            patch.object(main, "draw_b1", return_value=None),
            patch.object(main, "present_cave_frame"),
            patch.object(pico, "load_image"), patch.object(pico, "load_font"),
            patch.object(pico, "window", new=None, create=True),
            patch.object(pico, "SDL_SetWindowTitle"), patch.object(pico, "TTF_CloseFont"),
            patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
            patch.object(pico, "SDL_GetKeyboardState", return_value=[0] * 512),
            patch("tools.b1_encounter_stage.B1EncounterStage",
                  side_effect=AssertionError("Retry must reuse prepared boss textures")),
        )
        with ExitStack() as patches:
            for replacement in replacements:
                patches.enter_context(replacement)
            self.assertIsNone(main.run_opening_cave(
                False, preload=True, initial_state=state, save_session=session))

        self.assertEqual([room for room, _ in restores], [prepared, retry])
        make_lower.assert_called_once_with(self.cave)
        self.assertIsNot(restores[0][1], restores[1][1])
        stage.enter.assert_called_once_with(player, restores[1][1], defeated=False)
        self.assertEqual(retry.room, "b1")


class PreparedVisualRestoreTests(unittest.TestCase):
    def test_saved_seal_power_and_enemy_progress_restore_without_reloading_textures(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        cave = SimpleNamespace(width=main.SCREEN_WIDTH, height=main.SCREEN_HEIGHT,
                               shaft=SimpleNamespace(w=4096))
        lower = main.LowerCaves(cave)
        lower.prepare_routes()
        self.assertFalse(lower.route_a.seal_unlocked)
        player = main.Player(*opening_cave.SPAWN[:2], opening_cave.WORLD_WIDTH,
                             terrain=opening_cave.TERRAIN)
        camera = main.Camera(main.SCREEN_WIDTH, opening_cave.WORLD_WIDTH)
        state = new_state()
        state.update(room="route_a", resume_safe=False)
        state["progress"].update(has_relic=True, combat_cleared=True, a_powered=True,
                                 a_seal_open=True, c_checkpoint=True)
        state["defeated"]["a"] = [True, True, False]
        approach = main.SigilApproach()
        try:
            with patch.object(pico, "IMG_LoadTexture", side_effect=AssertionError("Unexpected texture reload")):
                restored, _ = restore_state(state, player, camera, cave, approach,
                                             lower_factory=lambda: lower)
            self.assertIs(restored, lower)
            self.assertTrue(lower.route_a.seal_unlocked)
            self.assertTrue(lower.route_a.powered)
            self.assertEqual([enemy.hp == 0 for enemy in lower.route_a.enemies], [True, True, False])
            self.assertTrue(lower.route_c.checkpoint_reached)
            self.assertTrue(lower.exit_open)
        finally:
            lower = restored = player = None
            gc.collect()


if __name__ == "__main__":
    unittest.main()
