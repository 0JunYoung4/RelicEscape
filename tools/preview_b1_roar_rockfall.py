"""Capture real B1 input-driven hit and dodge runs with the same random rocks."""

import gc
import json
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

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico
from health import MAX_HEALTH
from tools.b1_encounter_stage import B1EncounterStage, BOSS_MAX_HP
from tools.preview_b1_intro import SIZE
from tools.preview_b1_roar_game import _read_pixels


DT = 1 / 60


def main():
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        runs, results = [], []
        for dodge in (False, True):
            stage.reset()
            stage.roar_rocks.rng = Random(2)  # Reproducible preview; production uses fresh randomness.
            for _ in range(300):
                if stage.can_inspect:
                    break
                stage.advance(DT, -1, running=True)
            assert stage.can_inspect
            stage.advance(0, inspect_pressed=True)
            for _ in range(400):
                if stage.state == "roar":
                    break
                stage.advance(DT)
            assert stage.state == "roar"
            target = min(stage.roar_rocks.rocks, key=lambda r: abs(r.x - stage.player.x))
            target_x = target.x
            ordered = sorted(stage.roar_rocks.rocks, key=lambda r: r.x)
            gaps = [(a.x + a.half_width, b.x - b.half_width) for a, b in zip(ordered, ordered[1:])]
            safe_x = min(((a + b) / 2 for a, b in gaps if b - a > 80 and b < 4000),
                         key=lambda x: abs(x - target_x))
            dodge_at = target.impact - .65
            captures = set()
            frames, records = [], []
            hit_at = None
            for tick in range(260):
                if tick:
                    direction = 0
                    if stage.accepts_player_input:
                        goal = safe_x if dodge and stage.age >= dodge_at else target_x
                        if (stage.age < dodge_at or dodge) and abs(goal - stage.player.x) > 5:
                            direction = 1 if goal > stage.player.x else -1
                    stage.advance(DT, direction, running=True)
                if hit_at is None and stage.health.current < MAX_HEALTH:
                    hit_at = stage.age
                assert stage.boss_hp == BOSS_MAX_HP
                if tick % 4 == 0 or stage.state != "roar":
                    stage.draw()
                    rendered = _read_pixels(pico, pixels)
                    if not dodge:
                        for label, age in (("stun", .90), ("warning", target.birth + .10),
                                           ("impact", target.impact + .06)):
                            if label not in captures and stage.age >= age:
                                rendered.save(ROOT / "docs" / ("b1-roar-stun.png" if label == "stun"
                                              else f"b1-roar-rockfall-{label}.png"))
                                captures.add(label)
                    frames.append(rendered.resize((480, 270), Image.Resampling.LANCZOS))
                    records.append(dict(age=round(stage.age, 4), state=stage.state,
                                        hp=stage.health.current, x=round(stage.player.x, 2), stunned=stage.roar_stunned,
                                        camera_x=round(stage.camera.x, 4), camera_y=round(stage.camera.y, 4),
                                        shake=[round(v, 4) for v in stage.roar_rocks.shake_offset(stage.age)]))
                if stage.state != "roar":
                    break
            assert stage.state == "approach" and not stage.roar_rocks.rocks
            assert stage.health.current == MAX_HEALTH if dodge else stage.health.current < MAX_HEALTH
            runs.append((frames, records))
            results.append(dict(mode="dodge" if dodge else "hit", health=stage.health.current,
                                first_hit=hit_at, target_x=target_x, frames=records,
                                warning=target.birth, release=target.release, impact=target.impact))

        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 17)
        combined = []
        for index in range(max(len(r[0]) for r in runs)):
            frame = Image.new("RGB", (960, 310), (16, 26, 30))
            pen = ImageDraw.Draw(frame)
            for column, (frames, records) in enumerate(runs):
                i = min(index, len(frames) - 1)
                frame.paste(frames[i], (column * 480, 40))
                label = "같은 위치에 머무르기" if column == 0 else "그림자를 보고 이동해 회피"
                pen.text((column * 480 + 10, 9), f"{label} · HP {records[i]['hp']}",
                         font=font, fill=(238, 232, 215))
            combined.append(frame)
        durations = [70 if index % 3 else 60 for index in range(len(combined))]
        durations[-1] += 600
        combined[0].save(ROOT / "docs/b1-roar-rockfall.gif", save_all=True,
                         append_images=combined[1:], duration=durations, loop=0)
        indexes = [min(range(len(runs[0][1])), key=lambda i: abs(runs[0][1][i]['age'] - age))
                   for age in (.90, results[0]['warning'] + .10, results[0]['impact'] - .25,
                               results[0]['first_hit'] + .04)]
        board = Image.new("RGB", (960, 310 * len(indexes)))
        for row, i in enumerate(indexes):
            board.paste(combined[i], (0, row * 310))
        board.save(ROOT / "docs/b1-roar-rockfall.png")
        (ROOT / "docs/b1-roar-rockfall.json").write_text(
            json.dumps(dict(preview_seed=2, boss_health=BOSS_MAX_HP, runs=results), indent=2) + "\n",
            encoding="utf-8")
        print(f"Captured {len(combined)} paired frames: hit HP{results[0]['health']}, "
              f"dodge HP{results[1]['health']}, boss HP{BOSS_MAX_HP}")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
