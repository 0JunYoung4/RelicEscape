"""Reject invalid ascent metadata before it reaches collision or rendering."""

from copy import deepcopy
import unittest

from map2_layout import H, SECTION, TERRAIN, cover_gallery_overhang, load_ascent, validate_ascent
from player import STANDING_HITBOX_WIDTH
from section_layout import collision_bounds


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
        section.pop("legacy_platform_bounds")
        section.pop("lower_midground")
        section.pop("platform_art")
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
        self.assertEqual(section["legacy_platform_bounds"], {})
        self.assertEqual(section["platform_art"], {})
        self.assertEqual(section["lower_midground"], {
            "anchor": section["camera_settings"]["bounds"][:2], "parallax": [.60, .60], "placements": [],
            "air_color": [30, 65, 76], "air_mix": 0,
        })

    def test_city_midground_defaults_are_independent_of_geometry_and_ruin_assets(self):
        section = deepcopy(SECTION)
        original_objects = deepcopy(section["objects"])
        section.pop("city_midground", None)
        validate_ascent(section)
        self.assertEqual(section["city_midground"], {
            "anchor": section["camera_settings"]["bounds"][:2], "parallax": [.60, .60], "placements": [],
            "air_color": [30, 65, 76], "air_mix": 0,
        })
        tower = {"asset": "tower", "position": [100, 400], "width": 300}
        section["city_midground"] = {"placements": [tower]}
        validate_ascent(section)
        self.assertEqual(section["city_midground"]["placements"], [
            {**tower, "tint": [255, 255, 255], "opacity": 255, "mirror": False},
        ])
        self.assertEqual(section["objects"], original_objects)
        for grade in ({"air_mix": float("nan")}, {"air_mix": 1.1}, {"air_mix": True},
                      {"air_color": [256, 50, 60]}, {"air_color": [30, 60]}):
            invalid = deepcopy(section)
            invalid["city_midground"].update(grade)
            with self.subTest(grade=grade), self.assertRaisesRegex(ValueError, "city_midground"):
                validate_ascent(invalid)
        for asset in ("broken-pillar", "../background", None):
            invalid = deepcopy(section)
            invalid["city_midground"]["placements"][0]["asset"] = asset
            with self.subTest(asset=asset), self.assertRaisesRegex(ValueError, "city_midground"):
                validate_ascent(invalid)

    def test_lower_midground_defaults_and_validate_render_only_properties(self):
        prop = {"asset": "broken-arch", "position": [150, 40], "width": 300}
        section = deepcopy(SECTION)
        section["lower_midground"] = {"placements": [prop]}
        validate_ascent(section)
        self.assertEqual(section["lower_midground"]["placements"], [
            {**prop, "tint": [255, 255, 255], "opacity": 255, "mirror": False},
        ])
        for settings in (
            {"parallax": [1.2, .6]},
            {"placements": [{**prop, "asset": "../background"}]},
            {"placements": [{**prop, "width": 0}]},
            {"placements": [{**prop, "tint": [255, 255, -1]}]},
            {"placements": [{**prop, "opacity": 256}]},
            {"placements": [{**prop, "mirror": 1}]},
        ):
            local = deepcopy(SECTION)
            local["lower_midground"] = settings
            with self.subTest(settings=settings), self.assertRaisesRegex(ValueError, "lower_midground"):
                validate_ascent(local)

    def test_masonry_steps_keep_first_wall_kick_and_gaps_between_landings(self):
        section = load_ascent()
        objects = {obj["id"]: collision_bounds(obj) for obj in section["objects"]}
        stairs = [objects[name] for name in section["route"][1:7]]
        self.assertEqual(stairs[0][3], 378)
        self.assertGreaterEqual(stairs[0][3] - stairs[0][1], H)
        self.assertLess(stairs[1][3] - stairs[1][1], H / 2)
        self.assertEqual(stairs[2][0], section["corridor"][0])
        self.assertEqual(stairs[4][2], section["corridor"][1])
        self.assertEqual([after[3] - before[3] for before, after in zip(stairs, stairs[1:])],
                         [150, 164, 188, 177, 187])
        centers = [(left + right) / 2 for left, _, right, _ in stairs]
        self.assertGreater(centers[0], centers[1])
        self.assertGreater(centers[1], centers[2])
        self.assertLess(centers[2], centers[3])
        self.assertLess(centers[3], centers[4])
        self.assertTrue(all(max(before[0] - after[2], after[0] - before[2]) > STANDING_HITBOX_WIDTH
                            for before, after in zip(stairs, stairs[1:])))
        self.assertEqual(section["rail"]["start"][1] - stairs[-1][3], H / 2)

    def test_exterior_roof_defaults_and_rejects_invalid_right_building_art(self):
        section = deepcopy(SECTION)
        original_objects = deepcopy(section["objects"])
        section["exterior_roof"] = {"wall": "right-wall"}
        validate_ascent(section)
        self.assertEqual(section["objects"], original_objects)
        self.assertEqual(section["exterior_roof"], {
            "wall": "right-wall", "width": 800, "height": 416, "tint": [192, 207, 216],
        })
        section.pop("exterior_roof")
        validate_ascent(section)
        self.assertIsNone(section["exterior_roof"])
        for change in (
            {"wall": "left-wall-lower"}, {"wall": []}, {"width": 0},
            {"width": float("inf")}, {"height": -1}, {"tint": [256, 200, 200]},
        ):
            local = deepcopy(SECTION)
            local["exterior_roof"] = {"wall": "right-wall", **change}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "exterior_roof"):
                validate_ascent(local)

    def test_platform_art_validates_forms_and_bounds_attached_to_the_collider(self):
        section = deepcopy(SECTION)
        self.assertEqual(set(section["platform_art"]) | {section["cover_gallery"]["wall"]}, set(section["route"]))
        balcony = section["platform_art"]["first-landing"]
        unanchored = section["platform_art"]["lower-step-a"]["support"]
        for name, placement in (
            ("upper-cover", balcony), ("first-landing", {"form": "missing"}),
            ("first-landing", {**balcony, "mirror": 1}),
            ("first-landing", {**balcony, "support": {**balcony["support"], "asset": "../wall"}}),
            ("first-landing", {**balcony, "support": {**balcony["support"], "span": [-.1, 1]}}),
            ("first-landing", {**balcony, "support": {**balcony["support"], "depth": 0}}),
            ("first-landing", {**balcony, "support": {**balcony["support"], "wall": "entry-floor"}}),
            ("first-landing", {**balcony, "support": {**balcony["support"], "wall": "upper-cover"}}),
            ("first-landing", {**balcony, "support": {**unanchored, "collar": True}}),
        ):
            with self.subTest(name=name, placement=placement), self.assertRaisesRegex(ValueError, "platform_art"):
                validate_ascent({**section, "platform_art": {name: placement}})

    def test_cover_gallery_derives_an_unbroken_top_from_one_laser_cover_object(self):
        section = deepcopy(SECTION)
        gallery = section["cover_gallery"]
        objects = {obj["id"]: obj for obj in section["objects"]}
        self.assertNotIn("cover-exit", objects)
        left, bottom, right, top = collision_bounds(objects[gallery["wall"]])
        reach, depth = gallery["overhang"]
        arm = cover_gallery_overhang(section)
        self.assertEqual(arm, (right, top - depth, right + reach, top))
        self.assertIn(arm, TERRAIN)
        self.assertNotIn((left, bottom, right + reach, top), TERRAIN)
        for change in ({"wall": "lower-cover"}, {"overhang": [0, depth]},
                       {"overhang": [reach, top - bottom]}, {"overhang": [1120 - right, depth]}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "cover_gallery"):
                validate_ascent({**section, "cover_gallery": {**gallery, **change}})

    def test_legacy_platform_bounds_preserve_both_layout_generations_and_accept_flat_boxes(self):
        section = deepcopy(SECTION)
        section["legacy_platform_bounds"]["rail-dock"] = [112, 1250, 532, 1278]
        validate_ascent(section)
        self.assertEqual(section["legacy_platform_bounds"]["rail-dock"], [[112, 1250, 532, 1278]])
        self.assertEqual(section["legacy_platform_bounds"]["lower-step-b"],
                         [[812, 710, 1120, 738], [840, 560, 1120, 704]])

    def test_legacy_platform_bounds_reject_unknown_ids_walls_and_inverted_boxes(self):
        for legacy in ([], {"missing": [0, 0, 40, 40]}, {"right-wall": [0, 0, 40, 40]},
                       {"entry-floor": []}, {"entry-floor": [2, 3, 1, 4]},
                       {"entry-floor": [[0, 0, 40, 40], [2, 3, 1, 4]]}):
            section = deepcopy(SECTION)
            section["legacy_platform_bounds"] = legacy
            with self.subTest(legacy=legacy), self.assertRaisesRegex(ValueError, "legacy_platform_bounds"):
                validate_ascent(section)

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
            lambda section: section["objects"][0].update(resource="hall-floor"),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_ascent(section)

    def test_summit_passage_requires_connected_solids_hysteresis_and_a_safe_return(self):
        for changes in ({"reset_margin": 10}, {"floor": "missing"},
                        {"ceiling": "summit-platform"}, {"depth": 0},
                        {"bounds": [-720, 3039, 0, 3300]},
                        {"entrance_bounds": [-150, 3038, 10, 3300]},
                        {"exit_bounds": [10, 3038, 100, 3300]},
                        {"return_spawn": [-660, 3038, 0]},
                        {"return_spawn": [-540, 3120, 0]}):
            section = deepcopy(SECTION)
            section["summit_passage"].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "summit_passage"):
                validate_ascent(section)
        section = deepcopy(SECTION)
        section.pop("summit_passage")
        self.assertIsNone(validate_ascent(section)["summit_passage"])

    def test_marker_links_and_laser_timing_are_checked(self):
        for change in (
            lambda section: section["markers"][1].update(cover="missing-cover"),
            lambda section: section["markers"][1]["timing"].update(off=-1),
            lambda section: section["markers"][1].update(id=section["markers"][0]["id"]),
            lambda section: section.update(platform_supports=[{"platform": "entry-floor",
                                                               "bounds": [2, 3, 1, 4]}]),
            lambda section: section["render_palette"].pop("wall_core"),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(bounds=[0, 2084, 1120, 2851]),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(damage=0),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(
                recovery_platforms=["upper-cover"]),
            lambda section: next(m for m in section["markers"] if m["id"] == "upper-laser").update(
                recovery_platforms=["summit-platform"]),
            lambda section: section["relic_gate"].update(recovery_spawn=[1, 2, 0]),
            lambda section: section["relic_gate"].update(anchor_bounds=[700, 2000, 790, 2010]),
        ):
            section = deepcopy(SECTION)
            change(section)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_ascent(section)


if __name__ == "__main__":
    unittest.main()
