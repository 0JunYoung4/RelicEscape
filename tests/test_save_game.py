"""Save files survive interrupted replacement and recover only validated backups."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from save_game import SaveError, SaveStore, SlotOccupiedError
from save_state import new_state


class SaveStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SaveStore(directory.name)

    def test_slots_are_independent_and_new_game_needs_explicit_overwrite(self):
        self.assertEqual([entry["status"] for entry in self.store.list_slots()], ["empty"] * 3)
        one = new_state()
        one["play_seconds"] = 90
        self.store.create(1, one)
        two = new_state()
        two["player"]["pose"][0] += 500
        self.store.create(2, two)
        with self.assertRaises(SlotOccupiedError):
            self.store.create(1, two)
        self.assertEqual(self.store.read(1), one)
        self.assertEqual(self.store.read(2), two)
        self.store.create(1, two, overwrite=True)
        self.assertEqual(self.store.read(1), two)
        self.assertEqual(self.store.list_slots()[2]["status"], "empty")
        for slot in (0, 4, True, "1"):
            with self.assertRaises(SaveError):
                self.store.read(slot)

    def test_corrupt_primary_uses_previous_good_backup_without_touching_source(self):
        first, second = new_state(), new_state()
        second["play_seconds"] = 100
        self.store.write(1, first)
        self.store.write(1, second)
        path = self.store.path(1)
        damaged = b"{ interrupted save"
        path.write_bytes(damaged)
        self.assertEqual(self.store.read(1), first)
        self.assertEqual(self.store.list_slots()[0]["status"], "recovered")
        self.assertEqual(path.read_bytes(), damaged)
        self.store.write(1, second)
        archives = list(path.parent.glob("slot-1.corrupt-*.json"))
        self.assertEqual(len(archives), 1)
        self.assertEqual(archives[0].read_bytes(), damaged)
        self.assertEqual(self.store.read(1), second)

    def test_checksum_and_version_reject_corruption_and_leave_files_untouched(self):
        self.store.write(1, new_state())
        path = self.store.path(1)
        document = json.loads(path.read_text(encoding="utf-8"))
        document["payload"]["player"]["health"] -= 1
        path.write_text(json.dumps(document), encoding="utf-8")
        before = path.read_bytes()
        self.assertEqual(self.store.list_slots()[0]["status"], "corrupt")
        with self.assertRaises(SaveError):
            self.store.read(1)
        with self.assertRaises(SlotOccupiedError):
            self.store.create(1, new_state())
        self.assertEqual(path.read_bytes(), before)
        document["version"] = 99
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaisesRegex(SaveError, "버전"):
            self.store.read(1)

    def test_failed_atomic_replace_keeps_previous_playable_save(self):
        first, next_state = new_state(), new_state()
        self.store.write(1, first)
        next_state["play_seconds"] = 120
        path = self.store.path(1)
        original = path.read_bytes()
        import os

        replace = os.replace
        def fail_main(source, destination):
            if Path(destination) == path:
                raise OSError("simulated disk failure")
            return replace(source, destination)

        with patch("save_game.os.replace", side_effect=fail_main):
            with self.assertRaisesRegex(SaveError, "저장"):
                self.store.write(1, next_state)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.store.read(1), first)
        self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_invalid_nonfinite_payload_never_creates_a_save(self):
        state = new_state()
        state["player"]["pose"][0] = float("nan")
        with self.assertRaises(SaveError):
            self.store.write(1, state)
        self.assertFalse(self.store.path(1).exists())

    def test_valid_historical_location_label_is_normalized_after_checksum_validation(self):
        current = new_state()
        self.store.write(1, current)
        path = self.store.path(1)
        document = json.loads(path.read_text(encoding="utf-8"))
        document["payload"]["location"] = "구버전 시작 지점 이름"
        raw_payload = json.dumps(document["payload"], ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":"), allow_nan=False).encode("utf-8")
        document["checksum"] = hashlib.sha256(raw_payload).hexdigest()
        path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.store.read(1)["location"], current["location"])
        summary = self.store.list_slots()[0]
        self.assertEqual(summary["status"], "ready")
        self.assertEqual(summary["location"], current["location"])
