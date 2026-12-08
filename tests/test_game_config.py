import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from game_config import ConfigError, GAMEPLAY, GAMEPLAY_PATH, load_gameplay, read_config


class GameplayConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "play.json"
        self.raw = read_config(GAMEPLAY_PATH)

    def load(self):
        self.path.write_text(json.dumps(self.raw), encoding="utf-8")
        return load_gameplay(self.path)

    def test_tuning_is_immutable_and_edits_load_from_data(self):
        with self.assertRaises(FrozenInstanceError):
            GAMEPLAY.player.run_speed = 630
        self.raw["player"]["run_speed"] = 630
        self.raw["boss"]["boss_max_hp"] = 220
        config = self.load()
        self.assertEqual(config.player.run_speed, 630)
        self.assertEqual(config.boss.boss_max_hp, 220)
        self.assertEqual(GAMEPLAY.player.run_speed, 575)
        self.assertEqual(GAMEPLAY.boss.boss_max_hp, 384)

    def test_version_and_schema_errors(self):
        self.raw["version"] = True
        with self.assertRaisesRegex(ConfigError, "version"):
            self.load()
        self.raw["version"] = 1
        self.raw["player"]["runspeed"] = self.raw["player"].pop("run_speed")
        with self.assertRaisesRegex(ConfigError, "run_speed.*runspeed"):
            self.load()

    def test_types_ranges_and_cross_field_invariants(self):
        self.raw["health"]["max_health"] = True
        with self.assertRaisesRegex(ConfigError, "health.max_health"):
            self.load()
        self.raw["health"]["max_health"] = 100
        self.raw["relic"]["return_mark_duration"] = float("nan")
        with self.assertRaisesRegex(ConfigError, "relic.return_mark_duration"):
            self.load()
        self.raw["relic"]["return_mark_duration"] = 3
        self.raw["route_camera"]["fall_line"] = .6
        with self.assertRaisesRegex(ConfigError, "route_camera"):
            self.load()

    def test_duplicate_and_missing_file_errors(self):
        with self.assertRaises(ConfigError):
            load_gameplay(self.path)
        self.path.write_text('{"version":1,"version":1}', encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "duplicate key"):
            load_gameplay(self.path)

    def test_map2_passage_timing_defaults_and_rejects_invalid_durations(self):
        self.raw.pop("map2_passage", None)
        self.assertEqual(self.load().map2_passage.fade_duration, .3)
        for value in (0, -1, True, float("nan")):
            with self.subTest(value=value):
                self.raw["map2_passage"] = {"fade_duration": value}
                with self.assertRaisesRegex(ConfigError, "map2_passage.fade_duration"):
                    self.load()

    def test_presentation_toggle_is_optional_and_requires_a_boolean(self):
        self.assertFalse(self.load().presentation.block_map2_entry)
        self.raw["presentation"]["block_map2_entry"] = True
        self.assertTrue(self.load().presentation.block_map2_entry)
        del self.raw["presentation"]
        self.assertFalse(self.load().presentation.block_map2_entry)
        for value in (1, "true", None):
            with self.subTest(value=value):
                self.raw["presentation"] = {"block_map2_entry": value}
                with self.assertRaisesRegex(ConfigError, "presentation.block_map2_entry"):
                    self.load()

    def test_shield_recoil_multiplier_defaults_and_rejects_weaker_or_invalid_values(self):
        del self.raw["shield"]["block_recoil_multiplier"]
        self.assertEqual(self.load().shield.block_recoil_multiplier, 1.25)
        self.raw["shield"]["block_recoil_multiplier"] = 1.5
        self.assertEqual(self.load().shield.block_recoil_multiplier, 1.5)
        for value in (0, -1, .9, True, "1.25", float("nan"), float("inf")):
            with self.subTest(value=value):
                self.raw["shield"]["block_recoil_multiplier"] = value
                with self.assertRaisesRegex(ConfigError, "shield.block_recoil_multiplier"):
                    self.load()

    def test_shield_spark_scale_defaults_and_rejects_invalid_values(self):
        del self.raw["shield"]["block_spark_scale"]
        self.assertEqual(self.load().shield.block_spark_scale, 2.0)
        self.raw["shield"]["block_spark_scale"] = 1.5
        self.assertEqual(self.load().shield.block_spark_scale, 1.5)
        for value in (0, -1, True, "2", float("nan"), float("inf")):
            with self.subTest(value=value):
                self.raw["shield"]["block_spark_scale"] = value
                with self.assertRaisesRegex(ConfigError, "shield.block_spark_scale"):
                    self.load()

    def test_player_hit_addition_has_defaults_and_validates_recovery_and_render_limits(self):
        del self.raw["player_hit"]
        self.assertEqual(self.load().player_hit, GAMEPLAY.player_hit)
        self.raw["player_hit"] = {"hurt_duration": .4}
        self.assertEqual(self.load().player_hit.hurt_duration, .4)
        for changes, message in (({"hurt_duration": .1}, "knockback"),
                                 ({"hurt_duration": .8}, "invulnerability"),
                                 ({"blink_opacity": 1.1}, "blink_opacity"),
                                 ({"spark_count": 33}, "spark_count"),
                                 ({"spark_count": 4.5}, "spark_count")):
            with self.subTest(changes=changes):
                self.raw["player_hit"] = changes
                with self.assertRaisesRegex(ConfigError, message):
                    self.load()
