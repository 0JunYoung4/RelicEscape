"""Compare normal shield rear hits and frontal blocks through real enemy updates."""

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

from PIL import ImageDraw, ImageFont
from pico2d import pico2d as pico
from lower_caves import LowerCaves
from player import (ATTACK_RECOIL_DURATION, ATTACK_RECOIL_GROUND_FRICTION,
                    ATTACK_RECOIL_SPEED, Player)
from shield_soldier import BLOCK_RECOIL_MULTIPLIER, ShieldSoldier
from shield_block_effect import ShieldBlockImpact
from tools.preview_lower_route_a import read_render


SIZE = (1280, 720)
PANEL_WIDTH, PANEL_HEIGHT = SIZE[0] // 2, SIZE[1] // 2
STEP = .02
START_X, SHIELD_X, AIR_HEIGHT = 600, 700, 220
OUTPUT = ROOT / "docs/attack-recoil"


class PanelCamera:
    zoom = 1.0

    def __init__(self, index, height):
        self.left = index % 2 * PANEL_WIDTH
        self.bottom = (1 - index // 2) * PANEL_HEIGHT
        self.height = height

    def world_to_screen(self, x, y):
        foot_line = 140 if self.height else 40
        return self.left + x - 320, self.bottom + foot_line + y - self.height


def main(output):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    cases, frames, traces = [], [], []
    try:
        air_distance = ATTACK_RECOIL_SPEED * ATTACK_RECOIL_DURATION / 2
        ground_distance = air_distance / ATTACK_RECOIL_GROUND_FRICTION
        for index, (height, blocked) in enumerate(((0, False), (0, True),
                                                  (AIR_HEIGHT, False), (AIR_HEIGHT, True))):
            player = Player(START_X, 0, 2000, spawn_y=height)
            shield = ShieldSoldier(SHIELD_X, height, 650, 1200)
            shield.direction = -1 if blocked else 1
            initial_hp = shield.hp
            room = LowerCaves.__new__(LowerCaves)
            room.room, room.route_a, room.route_c = "route_b", None, None
            room.route_b = SimpleNamespace(shield=shield, enemies=(shield,),
                                           activate_enemies=lambda _player: None,
                                           enemy_target=lambda _enemy, target: target.get_hitbox(),
                                           art=SimpleNamespace(scenery=SimpleNamespace(time=0.0)))
            room.hit_impacts, room.projectiles = [], []
            room.bridge_release_age, room.section_test, room.shaft_visibility = None, None, 0.0
            room.wall_effects = SimpleNamespace(clear=lambda: None)
            player.attack_animation_key = "air_attack" if height else "attack"
            player.attack_facing, player.swing_id = 1, 1
            player.attack_time = player.slash_starts[player.attack_animation_key]
            player.slash = (0, 1, player.attack_animation_key)
            room.update_enemies(player, 0)
            assert shield.last_swing == player.swing_id, "The real shield strike was not accepted"
            assert player.recoil_remaining == ATTACK_RECOIL_DURATION
            assert isclose(player.recoil_strength, BLOCK_RECOIL_MULTIPLIER if blocked else 1)
            assert shield.hp == initial_hp if blocked else shield.hp < initial_hp
            assert len(room.hit_impacts) == 1
            original_impact = room.hit_impacts[0]
            assert isinstance(original_impact, ShieldBlockImpact) == blocked
            if blocked:
                assert getattr(room, "pending_hitstop", 0) == 0
            initial_remaining = player.recoil_remaining
            room.update_enemies(player, 0)
            assert player.recoil_remaining == initial_remaining, "Same swing refreshed recoil"
            assert room.hit_impacts == [original_impact], "Same swing duplicated the impact"
            cases.append({"key": ("air" if height else "ground") + ("_block" if blocked else "_normal"),
                          "player": player, "shield": shield, "room": room,
                          "camera": PanelCamera(index, height), "height": height,
                          "blocked": blocked, "initial_hp": initial_hp,
                          "normal_distance": air_distance if height else ground_distance,
                          "impact": original_impact,
                          "stop_time": None, "no_timer_refresh": True})

        font = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 20)
        small = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 16)
        count = ceil(ATTACK_RECOIL_DURATION / STEP) + 5
        for frame in range(count):
            pico.SDL_ClearError()
            pico.clear_canvas()
            values = {}
            for index, case in enumerate(cases):
                player, shield, room, camera = (case[name] for name in ("player", "shield", "room", "camera"))
                if frame:
                    player.update(0, False, STEP)
                    before = player.recoil_remaining
                    room.update_enemies(player, STEP)
                    assert player.recoil_remaining == before, (case["key"], "Same swing refreshed timer")
                    if case["stop_time"] is None and player.recoil_remaining <= 1e-9:
                        case["stop_time"] = frame * STEP
                    room.update_effects(STEP, player)
                if case["blocked"]:
                    assert shield.hp == case["initial_hp"], "A frontal block damaged the shield soldier"
                clip = pico.SDL_Rect(camera.left, SIZE[1] - camera.bottom - PANEL_HEIGHT,
                                     PANEL_WIDTH, PANEL_HEIGHT)
                pico.SDL_RenderSetClipRect(pico.renderer, clip)
                pico.draw_rectangle(camera.left, camera.bottom, camera.left + PANEL_WIDTH,
                                    camera.bottom + PANEL_HEIGHT, 12, 27, 34, filled=True)
                ground_y = camera.world_to_screen(0, 0)[1]
                pico.draw_rectangle(camera.left, camera.bottom, camera.left + PANEL_WIDTH,
                                    max(camera.bottom, ground_y), 31, 49, 49, filled=True)
                if case["height"]:
                    x0, y = camera.world_to_screen(670, case["height"])
                    pico.draw_rectangle(x0, y - 18, camera.left + PANEL_WIDTH, y,
                                        53, 76, 72, filled=True)
                # A fixed ordinary-hit stop marker makes the extra blocked distance readable.
                normal_x, _ = camera.world_to_screen(START_X - case["normal_distance"], player.y)
                current_x, foot_y = camera.world_to_screen(player.x, player.y)
                start_x, _ = camera.world_to_screen(START_X, player.y)
                pico.draw_line(normal_x, camera.bottom + 14, normal_x, camera.bottom + 96, 87, 126, 125)
                pico.draw_line(current_x, foot_y - 13, start_x, foot_y - 13, 133, 233, 212)
                shield.draw(camera)
                player.draw(camera)
                room.draw_hit_impacts(camera)
                pico.SDL_RenderSetClipRect(pico.renderer, None)
                values[case["key"]] = {"x": player.x, "y": player.y,
                                        "vertical_speed": player.vertical_speed,
                                        "distance": START_X - player.x,
                                        "remaining": player.recoil_remaining,
                                        "strength": player.recoil_strength,
                                        "active_impacts": len(room.hit_impacts),
                                        "enemy_hp": shield.hp, "enemy_last_swing": shield.last_swing}
            error = pico.SDL_GetError()
            assert not error, error
            picture = read_render(0, 0, *SIZE)
            labels = ImageDraw.Draw(picture)
            for index, case in enumerate(cases):
                left, top = index % 2 * PANEL_WIDTH, index // 2 * PANEL_HEIGHT
                surface = "공중" if case["height"] else "지상"
                result = "방패 정면 방어" if case["blocked"] else "후면 명중 · 일반 반동"
                distance = values[case["key"]]["distance"]
                labels.text((left + 18, top + 12), f"{surface} · {result}", font=font,
                            fill=(205, 234, 220))
                labels.text((left + 18, top + 42),
                            f"반동 {distance:.1f}  |  일반 기준 {case['normal_distance']:g}",
                            font=small, fill=(155, 215, 200))
                labels.text((left + 18, top + PANEL_HEIGHT - 26),
                            f"적 HP {case['initial_hp']} → {case['shield'].hp}",
                            font=small, fill=(155, 185, 184))
            frames.append(picture)
            traces.append({"time": frame * STEP, **values})

        results = {}
        for case in cases:
            expected = case["normal_distance"] * (BLOCK_RECOIL_MULTIPLIER if case["blocked"] else 1)
            actual = traces[-1][case["key"]]["distance"]
            expected_time = ATTACK_RECOIL_DURATION / (1 if case["height"] else ATTACK_RECOIL_GROUND_FRICTION)
            assert isclose(actual, expected, abs_tol=1e-6), (case["key"], actual, expected)
            assert isclose(case["stop_time"], expected_time, abs_tol=1e-6)
            assert not case["room"].hit_impacts, "Expired impact was retained"
            results[case["key"]] = {"expected_distance": expected, "actual_distance": actual,
                                     "stop_time": case["stop_time"], "no_timer_refresh": True,
                                     "impact_duration": case["impact"].duration,
                                     "impact_expired": not case["room"].hit_impacts,
                                     "enemy_damage": case["initial_hp"] - case["shield"].hp}
        for surface in ("ground", "air"):
            assert results[surface + "_block"]["actual_distance"] > results[surface + "_normal"]["actual_distance"]
        frames[0].save(output / "shield-impact.png")
        frames[round(ATTACK_RECOIL_DURATION / STEP)].save(output / "shield-comparison.png")
        frames[0].save(output / "shield-comparison.webp", save_all=True, append_images=frames[1:],
                       duration=[300] + [40] * (count - 2) + [900], loop=0, quality=85)
        report = {"multiplier": BLOCK_RECOIL_MULTIPLIER, "step": STEP,
                  "renderer": "SDL / real LowerCaves.update_enemies and Player.update",
                  "results": results, "traces": traces, "sdl_errors": 0}
        (output / "shield-trace.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(results, indent=2))
        print(f"Saved {len(frames)} shield recoil comparison frames to {output}")
    finally:
        cases.clear()
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    main(parser.parse_args().output)
