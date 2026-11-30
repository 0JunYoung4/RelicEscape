"""Keep roar camera motion through relic focus without moving world entities."""

import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import B1EncounterStage, SCALE
from tools.b1_roar_game_stage import B1RoarStage
from tools.preview_b1_intro import LAST_TREMOR, Preview, SIZE


class B1RoarCameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(*SIZE)
        cls.addClassCleanup(pico.close_canvas)
        cls.stage = B1EncounterStage()
        cls.addClassCleanup(cls.stage.close)

    def setUp(self):
        stage = self.stage
        stage.reset()
        stage.player.world_left = 0
        self.assertTrue(stage.player.recover_at(2300, 0, 0))
        stage.boss_x = 2000
        stage.combat_left = 400
        stage.start_attack(Attack.ROAR)
        stage.age = 1.4  # Relic focus is available after the brief roar stun.

    def render_snapshot(self, offset, focus):
        stage = self.stage
        with patch.object(stage.roar_rocks, "shake_offset", return_value=offset) as shake:
            stage.draw(show_hud=False, relic_focus=focus)
            shake.assert_called_once_with(stage.age)
        camera = stage.camera
        return dict(camera=(camera.x, camera.y, camera.zoom),
                    boss=camera.world_to_screen(stage.boss_x, 0),
                    player=camera.world_to_screen(stage.player.x, stage.player.y),
                    world=(stage.boss_x, stage.player.x, stage.player.y))

    def assert_camera_motion(self, focus):
        baseline = self.render_snapshot((0, 0), focus)
        shaken = self.render_snapshot((6, 4), focus)
        x, y, zoom = baseline["camera"]
        self.assertAlmostEqual(shaken["camera"][0] - x, 6 * SCALE)
        self.assertAlmostEqual(shaken["camera"][1] - y, -4 * SCALE)
        self.assertEqual(shaken["camera"][2], zoom)
        self.assertEqual(shaken["world"], baseline["world"])
        for actor in ("boss", "player"):
            self.assertAlmostEqual(shaken[actor][0] - baseline[actor][0], -6 * SCALE * zoom)
            self.assertAlmostEqual(shaken[actor][1] - baseline[actor][1], 4 * SCALE * zoom)

    def test_combat_roar_moves_the_shared_camera_once_with_or_without_relic_focus(self):
        for focus in (None, (2200, 200)):
            with self.subTest(focus=focus):
                self.assert_camera_motion(focus)

    def test_intro_roar_uses_the_same_camera_motion_after_relic_focus(self):
        self.stage.intro_camera = Preview(x=1439, elapsed=LAST_TREMOR)
        self.stage._enter("roar")
        self.stage.age = 1.4
        for focus in (None, (2200, 200)):
            with self.subTest(focus=focus):
                self.assert_camera_motion(focus)

    def test_return_to_regular_attack_has_no_remaining_roar_camera_motion(self):
        baseline = self.render_snapshot((0, 0), None)
        self.render_snapshot((6, 4), None)
        self.stage._enter("ready")
        with patch.object(self.stage.roar_rocks, "shake_offset", return_value=(6, 4)) as shake:
            self.stage.draw(show_hud=False)
            shake.assert_not_called()
        self.assertEqual((self.stage.camera.x, self.stage.camera.y, self.stage.camera.zoom),
                         baseline["camera"])
        self.assertEqual((self.stage.boss_x, self.stage.player.x, self.stage.player.y), baseline["world"])

    def test_standalone_roar_applies_camera_shake_once_with_explicit_or_automatic_view(self):
        stage = self.stage
        for view in (None, (450, 35, 1730, 755)):
            with self.subTest(view=view):
                snapshots = []
                before_world = stage.boss_x, stage.player.x, stage.player.y
                for offset in ((0, 0), (6, 4)):
                    with patch("tools.b1_roar_game_stage.roar_camera_shake", return_value=offset) as shake:
                        B1RoarStage.draw(stage, 1400, camera_view=view)
                        shake.assert_called_once_with(1.4, stage.apex_ms / 1000)
                    snapshots.append((stage.camera.x, stage.camera.y, stage.camera.zoom,
                                      stage.camera.world_to_screen(stage.boss_x, 0),
                                      stage.camera.world_to_screen(stage.player.x, stage.player.y)))
                baseline, shaken = snapshots
                self.assertAlmostEqual(shaken[0] - baseline[0], 6 * SCALE)
                self.assertAlmostEqual(shaken[1] - baseline[1], -4 * SCALE)
                self.assertEqual(shaken[2], baseline[2])
                self.assertEqual((stage.boss_x, stage.player.x, stage.player.y), before_world)
                for index in (3, 4):
                    self.assertAlmostEqual(shaken[index][0] - baseline[index][0], -6 * SCALE * baseline[2])
                    self.assertAlmostEqual(shaken[index][1] - baseline[index][1], 4 * SCALE * baseline[2])


if __name__ == "__main__":
    unittest.main()
