"""Replay real blockout inputs and capture SDL frames without adding map art."""

from argparse import ArgumentParser
from copy import copy
from itertools import chain, repeat
import json
from math import ceil
import os
from pathlib import Path
import sys
from unittest.mock import patch

for _device in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + _device, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

import main
from health import Health
from main import Camera, RELIC_IMAGE, RelicTravel, SCREEN_HEIGHT, SCREEN_WIDTH
from map2_ascent import Map2Ascent
from player import (
    GRAVITY,
    STANDING_HITBOX_HEIGHT,
    STANDING_HITBOX_WIDTH,
    WALK_SPEED,
    WALL_JUMP_PUSH_TIME,
    WALL_JUMP_SPEED_X,
    WALL_JUMP_SPEED_Y,
    Player,
)
from section_layout import collision_bounds
from tools.preview_lower_route_a import read_render


DT = 1 / 60
def on_platform(player, bounds):
    left, _, right, top = bounds
    return (player.grounded and abs(player.y - top) < .001
            and left < player.x + STANDING_HITBOX_WIDTH / 2
            and player.x - STANDING_HITBOX_WIDTH / 2 < right)


def plan_jump(player, source, target, *, running, hold_frames=None):
    """Find a short input replay; copied probes never alter the live player."""
    half = STANDING_HITBOX_WIDTH / 2
    left, _, right, top = source
    target_left, _, target_right, _ = target
    inset = half + 8
    step_distance = WALK_SPEED * DT
    launch_points = [player.x, player.x + step_distance, player.x - step_distance,
                     left + inset, right - inset, (left + right) / 2]
    launch_points += [left + inset + 40, right - inset - 40]
    goals = [(target_left + target_right) / 2, target_left + inset, target_right - inset]
    for launch in launch_points:
        if not left + half <= launch <= right - half:
            continue
        for goal in goals:
            for delay in (0, 6, 12, 18):
                probe = copy(player)
                inputs = []
                for _ in range(180):
                    if abs(probe.x - launch) <= 3:
                        break
                    direction = 1 if launch > probe.x else -1
                    inputs.append((direction, False, False, False))
                    probe.update(direction, False, DT, jump_held=False)
                    if not on_platform(probe, source):
                        break
                if not on_platform(probe, source) or abs(probe.x - launch) > 3:
                    continue
                for frame in range(120):
                    direction = (0 if frame < delay or abs(probe.x - goal) <= 5
                                 else 1 if goal > probe.x else -1)
                    hold = hold_frames is None or frame < hold_frames
                    inputs.append((direction, running, frame == 0, hold))
                    probe.update(direction, running, DT, jump_pressed=frame == 0, jump_held=hold)
                    # An almost exact ceiling graze can differ with live frame rounding.
                    x1, _, x2, head = probe.get_hitbox()
                    if probe.vertical_speed > 0 and any(
                            x1 < edge_right and edge_left < x2 and abs(head - bottom) < 1
                            for edge_left, bottom, edge_right, _ in probe.terrain):
                        break
                    if on_platform(probe, target):
                        return inputs
                    if probe.grounded and frame > 1:
                        break
    return None


