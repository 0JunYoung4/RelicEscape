"""Verify the texture-free ascent with the real player and device physics."""

from copy import deepcopy
import os
import unittest

for _device in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + _device, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

from launcher import FLIGHT_RADIUS
from map2_layout import load_ascent, validate_ascent
from player import STANDING_HITBOX_HEIGHT
from section_layout import collision_bounds
from tools.verify_map2_ascent import AscentDriver, DT, on_platform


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

    def test_stage_one_has_no_textures_monsters_or_active_traps(self):
        stage = self.driver.stage
        self.assertTrue(all(obj["type"] == "solid" and obj["resource"] is None
                            for obj in stage.section["objects"]))
        self.assertTrue(all(marker["kind"] in ("blade", "laser") and not marker["implemented"]
                            for marker in stage.section["markers"]))
        self.assertEqual(sum(marker["kind"] == "laser" for marker in stage.section["markers"]), 2)
        self.assertFalse(stage.section["boss_door"]["implemented"])
        self.assertFalse(self.driver.player._overlaps_terrain())
        self.assertEqual(self.driver.player.get_hitbox()[3] - self.driver.player.y, STANDING_HITBOX_HEIGHT)

    def test_laser_markers_end_at_the_opposite_cover_faces(self):
        stage = self.driver.stage
        objects = {obj["id"]: obj for obj in stage.section["objects"]}
        for marker in stage.section["markers"]:
            if marker["kind"] != "laser":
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
        for _ in range(50):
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

    def test_checkpoint_and_door_only_activate_on_the_summit(self):
        driver = self.driver
        self.assertFalse(driver.stage.checkpoint_reached)
        self.assertFalse(driver.stage.door_reached)
        checkpoint = driver.stage.section["checkpoint"]
        # Explicit placement is a local trigger test, not the route replay.
        self.assertTrue(driver.player.recover_at(*checkpoint["spawn"]))
        driver.step()
        self.assertTrue(driver.stage.checkpoint_reached)
        self.assertEqual(driver.stage.spawn_pose, tuple(checkpoint["spawn"]))
        door = driver.stage.section["boss_door"]["bounds"]
        self.assertTrue(driver.player.recover_at((door[0] + door[2]) / 2,
                                                 driver.platforms["summit-platform"][3], 0))
        driver.step()
        self.assertTrue(driver.stage.door_reached)


if __name__ == "__main__":
    unittest.main()
