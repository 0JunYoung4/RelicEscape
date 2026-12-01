"""Capture the closed combat wall, descent and lower passage to the bridge."""

from argparse import ArgumentParser
import os
from pathlib import Path
import sys

for key in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + key, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

import main
from lower_caves import (COMBAT_CENTER_X, COMBAT_EXIT_DELAY, COMBAT_EXIT_DURATION,
                         COMBAT_GATE_DURATION, COMBAT_RIGHT_EXIT_BARRIER, LowerCaves)
from opening_cave import OpeningCave
from player import CONTACT_EPSILON, Player
from tools.preview_lower_route_a import read_render


def capture(output):
    output.mkdir(parents=True, exist_ok=True)
    width, height = main.SCREEN_WIDTH, main.SCREEN_HEIGHT
    pico.open_canvas(width, height)
    try:
        rooms = LowerCaves(OpeningCave(width, height))
        player = Player(75, 0, main.WORLD_WIDTH)
        camera = main.Camera(width, main.WORLD_WIDTH)
        rooms.room, rooms.has_relic = "combat", True
        rooms.enter(player, camera)

        def render():
            pico.SDL_ClearError()
            pico.clear_canvas()
            rooms.draw(camera)
            player.draw(camera)
            rooms.draw_foreground(camera)
            error = pico.SDL_GetError()
            if error:
                raise RuntimeError(error)
            return read_render(0, 0, width, height)

        def step(direction=1):
            rooms.update(player, camera, 1 / 60, interact=False, direction=direction,
                         running=True, jump_pressed=False, jump_held=False,
                         crouching=False, attack_pressed=False)
            rooms.update_effects(1 / 60, player)

        def walk_until(condition, *, record=None, direction=1):
            for frame in range(1200):
                if condition():
                    return
                step(direction)
                if record is not None and frame % 4 == 0:
                    record.append(render())
            raise RuntimeError((rooms.room, player.x, player.y))

        player.recover_at(COMBAT_CENTER_X, 0, 0)
        rooms.update_enemies(player, COMBAT_GATE_DURATION)
        for enemies in (rooms.combat_pillbugs, rooms.golems):
            for enemy in enemies:
                enemy.hp = 0
            rooms.update_enemies(player, 0)
        rooms.update_enemies(player, COMBAT_EXIT_DELAY + COMBAT_EXIT_DURATION)
        player.recover_at(COMBAT_RIGHT_EXIT_BARRIER[0] - 80, 0, 0)
        rooms.follow_camera(player, camera)
        render().save(output / "combat-right-wall.png")
        for _ in range(100):
            step()
        assert rooms.room == "combat" and COMBAT_RIGHT_EXIT_BARRIER in player.terrain
        assert player.get_hitbox()[2] <= COMBAT_RIGHT_EXIT_BARRIER[0] + CONTACT_EPSILON
        player.recover_at(COMBAT_CENTER_X, 0, 0)
        walk_until(lambda: rooms.room == "route_a", direction=0)
        walk_until(lambda: player.grounded, direction=0)
        render().save(output / "descent-landing.png")

        walk_until(lambda: rooms.room == "bridge_approach")
        walk_until(lambda: rooms.bridge_contact_age is not None)
        render().save(output / "bridge-approach-sealed.png")
        rooms.b1_cleared = True
        rooms.enter(player, camera)
        frames = [render()]
        walk_until(lambda: player.x >= 800, record=frames)
        render().save(output / "bridge-approach-open.png")
        walk_until(lambda: rooms.room == "right_bridge", record=frames)
        for _ in range(100):
            step()
            if _ % 4 == 0:
                frames.append(render())
        render().save(output / "bridge-after-passage.png")
        frames[0].save(output / "bridge-approach-walk.webp", save_all=True,
                       append_images=frames[1:], duration=67, loop=0, quality=86, method=4)
        walk_until(lambda: rooms.room == "bridge_approach", direction=-1)
        walk_until(lambda: rooms.room == "route_a", direction=-1)
        assert rooms.exit_open and not player._overlaps_terrain()
        print(f"Captured closed combat wall → descent → sealed passage → bridge and A return; {len(frames)} frames.")
        del rooms, player
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/bridge-approach")
    capture(parser.parse_args().output)
