"""Capture B1's grounded claw pause and a late real counterattack in SDL."""

from argparse import ArgumentParser
from bisect import bisect_right
from ctypes import c_ubyte
import gc
import json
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

from hit_stop import HitStopClock
from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import (B1EncounterStage, BOSS_MAX_HP, CLAW_GROUND_HOLD,
                                     CLAW_RECOVERY, SCALE)
from tools.preview_b1_roar_game import SIZE, _read_pixels


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    options = parser.parse_args()
    output = options.output_dir
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        stage.state, stage.combat.attack = "claw", Attack.CLAW
        stage.boss_x, stage.boss_facing = 900 * SCALE, 1
        stage.player.world_left = 0
        stage.player.recover_at(stage.claw_center - 142, 0, 0)
        stage.player.facing = 1
        stage.gate_progress = 1
        stage.age = stage.claw.tell - .12
        clock = HitStopClock()
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        font_path = Path("C:/Windows/Fonts/malgun.ttf")
        font = (ImageFont.truetype(str(font_path), 18) if font_path.exists()
                else ImageFont.load_default(size=18))
        frames, records, samples, sample_times = [], [], {}, {}
        attacked = False
        step = .05
        for index in range(100):
            clock.request(stage.take_hitstop())
            dt = clock.advance(step if index else 0)
            pressed = not attacked and stage.age >= stage.claw.impact + .95
            if dt > 0:
                attacked = attacked or pressed
                stage.advance(dt, attack_pressed=pressed, now=clock.now)
            stage.combat_left = 320  # Keep the authored hold/lift comparison in one view.
            pico.clear_canvas()
            stage.draw(show_hud=False)
            frame = _read_pixels(pico, pixels).convert("RGB")
            post = stage.age - stage.claw.impact if stage.state == "claw" else CLAW_RECOVERY
            pose = min(bisect_right(stage.claw.ends, stage.age), len(stage.claw.frames) - 1)
            for threshold in (.10, .60, .90):
                if threshold not in samples and post >= threshold:
                    samples[threshold] = frame.copy()
                    sample_times[threshold] = post
            status = ("내려찍기 준비" if post < 0 else "집게를 바닥에 유지" if post < CLAW_GROUND_HOLD
                      else "회수 중 · 반격 가능" if stage.state == "claw" else "회복 종료")
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, 0, SIZE[0], 35), fill=(14, 24, 30))
            draw.text((12, 8), f"{status}   지면 유지 {CLAW_GROUND_HOLD:.2f}초 · 반격 구간 {CLAW_RECOVERY:.2f}초",
                      font=font, fill=(235, 232, 211))
            frames.append(frame)
            records.append(dict(real_ms=round(index * step * 1000), state=stage.state,
                                after_impact=round(post, 4), pose=pose, boss_hp=stage.boss_hp))
            if stage.state == "ready":
                break
        assert stage.state == "ready" and stage.combat.completed == 1
        assert stage.boss_hp == BOSS_MAX_HP - stage.player.attack_power
        assert stage.health.current == 100 and stage.hit_landed is False
        assert set(samples) == {.10, .60, .90}
        board = Image.new("RGB", (SIZE[0], SIZE[1] * len(samples)))
        for row, frame in enumerate(samples.values()):
            board.paste(frame, (0, row * SIZE[1]))
        palette = board.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        encoded = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        durations = [50] * len(encoded)
        durations[-1] += 300
        encoded[0].save(output / "b1-claw-recovery.gif", save_all=True,
                        append_images=encoded[1:], duration=durations, loop=0, optimize=True)
        samples[.60].save(output / "b1-claw-recovery.png")
        crop = (200, 225, 820, 535)
        strip_height = crop[3] - crop[1] + 32
        contact = Image.new("RGB", (620, strip_height * 3), (14, 24, 30))
        draw = ImageDraw.Draw(contact)
        for row, (threshold, frame) in enumerate(samples.items()):
            top = row * strip_height
            draw.text((10, top + 6), f"충돌 후 {sample_times[threshold]:.2f}초 · {'지면 유지' if threshold < CLAW_GROUND_HOLD else '회수 시작'}",
                      font=font, fill=(235, 232, 211))
            contact.paste(frame.crop(crop), (0, top + 32))
        contact.save(output / "b1-claw-recovery-contact-sheet.png")
        evidence = dict(ground_hold=CLAW_GROUND_HOLD, recovery=CLAW_RECOVERY,
                        impact=stage.claw.impact, animation_end=stage.claw.ends[-1],
                        game_health=stage.health.current, boss_hp=stage.boss_hp,
                        counterattack_threshold_after=.95,
                        counterattack_hit_after=next(row["after_impact"] for row in records
                                                    if row["boss_hp"] < BOSS_MAX_HP), frame_ms=50,
                        duration_ms=sum(durations), samples=records)
        (output / "b1-claw-recovery.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Captured {len(frames)} frames/{sum(durations)}ms; impact {stage.claw.impact:.2f}s, "
              f"ground hold {CLAW_GROUND_HOLD:.2f}s, recovery {CLAW_RECOVERY:.2f}s, boss HP {stage.boss_hp}")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
