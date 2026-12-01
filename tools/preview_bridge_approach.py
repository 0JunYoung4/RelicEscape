"""Capture the closed combat wall, descent and lower passage to the bridge."""

from argparse import ArgumentParser
import json
from math import ceil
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
import right_bridge
from lower_caves import (COMBAT_CENTER_X, COMBAT_EXIT_DELAY, COMBAT_EXIT_DURATION,
                         COMBAT_GATE_DURATION, COMBAT_RIGHT_EXIT_BARRIER, LowerCaves)
from opening_cave import OpeningCave
from player import CONTACT_EPSILON, Player
from tools.preview_lower_route_a import read_render


DT = 1 / 60
MAX_VIDEO_FRAMES = 96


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
        elapsed = 0.0
        release_samples, transitions, frames = [], [], []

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
            nonlocal elapsed
            was_waiting = (rooms.room == "bridge_approach" and rooms.b1_cleared
                           and not rooms.bridge_release_seen)
            previous_age = rooms.bridge_release_age
            rooms.update(player, camera, DT, interact=False, direction=direction,
                         running=True, jump_pressed=False, jump_held=False,
                         crouching=False, attack_pressed=False)
            rooms.update_effects(DT, player)
            elapsed += DT
            if was_waiting:
                right = player.get_hitbox()[2]
                assert right <= right_bridge.BARRIER[0] + CONTACT_EPSILON, (
                    "Player crossed before release completed", elapsed, previous_age, right)
                release_samples.append({"elapsed": elapsed, "age_before": previous_age,
                                        "release_age": rooms.bridge_release_age,
                                        "player_right": right, "sealed": rooms.bridge_sealed,
                                        "release_complete": rooms.bridge_release_seen})

        def record():
            frames.append((render(), elapsed))

        def still(name):
            render().save(output / f"{name}.png")
            transitions.append({"capture": name, "elapsed": elapsed, "room": rooms.room,
                                "player": [player.x, player.y],
                                "release_age": rooms.bridge_release_age,
                                "release_complete": rooms.bridge_release_seen,
                                "sealed": rooms.bridge_sealed})

        def walk_until(condition, *, filming=False, direction=1):
            for frame in range(1200):
                if condition():
                    return
                step(direction)
                if filming and frame % 2 == 0:
                    record()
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
        still("combat-right-wall")
        for _ in range(100):
            step()
        assert rooms.room == "combat" and COMBAT_RIGHT_EXIT_BARRIER in player.terrain
        assert player.get_hitbox()[2] <= COMBAT_RIGHT_EXIT_BARRIER[0] + CONTACT_EPSILON
        player.recover_at(COMBAT_CENTER_X, 0, 0)
        walk_until(lambda: rooms.room == "route_a", direction=0)
        walk_until(lambda: player.grounded, direction=0)
        still("descent-landing")

        walk_until(lambda: rooms.room == "bridge_approach")
        walk_until(lambda: rooms.bridge_contact_age is not None)
        assert right_bridge.BARRIER in player.terrain
        assert player.get_hitbox()[2] <= right_bridge.BARRIER[0] + CONTACT_EPSILON
        still("bridge-approach-sealed")
        rooms.b1_cleared = True
        rooms.enter(player, camera)
        assert rooms.bridge_sealed and right_bridge.BARRIER in player.terrain
        still("bridge-release-before")
        record()
        walk_until(lambda: rooms.bridge_release_age is not None, filming=True)
        assert not rooms.bridge_release_seen and rooms.bridge_sealed
        still("bridge-release-start")
        midpoint_saved = False
        for frame in range(ceil(right_bridge.RELEASE_DURATION / DT) + 4):
            if rooms.bridge_release_seen and rooms.bridge_release_age is None:
                break
            step()
            if frame % 2 == 0:
                record()
            age = rooms.bridge_release_age
            if not midpoint_saved and age is not None and age >= right_bridge.RELEASE_DURATION / 2:
                still("bridge-release-mid")
                midpoint_saved = True
        assert midpoint_saved and rooms.bridge_release_seen and rooms.bridge_release_age is None
        assert not rooms.bridge_sealed and right_bridge.BARRIER not in player.terrain
        assert release_samples, "No ordinary running frames were checked during release"
        still("bridge-release-end")
        record()
        walk_until(lambda: player.get_hitbox()[0] > right_bridge.BARRIER[2], filming=True)
        still("bridge-release-passed")
        walk_until(lambda: player.x >= 800, filming=True)
        still("bridge-approach-open")
        walk_until(lambda: rooms.room == "right_bridge", filming=True)
        for _ in range(100):
            step()
            if _ % 2 == 0:
                record()
        still("bridge-after-passage")
        if len(frames) > MAX_VIDEO_FRAMES:
            frames = [frames[round(index * (len(frames) - 1) / (MAX_VIDEO_FRAMES - 1))]
                      for index in range(MAX_VIDEO_FRAMES)]
        durations = [max(1, round((second[1] - first[1]) * 1000))
                     for first, second in zip(frames, frames[1:])] + [120]
        frames[0][0].save(output / "bridge-approach-walk.webp", save_all=True,
                          append_images=[frame for frame, _ in frames[1:]],
                          duration=durations, loop=0, quality=86, method=4)
        walk_until(lambda: rooms.room == "bridge_approach", direction=-1)
        assert not rooms.bridge_sealed and rooms.bridge_release_age is None
        walk_until(lambda: rooms.room == "route_a", direction=-1)
        assert rooms.exit_open and not player._overlaps_terrain()
        report = {"dt": DT, "release_duration": right_bridge.RELEASE_DURATION,
                  "barrier": right_bridge.BARRIER, "resolution": [width, height],
                  "video_frames": len(frames), "transitions": transitions,
                  "release_samples": release_samples,
                  "verified": {"blocked_until_release_complete": True,
                               "passed_after_release_complete": True,
                               "combat_right_wall_stays_closed": True,
                               "descent_approach_bridge_return_route_a": True,
                               "no_release_replay_on_return": True,
                               "sdl_draw_errors": 0},
                  "not_verified": ["Manual fullscreen play", "Performance"]}
        (output / "bridge-approach-verification.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Captured closed combat wall → descent → sealed passage → bridge and A return; {len(frames)} frames.")
        del rooms, player
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/bridge-approach")
    capture(parser.parse_args().output)
