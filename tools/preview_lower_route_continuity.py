"""Capture repeatable A/B and B/C join views with the real game renderer."""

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

from PIL import Image, ImageDraw
from pico2d import pico2d as pico
from lower_caves import LowerCaves
from lower_route_b import PLAY_TERRAIN
from lower_route_c import TERRAIN as C_TERRAIN
from main import Camera, SCREEN_HEIGHT, SCREEN_WIDTH
from player import Player
from tools.preview_lower_route_a import read_render

POSITIONS = (("ab-b", 4750, 180), ("ab-center", 5550, 180), ("ab-a", 6400, 180),
             ("bc-b", 1000, 590), ("bc-center", 250, 590), ("bc-c", -650, 590))
OUTPUT = ROOT / "docs/lower-route-continuity/after"


def main(output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    rooms = player = camera = None
    try:
        cave = SimpleNamespace(width=SCREEN_WIDTH, height=SCREEN_HEIGHT, shaft=SimpleNamespace(w=4096))
        rooms, player = LowerCaves(cave), Player(0, 0, 12000)
        camera = Camera(SCREEN_WIDTH, player.world_width)
        rooms.room = "route_b"
        rooms.enter(player, camera, seal_open=True)
        terrain = {"a": rooms.route_a.terrain, "b": PLAY_TERRAIN, "c": C_TERRAIN}
        samples, frames = [], []
        for tag, x, y in POSITIONS:
            player.x, player.y, player.grounded, player.facing = x, y, True, -1
            rooms.follow_camera(player, camera)
            rooms.update_effects(1 / 60, player)
            pico.SDL_ClearError()
            pico.clear_canvas()
            rooms.draw(camera)
            player.draw(camera)
            rooms.draw_foreground(camera)
            error = pico.SDL_GetError()
            assert not error, (tag, error)
            frame = read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
            frame.save(output / f"{tag}.png")
            frames.append((tag, frame))
            samples.append({"tag": tag, "player": [x, y], "room": rooms.room,
                            "camera": [camera.x, camera.y, camera.zoom],
                            "view_bounds": [camera.x, camera.y, camera.x + camera.view_width,
                                            camera.y + SCREEN_HEIGHT / camera.zoom]})
        current = {"a": rooms.route_a.terrain, "b": PLAY_TERRAIN, "c": C_TERRAIN}
        assert current == terrain, "Preview changed terrain geometry"
        width, height = 480, round(480 * SCREEN_HEIGHT / SCREEN_WIDTH)
        gallery = Image.new("RGB", (width * 3, (height + 22) * 2), (8, 18, 24))
        labels = ImageDraw.Draw(gallery)
        for i, (tag, frame) in enumerate(frames):
            x, y = i % 3 * width, i // 3 * (height + 22)
            gallery.paste(frame.resize((width, height), Image.Resampling.LANCZOS), (x, y))
            labels.text((x + 6, y + height + 4), tag, fill=(200, 216, 215))
        gallery.save(output / "contact-sheet.jpg", quality=92)
        motion_count = 0
        for name, start, end, y in (("ab", 4750, 6400, 180), ("bc", 1000, -650, 590)):
            motion = []
            steps = list(range(15)) + list(range(13, -1, -1))
            for index in steps:
                player.x, player.y = start + (end - start) * index / 14, y
                rooms.follow_camera(player, camera)
                rooms.update_effects(.065, player)
                pico.SDL_ClearError()
                pico.clear_canvas()
                rooms.draw(camera)
                player.draw(camera)
                rooms.draw_foreground(camera)
                assert not pico.SDL_GetError(), pico.SDL_GetError()
                motion.append(read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
            motion[0].save(output / f"{name}-round-trip.webp", save_all=True,
                           append_images=motion[1:], duration=65, loop=0, quality=83)
            motion_count += len(motion)
        report = {"resolution": [SCREEN_WIDTH, SCREEN_HEIGHT], "samples": samples,
                  "terrain": terrain, "terrain_unchanged_during_capture": current == terrain,
                  "sdl_errors": 0, "motion_frames": motion_count,
                  "scope": "Fixed views and camera round trips; no physics movement test"}
        (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {len(samples)} join views to {output}")
    finally:
        rooms = player = camera = None
        gc.collect()
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    main(parser.parse_args().output)
