"""Transient titles drawn in screen space above the world."""

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from player import ASSET_ROOT


ART_ROOT = ASSET_ROOT / "ui/title-cards"
TUNING = GAMEPLAY.title_cards


class TitleCard:
    def __init__(self, filename, y_ratio, fade_in, hold, fade_out):
        self.image = pico.load_image(str(ART_ROOT / filename))
        self.y_ratio = y_ratio
        self.fade_in = fade_in
        self.fade_out = fade_out
        self.end = fade_in + hold + fade_out
        self.started_at = None

    def start(self, now):
        self.started_at = now

    def reset(self):
        self.started_at = None

    def opacity(self, now):
        if self.started_at is None:
            return 0.0
        age = now - self.started_at
        fraction = max(0.0, min(1.0, age / self.fade_in, (self.end - age) / self.fade_out))
        return fraction * fraction * (3 - 2 * fraction)

    def draw(self, width, height, now):
        opacity = self.opacity(now)
        if opacity <= 0:
            return
        self.image.opacify(opacity)
        self.image.draw(width / 2, height * self.y_ratio)


def green_cavern_title():
    return TitleCard("green-cavern.png", 0.59, TUNING.area_fade_in, TUNING.area_hold, TUNING.area_fade_out)


def forgotten_guardian_title():
    return TitleCard("forgotten-guardian.png", 0.17, TUNING.boss_fade_in, TUNING.boss_hold, TUNING.boss_fade_out)
