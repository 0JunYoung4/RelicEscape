"""Reject invalid ascent metadata before it reaches collision or rendering."""

from copy import deepcopy
import unittest

from map2_layout import H, SECTION, load_ascent, validate_ascent


class Map2LayoutTests(unittest.TestCase):
    def test_layout_is_texture_free_and_uses_actual_collision_height(self):
        section = load_ascent()
        self.assertEqual(section["corridor"][1] - section["corridor"][0], 8 * H)
        self.assertTrue(all(obj["type"] == "solid" and obj["resource"] is None
                            for obj in section["objects"]))
        self.assertEqual([marker["id"] for marker in section["markers"] if marker["implemented"]],
                         ["upper-laser"])
        first = next(obj for obj in section["objects"] if obj["id"] == "first-landing")
        self.assertAlmostEqual(first["position"][1] + first["collision"]["size"][1], 2.7 * H)

    def test_optional_metadata_has_valid_defaults(self):
        section = deepcopy(SECTION)
        section.pop("corridor")
        section.pop("wall_face_width")
        section["crossbow"].pop("angle_degrees")
        section["camera_settings"].pop("response")
        section["rail"].pop("carriage_size")
        validate_ascent(section)
        self.assertEqual(section["corridor"], [0, H * 8])
        self.assertEqual(section["wall_face_width"], H * .5)
        self.assertGreater(section["camera_settings"]["response"], 0)
        self.assertEqual(section["rail"]["carriage_size"], [72, 63])

    def test_invalid_corridor_camera_and_wall_face_are_rejected(self):
        for change in (
            lambda section: section.update(corridor=[1120, 0]),
            lambda section: section.update(corridor=[0, 10000]),
            lambda section: section.update(wall_face_width=float("nan")),
            lambda section: section["camera_settings"].update(response=0),
            lambda section: section["camera_settings"].update(foot_line=.9),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(section=section["camera_settings"]), self.assertRaises(ValueError):
                validate_ascent(section)

    def test_nonfinite_gimmick_positions_and_invalid_aim_are_rejected(self):
        for change in (
            lambda section: section["crossbow"].update(angle_degrees=56),
            lambda section: section["crossbow"].update(position=[float("inf"), 0]),
            lambda section: section["rail"].update(end=section["rail"]["start"]),
            lambda section: section["rail"].update(start_platform="missing-platform"),
            lambda section: section["checkpoint"].update(spawn=[1, 2]),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_ascent(section)

    def test_blockout_rejects_additional_active_traps_and_monster_markers(self):
        for change in (
            lambda section: section["markers"][0].update(implemented=True),
            lambda section: section["markers"][0].update(kind="flying-enemy"),
            lambda section: section["boss_door"].update(implemented=True),
            lambda section: section["objects"][0].update(resource="hall-floor"),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_ascent(section)

    def test_marker_links_and_laser_timing_are_checked(self):
        for change in (
            lambda section: section["markers"][1].update(cover="missing-cover"),
            lambda section: section["markers"][1]["timing"].update(off=-1),
            lambda section: section["markers"][1].update(id=section["markers"][0]["id"]),
            lambda section: section["platform_supports"][0].update(bounds=[2, 3, 1, 4]),
            lambda section: section["render_palette"].pop("wall_core"),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(beam_height=150),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(damage=0),
            lambda section: section["relic_gate"].update(recovery_spawn=[1, 2, 0]),
            lambda section: section["relic_gate"].update(anchor_bounds=[700, 2000, 790, 2010]),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_ascent(section)


if __name__ == "__main__":
    unittest.main()
