"""Exercise save resume against actual game terrain and durable progression."""

import gc
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import right_bridge
from health import Health, MAX_HEALTH
from lower_caves import LowerCaves
from lower_route_a import BUTTON_LEFT, BUTTON_RIGHT
from main import Camera, SCREEN_HEIGHT, SCREEN_WIDTH
from opening_cave import END_WALL_X, GROUND_Y, PIT_LEFT, SPAWN, TERRAIN, WORLD_WIDTH, OpeningCave
from opening_cutscene import SigilApproach
from opening_return import BRIDGE_LEFT, BRIDGE_TOP
from player import Player
from save_state import capture_state, new_state, restore_state, validate_state


class SaveStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
        cls.cave = OpeningCave(SCREEN_WIDTH, SCREEN_HEIGHT)

    @classmethod
    def tearDownClass(cls):
        del cls.cave
        gc.collect()
        pico.close_canvas()

    def setUp(self):
        self.player = Player(*SPAWN[:2], WORLD_WIDTH, TERRAIN)
        self.camera = Camera(SCREEN_WIDTH, WORLD_WIDTH)
        self.approach = SigilApproach()
        self.health = Health(SPAWN)
        self.rooms = None

    def tearDown(self):
        del self.player, self.approach, self.rooms
        gc.collect()

    def restore(self, state):
        self.rooms, self.health = restore_state(state, self.player, self.camera, self.cave, self.approach)
        self.assertFalse(self.player._overlaps_terrain())
        self.assertTrue(self.player.grounded)

    def enter(self, room):
        self.rooms = LowerCaves(self.cave)
        self.rooms.room, self.rooms.has_relic = room, True
        self.rooms.enter(self.player, self.camera)

    def test_new_game_begins_at_full_opening_and_opening_position_survives(self):
        self.restore(new_state())
        self.assertIsNone(self.rooms)
        self.assertEqual((self.player.x, self.player.y), SPAWN[:2])
        self.assertEqual(self.health.current, MAX_HEALTH)
        self.player.recover_at(1800, GROUND_Y, 0)
        self.health.current = 77
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.player.recover_at(*SPAWN)
        self.restore(state)
        self.assertEqual((self.player.x, self.player.y), (1800, GROUND_Y))
        self.assertEqual(self.health.current, 77)

    def test_floor_collapse_and_boss_battle_resume_at_completed_safe_checkpoint(self):
        self.approach.phase = "descent"
        state = capture_state(self.player, self.health, None, self.approach)
        self.assertEqual(state["room"], "landing")
        self.restore(state)
        self.assertEqual(self.rooms.room, "landing")
        self.enter("route_c")
        self.rooms.route_c.checkpoint_reached = True
        self.rooms.room = "b1"
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertEqual(state["room"], "route_c")
        self.restore(state)
        self.assertEqual(self.rooms.room, "route_c")
        self.assertTrue(self.rooms.route_c.checkpoint_reached)
        self.assertTrue(self.rooms.has_relic)

    def test_durable_route_progress_and_enemy_defeats_survive_reload(self):
        self.enter("route_a")
        route = self.rooms.route_a
        self.player.recover_at(route.origin[0] + (BUTTON_LEFT + BUTTON_RIGHT) / 2, route.ground_y, 0)
        route.update(self.player, 0)
        self.assertTrue(route.powered)
        route.seal_height = 0
        route.pillbug.hp = 0
        route.button_pillbugs[0].hp = 0
        self.rooms.route_b.secret_revealed = self.rooms.route_b.secret_relic_collected = True
        self.rooms.route_b.shield.hp = 0
        self.rooms.route_c.checkpoint_reached = True
        self.rooms.b1_cleared = self.rooms.bridge_release_seen = True
        self.rooms.combat_phase = "cleared"
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.restore(state)
        self.assertTrue(self.rooms.route_a.powered)
        self.assertTrue(self.rooms.route_a.seal_unlocked)
        self.assertEqual([enemy.hp == 0 for enemy in self.rooms.route_a.enemies], [True, True, False])
        self.assertTrue(self.rooms.route_b.secret_relic_collected)
        self.assertEqual(self.rooms.route_b.shield.hp, 0)
        self.assertTrue(self.rooms.route_c.checkpoint_reached)
        self.assertTrue(self.rooms.b1_cleared)
        self.assertTrue(self.rooms.bridge_release_seen)
        self.assertTrue(self.rooms.exit_open)

    def test_active_combat_retries_but_completed_combat_does_not_relock(self):
        self.enter("combat")
        self.rooms.combat_phase = "pillbugs"
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.restore(state)
        self.assertEqual(self.rooms.combat_phase, "waiting")
        self.rooms.combat_phase = "cleared"
        self.player.recover_at(1500, 0, 0)
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.restore(state)
        self.assertTrue(self.rooms.exit_open)
        self.assertEqual(self.rooms.combat_phase, "cleared")
        self.assertTrue(all(enemy.hp == 0 for enemy in (*self.rooms.golems, *self.rooms.combat_pillbugs)))

    def test_preloaded_routes_do_not_mark_the_first_combat_complete(self):
        self.enter("gallery")
        self.rooms.prepare_routes()
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertFalse(state["progress"]["combat_cleared"])
        self.rooms.room = "combat"
        self.rooms.enter(self.player, self.camera)
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertFalse(state["progress"]["combat_cleared"])

    def test_bridge_pose_and_source_restore_while_airborne_or_dead_uses_safe_pose(self):
        self.enter("bridge_approach")
        self.rooms.b1_cleared = self.rooms.bridge_release_seen = True
        self.rooms.approach_return_room = "route_a"
        self.rooms.enter(self.player, self.camera)
        self.player.recover_at(800, 0, 0)
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.restore(state)
        self.assertEqual(self.player.x, 800)
        self.assertEqual(self.rooms.approach_return_room, "route_a")
        self.player.recover_at(800, 200, 0)
        self.health.current = 0
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.restore(state)
        self.assertEqual(self.health.current, MAX_HEALTH)
        self.assertNotEqual(self.player.y, 200)

    def test_interrupted_bridge_release_reloads_closed_and_only_completed_release_stays_open(self):
        self.enter("bridge_approach")
        rooms = self.rooms
        rooms.b1_cleared = True
        rooms.enter(self.player, self.camera)
        self.assertTrue(self.player.recover_at(right_bridge.RELEASE_APPROACH_X, 0, 0))
        rooms.update_effects(0, self.player)
        rooms.update_effects(right_bridge.RELEASE_DURATION / 2, self.player)
        self.assertFalse(rooms.bridge_release_seen)
        state = capture_state(self.player, self.health, rooms, self.approach)
        self.assertFalse(state["progress"]["bridge_release_seen"])
        self.restore(state)
        rooms = self.rooms
        self.assertTrue(rooms.bridge_sealed)
        self.assertIn(right_bridge.BARRIER, self.player.terrain)
        self.assertIsNone(rooms.bridge_release_age)
        destination = right_bridge.BARRIER[2] + 120, 0, 0
        self.assertFalse(rooms.allows_relic_destination(destination))
        rooms.update_effects(0, self.player)
        self.assertEqual(rooms.bridge_release_age, 0)
        rooms.update_effects(right_bridge.RELEASE_DURATION, self.player)
        self.assertTrue(rooms.bridge_release_seen)
        self.assertFalse(rooms.bridge_sealed)
        self.assertNotIn(right_bridge.BARRIER, self.player.terrain)
        self.assertTrue(self.player.recover_at(800, 0, 0))
        state = capture_state(self.player, self.health, rooms, self.approach)
        self.restore(state)
        self.assertTrue(self.rooms.bridge_release_seen)
        self.assertFalse(self.rooms.bridge_sealed)
        self.assertEqual(self.player.x, 800)
        self.assertTrue(self.rooms.allows_relic_destination(destination))
        self.rooms.update_effects(0, self.player)
        self.assertIsNone(self.rooms.bridge_release_age)

    def test_legacy_combat_shortcut_saves_return_to_the_lower_a_ledge(self):
        import right_bridge

        for room, pose in (("bridge_approach", right_bridge.APPROACH_SPAWN),
                           ("right_bridge", right_bridge.ENTRY_SPAWN)):
            with self.subTest(room=room):
                state = new_state()
                state["room"] = room
                state["player"]["pose"] = list(pose)
                state["progress"].update(has_relic=True, combat_cleared=True,
                                         b1_cleared=True, bridge_release_seen=True,
                                         approach_return_room="combat")
                self.restore(state)
                self.assertEqual(self.rooms.approach_return_room, "route_a")
                self.assertEqual(state["progress"]["approach_return_room"], "combat")
                for _ in range(720):
                    if self.rooms.room == "route_a":
                        break
                    self.rooms.update(self.player, self.camera, 1 / 60, interact=False,
                                      direction=-1, running=True, jump_pressed=False,
                                      jump_held=False, crouching=False, attack_pressed=False)
                self.assertEqual(self.rooms.room, "route_a")
                self.assertFalse(self.player._overlaps_terrain())
                self.assertTrue(self.player.grounded)

    def test_unfinished_legacy_bridge_positions_resume_in_front_of_the_field(self):
        for room, x in (("bridge_approach", 800), ("right_bridge", right_bridge.ENTRY_SPAWN[0])):
            with self.subTest(room=room):
                state = new_state()
                state["room"] = room
                state["player"]["pose"] = [x, 0, 0]
                state["progress"].update(has_relic=True, combat_cleared=True, b1_cleared=True)
                self.restore(state)
                self.assertEqual(self.rooms.room, "bridge_approach")
                self.assertTrue(self.rooms.bridge_sealed)
                self.assertFalse(self.rooms.bridge_release_seen)
                self.assertLessEqual(self.player.get_hitbox()[2], right_bridge.BARRIER[0])
                self.assertIsNone(self.rooms.bridge_release_age)

    def test_moving_b_rail_loads_the_last_safe_ledge_with_relic_reclaimed(self):
        from lower_route_b_layout import PILLBUG_LEDGE

        self.enter("route_b")
        route = self.rooms.route_b
        route.safe_pose = (3450, PILLBUG_LEDGE[3], 0)
        carriage = route.carriages[1]
        carriage.distance = carriage.length / 2
        carriage.relic_mounted = True
        route.rail_attempt = carriage
        self.player.x, self.player.y = carriage.position
        self.player.grounded = False
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertFalse(state["resume_safe"])
        self.assertEqual(state["player"]["pose"], list(route.safe_pose))
        self.restore(state)
        self.assertEqual((self.player.x, self.player.y), route.safe_pose[:2])
        self.assertIsNone(self.rooms.route_b.mounted_carriage)
        self.assertTrue(self.rooms.has_relic)
        self.assertTrue(all(carriage.distance == carriage.length for carriage in self.rooms.route_b.carriages))

    def test_ending_room_preserves_a_safe_pose_and_ascent_progress(self):
        self.enter("map2_ending")
        ascent = self.rooms.prepare_ascent()
        ascent.checkpoint_reached = ascent.gate_completed = True
        self.rooms.b1_cleared = self.rooms.bridge_release_seen = True
        spawn = self.rooms.ending.spawn_pose
        for _ in range(12):
            self.player.update(-1, False, 1 / 60)
        pose = (self.player.x, self.player.y, self.player.crouch_time)
        self.assertLess(pose[0], spawn[0])
        self.health.current = 70
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertEqual(state["room"], "map2_ending")
        self.assertTrue(state["resume_safe"])
        self.assertTrue(state["progress"]["combat_cleared"])
        self.restore(state)
        self.assertEqual((self.player.x, self.player.y, self.player.crouch_time), pose)
        self.assertEqual(self.health.current, 70)
        self.assertTrue(self.rooms.ascent.checkpoint_reached)
        self.assertTrue(self.rooms.ascent.gate_completed)
        self.assertTrue(self.rooms.b1_cleared and self.rooms.bridge_release_seen)

    def test_old_summit_ending_save_opens_at_separate_room_entrance(self):
        state = new_state()
        state["room"] = "map2_ascent"
        state["player"].update(pose=(-1860, 3038, 0), health=50)
        state["progress"].update(has_relic=True, combat_cleared=True, b1_cleared=True,
                                 bridge_release_seen=True, map2_checkpoint=True)
        self.restore(state)
        self.assertEqual(self.rooms.room, "map2_ending")
        self.assertEqual((self.player.x, self.player.y, self.player.crouch_time), self.rooms.ending.spawn_pose)
        self.assertEqual((self.player.facing, self.health.current), (-1, 50))
        self.assertTrue(self.rooms.ascent.checkpoint_reached)
        self.assertTrue(self.rooms.ascent.gate_open)
        saved = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertEqual(saved["room"], "map2_ending")
        self.assertEqual(saved["player"]["pose"], list(self.rooms.ending.spawn_pose))

    def test_opening_return_resumes_in_the_original_cave_without_restarting_the_intro(self):
        self.enter("opening_return")
        stage = self.rooms.opening_return
        self.assertIs(stage.cave, self.cave)
        self.assertEqual((self.player.x, self.player.y), stage.spawn_pose[:2])
        stage.start_collapse(self.player, self.camera)
        self.assertTrue(stage.collapse_active)
        self.restore(capture_state(self.player, self.health, self.rooms, self.approach))
        self.assertFalse(self.rooms.opening_return.collapse_active)
        bridge_center = (PIT_LEFT + END_WALL_X) / 2
        self.assertTrue(self.player.recover_at(bridge_center, BRIDGE_TOP, 0))
        self.restore(capture_state(self.player, self.health, self.rooms, self.approach))
        self.assertEqual((self.player.x, self.player.y), (bridge_center, BRIDGE_TOP))
        old_state = capture_state(self.player, self.health, self.rooms, self.approach)
        old_state["player"]["pose"] = [bridge_center, GROUND_Y, 0]
        self.restore(old_state)
        self.assertEqual((self.player.x, self.player.y), (bridge_center, BRIDGE_TOP))
        for _ in range(160):
            self.player.update(-1, False, 1 / 60)
        self.assertTrue(self.player.grounded)
        self.assertLess(self.player.x, BRIDGE_LEFT)
        self.assertEqual(self.player.y, GROUND_Y)
        self.assertTrue(self.player.recover_at(3820, GROUND_Y, 0))
        self.health.current = 62
        self.rooms.b1_cleared = self.rooms.bridge_release_seen = True
        ascent = self.rooms.prepare_ascent()
        ascent.checkpoint_reached = ascent.gate_completed = True
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertEqual(state["room"], "opening_return")
        self.assertTrue(state["progress"]["combat_cleared"])
        self.restore(state)
        self.assertIs(self.rooms.opening_return.cave, self.cave)
        self.assertEqual((self.player.x, self.player.y, self.player.facing), (3820, GROUND_Y, -1))
        self.assertEqual(self.health.current, 62)
        self.assertFalse(self.approach.active)
        self.assertTrue(self.rooms.ascent.checkpoint_reached)

    def test_early_a_enemy_stays_defeated_after_loading_in_the_approach(self):
        self.enter("route_a")
        self.rooms.route_a.pillbug.hp = 0
        self.assertFalse(self.rooms.route_a.powered)
        self.rooms.room = "bridge_approach"
        self.rooms.approach_return_room = "route_a"
        self.rooms.enter(self.player, self.camera)
        state = capture_state(self.player, self.health, self.rooms, self.approach)
        self.assertTrue(state["defeated"]["a"][0])
        self.assertFalse(state["progress"]["a_powered"])
        self.assertFalse(state["progress"]["a_seal_open"])
        self.assertFalse(state["progress"]["c_checkpoint"])
        self.restore(state)
        self.assertIsNotNone(self.rooms.route_a)
        self.assertEqual(self.rooms.route_a.pillbug.hp, 0)
        self.rooms.room = self.rooms.approach_return_room
        self.rooms.enter(self.player, self.camera, from_right=True)
        self.assertEqual(self.rooms.room, "route_a")
        self.assertEqual(self.rooms.route_a.pillbug.hp, 0)

    def test_validation_rejects_untrusted_position_and_progress_values(self):
        state = new_state()
        state["player"]["pose"][1] = float("inf")
        with self.assertRaises(ValueError):
            validate_state(state)
        state = new_state()
        state["progress"]["b1_cleared"] = "yes"
        with self.assertRaises(ValueError):
            validate_state(state)
