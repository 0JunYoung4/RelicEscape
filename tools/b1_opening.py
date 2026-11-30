"""Deterministic ceiling debris and the impact-to-rise opening timing."""

from math import sin, pi
from random import Random

from tools.preview_b1_intro import Particle

ROCK_RELEASE, ROCK_IMPACT = 2.15, 2.70
FLINCH_TIME, WRITHE_TIME, RISE_TIME = .22, .90, 1.15
RISE_START = ROCK_IMPACT + FLINCH_TIME + WRITHE_TIME
OPENING_END = RISE_START + RISE_TIME


def opening_particles():
    rng = Random(41)
    sources = ((120, 80), (330, 120), (540, 95), (760, 95), (980, 90),
               (1200, 120), (1420, 100), (1640, 70), (1880, 110),
               (2110, 120), (2300, 90))
    particles = []
    for onset in (.10, .48, .92, 1.38, 1.82):
        for x, y in sources:
            for index in range(3):
                stone = index != 2
                particles.append(Particle(
                    onset + rng.uniform(0, .18), x + rng.uniform(-65, 65),
                    y + rng.uniform(-12, 18), rng.uniform(-38, 38),
                    rng.uniform(25, 70), rng.randint(3, 9) if stone else rng.randint(12, 23),
                    rng.uniform(1.7, 2.3) if stone else rng.uniform(.9, 1.5), stone))
    return particles


def wake_pose(age, duration):
    """Closed-shell pulses followed by a continuous reverse of the authored tuck."""
    hit_age = max(0, age - ROCK_IMPACT)
    if age < RISE_START:
        pulse = max(0, sin(pi * (hit_age - FLINCH_TIME) / .28)) ** 2
        elapsed = max(0, duration - .085 * pulse) if hit_age >= FLINCH_TIME else duration
        angle = .016 * sin(hit_age * 48) * max(0, 1 - hit_age / (FLINCH_TIME + WRITHE_TIME))
        return elapsed, angle
    progress = min(1, max(0, (age - RISE_START) / RISE_TIME))
    progress = progress * progress * (3 - 2 * progress)
    return duration * (1 - progress), 0
