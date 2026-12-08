"""Render the underground city after replaying the unchanged ascent inputs."""

from argparse import ArgumentParser
from copy import copy
import json
from math import cos, sin, tau
import os
from pathlib import Path
import sys
from unittest.mock import patch

for device in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + device, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from health import Health
from main import Camera, RELIC_IMAGE, RelicTravel, SCREEN_HEIGHT, SCREEN_WIDTH
from map2_ascent import Map2Ascent
from map2_layout import load_ascent
from player import Player, STANDING_HITBOX_WIDTH
from render_frame import clear_frame
from tools.preview_lower_route_a import read_render
from tools.verify_map2_ascent import AscentDriver, DT


OVERVIEW_ZOOM = .75
DEPTH_PAN_DISTANCE = 320
DEPTH_PAN_STEPS = 16
DEPTH_FRAME_DURATION_MS = 80


def discharge_time(stage):
    timing = stage.laser["timing"]
    return timing["off"] + timing["warning"] + timing["active"] / 2


def depth_samples(driver, relic, output):
    """Inspect independent layers and camera translation without advancing the replay."""
    stage, camera = driver.stage, driver.camera
    clear_frame()
    stage.art.background.draw(camera, stage.width, stage.height, stage.section["camera_settings"]["bounds"])
    read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / "far-only.png")
    stage.art.city_midground.draw(camera)
    stage.art.midground.draw(camera)
    read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / "far-and-midground.png")
    stage.draw(driver.player, camera, driver.health, driver.travel, relic, driver.now, show_midground=False)
    read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / "without-midground.png")

    view = copy(camera)
    frames = []
    for step in range(DEPTH_PAN_STEPS + 1):
        view.y = camera.y + DEPTH_PAN_DISTANCE * (step / DEPTH_PAN_STEPS - .5)
        stage.draw(driver.player, view, driver.health, driver.travel, relic, driver.now)
        frames.append(read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
    sequence = frames + frames[-2:0:-1]
    sequence[0].save(output / "depth-parallax.webp", save_all=True, append_images=sequence[1:],
                     duration=DEPTH_FRAME_DURATION_MS, loop=0, quality=85, method=4)
    frames = []
    for step in range(DEPTH_PAN_STEPS * 2):
        angle = tau * step / (DEPTH_PAN_STEPS * 2)
        view.x = camera.x + DEPTH_PAN_DISTANCE / 4 * sin(angle)
        view.y = camera.y + DEPTH_PAN_DISTANCE / 4 * cos(angle)
        stage.draw(driver.player, view, driver.health, driver.travel, relic, driver.now)
        frames.append(read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
    frames[0].save(output / "attachment-camera-motion.webp", save_all=True,
                   append_images=frames[1:], duration=DEPTH_FRAME_DURATION_MS,
                   loop=0, quality=85, method=4)


def jump_peak_sample(driver, relic, output):
    driver.step(jump=True, keys=(pico.SDLK_SPACE,))
    peak = driver.player.y
    frame = None
    while not driver.player.grounded:
        if driver.player.y >= peak:
            peak = driver.player.y
            driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel, relic, driver.now)
            frame = read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
        driver.step(jump=True)
    frame.save(output)


def entry_jump_sample(output):
    """Inspect the hanging foundation with a real jump below the left building."""
    driver = AscentDriver()
    relic = pico.load_image(str(RELIC_IMAGE))
    driver.walk_to(-STANDING_HITBOX_WIDTH * 2)
    jump_peak_sample(driver, relic, output / "entry-jump.png")
    del driver, relic


def interior_jump_sample(output):
    """Start a separate local review pose, then jump against the real corridor ceiling."""
    driver = AscentDriver()
    relic = pico.load_image(str(RELIC_IMAGE))
    stage = driver.stage
    left, floor, right, _ = stage.passage["marker_bounds"]
    stage.checkpoint_reached = stage.gate_completed = True
    pose = ((left + right) / 2, floor, 0)
    stage.apply_player_bounds(driver.player, pose)
    assert driver.player.recover_at(*pose)
    stage.passage_reveal.reset(driver.player.get_hitbox())
    stage.follow_camera(driver.player, driver.camera)
    jump_peak_sample(driver, relic, output / "entrance-interior-jump.png")
    del driver, relic


def passage_reversal_sample(output):
    """Turn back mid-fade using real inputs from the existing summit checkpoint."""
    driver = AscentDriver()
    driver.stage.checkpoint_reached = driver.stage.gate_completed = True
    driver.stage.enter(driver.player, driver.camera)
    driver.walk_to(60)
    relic = pico.load_image(str(RELIC_IMAGE))
    records, frames = [], []
    for index, direction in enumerate([-1] * 8 + [1] * 28 + [0] * 6):
        before = driver.stage.passage_reveal.opacity
        driver.step(direction)
        opacity = driver.stage.passage_reveal.opacity
        assert abs(opacity - before) <= DT / GAMEPLAY.map2_passage.fade_duration + 1e-9
        records.append({"frame": index, "x": driver.player.x, "opacity": opacity,
                        "revealed": driver.stage.passage_reveal.inside})
        if index % 2 == 0:
            driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel, relic, driver.now)
            frames.append(read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
    assert 0 < records[7]["opacity"] < 1
    assert records[-1]["opacity"] == 1
    frames[0].save(output / "passage-reversal.webp", save_all=True, append_images=frames[1:],
                   duration=33, loop=0, quality=85, method=4)
    (output / "passage-reversal.json").write_text(
        json.dumps({"method": "Checkpoint start and real input; turn after eight walking frames",
                    "records": records}, indent=2) + "\n", encoding="utf-8")
    del driver, relic


def replay(output):
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    try:
        driver = AscentDriver()
        relic = pico.load_image(str(RELIC_IMAGE))
        captures = []
        captured = set()

        def still(name, *, active_laser=False):
            now = discharge_time(driver.stage) if active_laser else driver.now
            driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel, relic, now)
            read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / f"{name}.png")
            captures.append({"name": name, "pose": driver.pose,
                             "camera": [driver.camera.x, driver.camera.y, driver.camera.zoom],
                             "front_opacity": driver.stage.passage_reveal.opacity})
            captured.add(name)

        still("entry")
        driver.reach_dock()
        still("rail-dock")
        depth_samples(driver, relic, output)
        driver.ride_rail()
        still("rail-arrival", active_laser=True)
        driver.place_relic()
        driver.drop_to_device()
        driver.open_gate()
        driver.return_to_relic()
        driver.approach_cover()
        driver.wait_for_cover_opening()
        driver.climb_cover()
        still("upper-cover", active_laser=True)
        original_step = driver.step
        jump_frame, jump_peak = None, driver.player.y

        def record_jump(*args, **kwargs):
            nonlocal jump_frame, jump_peak
            result = original_step(*args, **kwargs)
            if not driver.player.grounded and driver.player.y > jump_peak:
                jump_peak = driver.player.y
                driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel, relic, driver.now)
                jump_frame = read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
            if driver.stage.checkpoint_reached and driver.player.grounded:
                opacity = driver.stage.passage_reveal.opacity
                if "summit" not in captured and driver.player.x <= 65:
                    still("summit")
                if "passage-fading" not in captured and .4 <= opacity <= .6:
                    still("passage-fading")
                if "entrance-interior" not in captured and driver.player.x <= -480:
                    still("entrance-interior")
            return result

        with patch.object(driver, "step", side_effect=record_jump):
            driver.finish_upper()
        if jump_frame is not None:
            jump_frame.save(output / "summit-jump.png")
        end = driver.stage.passage["bounds"][0] + STANDING_HITBOX_WIDTH / 2
        driver.walk_to(end)
        still("ending-sigil")
        assert driver.stage.checkpoint_reached and driver.stage.at_ending_marker(driver.player)
        assert driver.health.hit_at is None
        assert driver.step(keys=(pico.SDLK_e,)) == "ending"
        route_frames = driver.frames
        # Return while recording a real direction reversal and outside restoration.
        driver.walk_to(85)
        for _ in range(24):
            driver.step()
        still("passage-returned")
        assert driver.stage.passage_reveal.opacity == 1
        result = {"method": "Existing AscentDriver keyboard-input replay; no route pose injection",
                  "frames": route_frames, "frames_with_passage_return": driver.frames,
                  "visits": driver.visits, "captures": captures,
                  "checkpoint_reached": driver.stage.checkpoint_reached,
                  "ending_transition": "ending",
                  "additional_views": [
                      {"name": "entry-jump", "method": "Separate start, walk and real jump"},
                      {"name": "summit-jump", "method": "Peak of the main route's final jump"},
                      {"name": "entrance-interior-jump", "method": "Local entrance pose, then real ceiling jump"},
                      {"name": "passage-reversal", "method": "Checkpoint start; reverse real input mid-fade"},
                  ],
                  "not_verified": ["Physical keyboard/fullscreen play", "Hardware performance"]}
        del original_step, record_jump, driver, relic
        entry_jump_sample(output)
        interior_jump_sample(output)
        passage_reversal_sample(output)
        return result
    finally:
        pico.close_canvas()


