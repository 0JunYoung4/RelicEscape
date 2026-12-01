"""Capture real main-loop acquisition, pause and both tutorial fades with SDL."""

import argparse
from ctypes import c_ubyte
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image
from pico2d import pico2d as pico

import main
from lower_caves import RELIC_X
from save_state import new_state


def read_frame():
    width, height = main.SCREEN_WIDTH, main.SCREEN_HEIGHT
    pixels = (c_ubyte * (width * height * 4))()
    if pico.SDL_RenderReadPixels(pico.renderer, None, pico.SDL_PIXELFORMAT_RGBA32,
                                pixels, width * 4):
        raise RuntimeError(pico.SDL_GetError())
    return Image.frombytes("RGBA", (width, height), bytes(pixels)).convert("RGB")


def capture(output, *, fps=30):
    output.mkdir(parents=True, exist_ok=True)
    ctx = SimpleNamespace(time=10.0, frame=0, tutorial=None, player=None, room=None,
                          now=0.0, seen=False, ready_frames=0, done=False)
    images, records, saved = [], [], set()
    tutorial_type, restore, present, update_canvas = (
        main.RelicTutorial, main.restore_state, main.present_cave_frame, pico.update_canvas)

    def make_tutorial():
        ctx.tutorial = tutorial_type()
        return ctx.tutorial

    def restore_state(state, player, *args):
        ctx.player = player
        ctx.room, health = restore(state, player, *args)
        return ctx.room, health

    def events():
        if ctx.frame > fps * 10:
            raise RuntimeError("tutorial did not finish")
        ctx.time += 1 / fps
        ctx.frame += 1
        keys = []
        if ctx.frame == 1:
            keys = [pico.SDLK_e]
        if ctx.tutorial.can_dismiss:
            ctx.ready_frames += 1
            if ctx.ready_frames >= max(1, round(fps * .6)):
                keys = [pico.SDLK_x]
        if ctx.done:
            return [pico.Event(pico.SDL_QUIT)]
        result = []
        for key in keys:
            event = pico.Event(pico.SDL_KEYDOWN)
            event.key = key
            result.append(event)
        return result

    def record_present(health, center, started, **kwargs):
        ctx.now = kwargs["now"]
        return present(health, center, started, **kwargs)

    def record_frame():
        tutorial = ctx.tutorial
        frame = read_frame()
        images.append(frame)
        records.append({"phase": tutorial.phase, "alpha": round(tutorial.alpha, 6),
                        "game_time": ctx.now, "pose": [ctx.player.x, ctx.player.y],
                        "animation": ctx.player.animation_time, "has_relic": ctx.room.has_relic})
        label = None
        if not saved:
            label = "before"
        elif tutorial.phase == "fade_in" and .4 <= tutorial.alpha <= .65:
            label = "fade-in"
        elif tutorial.phase == "reading":
            label = "reading"
        elif tutorial.phase == "ready":
            label = "ready"
        elif tutorial.phase == "fade_out" and .4 <= tutorial.alpha <= .65:
            label = "fade-out"
        elif ctx.seen and not tutorial.active:
            label, ctx.done = "resumed", True
        if label is not None and label not in saved:
            frame.save(output / f"{label}.png")
            saved.add(label)
        ctx.seen |= tutorial.active
        update_canvas()

    state = new_state()
    state["room"] = "gallery"
    state["player"]["pose"] = [RELIC_X, 0, 0]
    state["defeated"]["gallery"] = [True, True]
    pico.open_canvas(main.SCREEN_WIDTH, main.SCREEN_HEIGHT)
    try:
        with patch.object(main, "RelicTutorial", side_effect=make_tutorial), \
                patch.object(main, "restore_state", side_effect=restore_state), \
                patch.object(main, "present_cave_frame", side_effect=record_present), \
                patch.object(main, "poll_events", side_effect=events), \
                patch.object(main, "perf_counter", side_effect=lambda: ctx.time), \
                patch.object(main, "sleep"), \
                patch.object(main, "read_movement", return_value=(0, False, False)), \
                patch.object(pico, "SDL_GetKeyboardFocus", return_value=True), \
                patch.object(pico, "update_canvas", side_effect=record_frame):
            main.run_opening_cave(False, initial_state=state)
    finally:
        pico.close_canvas()
    first = next(i for i, record in enumerate(records) if record["phase"] == "fade_in")
    frozen = records[first:]
    assert all(record["game_time"] == frozen[0]["game_time"]
               and record["pose"] == frozen[0]["pose"]
               and record["animation"] == frozen[0]["animation"] for record in frozen)
    assert saved == {"before", "fade-in", "reading", "ready", "fade-out", "resumed"}, saved
    # With opacity zero, the closing frame must exactly match the captured scene.
    assert images[first].tobytes() == images[-1].tobytes()
    images[0].save(output / "acquisition.webp", save_all=True, append_images=images[1:],
                   duration=round(1000 / fps), loop=0)
    (output / "verification.json").write_text(json.dumps(
        {"fps": fps, "frames": records, "paused_frames": len(frozen),
         "frozen_underlay_restored": True}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Captured {len(records)} frames, {len(frozen)} paused, 6 views: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="유물 획득 안내의 실제 SDL 페이드/정지 검수")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/relic-tutorial")
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error("--fps must be positive")
    capture(args.output, fps=args.fps)
