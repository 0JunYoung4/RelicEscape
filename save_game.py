"""Versioned save slots with atomic replacement and last-good recovery."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from save_state import validate_state


SAVE_VERSION = 1
MAX_SAVE_BYTES = 2 * 1024 * 1024


class SaveError(ValueError):
    """A save could not be read or safely written."""


class SlotOccupiedError(SaveError):
    """Starting over requires an explicit occupied-slot choice."""


def default_save_root():
    override = os.environ.get("RELIC_ESCAPE_SAVE_DIR")
    if override:
        return Path(override).expanduser()
    local = os.environ.get("LOCALAPPDATA")
    return (Path(local) if local else Path.home() / ".local/share") / "RelicEscape/saves"


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


class SaveStore:
    def __init__(self, root=None, *, slot_count=3):
        if type(slot_count) is not int or not 1 <= slot_count <= 32:
            raise ValueError("slot_count must be between 1 and 32")
        self.root = Path(root) if root is not None else default_save_root()
        self.slot_count = slot_count

    def path(self, slot):
        if type(slot) is not int or not 1 <= slot <= self.slot_count:
            raise SaveError("올바른 저장 칸을 선택해 주세요.")
        return self.root / f"slot-{slot}.json"

    def _read_file(self, path, slot):
        try:
            if path.stat().st_size > MAX_SAVE_BYTES:
                raise SaveError("저장 파일의 크기가 너무 큽니다.")
            document = json.loads(path.read_text(encoding="utf-8"))
            if (not isinstance(document, dict) or document.get("version") != SAVE_VERSION
                    or type(document.get("version")) is not int):
                raise SaveError("지원하지 않는 저장 파일 버전입니다.")
            if document.get("slot") != slot or type(document.get("slot")) is not int:
                raise SaveError("저장 칸 정보가 일치하지 않습니다.")
            raw_payload = document.get("payload")
            if document.get("checksum") != hashlib.sha256(_canonical(raw_payload)).hexdigest():
                raise SaveError("저장 파일의 내용이 손상되었습니다.")
            payload = validate_state(raw_payload)
            if not isinstance(document.get("saved_at"), str):
                raise SaveError("저장 시각이 올바르지 않습니다.")
            datetime.fromisoformat(document["saved_at"])
            document["payload"] = payload
            return document
        except SaveError:
            raise
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise SaveError(f"저장 파일을 읽을 수 없습니다: {exc}") from exc

    def _read_available(self, slot):
        path = self.path(slot)
        failures = []
        for candidate, recovered in ((path, False), (path.with_suffix(".bak"), True)):
            if candidate.exists():
                try:
                    return self._read_file(candidate, slot), recovered
                except SaveError as exc:
                    failures.append(str(exc))
        if failures:
            raise SaveError(failures[0])
        raise SaveError("이 칸에는 저장된 게임이 없습니다.")

    def read(self, slot):
        document, _ = self._read_available(slot)
        # Validating returns a detached JSON-shaped copy.
        return validate_state(document["payload"])

    def _summary(self, slot):
        path = self.path(slot)
        summary = {"slot": slot, "status": "empty", "location": "빈 저장 칸",
                   "play_seconds": 0.0, "saved_at": None}
        if not path.exists() and not path.with_suffix(".bak").exists():
            return summary
        try:
            document, recovered = self._read_available(slot)
        except SaveError as exc:
            return {**summary, "status": "corrupt", "location": "읽을 수 없는 저장 파일", "error": str(exc)}
        payload = document["payload"]
        return {**summary, "status": "recovered" if recovered else "ready",
                "location": payload["location"], "play_seconds": payload["play_seconds"],
                "saved_at": document["saved_at"]}

    def list_slots(self):
        return [self._summary(slot) for slot in range(1, self.slot_count + 1)]

    def _atomic_bytes(self, path, data):
        temporary = None
        try:
            with NamedTemporaryFile(mode="wb", dir=self.root, prefix=path.name + ".",
                                    suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()

    def write(self, slot, payload):
        path = self.path(slot)
        try:
            payload = validate_state(payload)
            document = {"version": SAVE_VERSION, "slot": slot,
                        "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "checksum": hashlib.sha256(_canonical(payload)).hexdigest(), "payload": payload}
            data = _canonical(document)
            if len(data) > MAX_SAVE_BYTES:
                raise SaveError("저장할 진행 정보의 크기가 너무 큽니다.")
            self.root.mkdir(parents=True, exist_ok=True)
            if path.exists():
                try:
                    self._read_file(path, slot)
                except SaveError:
                    # Keep unreadable source bytes available for later recovery.
                    archive = path.with_name(f"slot-{slot}.corrupt-{uuid4().hex}.json")
                    self._atomic_bytes(archive, path.read_bytes())
                else:
                    self._atomic_bytes(path.with_suffix(".bak"), path.read_bytes())
            self._atomic_bytes(path, data)
            return self._summary(slot)
        except SaveError:
            raise
        except (OSError, ValueError, TypeError) as exc:
            raise SaveError(f"게임을 저장하지 못했습니다: {exc}") from exc

    def create(self, slot, payload, *, overwrite=False):
        summary = self._summary(slot)
        if summary["status"] != "empty" and not overwrite:
            raise SlotOccupiedError("저장된 게임이 있습니다. 새 게임으로 덮어쓸지 선택해 주세요.")
        return self.write(slot, payload)
