"""Brief real-time impact pauses without advancing gameplay or losing key presses."""

from game_config import GAMEPLAY

HITSTOP_DURATION = GAMEPLAY.hit_stop.hitstop_duration


class HitStopClock:
    def __init__(self, now=0.0):
        self.now = now
        self.remaining = 0.0
        self._pressed_keys = set()

    def request(self, duration=HITSTOP_DURATION):
        # Multiple targets in one swing share one pause instead of multiplying it.
        self.remaining = max(self.remaining, duration)

    def advance(self, real_dt):
        real_dt = max(0.0, real_dt)
        paused = min(real_dt, self.remaining)
        self.remaining = max(0.0, self.remaining - paused)
        active_dt = real_dt - paused
        if active_dt < 1e-9:
            active_dt = 0.0
        self.now += active_dt
        return active_dt

    def buffer_keys(self, pressed_keys):
        self._pressed_keys.update(pressed_keys)

    def take_keys(self):
        pressed_keys = self._pressed_keys
        self._pressed_keys = set()
        return pressed_keys

    def clear_keys(self):
        self._pressed_keys.clear()

    def reset(self):
        self.remaining = 0.0
        self.clear_keys()
