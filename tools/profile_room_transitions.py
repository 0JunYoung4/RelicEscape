"""Measure room-entry resource loading separately from steady SDL drawing.

Run from the repository root with the project's Python environment. The default
dummy/software renderer makes results reproducible, but its drawing times do not
represent accelerated gameplay performance on the user's laptop.
"""

from argparse import ArgumentParser
from contextlib import ExitStack
import gc
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
ROOMS = ("landing", "gallery", "combat", "route_a", "route_b", "route_c",
         "bridge_approach", "right_bridge")


def profile_mode(main, pico, mode):
    rows = []
    counters = {"image_loads": 0, "texture_creations": 0, "image_load_seconds": 0.0}

    def counted(name, original):
        def invoke(*args, **kwargs):
            started = perf_counter()
            result = original(*args, **kwargs)
            counters[name] += 1
            if name == "image_loads":
                counters["image_load_seconds"] += perf_counter() - started
            return result
        return invoke

    def measure(phase, action):
        before = counters.copy()
        started = perf_counter()
        result = action()
        row = {"phase": phase, "seconds": perf_counter() - started,
               **{key: counters[key] - before[key] for key in counters}}
        rows.append(row)
        print(json.dumps({"mode": mode, **row}), flush=True)
        return result

    pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
    cave = lower = player = boss = None
    try:
        with ExitStack() as stack:
            for api, counter in (("IMG_LoadTexture", "image_loads"),
                                 ("SDL_CreateTexture", "texture_creations"),
                                 ("SDL_CreateTextureFromSurface", "texture_creations")):
                stack.enter_context(patch.object(pico, api, counted(counter, getattr(pico, api))))
            cave = measure("opening.prepare", lambda: main.opening_cave.OpeningCave(
                main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
            player = measure("player.prepare", lambda: main.Player(
                *main.opening_cave.SPAWN[:2], main.opening_cave.WORLD_WIDTH,
                terrain=main.opening_cave.TERRAIN))
            camera = main.Camera(main.SCREEN_WIDTH, main.opening_cave.WORLD_WIDTH)
            if mode == "preload":
                lower, boss = measure("regions.prepare", lambda: main.prepare_main_rooms(
                    cave, progress=lambda *_: True))
            else:
                lower = measure("lower.prepare", lambda: main.LowerCaves(cave))

            def draw_room():
                pico.SDL_SetRenderDrawColor(pico.renderer, 0, 0, 0, 255)
                pico.SDL_RenderClear(pico.renderer)
                lower.draw(camera)
                lower.draw_foreground(camera)

            for room in ROOMS:
                lower.room = room
                measure(room + ".enter", lambda: lower.enter(player, camera))
                measure(room + ".draw_first", draw_room)
                measure(room + ".draw_repeat", draw_room)

            def enter_boss():
                nonlocal boss
                health = main.Health((player.x, player.y, player.crouch_time))
                if boss is None:
                    from tools.b1_encounter_stage import B1EncounterStage

                    boss = B1EncounterStage(player=player, health=health)
                else:
                    boss.enter(player, health)

            measure("b1.enter", enter_boss)
            measure("b1.draw_first", boss.draw)
            measure("b1.draw_repeat", boss.draw)
    finally:
        if boss is not None:
            boss.close()
        cave = lower = player = boss = None
        gc.collect()
        pico.close_canvas()
    return rows


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("lazy", "preload", "both"), default="both")
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/room-transition/report.json")
    options = parser.parse_args()
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("SDL_RENDER_DRIVER", "software")
    sys.path.insert(0, str(ROOT))
    import main as game
    from pico2d import pico2d as pico

    modes = ("lazy", "preload") if options.mode == "both" else (options.mode,)
    report = {"python": sys.version.split()[0], "video_driver": os.environ["SDL_VIDEODRIVER"],
              "render_driver": os.environ["SDL_RENDER_DRIVER"], "modes": {}}
    for mode in modes:
        report["modes"][mode] = profile_mode(game, pico, mode)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved room-transition measurements: {options.output}")


if __name__ == "__main__":
    main()
