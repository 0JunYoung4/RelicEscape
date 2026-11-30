"""Random, telegraphed ceiling rocks for the B1 opening roar, in world units."""

from dataclasses import dataclass
from math import cos, sin
from random import Random

from game_config import GAMEPLAY

TELL_TIME = .75
FALL_TIME = 1.0
IMPACT_TIME = .32
SHAKE_TIME = .18
ROAR_STUN_TIME = .35
ROCK_COUNT = 9
DROP_INTERVAL = .10
ROCK_DAMAGE = GAMEPLAY.rockfall.rock_damage
ROAR_SHAKE_TIME = GAMEPLAY.rockfall.roar_shake_time


def roar_camera_shake(age, onset):
    """Sustained, bounded two-axis roar vibration, measured in art pixels."""
    if onset is None or not 0 <= age - onset < ROAR_SHAKE_TIME:
        return 0, 0
    since = age - onset
    envelope = min(1, since / .06) * min(1, (ROAR_SHAKE_TIME - since) / .25)
    return (9 * envelope * (.75 * cos(since * 37) + .25 * sin(since * 83)),
            6.5 * envelope * (.75 * sin(since * 43) + .25 * cos(since * 97)))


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
        self.roar_onset = None

    def shake_offset(self, age):
        """One bounded camera offset; multiple falling rocks never stack."""
        roar_x, roar_y = roar_camera_shake(age, self.roar_onset)
        since = min((age - rock.impact for rock in self.rocks
                     if 0 <= age - rock.impact < SHAKE_TIME), default=None)
        if since is None:
            falling = max((max(0, min(1, (age - rock.release) / .08,
                                      (rock.impact - age) / .08)) for rock in self.rocks
                           if rock.release <= age < rock.impact), default=0)
            dx, dy = .65 * falling * cos(age * 67), .85 * falling * sin(age * 83)
        else:
            strength = 2.8 * (1 - since / SHAKE_TIME) ** 2
            dx, dy = .55 * strength * cos(since * 90), strength * sin(since * 115)
        return max(-12, min(12, roar_x + dx)), max(-9, min(9, roar_y + dy))

    def start(self, onset, left, right, ceiling_y):
        self.clear()
        self.roar_onset = onset
        cell = (right - left) / ROCK_COUNT
        slots = list(range(ROCK_COUNT))
        self.rng.shuffle(slots)
        for order, slot in enumerate(slots):
            half = self.rng.uniform(60, 90)
            margin = half + min(60, cell * .1)
            x = self.rng.uniform(left + cell * slot + margin, left + cell * (slot + 1) - margin)
            birth = onset + ROAR_STUN_TIME + order * DROP_INTERVAL + self.rng.uniform(0, .04)
            self.rocks.append(FallingRock(birth, x, half, 0, ceiling_y))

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
