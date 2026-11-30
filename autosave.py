"""Track active play time and write periodic or progression-triggered snapshots."""

from copy import deepcopy
from math import isfinite

from game_config import GAMEPLAY
from save_game import SaveError


def _milestone_key(state):
    # Enemy health, pose and other moment-to-moment state are saved periodically.
    return state.get("room"), tuple(sorted(state.get("progress", {}).items()))


class AutosaveSession:
    def __init__(self, store, slot, play_seconds=0):
        if not isinstance(play_seconds, (int, float)) or not isfinite(play_seconds) or play_seconds < 0:
            raise ValueError("play_seconds must be a finite nonnegative number")
        self.store, self.slot = store, slot
        self.play_seconds = float(play_seconds)
        self.latest_state = None
        self.last_error = None
        self.last_saved_at = None
        self.saved_this_frame = False
        self._saved_key = None
        self._since_save = 0.0
        self._since_attempt = 0.0

    def update(self, dt, state):
        """Advance active time and save when due; callers pass zero while paused."""
        if not isinstance(dt, (int, float)) or not isfinite(dt) or dt < 0:
            raise ValueError("dt must be a finite nonnegative number")
        self.saved_this_frame = False
        self.play_seconds += dt
        self._since_save += dt
        self._since_attempt += dt
        self.latest_state = deepcopy(state)
        due = (self._saved_key != _milestone_key(state)
               or self._since_save >= GAMEPLAY.save.autosave_interval)
        retry_ready = self.last_error is None or self._since_attempt >= GAMEPLAY.save.write_retry_interval
        return self.flush(state) if due and retry_ready else False

    def flush(self, state):
        """Force a write, including on quit, without losing the latest failed snapshot."""
        self.latest_state = deepcopy(state)
        payload = deepcopy(state)
        payload["play_seconds"] = self.play_seconds
        self._since_attempt = 0.0
        self.saved_this_frame = False
        try:
            self.store.write(self.slot, payload)
        except (SaveError, OSError) as error:
            self.last_error = str(error)
            return False
        self.last_error = None
        self.last_saved_at = self.play_seconds
        self.saved_this_frame = True
        self._since_save = 0.0
        self._saved_key = _milestone_key(state)
        return True

    def flush_latest(self):
        return self.flush(self.latest_state) if self.latest_state is not None else False
