"""Render the separate raster save UI without reading or replacing personal saves."""

import os
from pathlib import Path
import sys

for key, value in (("VIDEODRIVER", "dummy"), ("AUDIODRIVER", "dummy"), ("RENDER_DRIVER", "software")):
    os.environ.setdefault("SDL_" + key, value)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico
from save_menu import SaveMenuArt, SaveMenuController
from tools.preview_lower_route_a import read_render


def capture(output=ROOT / "docs"):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(960, 540)
    art = None
    try:
        art = SaveMenuArt()
        empty = [{"slot": slot, "status": "empty"} for slot in range(1, 4)]
        populated = [
            {"slot": 1, "status": "ready", "location": "하단 동굴 A", "play_seconds": 1294,
             "saved_at": "2026-12-01T03:20:00+00:00"},
            {"slot": 2, "status": "recovered", "location": "봉인 통로", "play_seconds": 2488,
             "saved_at": "2026-12-01T03:01:00+00:00"},
            {"slot": 3, "status": "corrupt"},
        ]
        states = {"empty": SaveMenuController(empty), "ready": SaveMenuController(populated)}
        states["overwrite"] = SaveMenuController(populated)
        states["overwrite"].activate("new")
        for name, controller in states.items():
            pico.SDL_ClearError()
            art.draw(controller)
            if pico.SDL_GetError():
                raise RuntimeError(pico.SDL_GetError())
            read_render(0, 0, 960, 540).save(output / f"save-menu-{name}.png")
        print("Captured save menu: empty, ready/recovered/corrupt, overwrite confirmation.")
    finally:
        if art is not None:
            art.close()
            del art
        pico.close_canvas()


if __name__ == "__main__":
    capture()
