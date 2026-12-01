"""Capture player damage through the real opening-cave loop and SDL renderer."""

from argparse import ArgumentParser
from ctypes import c_ubyte
from hashlib import sha256
from itertools import count
import gc
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico

import main as game
import moss_art
from crystal_projectile import CrystalProjectile, DAMAGE as CRYSTAL_DAMAGE
from game_config import GAMEPLAY
from health import CONTACT_DAMAGE, Health
from lower_caves import COMBAT_CENTER_X, LowerCaves


SIZE = (960, 540)
STEP_MS = 20
HIT_FRAME = 20
END_FRAME = 78
SAMPLE_FRAMES = (19, 20, 28, 36, 49)
SCENARIOS = (("right_contact", "오른쪽 적 접촉", -1),
             ("left_contact", "왼쪽 적 접촉", 1),
             ("air_projectile", "공중 수정탄", 1))


def font(size):
    path = Path("C:/Windows/Fonts/malgun.ttf")
    return (ImageFont.truetype(str(path), size) if path.exists()
            else ImageFont.load_default(size=size))


def capture_scenario(name, label, expected_direction):
    state = SimpleNamespace(frame=0, player=None, room=None, camera=None, health=None)
    times = count(10, STEP_MS / 1000)
    frames, samples, trace, attempts = [], {}, [], []
    pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
    original_update = LowerCaves.update_enemies
    original_damage = Health.take_enemy_hit
    first_hit_hash = None
    first_hit_time = None
    frozen_matches = []
    initial_x = COMBAT_CENTER_X

    def start_combat(room, player, camera):
        room.room, room.has_relic, room.combat_phase = "combat", True, "pillbugs"
        room.entrance_progress = 1
        room.enter(player, camera)
        player.recover_at(initial_x, 0, 0)
        player.facing = -expected_direction
        room.follow_camera(player, camera)
        room.art.started = 10
        for bug, offset in zip(room.combat_pillbugs, (-420, 420)):
            bug.x = initial_x + offset
            bug.left, bug.right = bug.x - 50, bug.x + 50
            bug.attack_cooldown = 10
        state.player, state.room, state.camera = player, room, camera

    def update_enemies(room, player, dt):
        if state.frame == HIT_FRAME:
            if name == "air_projectile":
                player.recover_at(initial_x, 160, 0)
                room.projectiles.append(CrystalProjectile.aimed(
                    (initial_x - 22, 230), (initial_x + 100, 230)))
            else:
                bug = room.combat_pillbugs[0]
                bug.x = player.x - expected_direction * 65
                bug.left, bug.right = bug.x - 500, bug.x + 500
                bug.direction = -expected_direction
        # A second overlapping enemy exercises the shared immunity in the real loop.
        if name != "air_projectile" and state.frame == HIT_FRAME + 5:
            bug = room.combat_pillbugs[1]
            bug.x = player.x - expected_direction * 65
            bug.left, bug.right = bug.x - 500, bug.x + 500
            bug.direction = -expected_direction
        # These are real swept projectiles: they collide during immunity and must
        # disappear without another damage event, reaction, or impact pause.
        if state.frame in (HIT_FRAME + 5, HIT_FRAME + 7):
            room.projectiles.append(CrystalProjectile(
                player.x - expected_direction * 22, player.y + 70,
                expected_direction * 50, 0))
        return original_update(room, player, dt)

    def damage(health, position, now, amount, **kwargs):
        accepted = original_damage(health, position, now, amount, **kwargs)
        attempts.append(dict(frame=state.frame, game_seconds=now, accepted=accepted,
                             hp=health.current, amount=amount))
        return accepted

    def events():
        state.frame += 1
        if state.frame > END_FRAME:
            return [pico.Event(pico.SDL_QUIT)]
        if state.frame == HIT_FRAME - 1 and name != "air_projectile":
            event = pico.Event(pico.SDL_KEYDOWN)
            event.key = pico.SDLK_x
            return [event]
        return []

    def present(health, relic_center, frame_start, *, now, **kwargs):
        nonlocal first_hit_hash, first_hit_time
        state.health = health
        health.draw_hud(SIZE[1], now)
        health.draw_blackout(*SIZE, now)
        if pico.SDL_RenderReadPixels(pico.renderer, None, pico.SDL_PIXELFORMAT_RGBA32,
                                    pixels, SIZE[0] * 4) != 0:
            raise RuntimeError(pico.SDL_GetError())
        frame = Image.frombytes("RGBA", SIZE, bytes(pixels)).convert("RGB")
        image_hash = sha256(frame.tobytes()).hexdigest()
        if health.contact_hit_at is not None and first_hit_time is None:
            first_hit_time, first_hit_hash = now, image_hash
        elif first_hit_time is not None and now == first_hit_time:
            frozen_matches.append(image_hash == first_hit_hash)
        player = state.player
        trace.append(dict(frame=state.frame, real_ms=state.frame * STEP_MS,
                          game_ms=round((now - 10) * 1000, 3), hp=health.current,
                          x=round(player.x, 4), y=round(player.y, 4), state=player.state,
                          hurt_remaining=round(player.hurt_remaining, 6),
                          direction=player.hurt_direction, attack_active=player.attack_time is not None,
                          opacity=health.player_opacity(now), scene_sha256=image_hash))
        if state.frame in SAMPLE_FRAMES:
            samples[state.frame] = frame.copy()
        draw = ImageDraw.Draw(frame)
        draw.rectangle((0, 0, SIZE[0], 56), fill=(9, 18, 24))
        draw.text((18, 8), f"{label} · 실제 게임 화면 / 줌 0.5", font=font(18), fill=(224, 238, 227))
        status = "피격 전" if first_hit_time is None else "충격 정지" if now == first_hit_time else "피격 반동" if player.hurt_remaining else "조작 복귀 / 무적 점멸" if health.player_opacity(now) < 1 else "조작 복귀"
        draw.text((18, 33), f"{status}   {state.frame * STEP_MS / 1000:.2f}s   HP {health.current}",
                  font=font(13), fill=(203, 214, 176))
        frames.append(frame)

    with patch.object(LowerCaves, "start_after_relic", new=start_combat), \
            patch.object(LowerCaves, "update_enemies", new=update_enemies), \
            patch.object(Health, "take_enemy_hit", new=damage), \
            patch.object(game, "poll_events", side_effect=events), \
            patch.object(game, "read_movement", return_value=(0, False, False)), \
            patch.object(game, "perf_counter", side_effect=lambda: next(times)), \
            patch.object(moss_art, "perf_counter", return_value=10), \
            patch.object(game, "present_cave_frame", side_effect=present), \
            patch.object(pico, "SDL_GetKeyboardFocus", return_value=True):
        game.run_opening_cave(False, after_relic=True)

    accepted = [attempt for attempt in attempts if attempt["accepted"]]
    expected_damage = CRYSTAL_DAMAGE if name == "air_projectile" else CONTACT_DAMAGE
    assert len(accepted) == 1, (name, accepted)
    assert sum(not attempt["accepted"] for attempt in attempts) >= 2, (name, attempts)
    assert accepted[0]["frame"] == HIT_FRAME, (name, accepted)
    assert state.health.current == GAMEPLAY.health.max_health - expected_damage
    hit = next(sample for sample in trace if sample["frame"] == HIT_FRAME)
    assert hit["direction"] == expected_direction, (name, hit)
    assert hit["state"] == "hurt" and not hit["attack_active"], (name, hit)
    assert frozen_matches and all(frozen_matches), (name, frozen_matches)
    hurt_end = next(sample for sample in trace
                    if sample["frame"] > HIT_FRAME and sample["hurt_remaining"] == 0)
    assert abs(hurt_end["game_ms"] - hit["game_ms"] - GAMEPLAY.player_hit.hurt_duration * 1000) <= STEP_MS
    assert any(sample["opacity"] < 1 for sample in trace)
    assert state.player.hurt_remaining == 0
    assert not state.player._overlaps_terrain()
    evidence = dict(scenario=name, label=label, expected_direction=expected_direction,
                    hp_after=state.health.current, accepted_damage_events=len(accepted),
                    rejected_damage_events=len(attempts) - len(accepted),
                    frozen_scene_matches=frozen_matches,
                    hurt_recovered_game_ms=hurt_end["game_ms"] - hit["game_ms"],
                    final_terrain_overlap=False, samples=trace, damage_attempts=attempts)
    del state.room, state.player, state.camera, state.health
    gc.collect()
    return frames, samples, evidence


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    options = parser.parse_args()
    options.output_dir.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    try:
        frames, records, boards = [], [], []
        still = None
        for name, label, direction in SCENARIOS:
            sequence, samples, evidence = capture_scenario(name, label, direction)
            frames.extend(sequence)
            records.append(evidence)
            row = Image.new("RGB", (SIZE[0], 300), (9, 18, 24))
            draw = ImageDraw.Draw(row)
            draw.text((12, 8), label, font=font(17), fill=(226, 236, 224))
            for column, frame_index in enumerate(SAMPLE_FRAMES):
                source = samples[frame_index]
                # Fixed crops preserve motion between samples. The airborne panel
                # also includes the full upper body, burst origin, and landing.
                top = 245 if name == "air_projectile" else 285
                crop = source.crop((390, top, 560, top + 220))
                row.paste(crop, (column * 190 + 10, 48))
                draw.text((column * 190 + 10, 275), f"{frame_index * STEP_MS / 1000:.2f}s", font=font(13), fill=(172, 199, 195))
            boards.append(row)
            if still is None:
                still = samples[HIT_FRAME]
            print(json.dumps({key: value for key, value in evidence.items()
                              if key not in ("samples", "damage_attempts")}, ensure_ascii=False), flush=True)
        board = Image.new("RGB", (SIZE[0], 300 * len(boards)))
        for index, row in enumerate(boards):
            board.paste(row, (0, index * 300))
        palette_source = Image.new("RGB", (SIZE[0], SIZE[1] * 3))
        for row, index in enumerate((HIT_FRAME - 1, HIT_FRAME + 8, END_FRAME + HIT_FRAME - 1)):
            palette_source.paste(frames[index], (0, SIZE[1] * row))
        palette = palette_source.quantize(colors=224, method=Image.Quantize.MEDIANCUT)
        encoded = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        path = options.output_dir / "player-hit-feedback.gif"
        still.save(options.output_dir / "player-hit-feedback.png")
        board.save(options.output_dir / "player-hit-feedback-contact-sheet.png")
        evidence = dict(renderer="SDL software; main.run_opening_cave actual update and draw loop",
                        setup="Only enemy spawn positions, input, and capture time are scripted; ambient motes use a fixed time for pixel comparison",
                        capture_size=SIZE, zoom=.5, frame_step_ms=STEP_MS,
                        hitstop_seconds=GAMEPLAY.player_hit.hitstop_duration,
                        hurt_seconds=GAMEPLAY.player_hit.hurt_duration,
                        contact_invulnerability_seconds=GAMEPLAY.health.contact_invulnerability,
                        scenarios=records)
        (options.output_dir / "player-hit-feedback.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Atomic replacement also avoids truncating an earlier preview if encoding fails.
        temporary = path.with_name(f"{path.stem}.tmp.gif")
        encoded[0].save(temporary, save_all=True, append_images=encoded[1:], duration=STEP_MS,
                        loop=0, optimize=True)
        temporary.replace(path)
        print(path)
    finally:
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    main()
