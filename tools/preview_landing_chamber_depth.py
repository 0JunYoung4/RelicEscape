"""Render the actual opening fall and the independent landing depth planes."""

from argparse import ArgumentParser
from ctypes import byref, c_ubyte
import gc
import os
from pathlib import Path
import sys

for key in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + key, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

from lower_caves import LowerCaves
from main import Camera, SCREEN_HEIGHT, SCREEN_WIDTH
from opening_cave import OpeningCave, SHAFT_FLOOR, SHAFT_SCALE, SHAFT_TOP, SPAWN, TERRAIN, WORLD_WIDTH
from opening_cutscene import SigilApproach, TOUCH_X
from player import Player
from tools.preview_lower_route_a import read_render


def preview(output):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    try:
        cave = OpeningCave(SCREEN_WIDTH, SCREEN_HEIGHT)
        approach = SigilApproach()
        player = Player(*SPAWN[:2], WORLD_WIDTH, terrain=TERRAIN)
        camera = Camera(SCREEN_WIDTH, WORLD_WIDTH)
        player.recover_at(TOUCH_X - 120, SPAWN[1], 0)
        approach.start(player)
        fall_frames = []
        for frame in range(1200):
            approach.update(player, 1 / 60)
            if approach.phase in ("descent", "impact") and frame % 4 == 0:
                pico.clear_canvas()
                cave.draw_descent(camera, player)
                approach.draw(player, camera)
                depth = (SHAFT_TOP - player.y) / SHAFT_SCALE
                if depth > 1190:
                    fall_frames.append(read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
                alpha = c_ubyte()
                pico.SDL_GetTextureAlphaMod(cave.shaft.texture, byref(alpha))
                assert alpha.value == 255
                assert not pico.SDL_GetError(), pico.SDL_GetError()
            if approach.stood_up:
                break
        else:
            raise RuntimeError("Opening did not reach the lower chamber")
        assert player.y == SHAFT_FLOOR
        rooms = LowerCaves(cave)
        rooms.enter(player, camera)
        art = rooms.landing_scenery()
        assert art is cave.landing_scenery()
        assert player.grounded and player.y == 0 and rooms.room == "landing"

        def draw():
            pico.SDL_ClearError()
            pico.clear_canvas()
            rooms.draw(camera)
            player.draw(camera)
            rooms.draw_foreground(camera)
            assert not pico.SDL_GetError(), pico.SDL_GetError()
            return read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)

        draw().save(output / "landing-depth-center.png")
        for name, position in (("left", 280), ("right", rooms.door_x - 90)):
            player.recover_at(position, 0, 0)
            rooms.follow_camera(player, camera)
            draw().save(output / f"landing-depth-{name}.png")
        player.recover_at(rooms.landing_width / 2, 0, 0)
        rooms.follow_camera(player, camera)
        for name in ("far", "middle", "play"):
            pico.clear_canvas()
            art._layer(camera, name)
            read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / f"landing-depth-{name}.png")
        movement = []
        for direction, target in ((1, rooms.door_x - 100), (-1, 180)):
            for frame in range(600):
                if (player.x - target) * direction >= 0:
                    break
                rooms.update(player, camera, 1 / 60, interact=False, direction=direction, running=True,
                             jump_pressed=False, jump_held=False, crouching=False, attack_pressed=False)
                assert rooms.room == "landing" and player.grounded and player.y == 0
                if frame % 8 == 0:
                    movement.append(draw())
            else:
                raise RuntimeError(("Walking timed out", player.x, target))
        for frames, filename, duration in ((fall_frames, "landing-depth-fall.webp", 67),
                                           (movement, "landing-depth-walk.webp", 133)):
            frames[0].save(output / filename, save_all=True, append_images=frames[1:],
                           duration=duration, loop=0, quality=86, method=4)
        print(f"Verified opening fall, landing and both-way walk: {len(fall_frames)} fall/{len(movement)} movement frames")
        del art, rooms, cave, player, approach
        gc.collect()
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs")
    preview(parser.parse_args().output)
