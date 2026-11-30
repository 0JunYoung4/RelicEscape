"""Regression checks for the editable bridge and its real-game preview."""

import os
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

from pico2d import pico2d as pico

import main
import right_bridge
import section_layout as data
from lower_caves import LowerCaves
from opening_cave import OpeningCave
from player import Player
from section_editor import EditSession, SectionEditor, run_editor, sketch_bounds


def object_in(document, object_id):
    return next(obj for _, obj in data.placements(document) if obj["id"] == object_id)


class SectionLayoutTests(unittest.TestCase):
    def setUp(self):
        self.workspace = data.load(data.SEED)
        self.draft = data.load(data.DRAFT_EXAMPLE, base=self.workspace)

    def test_selective_draft_preserves_locks_links_unknown_fields_and_other_sections(self):
        bridge = data.find_section(self.workspace, "bridge")
        wall = object_in(self.workspace, "bridge-window-wall")
        wall.update(locked=True, author_note={"keep": "original"})
        bridge["objects"][0]["links"]["behind"] = wall["id"]
        patch_section = data.find_section(self.draft, "bridge")
        patch_section["remove"] = ["bridge-seal", "bridge-deck-hall"]
        current_seal = deepcopy(object_in(self.workspace, "bridge-seal"))
        result, applied, skipped = data.apply_draft(self.workspace, self.draft, "bridge", {
            "bridge-window-wall", "bridge-seal", "draft-door-step",
        })
        self.assertEqual(applied, ["draft-door-step"])
        self.assertCountEqual(skipped, ["bridge-window-wall", "bridge-seal"])
        self.assertEqual(object_in(result, "bridge-window-wall"), wall)
        self.assertEqual(object_in(result, "bridge-seal"), current_seal)
        self.assertEqual(object_in(result, "bridge-deck-hall"), object_in(self.workspace, "bridge-deck-hall"))
        self.assertEqual(result["sections"][1:], self.workspace["sections"][1:])
        self.assertNotIn("draft-door-step", [obj["id"] for _, obj in data.placements(self.workspace)])

        wall["locked"] = False
        self.workspace["editor"] = {"locked_layers": ["background"]}
        result, applied, skipped = data.apply_draft(self.workspace, self.draft, "bridge", {"bridge-window-wall"})
        self.assertFalse(applied)
        self.assertEqual(skipped, ["bridge-window-wall"])
        self.assertEqual(result, self.workspace)
        self.workspace["editor"]["locked_layers"].clear()
        result, applied, _ = data.apply_draft(self.workspace, self.draft, "bridge", {"bridge-window-wall"})
        self.assertEqual(applied, ["bridge-window-wall"])
        self.assertEqual(object_in(result, "bridge-window-wall")["author_note"], wall["author_note"])
        bridge["locked"] = True
        result, applied, _ = data.apply_draft(self.workspace, self.draft, "bridge", {"draft-door-step"})
        self.assertFalse(applied)
        self.assertEqual(result, self.workspace)

    def test_round_trip_and_atomic_failure(self):
        session = EditSession(self.workspace)
        design, _, _ = data.apply_draft(self.workspace, self.draft, "bridge", {"bridge-window-wall", "draft-door-step"})
        step = object_in(design, "draft-door-step")
        collision = data.collision_bounds(step)
        step["size"] = [200, 60]
        step["collision"]["source"] = "existing metadata"
        step["locked"] = True
        design["editor"] = {"hidden_layers": ["foreground"], "locked_layers": ["background"]}
        self.assertEqual(data.collision_bounds(step), collision)
        self.assertTrue(session.replace(design))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "layout.json"
            data.save(path, self.workspace)
            original = path.read_bytes()
            with patch.object(data.os, "replace", side_effect=PermissionError("file is in use")):
                with self.assertRaisesRegex(PermissionError, "in use"):
                    data.save(path, session.document)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).iterdir()), [path])
            self.assertEqual(session.document, design)
            data.save(path, session.document)
            self.assertEqual(data.load(path), design)
            self.assertEqual(data.collision_bounds(object_in(data.load(path), step["id"])), collision)

    def test_invalid_draft_reports_precise_field_and_keeps_workspace(self):
        before = deepcopy(self.workspace)
        bad_cases = (
            (lambda draft: draft.update(version=True), "version"),
            (lambda draft: draft["sections"][0]["objects"][0].update(resource="unknown"), "bridge-window-wall.resource"),
            (lambda draft: draft["sections"][0]["objects"][0].update(links={"lever": "missing"}), "links.lever"),
            (lambda draft: draft["sections"][0]["objects"].append(draft["sections"][0]["objects"][0]), "중복된"),
            (lambda draft: draft["sections"][0].update(remove=["entrance-floor"]), "속하지 않습니다"),
            (lambda draft: draft["sections"][0]["objects"][0].pop("position"), "position"),
        )
        for change, message in bad_cases:
            with self.subTest(field=message):
                draft = deepcopy(self.draft)
                change(draft)
                with self.assertRaisesRegex(ValueError, message):
                    data.apply_draft(self.workspace, draft, "bridge", {"bridge-window-wall"})
                self.assertEqual(self.workspace, before)

    def test_approach_settings_reject_invalid_camera_roof_and_return_position(self):
        for field, value in (("camera", [-590, -315, 0]),
                             ("camera", [-590, float("nan"), .42]),
                             ("return_spawn", [2000, 0]),
                             ("roof", [[1100, 550], [0, 550]])):
            with self.subTest(field=field, value=value):
                document = deepcopy(self.workspace)
                data.find_section(document, "bridge-approach")[field] = value
                with self.assertRaisesRegex(ValueError, field):
                    data.validate(document)
        legacy = deepcopy(self.workspace)
        approach = data.find_section(legacy, "bridge-approach")
        for field in ("camera", "roof", "return_spawn"):
            approach.pop(field)
        data.validate(legacy)


