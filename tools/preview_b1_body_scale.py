"""Compare the B1 shell, unfolding, roar and combat at one fixed camera."""

import argparse
import gc
import os
from ctypes import c_ubyte
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico
from tools.b1_encounter_stage import B1EncounterStage
from tools.b1_opening import OPENING_END
from tools.preview_b1_intro import SHELL_X, SIZE
from tools.preview_b1_roar_game import _read_pixels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="b1-body-scale")
    args = parser.parse_args()
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        stage._view = lambda: (SHELL_X - 640, 0, SHELL_X + 640, 720)
        stage.player.x = (SHELL_X + 430) * 2
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()

        def capture(state, age):
            stage.state, stage.age = state, age
            pico.clear_canvas()
            stage.draw(show_hud=False)
            return _read_pixels(pico, pixels).resize((640, 360), Image.Resampling.LANCZOS)

        duration = stage.retract.ends[-1]
        poses = (("waiting", 0, "숨은 자세"), ("reveal", duration / 2, "몸을 펴는 중"),
                 ("reveal", duration, "기상 완료"), ("roar", 0, "포효 시작"),
                 ("roar", stage.duration_ms / 1000 - .001, "포효 복귀"),
                 ("claw", 0, "기존 전투 자세"))
        board = Image.new("RGB", (1280, 400 * 3), (16, 26, 30))
        pen = ImageDraw.Draw(board)
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 20)
        for i, (state, age, label) in enumerate(poses):
            x, y = (i % 2) * 640, (i // 2) * 400
            board.paste(capture(state, age), (x, y + 40))
            pen.text((x + 10, y + 8), label, font=font, fill=(238, 232, 215))
        board.save(ROOT / "docs" / f"{args.name}.png")
        frames = [capture("waiting", 0)] * 5
        frames += [capture("reveal", duration * i / 18) for i in range(19)]
        frames += [capture("roar", i * .08) for i in range(round(stage.duration_ms / 80))]
        frames += [capture("claw", 0)] * 8
        frames[0].save(ROOT / "docs" / f"{args.name}.gif", save_all=True,
                       append_images=frames[1:], duration=80, loop=0)
        print(f"Saved fixed-camera comparison and {len(frames)} animation samples")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
