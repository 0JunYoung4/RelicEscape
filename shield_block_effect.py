"""A short, mirrored pixel spark at a shield's accepted sword contact."""

from dataclasses import dataclass
import json

from game_config import GAMEPLAY
from player import ASSET_ROOT, Animation


SPARK_METADATA = ASSET_ROOT / "effects/shield-block-sparks-v1/shield-block-sparks.json"


def load_block_sparks():
    """Prepare the exported sheet with the guard, before its first block."""
    data = json.loads(SPARK_METADATA.read_text(encoding="utf-8"))
    meta = data["meta"]
    frames = [{"x": item["frame"]["x"], "y": item["frame"]["y"],
               "width": item["frame"]["w"], "height": item["frame"]["h"]}
              for item in data["frames"]]
    return Animation(SPARK_METADATA.parent / meta["image"], frames,
                     meta["pixelfx"]["pivot"], GAMEPLAY.shield.block_spark_scale,
                     meta["pixelfx"]["fps"], [item["duration"] for item in data["frames"]])


@dataclass
class ShieldBlockImpact:
    x: float
    y: float
    facing: int
    animation: Animation
    age: float = 0.0

    @property
    def duration(self):
        return self.animation.duration

    @classmethod
    def from_strike(cls, strike, body, facing, animation):
        x, y, width, height = body
        bottom, top = max(strike[1], y), min(strike[3], y + height)
        return cls(x + facing * width / 2, (bottom + top) / 2, facing, animation)

    def draw(self, camera):
        if 0 <= self.age < self.duration:
            self.animation.draw(self.x, self.y, self.facing, self.age, camera)