class SectionEditorTests(unittest.TestCase):
    def setUp(self):
        pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        self.addCleanup(pico.close_canvas)
        self.editor = SectionEditor(data.SEED, main.Camera)

    def event(self, event_type, **fields):
        self.editor.on_event(SimpleNamespace(type=event_type, **fields))

    def pixel(self, obj, x, y):
        camera = right_bridge.placement_camera(self.editor.camera, obj)
        sx, sy = camera.world_to_screen(x, y)
        return round(sx), self.editor.height - round(sy)

    def test_drag_pan_zoom_and_history_use_the_actual_layer_projection(self):
        editor = self.editor
        wall = object_in(editor.document, "bridge-window-wall")
        wall["parallax"] = [.9, .8]
        left, bottom, right, top = sketch_bounds(wall)
        x, y = left + .25 * (right - left), (bottom + top) / 2
        pixel = self.pixel(wall, x, y)
        self.assertIs(editor.pick(pixel), wall)
        original = wall["position"].copy()
        n = len(editor.session.undo)
        self.event(pico.SDL_MOUSEBUTTONDOWN, button=pico.SDL_BUTTON_LEFT, x=pixel[0], y=pixel[1])
        self.event(pico.SDL_MOUSEMOTION, x=pixel[0] + 14, y=pixel[1] + 5)
        self.event(pico.SDL_MOUSEMOTION, x=pixel[0] + 25, y=pixel[1] - 9)
        self.event(pico.SDL_MOUSEBUTTONUP, button=pico.SDL_BUTTON_LEFT, x=pixel[0] + 35, y=pixel[1] - 14)
        self.assertEqual(len(editor.session.undo), n + 1)
        dx, dy = [after - before for before, after in zip(original, wall["position"])]
        self.assertAlmostEqual(dx * editor.camera.zoom, 35, places=3)
        self.assertAlmostEqual(dy * editor.camera.zoom, 14, places=3)
        editor.camera.x += 70
        editor.camera.y += 14
        editor.zoom(1, pixel)
        self.assertIs(editor.pick(self.pixel(wall, x + dx, y + dy)), wall)
        editor.history()
        self.assertEqual(object_in(editor.document, wall["id"])["position"], original)
        editor.history(True)
        self.assertEqual(object_in(editor.document, wall["id"])["position"], wall["position"])
        moved = wall["position"].copy()
        pixel = self.pixel(wall, x + dx, y + dy)
        self.event(pico.SDL_MOUSEBUTTONDOWN, button=pico.SDL_BUTTON_LEFT, x=pixel[0], y=pixel[1])
        self.event(pico.SDL_MOUSEMOTION, x=pixel[0] + 10, y=pixel[1])
        self.event(pico.SDL_WINDOWEVENT)
        self.assertIsNone(editor.drag)
        self.assertEqual(object_in(editor.document, wall["id"])["position"], moved)
        pico.SDL_ClearError()
        editor.draw()
        self.assertFalse(pico.SDL_GetError())

    def test_duplicate_delete_lock_and_draft_preview(self):
        editor = self.editor
        editor.selected = "bridge-window-wall"
        editor.duplicate_or_delete(duplicate=True)
        duplicate_id = editor.selected
        self.assertNotEqual(duplicate_id, "bridge-window-wall")
        editor.duplicate_or_delete()
        editor.history()
        self.assertEqual(object_in(editor.document, duplicate_id)["id"], duplicate_id)
        editor.history(True)
        self.assertNotIn(duplicate_id, [obj["id"] for _, obj in data.placements(editor.document)])
        editor.selected = "bridge-seal"
        with self.assertRaisesRegex(ValueError, "게임에서 관리"):
            editor.duplicate_or_delete()
        original_seal = deepcopy(editor.object)
        editor.selected = "bridge-window-wall"
        editor.lock_object()
        with self.assertRaisesRegex(ValueError, "잠겨"):
            editor.require_object()
        original = deepcopy(editor.document)

        with TemporaryDirectory() as folder:
            broken = Path(folder) / "bad.json"
            broken.write_text('{"version":99}', encoding="utf-8")
            with patch("section_editor.dialog", return_value=str(broken)):
                editor.handle_error(editor.open_draft)
            self.assertIn("version", editor.status)
            self.assertIsNone(editor.draft)
            self.assertEqual(editor.document, original)

        editor.open_draft(example=True)
        self.assertIsNot(editor.document, editor.session.document)
        self.assertEqual(editor.session.document, original)
        with patch("section_editor.dialog", return_value=SimpleNamespace(result=["bridge-window-wall", "draft-door-step"])):
            editor.apply()
        self.assertEqual(object_in(editor.document, "bridge-window-wall"), object_in(original, "bridge-window-wall"))
        self.assertEqual(object_in(editor.document, "bridge-seal"), original_seal)
        self.assertEqual(object_in(editor.document, "draft-door-step")["type"], "solid")
        editor.history()
        self.assertEqual(editor.document, original)

    def test_new_section_save_reopen_keeps_other_sections_and_layer_settings(self):
        editor = self.editor
        original = deepcopy(editor.document["sections"])

        def submit(_, title, fields, convert):
            self.assertEqual(title, "새 구간")
            values = {label: value for label, value, _ in fields}
            values.update({"이름": "작업 구간", "범위 (왼쪽 X, 아래 Y, 폭, 높이)": "1200, -90, 300, 850",
                           "시작점 (발 X, Y)": "1320, 0"})
            return SimpleNamespace(result=convert(values))

        with patch("section_editor.dialog", side_effect=submit):
            editor.edit_section(create=True)
        section_id = editor.section_id
        editor.fit()
        editor.choose_tool("platform")
        start = self.pixel({"parallax": [1, 1]}, 1220, 280)
        end = self.pixel({"parallax": [1, 1]}, 1390, 324)
        self.event(pico.SDL_MOUSEBUTTONDOWN, button=pico.SDL_BUTTON_LEFT, x=start[0], y=start[1])
        self.event(pico.SDL_MOUSEMOTION, x=end[0], y=end[1])
        self.event(pico.SDL_MOUSEBUTTONUP, button=pico.SDL_BUTTON_LEFT, x=end[0], y=end[1])
        object_id = editor.selected
        self.assertIsNone(editor.object["resource"])
        self.assertAlmostEqual(editor.object["collision"]["size"][0], 170, delta=3)
        self.assertAlmostEqual(editor.object["collision"]["size"][1], 44, delta=3)
        editor.choose_tool(None)
        _, right_x, top_y = list(editor.screen_corners(editor.object))[-1]
        undo_count = len(editor.session.undo)
        self.event(pico.SDL_MOUSEBUTTONDOWN, button=pico.SDL_BUTTON_LEFT, x=right_x, y=top_y)
        self.event(pico.SDL_MOUSEMOTION, x=right_x + 10, y=top_y)
        self.event(pico.SDL_MOUSEBUTTONUP, button=pico.SDL_BUTTON_LEFT, x=right_x + 30, y=top_y)
        self.assertEqual(len(editor.session.undo), undo_count + 1)
        self.assertGreater(editor.object["collision"]["size"][0], 220)
        self.assertAlmostEqual(editor.object["collision"]["size"][1], 44, delta=3)
        editor.lock_object()
        editor.toggle_layer("hidden_layers", "foreground")
        editor.toggle_layer("locked_layers", "background")
        before_save = deepcopy(editor.document)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "work.json"
            editor.path = path
            editor.workspace(save=True)
            self.assertFalse(editor.session.dirty)
            restarted = SectionEditor(path, main.Camera)
            self.assertEqual(restarted.document, before_save)
            self.assertEqual(restarted.document["sections"][:-1], original)
            restarted.section_id = section_id
            restarted.selected = object_id
            self.assertTrue(restarted.object["locked"])
            self.assertEqual(restarted.section["bounds"], [1200, -90, 300, 850])
            self.assertEqual(restarted.section["spawn"], [1320, 0])
            self.assertNotIn("foreground", restarted.visible)
            self.assertIn("background", restarted.layer_locks)

    def test_sample_physics_and_original_play_loop(self):
        editor = self.editor
        editor.open_draft(example=True)
        snapshot = deepcopy(editor.document)
        entrance_floor = object_in(snapshot, "entrance-floor")
        entrance_left, _, original_exit, _ = data.collision_bounds(entrance_floor)
        self.assertEqual(entrance_left, right_bridge.WORLD_WIDTH)
        self.assertEqual(data.collision_bounds(object_in(snapshot, "bridge-floor"))[2], entrance_left)
        self.assertEqual(original_exit, right_bridge.HALL_END)
        entrance_floor["collision"]["size"][0] += 340
        extended_exit = data.collision_bounds(entrance_floor)[2]
        step_left = data.collision_bounds(object_in(snapshot, "draft-door-step"))[0]
        spawn = (step_left - 205, 0)
        unchanged = deepcopy(snapshot)
        cave = OpeningCave(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
        player = Player(150, 0, right_bridge.WORLD_WIDTH)
        camera = main.Camera(main.SCREEN_WIDTH, right_bridge.WORLD_WIDTH)
        room = LowerCaves(cave, section_test=(snapshot, spawn, False))
        room.room, room.b1_cleared, room.has_relic = "right_bridge", True, True
        room.enter(player, camera)
        self.assertEqual(player.world_width, extended_exit)
        self.assertTrue(room.bridge.blockout)
        self.assertIn(data.collision_bounds(object_in(snapshot, "draft-door-step")), player.terrain)

        def step(jump=False):
            room.update(player, camera, 1 / 60, interact=False, direction=1, running=False,
                        jump_pressed=jump, jump_held=True, crouching=False, attack_pressed=False)

        for _ in range(75):
            step()
        self.assertLessEqual(player.get_hitbox()[2], step_left + .01)
        step(jump=True)
        self.assertFalse(player.grounded)
        for _ in range(240):
            step()
        self.assertGreater(player.x, entrance_left)
        step(jump=True)
        for _ in range(240):
            step()
        self.assertGreater(player.x, original_exit)
        self.assertTrue(player.grounded)
        self.assertEqual(room.room, "right_bridge")
        self.assertEqual(snapshot, unchanged)
        travel = main.RelicTravel()
        self.assertIsNone(travel.place_or_recall(player, 1))
        self.assertTrue(travel.teleport(player, camera, travel.place_or_recall(player, 2), 2, reclaim=True))
        game_events = [[SimpleNamespace(type=pico.SDL_KEYDOWN, key=key)] for key in
                       (pico.SDLK_e, pico.SDLK_e, pico.SDLK_r, pico.SDLK_ESCAPE)]
        with patch.object(main, "poll_events", side_effect=game_events):
            self.assertFalse(main.run_opening_cave(False, section_test=(snapshot, spawn, False)))
        self.assertEqual(snapshot, unchanged)
        self.assertNotIn("draft-door-step", [obj["id"] for _, obj in data.placements(editor.session.document)])

    def test_editor_f5_passes_copy_and_esc_returns_to_same_editor(self):
        editor = self.editor
        editor.selected = "bridge-window-wall"
        previous_camera = (editor.camera.x, editor.camera.y, editor.camera.zoom)
        events = iter([[SimpleNamespace(type=pico.SDL_KEYDOWN, key=pico.SDLK_F5, mod=0)],
                       [SimpleNamespace(type=pico.SDL_KEYDOWN, key=pico.SDLK_ESCAPE, mod=0)]])
        before = deepcopy(editor.document)

        def play(_, *, section_test):
            payload, spawn, sealed = section_test
            self.assertEqual(spawn, tuple(editor.section["spawn"]))
            self.assertFalse(sealed)
            object_in(payload, "bridge-window-wall")["position"][0] += 123
            return False

        with patch("section_editor.SectionEditor", return_value=editor):
            run_editor(None, main.Camera, lambda: next(events), play, main.set_fullscreen)
        self.assertEqual(editor.document, before)
        self.assertEqual(editor.selected, "bridge-window-wall")
        self.assertEqual((editor.camera.x, editor.camera.y, editor.camera.zoom), previous_camera)


if __name__ == "__main__":
    unittest.main()
