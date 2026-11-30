"""Capture the opening cave's live SDL layers, camera views, and short pan."""

import argparse
from ctypes import c_ubyte
import os
from pathlib import Path
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image
from pico2d import pico2d as pico

import main
from opening_cave import BROKEN_TERRAIN, GROUND_Y, SPAWN, TERRAIN, WORLD_WIDTH, OpeningCave
from opening_cutscene import RETREAT_DISTANCE, TOUCH_X, SigilApproach
from player import Player


SIZE = (main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
CAMERAS = (("entry", 0), ("middle", 2040), ("sigil", 4080))
PREFIX = "opening-cave-depth"


def read_frame():
    pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
    if pico.SDL_RenderReadPixels(pico.renderer, None, pico.SDL_PIXELFORMAT_RGBA32,
                                pixels, SIZE[0] * 4) != 0:
        raise RuntimeError(pico.SDL_GetError())
    return Image.frombytes("RGBA", SIZE, bytes(pixels)).convert("RGB")


def render(scene, player, camera, *, elapsed=0, sigil_light=0, collapse_time=None, approach=None):
    """Use the same world, floor shading, actor, and foreground order as main."""
    scene.draw(camera, elapsed=elapsed, sigil_light=sigil_light, collapse_time=collapse_time)
    main.shade_stone_depth(
        0, SIZE[0], SIZE[1] - round(main.CAVE_FLOOR_SCREEN_Y), SIZE[1],
    )
    if approach is None or not approach.draw(player, camera):
        player.draw(camera)
    scene.draw_foreground(camera)
    return read_frame()


def capture_layers(scene, camera, output, name):
    """Keep standalone depth passes visible on the same neutral dark backing."""
    passes = (
        ("far", lambda: scene.depth_art.draw_far(camera)),
        ("midground", lambda: scene.depth_art.draw_midground(camera, elapsed=0)),
        ("near", lambda: scene.depth_art.draw_near(camera)),
    )
    for layer, draw in passes:
        pico.SDL_SetRenderDrawColor(pico.renderer, 8, 15, 20, 255)
        pico.SDL_RenderClear(pico.renderer)
        draw()
        read_frame().save(output / f"{PREFIX}-{name}-layer-{layer}.png")


def capture(output, *, layers=True, animate=True):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    try:
        scene = OpeningCave(*SIZE)
        player = Player(*SPAWN[:2], WORLD_WIDTH, terrain=TERRAIN)
        camera = main.Camera(
            SIZE[0], WORLD_WIDTH,
            y=GROUND_Y - main.CAVE_FLOOR_SCREEN_Y / main.EXPLORATION_CAMERA_ZOOM,
        )
        approach = SigilApproach()

        for name, left in CAMERAS:
            camera.x = left
            player.recover_at(SPAWN[0] if name == "entry" else left + camera.view_width / 2,
                              GROUND_Y, 0)
            pose, glow = None, 0
            if name == "sigil":
                player.recover_at(TOUCH_X, GROUND_Y, 0)
                approach.phase = "reach"
                approach.phase_time = approach.reach_ends[-1] - .03
                pose, glow = approach, 3.0
            render(scene, player, camera, sigil_light=glow, approach=pose).save(
                output / f"{PREFIX}-{name}.png",
            )
            if layers:
                capture_layers(scene, camera, output, name)

        # Advance the actual jump controller to its first descending frame.
        camera.x = 0
        player.recover_at(700, GROUND_Y, 0)
        jump_elapsed = 0
        for index in range(90):
            player.update(0, False, 1 / 60, jump_pressed=index == 0, jump_held=True)
            jump_elapsed += 1 / 60
            if not player.grounded and player.vertical_speed <= 0:
                break
        render(scene, player, camera, elapsed=jump_elapsed).save(output / f"{PREFIX}-jump.png")

        # Reuse the cutscene's fall pose and its authored vertical motion.
        camera.x = CAMERAS[-1][1]
        player.terrain = BROKEN_TERRAIN
        player.ground_y = float("-inf")
        player.recover_at(TOUCH_X - RETREAT_DISTANCE, GROUND_Y - 720 * .25 ** 2, 0)
        approach.phase, approach.phase_time = "collapse", .25
        render(scene, player, camera, elapsed=4.8, sigil_light=3.0,
               collapse_time=.25, approach=approach).save(output / f"{PREFIX}-collapse.png")

        if animate:
            player.terrain, player.ground_y = TERRAIN, GROUND_Y
            player.recover_at(camera.view_width / 2, GROUND_Y, 0)
            frames = []
            for index in range(24):
                elapsed = index / 12
                camera.x = 900 * index / 23
                player.update(1, False, 1 / 12)
                player.x = camera.x + camera.view_width / 2
                frames.append(render(scene, player, camera, elapsed=elapsed))
            frames[0].save(
                output / f"{PREFIX}-motion.webp", format="WEBP", save_all=True,
                append_images=frames[1:], duration=83, loop=0, quality=92, method=3,
            )
    finally:
        pico.close_canvas()
    print(f"Saved {PREFIX} previews to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "docs")
    parser.add_argument("--no-layers", action="store_true", help="Skip standalone depth-layer views.")
    parser.add_argument("--no-animation", action="store_true", help="Skip the 24-frame camera pan.")
    options = parser.parse_args()
    capture(options.output_dir, layers=not options.no_layers, animate=not options.no_animation)
