"""Verify the ascent with the real player and device physics."""

from copy import deepcopy
import os
import unittest
from unittest.mock import Mock, call, patch

for _device in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + _device, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from launcher import FLIGHT_RADIUS
from map2_ascent import clip_laser_field
from map2_layout import load_ascent, validate_ascent
from player import CROUCH_HITBOX_WIDTH, CROUCH_SPEED, STANDING_HITBOX_HEIGHT, STANDING_HITBOX_WIDTH, WORLD_MARGIN
from section_layout import collision_bounds
from tools.verify_map2_ascent import AscentDriver, DT, on_platform


class LaserFieldClipTests(unittest.TestCase):
    def test_nearest_solid_wins_each_height_and_equal_faces_merge(self):
        bounds = (0, 0, 120, 100)
        terrain = ((10, 0, 30, 100), (50, 10, 80, 37), (65, 30, 80, 60),
                   (60, 65, 80, 90), (35, 27, 50, 50))
        expected_regions = ((30, 0, 120, 10), (80, 10, 120, 60), (30, 60, 120, 65),
                            (80, 65, 120, 90), (30, 90, 120, 100))
        expected_impacts = ((30, 0, 10), (80, 10, 60), (30, 60, 65), (80, 65, 90), (30, 90, 100))
        for solids in (terrain, terrain[::-1]):
            self.assertEqual(clip_laser_field(bounds, solids), (expected_regions, expected_impacts))

    def test_range_contact_and_a_blocked_source_are_distinct(self):
        bounds = (0, 0, 100, 80)
        terrain = ((12, -10, 32, 8), (-25, 10, 0, 36), (92, 42, 104, 49), (90, 60, 100, 66),
                   (100, -10, 120, 90), (-35, 0, -3, 80), (20, 80, 60, 90),
                   (40, 10, 40, 70), (40, 30, 70, 30), (99, 0, 89, 80))
        self.assertEqual(clip_laser_field(bounds, terrain), (
            ((32, 0, 100, 8), (0, 8, 100, 10), (0, 10, 100, 36), (0, 36, 100, 42),
             (0, 49, 100, 60), (0, 66, 100, 80)),
            ((32, 0, 8), (0, 10, 36)),
        ))


class AscentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(960, 540)

    @classmethod
    def tearDownClass(cls):
        pico.close_canvas()

    def setUp(self):
        self.driver = AscentDriver()

    def tearDown(self):
        del self.driver

    def test_play_geometry_uses_plain_solids_and_only_the_upper_laser_is_active(self):
        stage = self.driver.stage
        self.assertTrue(all(obj["type"] == "solid" and obj["resource"] is None
                            for obj in stage.section["objects"]))
        self.assertEqual([marker["id"] for marker in stage.section["markers"] if marker["implemented"]],
                         ["upper-laser"])
        self.assertEqual(sum(marker["kind"] == "laser" for marker in stage.section["markers"]), 2)
        self.assertFalse(self.driver.player._overlaps_terrain())
        self.assertEqual(self.driver.player.get_hitbox()[3] - self.driver.player.y, STANDING_HITBOX_HEIGHT)

    def test_summit_passage_reaches_its_end_wall_without_a_hidden_floor_gap(self):
        driver = self.driver
        stage = driver.stage
        stage.checkpoint_reached = stage.gate_completed = True
        x, floor, crouch = stage.section["checkpoint"]["spawn"]
        self.assertTrue(driver.player.recover_at(x, floor, crouch))
        for _ in range(600):
            driver.step(-1)
            self.assertTrue(driver.player.grounded)
            self.assertEqual(driver.player.y, floor)
        self.assertEqual(driver.player.x, stage.passage["bounds"][0] + STANDING_HITBOX_WIDTH / 2)
        self.assertTrue(stage.at_ending_marker(driver.player))

    def test_each_walkable_platform_draws_one_full_collision_slab(self):
        stage, camera = self.driver.stage, self.driver.camera
        slabs = [(obj["id"], collision_bounds(obj)) for obj in stage.section["objects"]
                 if obj.get("role") in ("floor", "platform")]
        colors = stage.section["render_palette"]
        with (patch.object(stage.art, "terrain") as art,
              patch.object(stage.art.facade, "draw_wall") as elevations,
              patch.object(stage, "_rectangle") as rectangle, patch.object(pico, "draw_line")):
            stage._draw_terrain(camera, colors, True)

        self.assertEqual(art.draw_platform.call_args_list, [
            call(name, camera, slab) for name, slab in slabs
        ])
        self.assertEqual(art.method_calls[:len(slabs)], [
            call.draw_platform_support(name, camera, slab, stage.platform_walls.get(name, (None, None))[1])
            for name, slab in slabs
        ])
        art.draw_shaft_wall.assert_called_once()
        art.draw_shaft_details.assert_not_called()
        art.draw_exterior_roof.assert_called_once_with(camera, (1120, -420, 1372, 2900))
        art.draw_roof_terrace.assert_called_once_with(camera, (1120, -420, 1372, 2900))
        self.assertEqual(elevations.call_args_list, [
            call("left-wall-lower", camera, (-252, 440, 0, 3038)),
            call("left-wall-above-door", camera, (-252, 3300, 0, 3580)),
            call("right-wall", camera, (1120, -420, 1372, 2900)),
        ])
        self.assertEqual(art.draw_wall_face.call_args_list, [
            call(camera, (660, 880, 710, 1048), mirrored=True),
            call(camera, (275, 1498, 305, 1580), mirrored=False),
            call(camera, (505, 1498, 530, 1520), mirrored=True),
        ])
        art.draw_cover_gallery.assert_called_once_with(camera, (280, 2180, 830, 2850))
        corridor_ceiling = self.driver.platforms[stage.passage["ceiling"]]
        self.assertEqual(art.draw_ceiling.call_args_list, [
            call(camera, (280, 2011, 1180, 2083), outside=False),
            call(camera, (-360, 2011, -192, 2083), outside=True),
            call(camera, (corridor_ceiling[0], 3300, -192, 3328), outside=True),
        ])
        art.draw_stone_collar.assert_called_once_with(camera, (1120, 2011, 1180, 2083), mirrored=True)
        self.assertEqual(art.draw_wall_joint.call_args_list, [
            call(name, camera, slab, wall, stage.section["wall_face_width"])
            for name, (slab, wall) in stage.platform_walls.items()
        ])
        for _, slab in slabs:
            rectangle.assert_any_call(camera, slab, colors["edge"], filled=False)
        rectangle.assert_any_call(camera, stage.laser_cover, colors["edge"], filled=False)
        rectangle.assert_any_call(camera, stage.cover_gallery_arm, colors["edge"], filled=False)

    def test_drawing_midground_is_optional_and_precedes_the_collision_terrain(self):
        driver = self.driver
        stage = driver.stage
        layers = Mock()
        with (patch.object(stage.art.background, "draw", layers.far),
              patch.object(stage.art.city_midground, "draw", layers.city),
              patch.object(stage.art.midground, "draw", layers.middle),
              patch.object(stage, "_draw_terrain", layers.terrain)):
            stage.draw(driver.player, driver.camera, driver.health, driver.travel, None, driver.now)
            self.assertEqual([item[0] for item in layers.mock_calls], ["far", "city", "middle", "terrain"])
            layers.reset_mock()
            stage.draw(driver.player, driver.camera, driver.health, driver.travel, None, driver.now,
                       show_midground=False)
            self.assertEqual([item[0] for item in layers.mock_calls], ["far", "terrain"])

    def test_laser_markers_end_at_the_opposite_cover_faces(self):
        stage = self.driver.stage
        objects = {obj["id"]: obj for obj in stage.section["objects"]}
        for marker in stage.section["markers"]:
            if marker["kind"] != "laser" or marker["implemented"]:
                continue
            beam = marker["bounds"]
            cover = collision_bounds(objects[marker["cover"]])
            if marker["facing"] == 1:
                self.assertEqual(beam[2], cover[0])
            else:
                self.assertEqual(beam[0], cover[2])
            self.assertLessEqual(cover[1], beam[1])
            self.assertGreaterEqual(cover[3], beam[3])

    def test_trap_markers_have_no_damage_or_collision(self):
        driver = self.driver
        for marker in driver.stage.section["markers"]:
            if marker["implemented"]:
                continue
            left, bottom, right, top = marker["bounds"]
            placed = False
            for x in ((left + right) / 2, left + 21, right - 21):
                for y in ((bottom + top) / 2 - STANDING_HITBOX_HEIGHT / 2,
                          bottom - STANDING_HITBOX_HEIGHT + 2, top - 2):
                    if driver.player.recover_at(x, y, 0):
                        placed = True
                        break
                if placed:
                    break
            self.assertTrue(placed, marker["id"])
            health = driver.health.current
            driver.step()
            self.assertEqual(driver.health.current, health, marker["id"])

    def test_only_debug_draws_plan_and_device_bounds_while_every_mode_draws_live_machinery(self):
        driver = self.driver
        stage = driver.stage
        timing = stage.laser["timing"]
        now = timing["off"] + timing["warning"] + timing["active"] / 2
        planned = [marker["bounds"] for marker in stage.section["markers"] if marker is not stage.laser]
        planned.append(stage.passage["marker_bounds"])
        beam = stage.laser_frame(now)[1]
        self.assertTrue(beam)
        checkpoint = stage.section["checkpoint"]["bounds"]
        diagnostic = (*planned, *beam, stage._carriage_bounds(), checkpoint,
                      *(stage.gate[name] for name in ("bounds", "anchor_bounds", "device_bounds")))
        for show_hitboxes in (False, True):
            with (self.subTest(debug=show_hitboxes), patch.object(stage, "_rectangle") as rectangle,
                  patch.object(stage.art.laser, "draw") as laser,
                  patch.object(stage.art.machinery, "draw_gate") as gate,
                  patch.object(stage.art.summit, "draw_checkpoint") as plinth,
                  patch.object(stage.art.summit, "draw_ending_passage") as passage):
                stage.draw(driver.player, driver.camera, driver.health, driver.travel, None, now,
                           show_hitboxes=show_hitboxes)
                drawn = [item.args[1] for item in rectangle.call_args_list]
                for bounds in diagnostic:
                    self.assertEqual(bounds in drawn, show_hitboxes)
                laser.assert_called_once_with(driver.camera, stage.laser, "active", beam, now,
                                              impacts=stage.laser_field[1])
                gate.assert_called_once_with(driver.camera, stage.gate["bounds"], False, False, now)
                plinth.assert_called_once_with(driver.camera, checkpoint, stage.checkpoint_reached, now)
                passage.assert_called_once_with(driver.camera, stage.passage["entrance_bounds"],
                                                stage.passage["bounds"], stage.passage["marker_bounds"])

    def test_rail_socket_feedback_follows_mount_motion_and_arrival(self):
        driver = self.driver
        stage, player, camera = driver.stage, driver.player, driver.camera
        x, y = stage.rail_docks[0]
        self.assertTrue(player.recover_at(x - 50, y, 0))
        with (patch.object(stage.art.machinery, "draw_rail") as draw,
              patch.object(stage, "_label") as label):
            stage._draw_rail_machinery(player, camera, True, driver.now)
            self.assertEqual(draw.call_args.args[3:6], (0, None, False))
            driver.step(keys=(pico.SDLK_e,))
            stage._draw_rail_machinery(player, camera, False, driver.now)
            self.assertEqual(draw.call_args.args[3:6], (None, 1, False))
            driver.step(1, keys=(pico.SDLK_x,))
            while not stage.carriage.direction:
                driver.step()
                self.assertLess(driver.now, 1)
            stage._draw_rail_machinery(player, camera, False, driver.now)
            self.assertEqual(label.call_args.args[2], "이동 중 · 도착 후 E")
            while stage.carriage.direction:
                driver.step()
                self.assertLess(driver.now, 2)
            stage._draw_rail_machinery(player, camera, False, driver.now)
            self.assertEqual(draw.call_args.args[3:6], (None, 1, True))
            self.assertEqual(label.call_args.args[2], "E 유물로 이동")

    def test_switch_feedback_indicates_actual_gate_opening_and_recall(self):
        driver = self.driver
        stage, player, camera = driver.stage, driver.player, driver.camera
        self.assertTrue(player.recover_at(*stage.gate["recovery_spawn"]))
        driver.place_relic()
        left, bottom, right, _ = stage.gate["device_bounds"]
        self.assertTrue(player.recover_at((left + right) / 2, bottom, 0))
        driver.step()
        with (patch.object(stage.art.machinery, "draw_switch") as switch,
              patch.object(stage.art.machinery, "draw_gate") as gate,
              patch.object(stage, "_label") as label):
            stage._draw_gate_machinery(player, camera, driver.travel, True, False, driver.now)
            switch.assert_called_once_with(camera, stage.gate["device_bounds"], "ready", driver.now)
            self.assertEqual(gate.call_args.args[2:4], (False, False))
            self.assertEqual(label.call_args.args[2], "E 차폐문 열기")
            driver.open_gate()
            stage._draw_gate_machinery(player, camera, driver.travel, True, False, driver.now)
            self.assertEqual(switch.call_args.args[2], "active")
            self.assertEqual(gate.call_args.args[2:4], (True, True))
            self.assertEqual(label.call_args.args[2], "E 유물로 복귀")
            driver.walk_to(323)  # Former return socket position.
            self.assertTrue(stage.in_chamber)
            driver.return_to_relic()
            stage._draw_gate_machinery(player, camera, driver.travel, True, True, driver.now)
            self.assertEqual(gate.call_args.args[2:4], (True, False))
            self.assertIs(player.terrain, stage.terrain)
            self.assertIsNotNone(driver.travel.return_pose(driver.now))
            dock_pose = driver.pose
            driver.step(keys=(pico.SDLK_q,))
            self.assertEqual(driver.pose, dock_pose)
            self.assertTrue(stage.gate_open)

    def test_upper_laser_warns_and_fires_the_same_whole_clipped_field(self):
        stage = self.driver.stage
        left, bottom, right, top = stage.laser["bounds"]
        _, pier_bottom, pier_right, pier_top = stage.laser_cover
        _, arm_bottom, arm_right, _ = stage.cover_gallery_arm
        self.assertEqual(top, pier_top)
        timing = stage.laser["timing"]
        charge, fire = timing["off"], timing["off"] + timing["warning"]
        cycle = fire + timing["active"]
        exposed = ((left, bottom, right, pier_bottom),
                   (pier_right, pier_bottom, right, arm_bottom),
                   (arm_right, arm_bottom, right, top))
        impacts = ((left, bottom, pier_bottom), (pier_right, pier_bottom, arm_bottom),
                   (arm_right, arm_bottom, top))
        self.assertEqual(stage.laser_field, (exposed, impacts))
        self.assertEqual(clip_laser_field(stage.laser["bounds"], stage.sealed_terrain), stage.laser_field)
        for now, phase, expected in (
            (charge - .001, "off", ()),
            (charge, "warning", exposed),
            (fire - .001, "warning", exposed),
            (fire, "active", exposed),
            (cycle - .001, "active", exposed),
            (cycle, "off", ()),
        ):
            with self.subTest(now=now, phase=phase):
                self.assertEqual(stage.laser_frame(now), (phase, expected))

        for now, x, feet, expect_hit in (
            (charge + .1, 550, 2400, False),
            (fire + .001, 140, 2020, True),
            (fire + .001, 140, 2150, True),
            (fire + .001, 140, 2400, False),
            (fire + .001, 550, 2400, True),
            (fire + .001, 920, 2742, True),
            (fire + .001, 140, 2770, False),
            (fire + .001, 550, pier_top, False),
            (cycle - .001, 550, 2400, True),
        ):
            with self.subTest(now=now, x=x, feet=feet):
                driver = AscentDriver()
                driver.stage.gate_completed = True
                driver.stage.enter(driver.player, driver.camera)
                driver.now = now - DT
                self.assertTrue(driver.player.recover_at(x, feet, 0))
                health_before = driver.health.current
                driver.step()
                self.assertEqual(health_before - driver.health.current, stage.laser["damage"] if expect_hit else 0)

        driver = AscentDriver()
        driver.stage.gate_completed = True
        driver.stage.enter(driver.player, driver.camera)
        driver.now = fire - DT / 2
        health_before = driver.health.current
        self.assertTrue(driver.player.recover_at(550, driver.platforms["upper-entry-ceiling"][3], 0))
        driver.step()
        self.assertTrue(driver.health.awaiting_return)
        while driver.now < cycle:
            driver.step()
        self.assertEqual(health_before - driver.health.current, 20)
        self.assertEqual(driver.pose, [678, 1778])
        self.assertTrue(driver.player.grounded)
        self.assertTrue(driver.stage.gate_open)
        self.assertFalse(driver.health.recovering(driver.now))

    def test_default_shot_lands_and_teleports_with_standing_headroom(self):
        driver = self.driver
        landing = driver.fire_first_shot()
        self.assertAlmostEqual(landing[1], driver.platforms["first-landing"][3] + FLIGHT_RADIUS)
        self.assertTrue(driver.player.grounded)
        self.assertFalse(driver.player._overlaps_terrain())

    def test_missed_horizontal_shot_is_recalled_and_can_be_fired_again(self):
        driver = self.driver
        driver.walk_to(driver.stage.crossbow.x - 25)
        driver.step(keys=(pico.SDLK_e,))
        for _ in range(60):
            driver.step(aim_elevation=-1)
        self.assertEqual(driver.stage.crossbow.angle, 0)
        driver.step(keys=(pico.SDLK_x,))
        for _ in range(360):
            if driver.stage.crossbow.flight.landed:
                break
            driver.step()
        self.assertTrue(driver.stage.crossbow.flight.landed)
        self.assertLess(driver.stage.crossbow.flight.y, 0)
        pose = driver.pose
        driver.step(keys=(pico.SDLK_e,))
        self.assertIsNone(driver.stage.crossbow.flight)
        self.assertEqual(driver.pose, pose)
        driver.step(keys=(pico.SDLK_e,))
        self.assertTrue(driver.stage.crossbow.aiming)
        for _ in range(round(driver.stage.section["crossbow"]["angle_degrees"])):
            driver.step(aim_elevation=1)
        driver.step(keys=(pico.SDLK_x,))
        for _ in range(360):
            if driver.stage.crossbow.flight.landed:
                break
            driver.step()
        driver.step(keys=(pico.SDLK_e,))
        self.assertTrue(on_platform(driver.player, driver.platforms["first-landing"]))

    def test_pit_fall_recovers_at_last_safe_platform_and_clears_devices(self):
        driver = self.driver
        original_y = driver.player.y
        for _ in range(160):
            driver.step(1, running=True)
            if driver.stage.fall_recoveries:
                break
        self.assertEqual(driver.stage.fall_recoveries, 1)
        self.assertEqual(driver.player.y, original_y)
        self.assertTrue(driver.player.grounded)
        self.assertFalse(driver.player._overlaps_terrain())
        self.assertIsNone(driver.stage.crossbow.flight)
        self.assertFalse(driver.stage.carriage.relic_mounted)

    def test_masonry_side_supports_a_full_wall_slide_and_kick(self):
        driver = self.driver
        driver.fire_first_shot()
        side = driver.platforms["first-landing"]
        driver.walk_to(side[0] + 25)
        for _ in range(40):
            driver.step(-1, running=True)
            if not driver.player.grounded:
                break
        for _ in range(120):
            driver.step(1)
            if driver.player.state == "wall_slide":
                break
        _, feet, right, head = driver.player.get_hitbox()
        self.assertEqual(driver.player.state, "wall_slide")
        self.assertEqual(driver.player.wall_direction, 1)
        self.assertAlmostEqual(right, side[0])
        self.assertGreaterEqual(feet, side[1])
        self.assertLessEqual(head, side[3])

        driver.step(1, jump=True, keys=(pico.SDLK_SPACE,))
        self.assertLess(driver.player.wall_jump_speed, 0)
        for _ in range(80):
            driver.step(1, jump=True)
            if on_platform(driver.player, side):
                break
        self.assertTrue(on_platform(driver.player, side))
        driver.jump_to("lower-step-a")
        self.assertEqual(driver.platform_side_kick["wall_x"], side[0])
        self.assertTrue(on_platform(driver.player, driver.platforms["lower-step-a"]))

    def test_right_wall_jump_reuses_the_player_impulse(self):
        driver = self.driver
        driver.fire_first_shot()
        driver.step(1, running=True, jump=True, keys=(pico.SDLK_SPACE,))
        driver.step(1, running=True, jump=True, keys=(pico.SDLK_SPACE,))
        self.assertGreater(driver.player.wall_jump_remaining, 0)
        self.assertLess(driver.player.wall_jump_speed, 0)
        self.assertLess(driver.player.x, driver.platforms["right-wall"][0])

    def test_entry_cannot_be_skipped_by_running_jump_or_left_wall_repeat(self):
        driver = self.driver
        peak = driver.player.y
        for frame in range(240):
            wall_jump = bool(driver.player.wall_direction)
            driver.step(1, running=True, jump=True,
                        keys=(pico.SDLK_SPACE,) if frame == 0 or wall_jump else ())
            peak = max(peak, driver.player.y)
        self.assertLess(peak, driver.platforms["first-landing"][3])
        self.assertNotIn("first-landing", driver.visits)
        driver.stage.enter(driver.player, driver.camera)
        peak = driver.player.y
        for frame in range(240):
            wall_jump = bool(driver.player.wall_direction)
            driver.step(-1, running=True, jump=True,
                        keys=(pico.SDLK_SPACE,) if frame == 0 or wall_jump else ())
            peak = max(peak, driver.player.y)
        self.assertLess(peak + STANDING_HITBOX_HEIGHT, driver.platforms["left-wall-lower"][1])

    def test_crouched_edge_cannot_reach_the_first_platform_side_without_the_ballista(self):
        driver = self.driver
        player = driver.player
        dt = 1 / 120
        takeoff = driver.platforms["entry-floor"][2] + CROUCH_HITBOX_WIDTH / 2 - CROUCH_SPEED * dt
        first_side = driver.platforms["first-landing"][0]

        def advance(*, crouching=False, jumping=False):
            driver.now += dt
            driver.stage.update(
                player, driver.camera, dt, driver.now, driver.health, driver.travel,
                pressed_keys={pico.SDLK_SPACE} if jumping else set(), direction=1,
                running=True, crouching=crouching, jump_held=True,
            )

        for _ in range(240):
            if player.x >= takeoff:
                break
            advance(crouching=True)
        self.assertTrue(player.grounded)
        self.assertGreaterEqual(player.x, takeoff)

        for frame in range(180):
            advance(jumping=frame == 0)
            self.assertFalse(player.wall_direction == 1 and abs(player.get_hitbox()[2] - first_side) < .001)
        self.assertGreater(driver.stage.fall_recoveries, 0)

    def test_metadata_rejects_broken_rail_and_invalid_camera(self):
        section = load_ascent()
        broken = deepcopy(section)
        broken["rail"]["end"] = broken["rail"]["start"]
        with self.assertRaises(ValueError):
            validate_ascent(broken)
        broken = deepcopy(section)
        broken["camera_settings"]["zoom"] = 0
        with self.assertRaises(ValueError):
            validate_ascent(broken)

    def test_checkpoint_and_ending_marker_only_activate_on_the_summit(self):
        driver = self.driver
        self.assertFalse(driver.stage.checkpoint_reached)
        self.assertFalse(driver.stage.at_ending_marker(driver.player))
        checkpoint = driver.stage.section["checkpoint"]
        driver.stage.gate_completed = True
        driver.stage.enter(driver.player, driver.camera)
        # Explicit placement is a local trigger test, not the route replay.
        self.assertTrue(driver.player.recover_at(*checkpoint["spawn"]))
        driver.step()
        self.assertTrue(driver.stage.checkpoint_reached)
        self.assertEqual(driver.stage.spawn_pose, tuple(checkpoint["spawn"]))
        marker = driver.stage.passage["marker_bounds"]
        self.assertTrue(driver.player.recover_at((marker[0] + marker[2]) / 2,
                                                 driver.platforms["summit-platform"][3], 0))
        driver.step()
        self.assertTrue(driver.stage.at_ending_marker(driver.player))


if __name__ == "__main__":
    unittest.main()
