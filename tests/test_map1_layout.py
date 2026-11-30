import json
import tempfile
import unittest
from pathlib import Path

from game_config import ConfigError, read_config
from map1_layout import MAP1, MAP1_PATH, load_map1


class Map1ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "map.json"
        self.raw = read_config(MAP1_PATH)

    def load(self):
        self.path.write_text(json.dumps(self.raw), encoding="utf-8")
        return load_map1(self.path)

    def test_config_is_immutable_and_can_load_an_alternate_layout(self):
        with self.assertRaises(TypeError):
            MAP1["gallery"]["relic_y"] = 111
        self.raw["gallery"]["relic_y"] = 125
        self.raw["route_c"]["checkpoint_x"] = -730
        one = self.load()
        self.assertEqual(one["gallery"]["relic_y"], 125)
        self.assertEqual(one["route_c"]["checkpoint_x"], -730)
        self.assertNotEqual(MAP1["gallery"]["relic_y"], one["gallery"]["relic_y"])

    def test_rejects_zero_area_and_out_of_order_checkpoint(self):
        self.raw["gallery"]["pillar"][2] = self.raw["gallery"]["pillar"][0]
        with self.assertRaisesRegex(ConfigError, "gallery.pillar.*positive area"):
            self.load()
        self.raw["gallery"] = read_config(MAP1_PATH)["gallery"]
        self.raw["route_c"]["checkpoint_x"] = self.raw["route_c"]["entrance_x"]
        with self.assertRaisesRegex(ConfigError, "route_c.*stay in order"):
            self.load()

    def test_rejects_disconnected_rails_and_non_circular_bends(self):
        self.raw["route_b"]["rail_one"][1][0] += 1
        with self.assertRaisesRegex(ConfigError, r"rail_one\[1\].*meet end to start"):
            self.load()
        self.raw["route_b"] = read_config(MAP1_PATH)["route_b"]
        self.raw["route_b"]["rail_two"][1][4] += 10
        with self.assertRaisesRegex(ConfigError, r"rail_two\[1\].*quarter circle"):
            self.load()

    def test_rail_points_are_immutable(self):
        piece = MAP1["route_b"]["rail_one"][1]
        self.assertIsInstance(piece[0], tuple)
        self.assertIsInstance(piece[1], tuple)
        self.assertIsInstance(piece[2], tuple)
