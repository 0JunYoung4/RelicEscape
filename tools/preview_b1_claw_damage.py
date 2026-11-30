"""Capture real grounded and airborne sword hits on the exposed B1 pincers."""

from argparse import ArgumentParser
from ctypes import c_ubyte
import gc
from hashlib import sha256
import json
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

from hit_stop import HitStopClock
from tools.b1_combat_tree import Attack
from tools.b1_encounter_stage import B1EncounterStage, BOSS_MAX_HP, CLAW_RECOVERY, SCALE
from tools.preview_b1_roar_game import SIZE, _read_pixels


STEP_MS = 20
CAPTURE_TAIL_MS = 120


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    options = parser.parse_args()
    output = options.output_dir
    output.mkdir(parents=True, exist_ok=True)
    metadata = ROOT / "assets/concepts/b1-hermit-crab/boss-claw-hitboxes-v1.json"
    source_hash = sha256(metadata.read_bytes()).hexdigest()
    pico.open_canvas(*SIZE)
    stage = None
    try:
        stage = B1EncounterStage()
        stage.state, stage.age = "claw", 0.0
        stage.boss_x, stage.boss_facing = 1800, 1
        stage.combat.attack = Attack.CLAW
        stage.player.world_left = 0
        stage.player.recover_at(stage.boss_x - 600, 0, 0)
        stage.player.facing = 1
        stage.gate_progress = 1
        fixed_left = 250
        end_ms = ceil(((stage.claw.impact + CLAW_RECOVERY) * 1000 + 80 + CAPTURE_TAIL_MS) / STEP_MS) * STEP_MS
        clock = HitStopClock()
        contacts, slams, completions, frames, hit_frames = [], [], [], [], []
        pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
        font_path = Path("C:/Windows/Fonts/malgun.ttf")
        font = (ImageFont.truetype(str(font_path), 19) if font_path.exists()
                else ImageFont.load_default(size=19))
        original_check, original_strike = stage._check_player_strike, stage._strike
        current_real_ms = 0

        def check_hit():
            before = stage.boss_hp
            context = dict(real_ms=current_real_ms, game_seconds=clock.now,
                           boss_state=stage.state, boss_age=stage.age,
                           player_x=stage.player.x, player_y=stage.player.y,
                           player_grounded=stage.player.grounded,
                           attack_kind=stage.player.slash[2] if stage.player.slash else None,
                           swing_id=stage.player.swing_id,
                           claw_hitboxes=stage._claw_hitboxes(), hp_before=before)
            original_check()
            if stage.boss_hp < before:
                context["hp_after"] = stage.boss_hp
                contacts.append(context)

        def record_slam(*args):
            slams.append(dict(real_ms=current_real_ms, game_seconds=clock.now,
                              boss_age=stage.age, state=stage.state))
            return original_strike(*args)

        stage._check_player_strike = check_hit
        stage._strike = record_slam
        frozen_frames = 0
        for real_ms in range(0, end_ms, STEP_MS):
            current_real_ms = real_ms
            clock.request(stage.take_hitstop())
            dt = clock.advance(STEP_MS / 1000 if real_ms else 0)
            before_hits, before_completed = len(contacts), stage.combat.completed
            if dt > 0:
                stage.advance(dt, jump_pressed=real_ms == 600,
                              jump_held=600 <= real_ms <= 900,
                              attack_pressed=real_ms in (100, 640), now=clock.now)
            elif real_ms:
                frozen_frames += 1
            if stage.combat.completed > before_completed:
                completions.append(dict(real_ms=real_ms, game_seconds=clock.now,
                                        expected_game_seconds=stage.claw.impact + CLAW_RECOVERY))

            tracking_left = stage.combat_left
            stage.combat_left = fixed_left
            pico.clear_canvas()
            stage.draw(show_hud=False)
            frame = _read_pixels(pico, pixels).convert("RGB")
            stage.combat_left = tracking_left
            pen = ImageDraw.Draw(frame)
            label = "지상 집게 명중" if len(contacts) == 1 else "공중 집게 명중" if len(contacts) >= 2 else "노출 집게를 향해 공격"
            pen.text((16, 12), f"{label}  |  보스 HP {stage.boss_hp}", font=font,
                     fill=(244, 232, 188))
            pen.text((16, 38), f"공격 계속  ·  {clock.now:.2f}s", font=font,
                     fill=(193, 213, 207))
            if len(contacts) > before_hits:
                hit_frames.append(frame.copy())
            frames.append(frame)

        assert len(contacts) == 2, contacts
        assert [hit["hp_after"] for hit in contacts] == [
            BOSS_MAX_HP - stage.player.attack_power, BOSS_MAX_HP - 2 * stage.player.attack_power]
        assert [hit["player_grounded"] for hit in contacts] == [True, False]
        assert len({hit["swing_id"] for hit in contacts}) == 2
        assert all(hit["boss_state"] == "claw" and hit["boss_age"] < stage.claw.impact for hit in contacts)
        assert len(slams) == len(completions) == 1, (slams, completions)
        assert abs(completions[0]["game_seconds"] - completions[0]["expected_game_seconds"]) <= STEP_MS / 1000 + 1e-9
        assert stage.health.current == 100
        assert frozen_frames == 4

        contact = Image.new("RGB", (SIZE[0], SIZE[1] * 2))
        for row, frame in enumerate(hit_frames):
            contact.paste(frame, (0, SIZE[1] * row))
        contact.save(output / "b1-claw-damage.png")
        palette_board = Image.new("RGB", (SIZE[0], SIZE[1] * 4))
        for row, sample in enumerate((frames[0], *hit_frames, frames[-1])):
            palette_board.paste(sample, (0, SIZE[1] * row))
        palette = palette_board.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        encoded = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        encoded[0].save(output / "b1-claw-damage.gif", save_all=True,
                        append_images=encoded[1:], duration=STEP_MS, loop=0, optimize=True)
        report = dict(renderer="SDL software with actual stage.advance, Player attacks, and HitStopClock",
                      hitbox_metadata_sha256=source_hash, frame_size=list(SIZE),
                      source_frames=len(frames), duration_ms=len(frames) * STEP_MS,
                      contacts=contacts, slam_events=slams, completion_events=completions,
                      frozen_frames=frozen_frames, frozen_ms=frozen_frames * STEP_MS,
                      player_hp=stage.health.current, boss_hp=stage.boss_hp,
                      attack_kept_running=True, camera="fixed only while rendering capture")
        (output / "b1-claw-damage.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False))
    finally:
        if stage is not None:
            stage.close()
        stage = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