def overview(output):
    section = load_ascent()
    left, bottom, world_width, world_height = section["bounds"]
    right = left + world_width
    if section.get("ending_passage") is not None:
        end = next(obj for obj in section["objects"] if obj["id"] == section["ending_passage"]["end_wall"])
        left = min(left, end["position"][0])
        world_width = right - left
    width, height = round(world_width * OVERVIEW_ZOOM), round(world_height * OVERVIEW_ZOOM)
    pico.open_canvas(width, height)
    try:
        stage = Map2Ascent(width, height)
        player = Player(0, section["pit"]["bottom"], section["corridor"][1])
        camera = Camera(width, left + world_width, zoom=OVERVIEW_ZOOM, y=bottom)
        stage.enter(player, camera)
        camera.zoom, camera.x, camera.y = OVERVIEW_ZOOM, left, bottom
        health, travel = Health(stage.spawn_pose), RelicTravel()
        relic = pico.load_image(str(RELIC_IMAGE))
        stage.draw(player, camera, health, travel, relic, discharge_time(stage))
        read_render(0, 0, width, height).save(output / "overview.png")
        del stage, player, camera, health, travel, relic
    finally:
        pico.close_canvas()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/map2-ending-preview")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    report = replay(output)
    overview(output)
    (output / "verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