class AscentDriver:
    def __init__(self):
        self.stage = Map2Ascent(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.player = Player(0, -420, 1120)
        self.camera = Camera(SCREEN_WIDTH, 1120)
        self.stage.enter(self.player, self.camera)
        self.health = Health(self.stage.spawn_pose)
        self.travel = RelicTravel()
        self.now = 0.0
        self.frames = 0
        self.inputs = []
        self.platforms = {obj["id"]: collision_bounds(obj) for obj in self.stage.section["objects"]
                          if obj["type"] == "solid"}
        if self.stage.cover_gallery_bounds is not None:
            self.platforms[self.stage.laser["cover"]] = self.stage.cover_gallery_bounds
        self.route_ids = set(self.stage.section["route"])
        self.visits = []
        self.platform_side_kick = None

    def step(self, direction=0, *, running=False, jump=False, keys=(), aim_elevation=0):
        self.now += DT
        self.frames += 1
        record = {"direction": direction, "running": running, "jump": jump,
                  "keys": sorted(keys), "aim_elevation": aim_elevation}
        if self.inputs and self.inputs[-1]["input"] == record:
            self.inputs[-1]["frames"] += 1
        else:
            self.inputs.append({"frames": 1, "input": record})
        result = self.stage.update(self.player, self.camera, DT, self.now, self.health, self.travel,
                                   pressed_keys=set(keys), direction=direction, running=running,
                                   crouching=False, jump_held=jump, aim_elevation=aim_elevation)
        for name, bounds in self.platforms.items():
            if name in self.route_ids and on_platform(self.player, bounds) and (not self.visits or self.visits[-1] != name):
                self.visits.append(name)
        return result

    def walk_to(self, x, *, max_frames=None):
        if max_frames is None:
            max_frames = max(360, ceil(abs(self.player.x - x) / (WALK_SPEED * DT)) + 60)
        for _ in range(max_frames):
            if abs(self.player.x - x) <= 5:
                return
            self.step(1 if x > self.player.x else -1)
        raise AssertionError(("walk", x, self.pose))

    @property
    def pose(self):
        return [round(self.player.x, 3), round(self.player.y, 3)]

    def fire_first_shot(self):
        self.walk_to(self.stage.crossbow.x - 25)
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.crossbow.aiming, ("Cannot aim", self.pose)
        self.step(keys=(pico.SDLK_x,))
        assert self.stage.crossbow.flight is not None
        for _ in range(360):
            if self.stage.crossbow.flight.landed:
                break
            self.step()
        assert self.stage.crossbow.flight.landed, "Shot did not land"
        landed = list(self.stage.crossbow.flight.position)
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.crossbow.flight is None, ("Landing teleport rejected", landed, self.pose)
        assert on_platform(self.player, self.platforms["first-landing"]), (landed, self.pose)
        return landed

    def jump_to(self, name, *, running=True):
        target = self.platforms[name]
        source = next((bounds for bounds in self.platforms.values() if on_platform(self.player, bounds)), None)
        assert source is not None, ("Player is not on a platform", self.pose)
        if source == self.platforms["first-landing"] and name == self.stage.section["route"][2]:
            self.kick_from_platform_side(source, target)
            return
        path = plan_jump(self.player, source, target, running=running)
        if path is None:
            path = plan_jump(self.player, source, target, running=running, hold_frames=5)
        if path is None:
            raise AssertionError(("No ordinary jump replay found", self.pose, source, name, target))
        for direction, sprint, press, hold in path:
            self.step(direction, running=sprint, jump=hold, keys=(pico.SDLK_SPACE,) if press else ())
        assert on_platform(self.player, target), ("Replay diverged", name, self.pose)

    def kick_from_platform_side(self, source, target):
        direction = -1 if target[2] <= source[0] else 1
        side = source[0] if direction < 0 else source[2]
        for _ in range(240):
            if not self.player.grounded and self.player.wall_direction == -direction:
                break
            self.step(direction if self.player.grounded else -direction)
        else:
            raise AssertionError(("Platform side contact missed", self.pose))
        hitbox = self.player.get_hitbox()
        edge = hitbox[2] if direction < 0 else hitbox[0]
        assert abs(edge - side) < .001 and hitbox[1] < source[3] and hitbox[3] > source[1], hitbox
        takeoff = self.pose
        kick_frame = self.frames + 1
        self.step(direction, running=True, jump=True, keys=(pico.SDLK_SPACE,))
        assert self.player.wall_jump_remaining > 0 and direction * self.player.wall_jump_speed > 0
        goal = (target[0] + target[2]) / 2
        for _ in range(120):
            if on_platform(self.player, target):
                self.platform_side_kick = {"frames": [kick_frame, self.frames], "wall_x": side,
                                           "takeoff": takeoff, "landing": self.pose}
                return
            steer = direction if (goal - self.player.x) * direction > 5 else 0
            self.step(steer, running=True, jump=True)
        raise AssertionError(("Platform wall kick did not reach the upper slab", takeoff, self.pose))

    def ride_rail(self, direction=1):
        config = self.stage.section["rail"]
        start, end, platform = (("start", "end", "end_platform") if direction == 1
                                else ("end", "start", "start_platform"))
        self.walk_to(config[start][0] - 50 * direction)
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.carriage.relic_mounted, ("Cannot mount rail", self.pose)
        self.step(direction, keys=(pico.SDLK_x,))
        for _ in range(360):
            self.step()
            if self.stage.carriage.position == tuple(config[end]):
                break
        assert self.stage.carriage.position == tuple(config[end]), "Rail did not reach its endpoint"
        self.step(keys=(pico.SDLK_e,))
        assert not self.stage.carriage.relic_mounted
        assert on_platform(self.player, self.platforms[config[platform]]), self.pose

    def reach_dock(self):
        landing = self.fire_first_shot()
        for name in self.stage.section["route"][2:]:
            if name == self.stage.section["rail"]["end_platform"]:
                break
            self.jump_to(name)
        return landing

    def place_relic(self):
        self.walk_to(self.stage.gate["recovery_spawn"][0])
        self.step(keys=(pico.SDLK_e,))
        assert self.travel.anchor is not None and self.travel.anchor is self.stage.marked_anchor, self.pose

    def drop_to_device(self):
        left, _, right, _ = self.stage.gate["device_bounds"]
        self.walk_to((left + right) / 2)
        for _ in range(60):
            if on_platform(self.player, self.platforms["device-room-floor"]):
                assert self.stage.in_chamber
                return
            self.step()
        raise AssertionError(("Device room drop missed", self.pose))

    def open_gate(self):
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.gate_open and not self.stage.gate_completed, self.pose

    def return_to_relic(self):
        self.step()
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.gate_completed and self.travel.anchor is None, self.pose
        assert on_platform(self.player, self.platforms["rail-arrival"]), self.pose

    def approach_cover(self):
        self.jump_to("cover-approach", running=False)
        self.walk_to(self.stage.section["corridor"][0] + STANDING_HITBOX_WIDTH / 2)

    def wait_for_cover_opening(self):
        timing = self.stage.laser["timing"]
        cycle = timing["off"] + timing["warning"] + timing["active"]
        # Enter just after the discharge and climb behind the cover between pulses.
        for _ in range(ceil(cycle / DT) + 1):
            if self.now % cycle < timing["off"] * .10:
                return
            self.step()
        raise AssertionError(("Upper laser cycle has no replay start frame", timing))

    def climb_cover(self, *, stop_after=None):
        wall = self.platforms[self.stage.laser["cover"]]
        summit_bottom = self.platforms["summit-platform"][1]
        turn_time = WALL_JUMP_PUSH_TIME * (1 + WALL_JUMP_SPEED_X / WALK_SPEED)
        return_rise = WALL_JUMP_SPEED_Y * turn_time - GRAVITY * turn_time ** 2 / 2
        jump_height = WALL_JUMP_SPEED_Y ** 2 / (2 * GRAVITY)
        min_takeoff_y = wall[3] - return_rise
        max_takeoff_y = summit_bottom - STANDING_HITBOX_HEIGHT - jump_height
        turn_y = (min_takeoff_y + max_takeoff_y) / 2
        # A full floor jump into the left wall sets up the first wall kick.
        for frame in range(17):
            self.step(-1, jump=True, keys=(pico.SDLK_SPACE,) if frame == 0 else ())
        direction = -1
        kicks = []
        waiting_to_turn = False
        turning = False
        for _ in range(600):
            contact = self.player.wall_direction
            kick = not turning and contact == direction and self.player.wall_jump_remaining <= 0
            if kick and contact == 1 and (waiting_to_turn or self.player.y >= turn_y):
                # Slide before the final turn so the jump clears the gallery without hitting the summit.
                waiting_to_turn = True
                kick = self.player.vertical_speed < 0 and self.player.y <= turn_y
                turning = kick
            elif kick:
                direction = -contact
            if kick:
                kicks.append(contact)
            self.step(direction, jump=True, keys=(pico.SDLK_SPACE,) if kick else ())
            if stop_after == len(kicks) or on_platform(self.player, wall):
                assert len(kicks) >= 2 and all(a != b for a, b in zip(kicks, kicks[1:])), kicks
                return kicks
        raise AssertionError(("Wall jump passage missed", self.pose, kicks))

    def finish_upper(self):
        arm = self.stage.cover_gallery_arm
        if arm is not None:
            self.walk_to(arm[0] + STANDING_HITBOX_WIDTH)
            assert on_platform(self.player, arm), self.pose
        self.jump_to("summit-platform", running=False)
        self.walk_to(self.stage.section["checkpoint"]["spawn"][0])
        assert self.stage.checkpoint_reached

    def walk_to_exit(self):
        left, _, right, _ = self.stage.passage["bounds"]
        for _ in range(ceil((right - left) / (WALK_SPEED * DT)) + 120):
            if self.step(-1) == "ending_room":
                assert self.stage.at_exit(self.player)
                return
        raise AssertionError(("Summit passage exit missed", self.pose))


def diagnose_wall_repeat_and_fall():
    """Probe a known same-wall pattern and a natural drop, using no pose setup."""
    driver = AscentDriver()
    driver.reach_dock()
    dock_height = driver.player.y
    # Walk just beyond the dock's right edge and drop onto the cover slab below it.
    dock = driver.platforms[driver.stage.section["rail"]["start_platform"]]
    lower = driver.platforms["lower-cover-platform"]
    driver.walk_to(dock[2] + STANDING_HITBOX_WIDTH / 2 + 8)
    for _ in range(120):
        if on_platform(driver.player, lower):
            break
        driver.step()
    assert on_platform(driver.player, lower)
    fall_pose = driver.pose

    driver = AscentDriver()
    driver.reach_dock()
    driver.walk_to(dock[0] + 30)
    peak, impulses = driver.player.y, 0
    for frame in range(360):
        wall = driver.player.wall_direction == -1 and driver.player.wall_jump_remaining <= 0
        keys = (pico.SDLK_SPACE,) if frame == 0 or wall else ()
        driver.step(-1, running=True, jump=True, keys=keys)
        impulses += int(wall)
        peak = max(peak, driver.player.y)
    assert not driver.stage.arrival_reached and not driver.stage.gate_open
    return {"natural_drop": {"from_height": dock_height, "landed_pose": fall_pose,
                              "landed_platform": "lower-cover-platform"},
            "same_wall_repeat": {"frames": 360, "wall_jump_impulses": impulses,
                                 "peak_feet_y": round(peak, 3), "rail_used": False,
                                 "next_platform_reached": False,
                                 "scope": "One repeated-left-wall input pattern; not an exhaustive shortcut search"}}


def diagnose_gate_and_retry():
    driver = AscentDriver()
    driver.reach_dock()
    driver.ride_rail()
    driver.ride_rail(-1)
    lower_dock = driver.pose
    driver.ride_rail()

    driver.drop_to_device()
    driver.step(keys=(pico.SDLK_e,))
    for _ in range(420):
        driver.step()
    assert driver.stage.in_chamber and not driver.stage.gate_open and driver.health.hit_at is None
    driver.stage.enter(driver.player, driver.camera)
    driver.travel.reset()
    assert driver.pose == list(driver.stage.gate["recovery_spawn"][:2])

    driver.step(jump=True, keys=(pico.SDLK_SPACE,))
    driver.step(jump=True, keys=(pico.SDLK_e,))
    assert driver.travel.anchor is not None and driver.stage.marked_anchor is None
    for _ in range(90):
        driver.step()
        if driver.player.grounded:
            break
    driver.drop_to_device()
    driver.step(keys=(pico.SDLK_q,))
    driver.step(keys=(pico.SDLK_e,))
    assert driver.stage.in_chamber and not driver.stage.gate_open
    driver.stage.enter(driver.player, driver.camera)
    driver.travel.reset()

    driver.place_relic()
    driver.drop_to_device()
    driver.open_gate()
    # Try to leave the room under movement input instead of recalling the marked relic.
    right_lip = driver.platforms["device-room-right"][0]
    driver.walk_to(right_lip - STANDING_HITBOX_WIDTH * .75)
    falls = driver.stage.fall_recoveries
    for frame in range(180):
        wall = driver.player.wall_direction and driver.player.wall_jump_remaining <= 0
        driver.step(1, running=True, jump=True, keys=(pico.SDLK_SPACE,) if frame == 0 or wall else ())
        if driver.stage.fall_recoveries > falls:
            break
    assert driver.stage.fall_recoveries > falls and not driver.stage.gate_open
    assert driver.pose == list(driver.stage.gate["recovery_spawn"][:2])

    driver.approach_cover()
    peak = driver.player.y
    for frame in range(360):
        wall = driver.player.wall_direction == -1 and driver.player.wall_jump_remaining <= 0
        driver.step(-1, running=True, jump=True,
                    keys=(pico.SDLK_SPACE,) if frame == 0 or wall else ())
        peak = max(peak, driver.player.y)
    assert peak < driver.stage.gate["bounds"][1] and not driver.stage.gate_open

    # A second intact run isolates the fall in the open shaft from the sealed-wall probes.
    driver = AscentDriver()
    driver.reach_dock()
    driver.ride_rail()
    driver.place_relic()
    driver.drop_to_device()
    driver.open_gate()
    driver.return_to_relic()
    driver.step(keys=(pico.SDLK_q,))
    assert not driver.stage.in_chamber and driver.stage.gate_open
    driver.approach_cover()
    driver.wait_for_cover_opening()
    driver.climb_cover(stop_after=3)
    assert driver.stage.upper_attempt
    for _ in range(180):
        driver.step()
        if driver.stage.fall_recoveries:
            break
    assert driver.stage.fall_recoveries == 1 and driver.stage.gate_completed
    assert driver.pose == list(driver.stage.gate["recovery_spawn"][:2])
    return {"rail_return_pose": lower_dock, "missing_relic_requires_retry": True,
            "chamber_return_mark_blocked": True,
            "unmarked_air_anchor_rejected": True, "chamber_escape_relocked_gate": True,
            "sealed_left_wall_peak_y": round(peak, 3),
            "upper_fall_retry_pose": driver.pose, "gate_open_after_fall": driver.stage.gate_open}


def replay_blockout(inputs):
    """Feed SDL key-downs and held keys into the game's --map2-blockout entry point."""
    stream = chain.from_iterable(repeat(record["input"], record["frames"]) for record in inputs)
    result = {}
    keyboard = [0] * 512
    keys = ((pico.SDL_SCANCODE_A, lambda item: item["direction"] < 0),
            (pico.SDL_SCANCODE_D, lambda item: item["direction"] > 0),
            (pico.SDL_SCANCODE_LSHIFT, lambda item: item["running"]),
            (pico.SDL_SCANCODE_SPACE, lambda item: item["jump"]),
            (pico.SDL_SCANCODE_UP, lambda item: item["aim_elevation"] > 0))
    frame = 0
    ticks = chain((0.0,), (i * DT for i in range(1, sum(row["frames"] for row in inputs) + 2)
                           for _ in range(2)))
    draw = Map2Ascent.draw

    def poll():
        nonlocal frame
        item = next(stream, None)
        if item is None:
            return [pico.Event(pico.SDL_QUIT)]
        frame += 1
        for code, is_down in keys:
            keyboard[code] = is_down(item)
        events = []
        for key in item["keys"]:
            event = pico.Event(pico.SDL_KEYDOWN)
            event.key = key
            events.append(event)
        return events

    def observe(stage, player, camera, health, travel, relic_image, now, **kwargs):
        if stage.in_passage(player.x, player.y) and "passage_frame" not in result:
            result.update(passage_frame=frame, passage_pose=[round(player.x, 3), round(player.y, 3)],
                          health=health.current)
        result.update(gate_after_restart=stage.gate_open, at_checkpoint_after_restart=(
            stage.checkpoint_reached and abs(player.x - stage.spawn_pose[0]) < .001
            and player.y == stage.spawn_pose[1]))
        return draw(stage, player, camera, health, travel, relic_image, now, **kwargs)

    with (patch.object(main, "poll_events", poll), patch.object(main, "perf_counter", lambda: next(ticks)),
          patch.object(main, "sleep"), patch.object(pico, "SDL_GetKeyboardFocus", return_value=True),
          patch.object(pico, "SDL_GetKeyboardState", lambda _: keyboard), patch.object(Map2Ascent, "draw", observe)):
        main.main(map2_blockout=True)
    assert result.get("passage_frame") and result["gate_after_restart"] and result["at_checkpoint_after_restart"], result
    return result


def capture(output):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    try:
        driver = AscentDriver()
        relic = pico.load_image(str(RELIC_IMAGE))
        captures = []

        def still(name, *, at=None):
            now = driver.now if at is None else at
            pico.SDL_ClearError()
            driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel,
                              relic, now, show_hitboxes=True)
            driver.health.draw_hud(SCREEN_HEIGHT, now)
            error = pico.SDL_GetError()
            if error:
                raise RuntimeError(error)
            read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / f"{name}.png")
            captures.append({"name": name, "pose": driver.pose, "elapsed": driver.now,
                             "laser_sample_time": now})

        still("entry")
        landing = driver.reach_dock()
        driver.ride_rail()
        post_rail_input = len(driver.inputs)
        driver.place_relic()
        still("relic-placement")
        driver.drop_to_device()
        driver.open_gate()
        still("device-room")
        driver.return_to_relic()
        driver.approach_cover()
        timing = driver.stage.laser["timing"]
        driver.wait_for_cover_opening()
        kicks = driver.climb_cover()
        still("cover-top")
        # Capture the full discharge from the same camera without advancing the run.
        still("cover-beam", at=timing["off"] + timing["warning"] + timing["active"] / 2)
        driver.finish_upper()
        driver.walk_to(driver.stage.passage["return_spawn"][0])
        still("summit-connector")
        assert list(dict.fromkeys(driver.visits)) == driver.stage.section["route"], driver.visits
        assert not any(row["input"]["running"] or pico.SDLK_q in row["input"]["keys"]
                       for row in driver.inputs[post_rail_input:])
        assert driver.health.hit_at is None
        diagnostics = diagnose_gate_and_retry()
        diagnostics.update(diagnose_wall_repeat_and_fall())
        report = {"dt": DT, "resolution": [SCREEN_WIDTH, SCREEN_HEIGHT], "frames": driver.frames,
                  "first_shot_landing": landing, "platform_side_kick": driver.platform_side_kick,
                  "visits": driver.visits, "captures": captures,
                  "inputs": driver.inputs, "wall_kicks": kicks, "crest": driver.platforms[driver.stage.laser["cover"]][3],
                  "checkpoint_reached": driver.stage.checkpoint_reached,
                  "summit_passage_reached": driver.stage.in_passage(driver.player.x, driver.player.y),
                  "diagnostics": diagnostics, "method": "Scripted keyboard inputs, no route pose injection",
                  "not_verified": ["Physical keyboard/fullscreen play", "Hardware performance"]}
        del driver, relic
    finally:
        pico.close_canvas()

    report["blockout_entry_replay"] = replay_blockout([
        *report["inputs"],
        {"frames": 1, "input": {"direction": 0, "running": False, "jump": False,
                               "keys": [pico.SDLK_r], "aim_elevation": 0}},
    ])
    (output / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("frames", "visits", "platform_side_kick", "wall_kicks", "diagnostics",
                                                   "blockout_entry_replay")}, ensure_ascii=False))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/map2-ending-verification")
    capture(parser.parse_args().output)
