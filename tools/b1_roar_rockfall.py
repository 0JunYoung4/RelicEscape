"""Random, telegraphed ceiling rocks for the B1 opening roar, in world units."""

from dataclasses import dataclass
from random import Random

TELL_TIME = .75
FALL_TIME = 1.0
IMPACT_TIME = .26
WAVE_INTERVAL = .60
ROCK_DAMAGE = 15


@dataclass
class FallingRock:
    birth: float
    x: float
    half_width: float
    surface: float
    start_y: float

    @property
    def height(self):
        return self.half_width * 1.76

    @property
    def release(self):
        return self.birth + TELL_TIME

    @property
    def impact(self):
        return self.release + FALL_TIME

    def center_y(self, age):
        progress = min(1, max(0, (age - self.release) / FALL_TIME))
        return self.start_y + (self.surface + self.height / 2 - self.start_y) * progress ** 2


class RoarRockfall:
    def __init__(self, rng=None):
        self.rng = Random() if rng is None else rng
        self.clear()

    def clear(self):
        self.rocks = []

    def start(self, onset, left, right, ceiling_y, ledges):
        self.clear()
        cell = (right - left) / 3
        for wave in range(3):
            for slot in range(3):
                # Stratification leaves navigable gaps while varying every trial.
                x = left + cell * (slot + self.rng.uniform(.20, .80))
                half = self.rng.uniform(40, 60)
                surface = max((top for x1, _, x2, top in ledges
                               if x + half > x1 and x - half < x2), default=0)
                self.rocks.append(FallingRock(onset + wave * WAVE_INTERVAL, x, half,
                                              surface, ceiling_y))
