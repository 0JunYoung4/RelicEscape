"""Review full-ceiling rock coverage with a wide SDL inspection camera."""

import gc
import os
from ctypes import c_ubyte
from pathlib import Path
from random import Random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico
from tools.b1_encounter_stage import B1EncounterStage
from tools.b1_combat_tree import Attack
from tools.b1_room_art import ROOM_SIZE
from tools.preview_b1_roar_game import _read_pixels


if __name__ == "__main__":
    size = (1600, 540)
    pico.open_canvas(*size)
    stage = None
    try:
        stage = B1EncounterStage()
        stage.roar_rocks.rng = Random(2)
        stage._view = lambda: (0, 0, ROOM_SIZE[0], ROOM_SIZE[0] * size[1] / size[0])
        stage.start_attack(Attack.ROAR)
        stage.age = 2.50
        stage.draw(show_hud=False)
        _read_pixels(pico, (c_ubyte * (size[0] * size[1] * 4))(), size).save(
            ROOT / "docs/b1-roar-rockfall-room.png")
        print("Captured entire room with independently falling rocks")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()
