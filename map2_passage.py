"""Position-driven cover visibility; independent of collision and camera rendering."""

from game_config import GAMEPLAY


class PassageReveal:
    def __init__(self, settings):
        self.settings = settings
        self.inside = False
        self.opacity = 1.0

    def _inside(self, hitbox, *, restoring=False):
        if not self.settings:
            return False
        left, bottom, right, top = hitbox
        passage_left, floor, mouth, ceiling = self.settings["bounds"]
        margin = self.settings["reset_margin"] if self.inside and not restoring else self.settings["reveal_margin"]
        return (left <= mouth + margin and right > passage_left
                and bottom < ceiling and top > floor)

    def reset(self, hitbox):
        self.inside = self._inside(hitbox, restoring=True)
        self.opacity = 0.0 if self.inside else 1.0

    def update(self, hitbox, dt):
        self.inside = self._inside(hitbox)
        target = 0.0 if self.inside else 1.0
        change = max(0.0, dt) / GAMEPLAY.map2_passage.fade_duration
        if target < self.opacity:
            self.opacity = max(target, self.opacity - change)
        else:
            self.opacity = min(target, self.opacity + change)
