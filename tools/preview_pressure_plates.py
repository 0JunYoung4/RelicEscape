"""Capture the connected A chamber's pressure plates through the real SDL renderer."""

from argparse import ArgumentParser
import gc
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

import lower_route_a as layout
from lower_caves import LowerCaves
from lower_route_connection import A_ORIGIN
from main import Camera, SCREEN_HEIGHT, SCREEN_WIDTH
from player import Player
from pressure_plate_art import load_plate_config
from tools.preview_lower_route_a import read_render


OUTPUT = ROOT / "docs/pressure-plates"
PULSE_FRAMES = 32
FRAME_TIME = 1 / 60


def main(output_dir):
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    rooms = player = camera = route = None
    try:
        cave = SimpleNamespace(width=SCREEN_WIDTH, height=SCREEN_HEIGHT,
                               shaft=SimpleNamespace(w=4096))
        rooms = LowerCaves(cave)
        player = Player(0, 0, A_ORIGIN[0] + layout.WIDTH)
        camera = Camera(SCREEN_WIDTH, player.world_width)
        rooms.room = "route_a"
        rooms.enter(player, camera)
        route = rooms.route_a
        pulse_duration = load_plate_config()["pulse_period"]
        geometry = tuple(route.terrain)
        closed_barrier = route.seal_barrier
        power = route.point(layout.BUTTON_CENTER[0], layout.GROUND_Y)
        lower = route.point(*layout.SEAL_LOWER_PLATE)
        upper = route.point(*layout.SEAL_UPPER_PLATE)
        samples = []

        def place(position, *, offset=0):
            assert player.recover_at(position[0] + offset, position[1], 0), position
            player.facing = -1
            rooms.follow_camera(player, camera)

        def draw(tag, *, elapsed=FRAME_TIME):
            rooms.update_effects(elapsed, player)
            pico.SDL_ClearError()
            pico.clear_canvas()
            rooms.draw(camera)
            player.draw(camera)
            rooms.draw_foreground(camera)
            error = pico.SDL_GetError()
            assert not error, (tag, error)
            return read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)

        def capture(tag):
            image = draw(tag)
            image.save(output_dir / f"{tag}.png")
            samples.append({
                "file": f"{tag}.png",
                "camera": {"x": camera.x, "y": camera.y, "zoom": camera.zoom},
                "player": {"x": player.x, "y": player.y, "grounded": player.grounded},
                "powered": route.powered,
                "seal_remaining": route.seal_remaining,
                "seal_unlocked": route.seal_unlocked,
                "plate_screen_centers": {
                    name: camera.world_to_screen(*position)
                    for name, position in (("power", power), ("lower", lower), ("upper", upper))
                },
            })

        place(power, offset=220)
        assert not route.powered
        capture("01-power-waiting")
        pulse = [draw("power-pulse", elapsed=pulse_duration / PULSE_FRAMES)
                 for _ in range(PULSE_FRAMES)]
        pulse[0].save(output_dir / "power-guidance.webp", save_all=True,
                      append_images=pulse[1:], duration=round(pulse_duration * 1000 / PULSE_FRAMES),
                      loop=0, quality=82)

        # The same grounded overlap used by ordinary walking powers the lift once.
        place(power)
        rooms.update(player, camera, FRAME_TIME, interact=False, direction=0,
                     running=False, jump_pressed=False, jump_held=False,
                     crouching=False, attack_pressed=False)
        assert route.powered and len(route.button_pillbugs) == 2
        capture("02-power-activated")

        place(lower, offset=180)
        rooms.update_relic_seal(player, 1)
        assert not route.seal_remaining and not route.seal_unlocked
        capture("03-seal-lower-waiting")

        place(lower)
        press_time = 10.0
        rooms.update_relic_seal(player, press_time)
        assert route.seal_remaining == layout.SEAL_WINDOW
        capture("04-seal-lower-pressed")

        # Move near the upper plate without triggering it, keeping the next target visible.
        place(upper, offset=160)
        rooms.update_relic_seal(player, press_time + layout.SEAL_WINDOW / 3)
        assert 0 < route.seal_remaining < layout.SEAL_WINDOW and not route.seal_unlocked
        capture("05-seal-upper-target")

        place(upper)
        unlock_time = press_time + layout.SEAL_WINDOW / 2
        rooms.update_relic_seal(player, unlock_time)
        assert route.seal_unlocked
        rooms.update_relic_seal(player, unlock_time + layout.SEAL_OPEN_DURATION + FRAME_TIME)
        assert route.seal_barrier is None and closed_barrier not in player.terrain
        capture("06-seal-unlocked")

        assert tuple(route.terrain) == geometry, "The device preview changed terrain geometry"
        report = {
            "renderer": "SDL software / real LowerCaves draw order",
            "resolution": [SCREEN_WIDTH, SCREEN_HEIGHT],
            "samples": samples,
            "verified": {
                "grounded_press_powers_lift": route.powered,
                "power_press_spawns_two_pillbugs": len(route.button_pillbugs) == 2,
                "lower_press_starts_existing_seal_window": True,
                "upper_press_within_window_opens_gate": route.seal_unlocked,
                "opened_gate_removed_from_shared_collision": closed_barrier not in player.terrain,
                "terrain_geometry_preserved": tuple(route.terrain) == geometry,
                "sdl_draw_errors": 0,
            },
            "not_verified": ["장시간 전체화면 수동 조작", "실기기 성능"],
        }
        (output_dir / "verification.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {len(samples)} SDL views and {len(pulse)} guidance frames to {output_dir}")
    finally:
        rooms = player = camera = route = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    main(parser.parse_args().output)
