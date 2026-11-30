"""Verify real save cadence, progress writes and recoverable storage failures."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from autosave import AutosaveSession
from game_config import ConfigError, GAMEPLAY, GAMEPLAY_PATH, load_gameplay
from save_game import SaveError


class AutosaveTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.session = AutosaveSession(self.store, 2, play_seconds=11)
        self.state = {"room": "opening", "progress": {"has_relic": False},
                      "player": {"pose": [180, 200, 0], "health": 100}}

    def test_initial_periodic_and_progress_writes_preserve_callers_state(self):
        session, state = self.session, self.state
        before = deepcopy(state)
        self.assertTrue(session.update(0, state))
        self.store.write.assert_called_once_with(2, {**state, "play_seconds": 11})
        self.assertEqual(state, before)
        self.assertTrue(session.saved_this_frame)

        state["player"]["pose"][0] = 240
        state["player"]["health"] = 90
        self.assertFalse(session.update(GAMEPLAY.save.autosave_interval / 2, state))
        self.assertFalse(session.saved_this_frame)
        self.assertTrue(session.update(GAMEPLAY.save.autosave_interval / 2, state))
        payload = self.store.write.call_args.args[1]
        self.assertEqual(payload["player"], state["player"])
        self.assertEqual(payload["play_seconds"], 11 + GAMEPLAY.save.autosave_interval)

        state["progress"]["has_relic"] = True
        self.assertTrue(session.update(0, state))
        state["room"] = "combat"
        self.assertTrue(session.update(0, state))
        self.assertEqual(self.store.write.call_count, 4)

    def test_zero_time_does_not_advance_playtime_and_exit_flush_uses_latest_snapshot(self):
        session = self.session
        self.assertFalse(session.flush_latest())
        session.update(0, self.state)
        self.state["player"]["pose"][0] += 30
        self.assertFalse(session.update(0, self.state))
        self.assertEqual(session.play_seconds, 11)
        snapshot = deepcopy(self.state)
        self.state["player"]["pose"][0] = -500
        self.assertTrue(session.flush_latest())
        self.assertEqual(self.store.write.call_args.args[1], {**snapshot, "play_seconds": 11})

    def test_storage_failure_retries_latest_progress_after_configured_delay(self):
        session = self.session
        self.store.write.side_effect = [SaveError("disk unavailable"), None]
        self.assertFalse(session.update(0, self.state))
        self.assertIn("disk unavailable", session.last_error)
        self.assertIsNone(session.last_saved_at)
        self.state["progress"]["has_relic"] = True
        delay = GAMEPLAY.save.write_retry_interval
        self.assertFalse(session.update(delay / 2, self.state))
        self.assertEqual(self.store.write.call_count, 1)
        self.assertTrue(session.update(delay / 2, self.state))
        self.assertIsNone(session.last_error)
        self.assertEqual(session.last_saved_at, 11 + delay)
        self.assertTrue(self.store.write.call_args.args[1]["progress"]["has_relic"])

    def test_forced_exit_save_retries_without_wait_and_catches_oserror(self):
        session = self.session
        self.store.write.side_effect = [OSError("disk full"), None]
        self.assertFalse(session.flush(self.state))
        self.assertIn("disk full", session.last_error)
        self.assertTrue(session.flush_latest())
        self.assertEqual(self.store.write.call_count, 2)

    def test_invalid_time_never_reaches_storage(self):
        for value in (-1, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.session.update(value, self.state)
                with self.assertRaises(ValueError):
                    AutosaveSession(self.store, 1, play_seconds=value)
        self.store.write.assert_not_called()


class SaveTuningTests(unittest.TestCase):
    def load(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gameplay.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            return load_gameplay(path)

    def test_older_files_and_partial_settings_receive_defaults(self):
        raw = json.loads(GAMEPLAY_PATH.read_text(encoding="utf-8"))
        raw.pop("save")
        self.assertEqual(self.load(raw).save.autosave_interval, 5)
        raw["save"] = {"autosave_interval": 8}
        tuning = self.load(raw).save
        self.assertEqual(tuning.autosave_interval, 8)
        self.assertEqual(tuning.write_retry_interval, 5)

    def test_invalid_save_settings_report_the_field(self):
        for value in (0, -1, float("nan"), True):
            with self.subTest(value=value):
                raw = json.loads(GAMEPLAY_PATH.read_text(encoding="utf-8"))
                raw["save"]["autosave_interval"] = value
                with self.assertRaisesRegex(ConfigError, "save.autosave_interval"):
                    self.load(raw)


if __name__ == "__main__":
    unittest.main()
