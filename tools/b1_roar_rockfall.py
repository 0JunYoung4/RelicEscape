"""Random, telegraphed ceiling rocks for the B1 opening roar, in world units."""

from dataclasses import dataclass
from math import cos, sin
from random import Random

TELL_TIME = .75
FALL_TIME = 1.0
IMPACT_TIME = .32
SHAKE_TIME = .18
WAVE_INTERVAL = .60
ROCK_DAMAGE = 15


@dataclass
class FallingRock:
    birth: float
    x: float
    half_width: float
    surface: float
    start_y: float
    spent: bool = False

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

    def shake_offset(self, age):
        """Gentle falling rumble and a bounded landing impulse, in art pixels."""
        since = min((age - rock.impact for rock in self.rocks
                     if 0 <= age - rock.impact < SHAKE_TIME), default=None)
        if since is None:
            falling = max((max(0, min(1, (age - rock.release) / .08,
                                      (rock.impact - age) / .08)) for rock in self.rocks
                           if rock.release <= age < rock.impact), default=0)
            return .65 * falling * cos(age * 67), .85 * falling * sin(age * 83)
        strength = 2.8 * (1 - since / SHAKE_TIME) ** 2
        return .55 * strength * cos(since * 90), strength * sin(since * 115)

    def start(self, onset, left, right, ceiling_y):
        self.clear()
        cell = (right - left) / 3
        for wave in range(3):
            for slot in range(3):
                # Stratification leaves navigable gaps while varying every trial.
                x = left + cell * (slot + self.rng.uniform(.20, .80))
                half = self.rng.uniform(60, 90)
                self.rocks.append(FallingRock(onset + wave * WAVE_INTERVAL, x, half,
                                              0, ceiling_y))

    def check_hit(self, before, age, hitbox, health, now):
        """Sweep each falling stone so a slow frame cannot skip the player's body."""
        left, bottom, right, top = hitbox
        landed = False
        for rock in self.rocks:
            if rock.spent or age <= rock.release or before >= rock.impact:
                continue
            start, end = max(before, rock.release), min(age, rock.impact)
            high = rock.center_y(start) + rock.height / 2
            low = max(rock.surface, rock.center_y(end) - rock.height / 2)
            if (left < rock.x + rock.half_width and right > rock.x - rock.half_width
                    and bottom < high and top > low):
                rock.spent = True
                position = ((max(left, rock.x - rock.half_width) + min(right, rock.x + rock.half_width)) / 2,
                            (max(bottom, low) + min(top, high)) / 2)
                landed = health.take_enemy_hit(position, now, ROCK_DAMAGE) or landed
        return landed
