"""Capture the relic passage's live SDL depth layers and pickup states."""

import argparse
from ctypes import c_ubyte
import os
from pathlib import Path
import sys
from types import SimpleNamespace

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image
from pico2d import pico2d as pico

from lower_caves import (
    GALLERY_CEILING_Y, GALLERY_TERRAIN, GALLERY_WIDTH, PICKUP_TIME,
    PILLAR, RELIC_X, LowerCaves,
)
from main import Camera, RELIC_IMAGE, SCREEN_HEIGHT, SCREEN_WIDTH, draw_relic
from player import Player


SIZE = (SCREEN_WIDTH, SCREEN_HEIGHT)
PREFIX = "relic-gallery-depth"
ZOOM = .5
CAMERA_Y = -216
CAMERAS = (("entry", 0), ("platform", 2400), ("shrine", 4296))


def set_view(camera, left):
    """Keep comparison views independent of the pickup/jump tracking camera."""
    camera.x, camera.y, camera.zoom = left, CAMERA_Y, ZOOM


def read_frame():
    pixels = (c_ubyte * (SIZE[0] * SIZE[1] * 4))()
    if pico.SDL_RenderReadPixels(pico.renderer, None, pico.SDL_PIXELFORMAT_RGBA32,
                                pixels, SIZE[0] * 4) != 0:
        raise RuntimeError(pico.SDL_GetError())
    return Image.frombytes("RGBA", SIZE, bytes(pixels)).convert("RGB")


def render(room, relic, player, camera, *, elapsed=0):
    """Draw the real room, interpolated pickup, actor, and front silhouettes."""
    room.gallery_elapsed = elapsed
    pico.clear_canvas()
    room.draw(camera)
    position = room.relic_position(player)
    if position is not None:
        draw_relic(relic, camera, *position, elapsed)
    player.draw(camera)
    room.draw_foreground(camera)
    return read_frame()


def capture_layers(scene, camera, output):
    passes = (
        ("far", lambda: scene.draw_far(camera)),
        ("backlight", lambda: scene.draw_backlight(camera, collected=False, elapsed=0)),
        ("midground", lambda: scene.draw_midground(camera, elapsed=0)),
        ("foreground", lambda: scene.draw_foreground(camera)),
    )
    for name, draw in passes:
        pico.SDL_SetRenderDrawColor(pico.renderer, 8, 15, 20, 255)
        pico.SDL_RenderClear(pico.renderer)
        draw()
        read_frame().save(output / f"{PREFIX}-shrine-layer-{name}.png")


def update_pickup(room, player, camera, dt, *, interact):
    """Advance LowerCaves' existing interaction rather than posing a fake pickup."""
    room.update(player, camera, dt, interact=interact, direction=0, running=False,
                jump_pressed=False, jump_held=False, crouching=False, attack_pressed=False)
    set_view(camera, CAMERAS[-1][1])


def capture(output, *, layers=True, animate=True):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(*SIZE)
    try:
        cave = SimpleNamespace(width=SIZE[0], height=SIZE[1], shaft=SimpleNamespace(w=4096))
        room = LowerCaves(cave)
        room.room = "gallery"
        scene = room.art.gallery_scenery(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X)
        relic = pico.load_image(str(RELIC_IMAGE))
        player = Player(130, 0, GALLERY_WIDTH, terrain=GALLERY_TERRAIN)
        camera = Camera(SIZE[0], GALLERY_WIDTH, zoom=ZOOM, y=CAMERA_Y)

        for name, left in CAMERAS:
            set_view(camera, left)
            x = 130 if name == "entry" else PILLAR[0] - 150 if name == "platform" else RELIC_X - 100
            player.recover_at(x, 0, 0)
            render(room, relic, player, camera).save(output / f"{PREFIX}-{name}.png")

        if layers:
            capture_layers(scene, camera, output)

        # The shrine view's actor is within the real grounded interaction radius.
        if room.target(player) != RELIC_X:
            raise RuntimeError("The shrine preview is outside the real pickup interaction radius")
        update_pickup(room, player, camera, .16, interact=True)
        if room.pickup_time is None:
            raise RuntimeError("The preview did not enter the real pickup animation")
        render(room, relic, player, camera, elapsed=.16).save(output / f"{PREFIX}-pickup.png")
        update_pickup(room, player, camera, max(0, PICKUP_TIME - .16) + 1e-6, interact=False)
        if not room.has_relic:
            raise RuntimeError("The preview did not complete the real relic pickup")
        render(room, relic, player, camera, elapsed=PICKUP_TIME).save(output / f"{PREFIX}-collected.png")

        # Jump from the collision pillar toward the existing airborne platform.
        room.has_relic, room.pickup_time = False, None
        player.recover_at((PILLAR[0] + PILLAR[2]) / 2, PILLAR[3], 0)
        elapsed = 0
        for index in range(90):
            player.update(1, True, 1 / 60, jump_pressed=index == 0, jump_held=True)
            elapsed += 1 / 60
            if not player.grounded and player.vertical_speed <= 0:
                break
        set_view(camera, CAMERAS[1][1])
        render(room, relic, player, camera, elapsed=elapsed).save(output / f"{PREFIX}-jump.png")

        if animate:
            player.recover_at(3600 + camera.view_width / 2, 0, 0)
            frames = []
            for index in range(24):
                set_view(camera, 3600 + 960 * index / 23)
                player.update(1, False, 1 / 12)
                player.x = camera.x + camera.view_width / 2
                frames.append(render(room, relic, player, camera, elapsed=index / 12))
            frames[0].save(
                output / f"{PREFIX}-motion.webp", format="WEBP", save_all=True,
                append_images=frames[1:], duration=83, loop=0, quality=92, method=3,
            )
    finally:
        pico.close_canvas()
    print(f"Saved {PREFIX} previews to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs")
    parser.add_argument("--no-layers", action="store_true", help="Skip the four standalone shrine layers.")
    parser.add_argument("--no-animation", action="store_true", help="Skip the 24-frame camera pan.")
    options = parser.parse_args()
    capture(options.output_dir, layers=not options.no_layers, animate=not options.no_animation)
