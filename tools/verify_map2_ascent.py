"""Replay real blockout inputs and capture SDL frames without adding map art."""

from argparse import ArgumentParser
from copy import copy
import json
import os
from pathlib import Path
import sys

for _device in ("VIDEODRIVER", "AUDIODRIVER"):
    os.environ.setdefault("SDL_" + _device, "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pico2d import pico2d as pico

from health import Health
from main import Camera, RELIC_IMAGE, RelicTravel, SCREEN_HEIGHT, SCREEN_WIDTH
from map2_ascent import Map2Ascent
from player import Player, STANDING_HITBOX_WIDTH
from section_layout import collision_bounds
from tools.preview_lower_route_a import read_render


DT = 1 / 60
def on_platform(player, bounds):
    left, _, right, top = bounds
    return (player.grounded and abs(player.y - top) < .001
            and left < player.x + STANDING_HITBOX_WIDTH / 2
            and player.x - STANDING_HITBOX_WIDTH / 2 < right)


def plan_jump(player, source, target):
    """Find a short input replay; copied probes never alter the live player."""
    half = STANDING_HITBOX_WIDTH / 2
    left, _, right, top = source
    target_left, _, target_right, _ = target
    inset = half + 8
    launch_points = [player.x, left + inset, right - inset, (left + right) / 2]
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
                    inputs.append((direction, False, False))
                    probe.update(direction, False, DT, jump_held=False)
                    if not on_platform(probe, source):
                        break
                if not on_platform(probe, source) or abs(probe.x - launch) > 3:
                    continue
                for frame in range(120):
                    direction = (0 if frame < delay or abs(probe.x - goal) <= 5
                                 else 1 if goal > probe.x else -1)
                    inputs.append((direction, True, frame == 0))
                    probe.update(direction, True, DT, jump_pressed=frame == 0, jump_held=True)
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
        self.route_ids = set(self.stage.section["route"])
        self.visits = []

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

    def walk_to(self, x, *, max_frames=360):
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

    def jump_to(self, name):
        target = self.platforms[name]
        source = next((bounds for bounds in self.platforms.values() if on_platform(self.player, bounds)), None)
        assert source is not None, ("Player is not on a platform", self.pose)
        path = plan_jump(self.player, source, target)
        if path is None:
            raise AssertionError(("No ordinary jump replay found", self.pose, source, name, target))
        for direction, running, jump in path:
            self.step(direction, running=running, jump=running,
                      keys=(pico.SDLK_SPACE,) if jump else ())
        assert on_platform(self.player, target), ("Replay diverged", name, self.pose)

    def ride_rail(self):
        self.walk_to(self.stage.carriage.position[0] - 50)
        self.step(keys=(pico.SDLK_e,))
        assert self.stage.carriage.relic_mounted, ("Cannot mount rail", self.pose)
        self.step(1, keys=(pico.SDLK_x,))
        for _ in range(360):
            self.step()
            if self.stage.carriage.distance == self.stage.carriage.length:
                break
        assert self.stage.carriage.distance == self.stage.carriage.length, "Rail did not reach its endpoint"
        self.step(keys=(pico.SDLK_e,))
        assert not self.stage.carriage.relic_mounted
        assert on_platform(self.player, self.platforms["rail-arrival"]), self.pose


def diagnose_wall_repeat_and_fall():
    """Probe a known same-wall pattern and a natural drop, using no pose setup."""
    driver = AscentDriver()
    driver.fire_first_shot()
    for name in driver.stage.section["route"][2:]:
        if name == driver.stage.section["rail"]["end_platform"]:
            break
        driver.jump_to(name)
    dock_height = driver.player.y
    # Walk off the right edge and stop over the broad platform below it.
    dock = driver.platforms[driver.stage.section["rail"]["start_platform"]]
    lower = driver.platforms["lower-landing"]
    driver.walk_to((dock[2] + lower[2]) / 2)
    for _ in range(120):
        driver.step()
        if on_platform(driver.player, lower):
            break
    assert on_platform(driver.player, lower)
    fall_pose = driver.pose
    driver.jump_to(driver.stage.section["rail"]["start_platform"])
    driver.walk_to(dock[0] + 30)
    peak, impulses = driver.player.y, 0
    for frame in range(360):
        wall = driver.player.wall_direction == -1 and driver.player.wall_jump_remaining <= 0
        keys = (pico.SDLK_SPACE,) if frame == 0 or wall else ()
        driver.step(-1, running=True, jump=True, keys=keys)
        impulses += int(wall)
        peak = max(peak, driver.player.y)
    return {"natural_drop": {"from_height": dock_height, "landed_pose": fall_pose,
                              "landed_platform": "lower-landing"},
            "same_wall_repeat": {"frames": 360, "wall_jump_impulses": impulses,
                                 "peak_feet_y": round(peak, 3), "rail_used": False,
                                 "next_platform_reached": False,
                                 "scope": "One repeated-left-wall input pattern; not an exhaustive shortcut search"}}


def capture(output):
    output.mkdir(parents=True, exist_ok=True)
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    driver = None
    try:
        driver = AscentDriver()
        relic = pico.load_image(str(RELIC_IMAGE))
        captures = []

        def still(name):
            for _ in range(30):
                driver.step()
            pico.SDL_ClearError()
            driver.stage.draw(driver.player, driver.camera, driver.health, driver.travel,
                              relic, driver.now, show_hitboxes=True)
            driver.health.draw_hud(SCREEN_HEIGHT, driver.now)
            error = pico.SDL_GetError()
            if error:
                raise RuntimeError(error)
            read_render(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT).save(output / f"{name}.png")
            captures.append({"name": name, "pose": driver.pose, "elapsed": driver.now})

        still("entry")
        landing = driver.fire_first_shot()
        still("first-landing")
        for name in driver.stage.section["route"][2:]:
            if name == "rail-arrival":
                driver.ride_rail()
            else:
                driver.jump_to(name)
            if name in ("lower-cover-platform", "lower-landing", "rail-dock", "rail-arrival",
                        "upper-cover-platform", "summit-platform"):
                still(name)
        checkpoint = driver.stage.section["checkpoint"]
        driver.walk_to(checkpoint["spawn"][0])
        assert driver.stage.checkpoint_reached
        still("checkpoint")
        door = driver.stage.section["boss_door"]["bounds"]
        driver.walk_to(door[2] + STANDING_HITBOX_WIDTH / 4)
        assert driver.stage.door_reached
        still("boss-door")
        diagnostics = diagnose_wall_repeat_and_fall()
        report = {"dt": DT, "resolution": [SCREEN_WIDTH, SCREEN_HEIGHT], "frames": driver.frames,
                  "first_shot_landing": landing, "visits": driver.visits, "captures": captures,
                  "inputs": driver.inputs, "checkpoint_reached": driver.stage.checkpoint_reached,
                  "door_reached": driver.stage.door_reached,
                  "diagnostics": diagnostics,
                  "method": "Real Player and Map2Ascent updates with scripted inputs; no route teleport setup",
                  "not_verified": ["Manual fullscreen play", "Performance", "Inactive trap damage/timing"]}
        (output / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
        print(json.dumps({"frames": driver.frames, "visits": driver.visits,
                          "captures": len(captures)}, ensure_ascii=False))
        del driver
    finally:
        pico.close_canvas()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/map2-blockout-verification")
    capture(parser.parse_args().output)
