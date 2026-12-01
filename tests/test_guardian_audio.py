"""Check the actual B1 animation cue boundaries and SDL sound playback."""
import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

from pico2d import pico2d as pico

from guardian_audio import BODY_SLAM, CLAW_SLAM, CUES, ROAR
from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import B1EncounterStage
from tools.preview_b1_intro import SIZE


class GuardianAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pico.open_canvas(*SIZE)
        cls.addClassCleanup(pico.close_canvas)
        cls.stage = B1EncounterStage()
        cls.addClassCleanup(cls.stage.close)

    def setUp(self):
        self.stage.reset()
        pico.Mix_HaltChannel(-1)

    def check_crossing(self, state, marker, tick, cue):
        stage = self.stage
        stage._enter(state)
        if state == "jump":
            stage.jump_target = stage.boss_x  # The aerial tell has already run.
        stage.age = marker - .03
        with patch.object(stage.guardian_audio, "play", wraps=stage.guardian_audio.play) as play:
            tick(.02)
            play.assert_not_called()
            self.assertEqual(pico.Mix_Playing(-1), 0)
            tick(.02)
            play.assert_called_once_with(cue)
            self.assertEqual(pico.Mix_Playing(-1), 1)
            tick(0)
            tick(.02)
            play.assert_called_once_with(cue)
        pico.Mix_HaltChannel(-1)

    def test_roar_in_intro_and_combat_at_animation_apex(self):
        self.assertEqual(set(self.stage.guardian_audio.sounds), set(CUES))
        self.check_crossing("roar", self.stage.apex_ms / 1000, self.stage.advance, ROAR)
        self.check_crossing("combat_roar", self.stage.apex_ms / 1000, self.stage.advance_attack, ROAR)

    def test_claw_on_contact_in_normal_and_center_attack(self):
        stage = self.stage
        # Ground contact still makes a sound when the player is out of range.
        stage.boss_facing = -1
        self.check_crossing("claw", stage.claw.impact, stage.advance_attack, CLAW_SLAM)
        self.assertFalse(stage.hit_landed)
        self.check_crossing("center_claw", stage.claw.impact, stage.advance_shell_event, CLAW_SLAM)

    def test_body_slam_on_each_landing(self):
        stage = self.stage
        self.check_crossing("jump", stage.jump.impact, stage.advance_attack, BODY_SLAM)
        stage.reset()
        stage.start_attack(Attack.DOUBLE_JUMP)
        with patch.object(stage.guardian_audio, "play") as play:
            for _ in range(650):
                if stage.state != "jump":
                    break
                stage.advance_attack(1 / 60)
            self.assertEqual([call.args for call in play.call_args_list],
                             [(BODY_SLAM,), (BODY_SLAM,)])
