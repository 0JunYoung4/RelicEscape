"""Capture the current rockfall, hurt-shell and gradual wake sequence in SDL."""

import gc
import json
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
from tools.b1_encounter_stage import B1EncounterStage, BOSS_MAX_HP
from tools.b1_opening import ROCK_IMPACT, OPENING_END
from tools.preview_b1_roar_game import SIZE, _read_pixels


def main():
    out = ROOT / "docs"
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        for _ in range(300):
            if stage.can_inspect:
                break
            stage.advance(1 / 60, -1, running=True)
        assert stage.can_inspect
        stage.advance(0, inspect_pressed=True)
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        frames, samples, records = [], {}, []
        for index in range(110):
            if index:
                stage.advance(.08)
            pico.clear_canvas()
            stage.draw(show_hud=False)
            frame = _read_pixels(pico, pixels)
            frames.append(frame.resize((768, 432), Image.Resampling.LANCZOS))
            if stage.state == "tremor":
                for age in (2.48, ROCK_IMPACT + .12, 3.45, 4.55):
                    if age not in samples and stage.age >= age:
                        samples[age] = frame.copy()
            records.append(dict(real_ms=index * 80, state=stage.state,
                                age=round(stage.age, 4), hp=stage.boss_hp))
            assert stage.boss_hp == BOSS_MAX_HP
            if stage.state == "roar" and stage.age >= .48:
                break
        assert len(samples) == 4 and stage.state == "roar"
        board = Image.new("RGB", (768, 432 * 6))
        for row, sample in enumerate((frames[0], frames[30], frames[35], frames[43], frames[55], frames[-1])):
            board.paste(sample, (0, row * 432))
        palette = board.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        encoded = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
        durations = [80] * len(frames)
        durations[-1] += 320
        encoded[0].save(out / "b1-opening-rockfall-v2.gif", save_all=True,
                        append_images=encoded[1:], duration=durations, loop=0, optimize=True)
        contact = Image.new("RGB", (960, 580 * 4), (14, 24, 30))
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 20)
        pen = ImageDraw.Draw(contact)
        for row, ((age, frame), label) in enumerate(zip(samples.items(),
                ("천장 전반의 잔돌 · 중앙 돌 낙하", "등딱지 피격 · 체력 유지", "웅크린 채 꿈틀거림", "몸과 집게를 서서히 펴기"))):
            pen.text((12, row * 580 + 8), f"{label}  {age:.2f}s", font=font, fill=(235, 232, 211))
            contact.paste(frame, (0, row * 580 + 40))
        contact.save(out / "b1-opening-rockfall-v2.png")
        report = dict(render_size=list(SIZE), gif_size=[768, 432], source_frames=len(frames),
                      duration_ms=sum(durations), rock_impact=ROCK_IMPACT, opening_end=OPENING_END,
                      health=BOSS_MAX_HP, sequence=records)
        (out / "b1-opening-rockfall-v2.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Captured {len(frames)} frames/{sum(durations)}ms; HP{stage.boss_hp}; opening{OPENING_END}s")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
