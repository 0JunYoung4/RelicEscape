"""Capture an organically selected mid-combat roar and return to normal attacks."""

from collections import deque
from ctypes import c_ubyte
import gc
import json
import os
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
from tools.b1_combat_terrain import GATE_LEFT
from tools.b1_encounter_stage import B1EncounterStage, SCALE
from tools.preview_b1_intro import SIZE
from tools.preview_b1_roar_game import _read_pixels


DT = 1 / 60


def main():
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        stage.combat.rng = Random(2)
        stage.roar_rocks.rng = Random(2)
        stage.reset()
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        history = deque(maxlen=8)
        frames, records, transitions = [], [], []
        active = resumed_at = None
        direction, prior_state = -1, None
        jumped = False
        rock_schedule = []
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 18)
        for tick in range(3000):
            state = stage.state
            if state != prior_state:
                transitions.append(dict(time=round(stage.time, 3), state=state,
                                        attack=stage.combat.attack.name if stage.combat.attack else None,
                                        completed=stage.combat.completed))
                jumped = False
                prior_state = state
            jump = False
            if state == "waiting":
                direction = -1
            elif state == "roar":
                direction = 1
            elif state not in ("tremor", "waiting"):
                if stage.player.x > (GATE_LEFT - 200) * SCALE:
                    direction = -1
                elif stage.player.x < 400:
                    direction = 1
                if state == "claw" and not jumped and stage.age >= stage.claw.impact - .35:
                    jump = jumped = True
            stage.advance(DT, direction, running=True, jump_pressed=jump, jump_held=jump,
                          inspect_pressed=stage.can_inspect)
            assert stage.health.current > 0, (stage.state, stage.time)
            if stage.state == "combat_roar" and active is None:
                active = stage.time
                rock_schedule = [dict(x=round(r.x, 2), birth=round(r.birth, 4),
                                      release=round(r.release, 4), impact=round(r.impact, 4))
                                 for r in stage.roar_rocks.rocks]
                frames.extend(item[0] for item in history)
                records.extend(item[1] for item in history)
            if active is not None and stage.state != "combat_roar" and resumed_at is None:
                resumed_at = stage.time
                assert stage.combat.completed == 4 and not stage.roar_rocks.rocks
            if tick % 6 == 0 and (active is not None or stage.combat.completed >= 2):
                stage.draw()
                rendered = _read_pixels(pico, pixels)
                record = dict(time=round(stage.time, 3), state=stage.state, age=round(stage.age, 3),
                              completed=stage.combat.completed, player_hp=stage.health.current,
                              boss_x=round(stage.boss_x, 2), controls=stage.accepts_player_input,
                              camera_x=round(stage.camera.x, 4), camera_y=round(stage.camera.y, 4),
                              camera_zoom=round(stage.camera.zoom, 6),
                              stunned=stage.roar_stunned,
                              falling=sum(r.release <= stage.age < r.impact for r in stage.roar_rocks.rocks))
                frame = Image.new("RGB", (768, 464), (16, 26, 30))
                frame.paste(rendered.resize((768, 432), Image.Resampling.LANCZOS), (0, 32))
                label = ("포효 충격 · 짧은 경직" if stage.roar_stunned else
                         "전투 중 포효 · 천장 전체 개별 낙석" if stage.state == "combat_roar" else
                         "일반 공격으로 연결")
                ImageDraw.Draw(frame).text((12, 6), label, font=font, fill=(238, 232, 215))
                if active is None:
                    history.append((frame, record))
                else:
                    frames.append(frame)
                    records.append(record)
            if resumed_at is not None and stage.time - resumed_at >= .70:
                break
        assert active is not None and resumed_at is not None
        durations = [100] * len(frames)
        durations[-1] += 400
        frames[0].save(ROOT / "docs/b1-combat-roar.gif", save_all=True, append_images=frames[1:],
                       duration=durations, loop=0)
        samples = tuple(min(range(len(records)), key=lambda i: abs(records[i]['time'] - active - age))
                        for age in (.90, 1.4, 2.5)) + (len(frames) - 1,)
        board = Image.new("RGB", (768, 464 * len(samples)))
        for row, index in enumerate(samples):
            board.paste(frames[index], (0, row * 464))
        board.save(ROOT / "docs/b1-combat-roar.png")
        (ROOT / "docs/b1-combat-roar.json").write_text(json.dumps(
            dict(preview_seed=2, frames=records, transitions=transitions,
                 roar_start=active, resumed=resumed_at, rock_schedule=rock_schedule), indent=2) + "\n", encoding="utf-8")
        print(f"Captured {len(frames)} frames; roar after 3 normal attacks; resumed at {resumed_at:.3f}s; "
              f"player HP{stage.health.current}; boss x{stage.boss_x:.1f}")
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
