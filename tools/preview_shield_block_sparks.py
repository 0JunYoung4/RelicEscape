"""Review one accepted shield spark in both directions at game scale and detail scale."""

from argparse import ArgumentParser
import gc
import json
from math import ceil, isclose
import os
from pathlib import Path
import sys
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import ImageChops, ImageDraw, ImageFont
from pico2d import pico2d as pico
from lower_caves import LowerCaves
from player import (ATTACK_RECOIL_DURATION, ATTACK_RECOIL_GROUND_FRICTION,
                    ATTACK_RECOIL_SPEED, Player)
from shield_block_effect import SPARK_METADATA, ShieldBlockImpact
from shield_soldier import BLOCK_RECOIL_MULTIPLIER, ShieldSoldier
from tools.preview_lower_route_a import read_render


SIZE = (1280, 720)
PANEL_WIDTH, PANEL_HEIGHT = SIZE[0] // 2, SIZE[1] // 2
OUTPUT = ROOT / "docs/shield-block-sparks"


class PanelCamera:
    def __init__(self, index, zoom):
        self.left = index % 2 * PANEL_WIDTH
        self.bottom = (1 - index // 2) * PANEL_HEIGHT
        self.zoom = zoom

    def world_to_screen(self, x, y):
        return self.left + PANEL_WIDTH / 2 + (x - 700) * self.zoom, self.bottom + 64 + y * self.zoom


def make_case(direction):
    player = Player(700 + 100 * direction, 0, 2000)
    shield = ShieldSoldier(700, 0, 500, 900)
    shield.direction = direction
    player.facing = player.attack_facing = -direction
    room = LowerCaves.__new__(LowerCaves)
    room.room, room.route_a, room.route_c = "route_b", None, None
    room.route_b = SimpleNamespace(shield=shield, enemies=(shield,),
                                   activate_enemies=lambda _player: None,
                                   enemy_target=lambda _enemy, target: target.get_hitbox(),
                                   art=SimpleNamespace(scenery=SimpleNamespace(time=0.0)))
    room.hit_impacts, room.projectiles, room.pending_hitstop = [], [], 0.0
    room.bridge_release_age, room.section_test, room.shaft_visibility = None, None, 0.0
    room.wall_effects = SimpleNamespace(clear=lambda: None)
    player.attack_animation_key, player.swing_id = "attack", 1
    player.attack_time = player.slash_starts["attack"]
    player.slash = (0, player.attack_facing, "attack")
    initial_hp = shield.hp
    room.update_enemies(player, 0)
    assert len(room.hit_impacts) == 1 and isinstance(room.hit_impacts[0], ShieldBlockImpact)
    impact = room.hit_impacts[0]
    room.update_enemies(player, 0)
    assert room.hit_impacts == [impact] and impact.age == 0, "Duplicate block restarted the burst"
    assert shield.hp == initial_hp and room.pending_hitstop == 0
    return {"player": player, "shield": shield, "room": room, "impact": impact,
            "initial_hp": initial_hp, "start_x": player.x, "expiry_time": None}


def main(output):
    output.mkdir(parents=True, exist_ok=True)
    metadata = json.loads(SPARK_METADATA.read_text(encoding="utf-8"))
    step = metadata["frames"][0]["duration"] / 1000
    duration = sum(frame["duration"] for frame in metadata["frames"]) / 1000
    pico.open_canvas(*SIZE)
    cases, frames, traces = [], [], []
    try:
        cases = [make_case(-1), make_case(1)]
        assert all(isclose(case["impact"].duration, duration) for case in cases)
        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 19)
        small = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 15)

        def draw(elapsed, *, effects=True):
            pico.SDL_ClearError()
            pico.clear_canvas()
            for index in range(4):
                case = cases[index % 2]
                camera = PanelCamera(index, .45 if index < 2 else 1.1)
                clip = pico.SDL_Rect(camera.left, SIZE[1] - camera.bottom - PANEL_HEIGHT,
                                     PANEL_WIDTH, PANEL_HEIGHT)
                pico.SDL_RenderSetClipRect(pico.renderer, clip)
                pico.draw_rectangle(camera.left, camera.bottom, camera.left + PANEL_WIDTH,
                                    camera.bottom + PANEL_HEIGHT, 12, 27, 34, filled=True)
                pico.draw_rectangle(camera.left, camera.bottom, camera.left + PANEL_WIDTH,
                                    camera.bottom + 64, 31, 49, 49, filled=True)
                case["shield"].draw(camera)
                case["player"].draw(camera)
                if effects:
                    case["room"].draw_hit_impacts(camera)
                pico.SDL_RenderSetClipRect(pico.renderer, None)
            assert not pico.SDL_GetError(), pico.SDL_GetError()
            picture = read_render(0, 0, *SIZE)
            labels = ImageDraw.Draw(picture)
            for index in range(4):
                case = cases[index % 2]
                x, y = index % 2 * PANEL_WIDTH + 18, index // 2 * PANEL_HEIGHT + 14
                scale = "실제 게임 크기 · 0.45배" if index < 2 else "접촉부 확대 · 1.10배"
                side = "왼쪽 방패" if index % 2 == 0 else "오른쪽 방패"
                labels.text((x, y), f"{side} · {scale}", font=font, fill=(205, 234, 220))
                labels.text((x, y + 28), f"{elapsed:.3f}초 · 방어 피해 0 · 불꽃 1회", font=small,
                            fill=(155, 215, 200))
                distance = abs(case["player"].x - case["start_x"])
                labels.text((x, y + PANEL_HEIGHT - 42), f"반동 {distance:.1f} · 히트스톱 0", font=small,
                            fill=(155, 185, 184))
            return picture

        without = draw(0, effects=False)
        with_sparks = draw(0)
        difference = ImageChops.difference(with_sparks, without)
        visible_pixels = []
        for index in range(4):
            left, top = index % 2 * PANEL_WIDTH, index // 2 * PANEL_HEIGHT
            crop = difference.crop((left, top, left + PANEL_WIDTH, top + PANEL_HEIGHT))
            channels = crop.split()
            mask = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
            changed = sum(mask.histogram()[1:])
            assert changed > 0, (index, "Contact spark was invisible")
            visible_pixels.append(changed)
        with_sparks.save(output / "contact.png")

        for frame in range(ceil((duration + .12) / step) + 1):
            elapsed = frame * step
            if frame:
                for case in cases:
                    player, room, impact = (case[name] for name in ("player", "room", "impact"))
                    previous_age = impact.age
                    player.update(0, False, step)
                    room.update_enemies(player, step)
                    room.update_effects(step, player)
                    assert impact.age >= previous_age, "The burst restarted"
                    assert len(room.hit_impacts) <= 1 and case["shield"].hp == case["initial_hp"]
                    assert room.pending_hitstop == 0
                    if case["expiry_time"] is None and not room.hit_impacts:
                        case["expiry_time"] = elapsed
            frames.append(draw(elapsed))
            traces.append({"time": elapsed, "cases": [
                {"shield_direction": case["shield"].direction,
                 "player_x": case["player"].x, "player_y": case["player"].y,
                 "enemy_hp": case["shield"].hp, "impact_age": case["impact"].age,
                 "active_impacts": len(case["room"].hit_impacts),
                 "hitstop": case["room"].pending_hitstop} for case in cases]})
        for case in cases:
            assert not case["room"].hit_impacts
            assert duration - 1e-9 <= case["expiry_time"] <= duration + step + 1e-9
            expected_recoil = (ATTACK_RECOIL_SPEED * ATTACK_RECOIL_DURATION
                               * BLOCK_RECOIL_MULTIPLIER / (2 * ATTACK_RECOIL_GROUND_FRICTION))
            assert isclose(abs(case["player"].x - case["start_x"]), expected_recoil, abs_tol=1e-6)
        frames[0].save(output / "block.webp", save_all=True, append_images=frames[1:],
                       duration=[round(step * 1000)] * (len(frames) - 1) + [650], loop=0, quality=88)
        report = {"duration": duration, "sheet_frames": len(metadata["frames"]), "step": step,
                  "sdl_frames": len(frames), "sdl_errors": 0,
                  "visible_spark_pixels_by_panel": visible_pixels,
                  "verified": {"both_shield_directions": True, "game_scale_and_detail": True,
                               "single_accepted_block_burst": True, "no_duplicate_or_restart": True,
                               "zero_enemy_damage": True, "zero_hitstop": True,
                               "expired_after_metadata_duration": True},
                  "expiry_times": [case["expiry_time"] for case in cases], "traces": traces}
        (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Shield spark: {duration:.3f}s, {len(frames)} SDL frames, visible pixels {visible_pixels}")
    finally:
        cases.clear()
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    main(parser.parse_args().output)
