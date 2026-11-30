"""Capture the actual B1 landing warning before and after the shadow replacement."""

from argparse import ArgumentParser
from ctypes import c_ubyte
import gc
from math import ceil
import os
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico

from tools.b1_encounter_stage import B1EncounterStage, COMBAT_WIDTH, SCALE
from tools.preview_b1_roar_game import SIZE, _read_pixels


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    options = parser.parse_args()
    output = options.output_dir
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    stage = old_marker = new_marker = None
    try:
        stage = B1EncounterStage()
        old_marker = pico.load_image(str(ROOT / "assets/concepts/b1-hermit-crab/boss-landing-shadow-v1.png"))
        new_marker = stage.jump_marker
        stage.state = "jump"
        stage.boss_x = stage.jump_target = 900 * SCALE
        stage.boss_facing = 1
        stage.combat_left = 900 - COMBAT_WIDTH / 2
        stage.player.world_left = 0
        stage.player.recover_at(stage.jump_target + 400, 0, 0)
        stage.gate_progress = 1
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()

        def render(age):
            stage.age = age
            stage.time = 0
            pico.clear_canvas()
            stage.draw(show_hud=False)
            return _read_pixels(pico, pixels).convert("RGB")

        sample_age = stage.jump.tell + .40
        stage.jump_marker = old_marker
        before = render(sample_age)
        stage.jump_marker = new_marker
        after = render(sample_age)
        font_path = Path("C:/Windows/Fonts/malgun.ttf")
        font = (ImageFont.truetype(str(font_path), 20) if font_path.exists()
                else ImageFont.load_default(size=20))
        label_height = 38
        comparison = Image.new("RGB", (SIZE[0], (SIZE[1] + label_height) * 2), (14, 24, 30))
        pen = ImageDraw.Draw(comparison)
        for row, (frame, label) in enumerate(((before, "변경 전 · 주황색 낙하 표식"),
                                               (after, "변경 후 · 어두운 낙하 그림자"))):
            top = row * (SIZE[1] + label_height)
            pen.text((14, top + 7), label, font=font, fill=(230, 234, 221))
            comparison.paste(frame, (0, top + label_height))
        comparison.save(output / "b1-landing-shadow-comparison.png")
        after.save(output / "b1-landing-shadow.png")
        after.crop((360, 475, 600, 535)).resize((960, 240), Image.Resampling.NEAREST).save(
            output / "b1-landing-shadow-detail.png")

        start = stage.jump.tell - .12
        end = stage.jump.impact + .24
        step = .05
        frames = [render(start + index * step) for index in range(ceil((end - start) / step) + 1)]
        # A shared palette keeps the dark warning stable instead of quantizing it per frame.
        palette = after.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        encoded = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        encoded[0].save(output / "b1-landing-shadow.gif", save_all=True,
                        append_images=encoded[1:], duration=50, loop=0, optimize=True)
        print(f"Captured {len(frames)} frames ({len(frames) * 50} ms), tell {stage.jump.tell:.3f}s, impact {stage.jump.impact:.3f}s")
        print(output / "b1-landing-shadow-comparison.png")
        print(output / "b1-landing-shadow.gif")
    finally:
        if stage is not None:
            stage.close()
        stage = old_marker = new_marker = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
