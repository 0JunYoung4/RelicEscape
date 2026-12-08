"""Exercise the main game's right bridge before and after B1 is cleared."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
import right_bridge
from lower_caves import (COMBAT_CENTER_X, COMBAT_EXIT_DELAY, COMBAT_EXIT_DURATION, COMBAT_GATE_DURATION,
                         COMBAT_RIGHT_EXIT_BARRIER, ENTRY_LEDGE, LowerCaves)
from lower_route_a import ENTRY_STEP
from lower_route_b import SPIKES
from lower_route_c import BOSS_RETURN
from opening_cave import OpeningCave
from player import Player, RUN_SPEED, STANDING_HITBOX_WIDTH, WORLD_MARGIN


DT = 1 / 60


class B1RightBridgeTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        self.rooms = LowerCaves(OpeningCave(main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        self.addCleanup(delattr, self, "rooms")
        self.player = Player(75, 0, main.WORLD_WIDTH)
        self.addCleanup(delattr, self, "player")
        self.camera = main.Camera(main.SCREEN_WIDTH, main.WORLD_WIDTH)
        self.rooms.room, self.rooms.has_relic = "route_a", True
        self.rooms.enter(self.player, self.camera, seal_open=True)

    def step(self, direction=0, *, jump_pressed=False, attack_pressed=False):
        self.rooms.update(self.player, self.camera, DT, interact=False, direction=direction,
                          running=True, jump_pressed=jump_pressed, jump_held=True,
                          crouching=False, attack_pressed=attack_pressed)
        self.rooms.update_effects(DT, self.player)

    def enter_from_a(self):
        self.assertEqual(self.rooms.room, "route_a")
        route = self.rooms.route_a
        floor_y = route.point(0, ENTRY_LEDGE[3])[1]
        self.assertTrue(self.player.recover_at(route.world_width - WORLD_MARGIN, floor_y, 0))
        self.step(1)
        self.assertEqual(self.rooms.room, "bridge_approach")
        self.assertEqual((self.player.x, self.player.y), right_bridge.APPROACH_SPAWN[:2])
        self.assertEqual(self.rooms.approach_return_room, "route_a")

    def walk_until(self, condition, direction):
        for _ in range(720):
            if condition():
                return
            self.step(direction)
        self.fail(f"Bridge movement timed out in {self.rooms.room} at {(self.player.x, self.player.y)}")

    def draw_bridge(self):
        pico.SDL_ClearError()
        self.rooms.draw(self.camera)
        self.rooms.draw_foreground(self.camera)
        self.assertFalse(pico.SDL_GetError())

    def test_returns_from_b1_exit_through_open_bridge_to_map2(self):
        rooms, player = self.rooms, self.player
        rooms.leave_b1(player, self.camera)
        self.assertEqual((player.x, player.y), BOSS_RETURN[:2])
        second, first = reversed(rooms.route_b.carriages)
        near_left_dock = second.segments[0].start[0] - 57
        self.walk_until(lambda: player.x >= near_left_dock and player.grounded, 1)
        self.assertIsNone(rooms.route_b.nearby_dock(player, relic_placed=False))

        rooms.b1_cleared = True
        rooms.leave_b1(player, self.camera)
        travel = main.RelicTravel()
        for carriage in (second, first):
            start_x, _ = carriage.segments[0].start
            self.walk_until(lambda: player.x >= start_x - 57 and player.grounded, 1)
            self.assertEqual(rooms.route.use_relic(player, relic_placed=False), (True, None))
            self.assertIs(rooms.route_b.mounted_carriage, carriage)
            self.assertEqual(carriage.distance, 0)
            self.step(attack_pressed=True)
            self.walk_until(lambda: carriage.distance == carriage.length, 0)
            handled, destination = rooms.route.use_relic(player, relic_placed=False)
            self.assertTrue(handled)
            self.assertTrue(travel.teleport(player, self.camera, destination, 1, reclaim=True))
            carriage.relic_mounted = False
            self.assertFalse(any(spike.overlaps(player.get_hitbox()) for spike in SPIKES))

        route = rooms.route_a
        step_left, _, _, step_top = route.bounds(ENTRY_STEP)
        ledge_left = route.bounds(ENTRY_LEDGE)[0]
        jumped = False
        for _ in range(1100):
            if rooms.room == "bridge_approach":
                break
            ground_jump = player.grounded and (
                (not jumped and player.x >= step_left - 115)
                or (jumped and abs(player.y - step_top) < .1 and player.x >= ledge_left - 115)
            )
            wall_jump = (not player.grounded and player.wall_direction == 1 and player.wall_jump_remaining == 0
                         and player.x >= step_left - 125)
            jumped = jumped or ground_jump or wall_jump
            self.step(1, jump_pressed=ground_jump or wall_jump)
        self.assertEqual(rooms.room, "bridge_approach",
                         (player.x, player.y, player.wall_direction, player.grounded))
        self.assertIn(right_bridge.BARRIER, player.terrain)
        self.walk_until(lambda: rooms.bridge_release_seen, 1)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)
        self.walk_until(lambda: player.get_hitbox()[0] > right_bridge.BARRIER[2], 1)
        self.assertIsNone(rooms.bridge_release_age)
        self.walk_until(lambda: rooms.room == "right_bridge", 1)
        self.assertEqual((player.x, player.y), right_bridge.ENTRY_SPAWN[:2])
        self.assertEqual(player.world_left, right_bridge.BRIDGE_LEFT)
        self.walk_until(lambda: rooms.room == "map2_ascent", 1)
        self.assertEqual((player.x, player.y), rooms.ascent.spawn_pose[:2])
        self.assertFalse(player._overlaps_terrain())

    def test_b1_clear_keeps_the_bridge_sealed_until_one_release_finishes(self):
        rooms, player = self.rooms, self.player
        self.enter_from_a()
        self.assertLess(right_bridge.BARRIER[2], right_bridge.BRIDGE_START)
        self.assertLess(right_bridge.APPROACH_SPAWN[0], right_bridge.RELEASE_APPROACH_X)
        self.assertLess(right_bridge.RELEASE_APPROACH_X, right_bridge.BARRIER[0])
        self.assertEqual(self.camera.x, right_bridge.APPROACH_CAMERA_X)
        self.assertEqual(player.world_width, right_bridge.APPROACH_END)
        self.assertIn(right_bridge.BARRIER, player.terrain)
        self.walk_until(lambda: rooms.bridge_contact_age is not None, 1)
        self.assertAlmostEqual(player.get_hitbox()[2], right_bridge.BARRIER[0])
        self.draw_bridge()
        contact_x = player.x
        self.step()
        self.assertLess(player.x, contact_x)
        for tick in range(100):
            self.step(1, jump_pressed=tick % 28 == 0)
            self.assertLessEqual(player.get_hitbox()[2], right_bridge.BARRIER[0])
        right_destination = right_bridge.BARRIER[2] + 120, player.ground_y, 0
        self.assertFalse(rooms.allows_relic_destination(right_destination))
        self.assertTrue(rooms.allows_relic_destination(right_bridge.APPROACH_SPAWN))
        self.assertIsNone(rooms.bridge_release_age)
        self.assertFalse(rooms.bridge_release_seen)

        self.walk_until(lambda: rooms.room == "route_a", -1)
        rooms.b1_cleared = True
        self.enter_from_a()
        self.assertIn(right_bridge.BARRIER, player.terrain)
        self.assertFalse(rooms.allows_relic_destination(right_destination))
        self.assertFalse(rooms.allows_relic_destination(right_bridge.ENTRY_SPAWN))
        self.assertIsNone(rooms.bridge_release_age)
        self.walk_until(lambda: rooms.bridge_release_age is not None, 1)
        self.assertGreaterEqual(player.x, right_bridge.RELEASE_APPROACH_X)
        self.assertEqual(rooms.bridge_release_age, 0)
        self.assertFalse(rooms.bridge_release_seen)
        self.assertIsNone(rooms.bridge_contact_age)
        self.draw_bridge()
        for _ in range(720):
            if rooms.bridge_release_seen:
                break
            self.assertTrue(rooms.bridge_sealed)
            self.assertIn(right_bridge.BARRIER, player.terrain)
            self.assertFalse(rooms.allows_relic_destination(right_destination))
            self.step(1)
            self.assertLessEqual(player.get_hitbox()[2], right_bridge.BARRIER[0])
        self.assertTrue(rooms.bridge_release_seen)
        self.assertFalse(rooms.bridge_sealed)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)
        self.assertTrue(rooms.allows_relic_destination(right_destination))
        self.walk_until(lambda: player.get_hitbox()[0] > right_bridge.BARRIER[2], 1)
        self.assertIsNone(rooms.bridge_release_age)
        middle = (right_bridge.BRIDGE_START + right_bridge.WORLD_WIDTH) / 2
        self.walk_until(lambda: player.x >= middle, 1)
        self.assertGreater(self.camera.x, right_bridge.CAMERA_LEFT)
        self.assertAlmostEqual(self.camera.x, player.x - self.camera.view_width / 2)
        self.draw_bridge()
        self.walk_until(lambda: player.x >= right_bridge.WORLD_WIDTH + 120, 1)
        self.assertEqual(rooms.room, "right_bridge")
        self.assertTrue(player.grounded)
        self.assertEqual(player.y, right_bridge.ENTRY_SPAWN[1])
        self.assertAlmostEqual(self.camera.x, player.x - self.camera.view_width / 2)
        self.draw_bridge()
        self.walk_until(lambda: rooms.bridge_release_age is None, 0)

        self.walk_until(lambda: rooms.room == "route_a", -1)
        self.enter_from_a()
        self.assertEqual(self.camera.x, right_bridge.APPROACH_CAMERA_X)
        self.walk_until(lambda: player.get_hitbox()[0] > right_bridge.BARRIER[2], 1)
        self.assertTrue(rooms.b1_cleared and rooms.bridge_release_seen)
        self.assertIsNone(rooms.bridge_release_age)
        self.assertIsNone(rooms.bridge_contact_age)

    def test_release_completion_updates_collision_and_relic_permission_in_the_same_update(self):
        rooms, player = self.rooms, self.player
        rooms.b1_cleared = True
        self.enter_from_a()
        front = right_bridge.BARRIER[0] - STANDING_HITBOX_WIDTH / 2
        self.assertTrue(player.recover_at(front, 0, 0))
        destination = right_bridge.BARRIER[2] + 120, 0, 0
        rooms.update_effects(0, player)
        self.assertEqual(rooms.bridge_release_age, 0)
        rooms.update_effects(right_bridge.RELEASE_DURATION - .01, player)
        self.assertTrue(rooms.bridge_sealed)
        self.assertFalse(rooms.bridge_release_seen)
        self.assertFalse(rooms.allows_relic_destination(destination))
        player.update(1, True, .02)
        self.assertEqual(player.x, front)
        rooms.update_effects(.02, player)
        self.assertTrue(rooms.bridge_release_seen)
        self.assertIsNone(rooms.bridge_release_age)
        self.assertFalse(rooms.bridge_sealed)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)
        self.assertTrue(rooms.allows_relic_destination(destination))
        player.update(1, True, .02)
        self.assertGreater(player.x, front)

    def test_release_pauses_in_another_room_and_resumes_after_return(self):
        rooms, player = self.rooms, self.player
        rooms.b1_cleared = True
        self.enter_from_a()
        self.assertTrue(player.recover_at(right_bridge.RELEASE_APPROACH_X, 0, 0))
        rooms.update_effects(0, player)
        rooms.update_effects(right_bridge.RELEASE_DURATION / 3, player)
        paused_age = rooms.bridge_release_age
        rooms.room = "route_a"
        rooms.enter(player, self.camera, from_right=True, seal_open=True)
        rooms.update_effects(right_bridge.RELEASE_DURATION * 2, player)
        self.assertEqual(rooms.bridge_release_age, paused_age)
        self.assertFalse(rooms.bridge_release_seen)
        self.enter_from_a()
        self.assertGreater(rooms.bridge_release_age, paused_age)
        self.assertTrue(rooms.bridge_sealed)
        self.assertIn(right_bridge.BARRIER, player.terrain)
        rooms.update_effects(right_bridge.RELEASE_DURATION, player)
        self.assertTrue(rooms.bridge_release_seen)
        self.assertFalse(rooms.bridge_sealed)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)

    def test_bridge_walks_and_jumps_straight_through_the_hall_in_both_directions(self):
        rooms, player, camera = self.rooms, self.player, self.camera
        rooms.b1_cleared = True
        self.enter_from_a()
        self.walk_until(lambda: rooms.room == "right_bridge", 1)
        near_pose = (right_bridge.WORLD_WIDTH - 150, 0, 0)
        hall_pose = (right_bridge.WORLD_WIDTH + 150, 0, 0)
        self.assertEqual(player.world_width, right_bridge.HALL_END)
        self.assertTrue(rooms.allows_relic_destination(near_pose))
        self.assertTrue(rooms.allows_relic_destination(hall_pose))
        self.assertFalse(rooms.allows_relic_destination((right_bridge.HALL_END + 80, 0, 0)))
        self.assertFalse(rooms.allows_relic_destination(right_bridge.APPROACH_SPAWN))
        self.assertEqual(rooms.restart_room, "route_a")
        rooms.route_c.checkpoint_reached = True
        self.assertEqual(rooms.restart_room, "route_c")

        for direction, spawn in ((1, near_pose), (-1, hall_pose)):
            self.assertTrue(player.recover_at(*spawn))
            rooms.follow_camera(player, camera)
            for _ in range(34):
                previous_x, previous_camera_x = player.x, camera.x
                self.step(direction)
                self.assertAlmostEqual(player.x - previous_x, direction * RUN_SPEED * DT)
                self.assertAlmostEqual(camera.x - previous_camera_x, player.x - previous_x)
                self.assertEqual(rooms.room, "right_bridge")
                self.assertEqual((camera.y, camera.zoom), (right_bridge.CAMERA_Y, right_bridge.CAMERA_ZOOM))
                self.assertTrue(player.grounded and player.y == 0)
            self.assertGreater((player.x - right_bridge.WORLD_WIDTH) * direction, 0)
            self.draw_bridge()

        self.assertTrue(player.recover_at(right_bridge.WORLD_WIDTH - 45, 0, 0))
        self.step(1, jump_pressed=True)
        self.walk_until(lambda: player.x > right_bridge.WORLD_WIDTH + 45, 1)
        self.assertFalse(player.grounded)
        self.assertEqual(rooms.room, "right_bridge")
        self.assertEqual((camera.y, camera.zoom), (right_bridge.CAMERA_Y, right_bridge.CAMERA_ZOOM))
        self.walk_until(lambda: player.grounded, 0)

        travel = main.RelicTravel()
        for destination in (near_pose, hall_pose, near_pose):
            self.assertTrue(rooms.allows_relic_destination(destination))
            self.assertTrue(travel.teleport(player, camera, destination, 1, reclaim=True))
            rooms.follow_camera(player, camera)
            self.assertEqual((player.x, player.y), destination[:2])
            self.assertEqual(rooms.room, "right_bridge")

        self.walk_until(lambda: player.x >= right_bridge.HALL_END - 2 * WORLD_MARGIN, 1)
        self.assertEqual(rooms.room, "right_bridge")
        self.assertEqual(player.y, 0)
        self.assertAlmostEqual(camera.x, right_bridge.HALL_END - camera.view_width)
        self.draw_bridge()
        self.walk_until(lambda: rooms.room == "map2_ascent", 1)
        self.assertIsNotNone(rooms.ascent)
        self.assertEqual((player.x, player.y), rooms.ascent.spawn_pose[:2])
        self.assertFalse(player._overlaps_terrain())

    def test_presentation_stops_at_bridge_end_after_boss_seal_opens(self):
        rooms, player, camera = self.rooms, self.player, self.camera
        rooms.block_map2_entry = True
        rooms.b1_cleared = True
        self.enter_from_a()
        self.walk_until(lambda: rooms.room == "right_bridge", 1)
        self.assertTrue(rooms.bridge_release_seen)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)
        self.assertEqual(player.world_width, right_bridge.WORLD_WIDTH)
        edge = right_bridge.WORLD_WIDTH - WORLD_MARGIN
        self.walk_until(lambda: player.x == edge, 1)
        self.step(1, jump_pressed=True)
        self.assertFalse(player.grounded)
        for _ in range(45):
            self.step(1)
            self.assertLessEqual(player.get_hitbox()[2], right_bridge.WORLD_WIDTH)
        self.assertFalse(rooms.allows_relic_destination((right_bridge.WORLD_WIDTH + 150, 0, 0)))
        self.assertEqual(rooms.room, "right_bridge")
        self.assertIsNone(rooms.ascent)
        self.assertAlmostEqual(camera.x, right_bridge.WORLD_WIDTH - camera.view_width)
        self.draw_bridge()
        self.walk_until(lambda: rooms.room == "bridge_approach", -1)

    def test_combat_right_wall_stays_closed_and_only_descent_reaches_the_bridge(self):
        rooms, player, camera = self.rooms, self.player, self.camera
        rooms.room = "combat"
        rooms.enter(player, camera)
        self.assertIn(COMBAT_RIGHT_EXIT_BARRIER, player.terrain)
        self.assertTrue(player.recover_at(COMBAT_RIGHT_EXIT_BARRIER[0] - 80, 0, 0))
        for _ in range(100):
            self.step(1)
        self.assertEqual(rooms.room, "combat")
        self.assertLessEqual(player.get_hitbox()[2], COMBAT_RIGHT_EXIT_BARRIER[0])

        self.assertTrue(player.recover_at(COMBAT_CENTER_X, 0, 0))
        rooms.update_enemies(player, COMBAT_GATE_DURATION)
        for bug in rooms.combat_pillbugs:
            bug.hp = 0
        rooms.update_enemies(player, 0)
        for golem in rooms.golems:
            golem.hp = 0
        rooms.update_enemies(player, COMBAT_EXIT_DELAY + COMBAT_EXIT_DURATION)
        self.assertTrue(rooms.exit_open)
        self.assertIn(COMBAT_RIGHT_EXIT_BARRIER, player.terrain)
        self.assertTrue(player.recover_at(COMBAT_RIGHT_EXIT_BARRIER[0] - 80, 0, 0))
        for _ in range(100):
            self.step(1)
        self.assertEqual(rooms.room, "combat")
        self.assertLessEqual(player.get_hitbox()[2], COMBAT_RIGHT_EXIT_BARRIER[0])

        self.assertTrue(player.recover_at(COMBAT_CENTER_X, 0, 0))
        self.walk_until(lambda: rooms.room == "route_a" and player.grounded, 0)
        self.walk_until(lambda: rooms.room == "bridge_approach", 1)
        self.assertEqual(rooms.approach_return_room, "route_a")
        self.assertEqual((player.x, player.y), right_bridge.APPROACH_SPAWN[:2])
        self.assertEqual((player.world_left, player.world_width), (0, right_bridge.APPROACH_END))
        self.assertEqual(camera.x, right_bridge.APPROACH_CAMERA_X)
        self.assertIn(right_bridge.BARRIER, player.terrain)
        self.assertTrue(rooms.in_bridge_span)
        self.assertEqual(rooms.restart_room, "route_a")
        rooms.route_c.checkpoint_reached = True
        self.assertEqual(rooms.restart_room, "route_c")
        self.draw_bridge()

        self.walk_until(lambda: rooms.room == "route_a", -1)
        self.assertTrue(rooms.exit_open)
        self.assertEqual(player.y, rooms.route_a.point(0, ENTRY_LEDGE[3])[1])
        self.assertFalse(player._overlaps_terrain())
        self.walk_until(lambda: rooms.room == "bridge_approach", 1)

        rooms.b1_cleared = True
        rooms.enter(player, camera)
        self.assertFalse(rooms.allows_relic_destination((-80, 0, 0)))
        self.assertFalse(rooms.allows_relic_destination(right_bridge.ENTRY_SPAWN))
        self.walk_until(lambda: rooms.room == "right_bridge", 1)
        self.assertNotIn(right_bridge.BARRIER, player.terrain)
        self.assertEqual((player.world_left, player.world_width), (right_bridge.BRIDGE_LEFT, right_bridge.HALL_END))
        self.assertFalse(rooms.allows_relic_destination(right_bridge.APPROACH_SPAWN))
        self.walk_until(lambda: rooms.room == "bridge_approach", -1)
        self.assertEqual((player.x, player.y), right_bridge.APPROACH_RETURN[:2])
        self.assertEqual(rooms.approach_return_room, "route_a")
        self.walk_until(lambda: rooms.room == "route_a", -1)
        self.assertTrue(rooms.exit_open)
        self.assertFalse(player._overlaps_terrain())
