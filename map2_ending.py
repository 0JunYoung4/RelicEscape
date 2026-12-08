"""The separate sigil hall beyond the left end of the Map 2 ascent."""

from math import exp, isfinite
from pathlib import Path

from pico2d import pico2d as pico

from map2_ending_art import MIDGROUND_ASSETS, PAVER_BACK_EDGE, RUIN_PARALLAX, Map2EndingArt
from player import WORLD_MARGIN
from render_frame import clear_frame
from save_menu import ui_font_path
from section_layout import collision_bounds, load, terrain


PATH = Path(__file__).resolve().parent / "data/sections/map2-ending.json"
ROOM_ID = "map2-ending"


def _numbers(values, length):
    return (isinstance(values, list) and len(values) == length
            and all(type(value) in (int, float) and isfinite(value) for value in values))


def load_ending(path=PATH):
    workspace = load(path)
    section = next((section for section in workspace["sections"] if section["id"] == ROOM_ID), None)
    if section is None:
        raise ValueError("맵 2 문양 전당 구간이 필요합니다.")

    left, bottom, width, height = section["bounds"]
    right, top = left + width, bottom + height
    floor = next((box for box in terrain({"sections": [section]}) if box[0] == left and box[2] == right
                  and box[3] == section["spawn"][1]), None)
    if floor is None:
        raise ValueError("문양 전당의 바닥은 구간을 가로질러야 합니다.")
    x, y = section["spawn"]
    edge = section.get("return_x")
    if type(edge) not in (int, float) or not left + WORLD_MARGIN <= x < edge <= right - WORLD_MARGIN:
        raise ValueError("문양 전당 입구와 복귀 경계가 구간 안에서 이어져야 합니다.")
    marker = section.get("marker_bounds")
    if (not _numbers(marker, 4)
            or not (left + WORLD_MARGIN <= marker[0] < marker[2] < x and marker[1] == y
                    and y < marker[3] <= top)):
        raise ValueError("문양의 조사 범위는 전당 왼쪽의 바닥에서 시작해야 합니다.")
    wall = next((collision_bounds(obj) for obj in section["objects"] if obj.get("role") == "wall"), None)
    if wall is None or wall[2] != marker[0]:
        raise ValueError("문양의 조사 범위는 왼쪽 경계에서 시작해야 합니다.")
    door = section.get("door_bounds")
    if (not _numbers(door, 4)
            or not (wall[2] <= door[0] < door[2] <= right and door[1] == y + PAVER_BACK_EDGE < door[3] <= top)):
        raise ValueError("문양 돌문은 뒷벽에 배치하고 바닥 이음선에서 시작해야 합니다.")
    bays = section.setdefault("wall_bays", [])
    if not isinstance(bays, list) or not all(
            _numbers(bay, 4) and wall[2] <= bay[0] < bay[2] <= right and y <= bay[1] < bay[3] <= top
            for bay in bays):
        raise ValueError("문양 전당의 창 범위는 뒷벽 안에 있어야 합니다.")
    for key, label in (("wall_pilasters", "벽기둥"), ("wall_debris", "석재 파편")):
        spans = section.setdefault(key, [])
        if not isinstance(spans, list) or not all(
                _numbers(span, 2) and span[1] > 0
                and wall[2] + span[1] / 2 <= span[0] <= right - span[1] / 2
                for span in spans):
            raise ValueError(f"문양 전당의 {label}은 뒷벽 안에 양수 폭으로 배치해야 합니다.")
    midground = section.setdefault("midground", [])
    if not isinstance(midground, list):
        raise ValueError("문양 전당의 중경은 석재 배치 목록이어야 합니다.")
    for placement in midground:
        if not isinstance(placement, dict) or placement.get("asset") not in MIDGROUND_ASSETS:
            raise ValueError("문양 전당의 중경에는 등록된 석재 이미지가 필요합니다.")
        layer = placement.setdefault("layer", "near")
        if not isinstance(layer, str) or layer not in RUIN_PARALLAX:
            raise ValueError("문양 전당의 폐허는 먼 중경, 가까운 중경 또는 보행 바닥에 배치해야 합니다.")
        if type(placement.setdefault("mirror", False)) is not bool:
            raise ValueError("문양 전당 중경 이미지의 좌우 반전은 참 또는 거짓이어야 합니다.")
        bounds = placement.get("bounds")
        if (not _numbers(bounds, 4)
                or not (wall[2] <= bounds[0] < bounds[2] <= right and y <= bounds[1] < bounds[3] <= top)):
            raise ValueError("문양 전당의 중경 범위는 바닥 위에 있고 폭과 높이가 양수여야 합니다.")
        if layer == "floor" and bounds[1] > y + PAVER_BACK_EDGE:
            raise ValueError("보행 바닥의 폐허는 석재 바닥 면에 닿아야 합니다.")
    section.setdefault("camera", [left, -220, .55])
    return section


class Map2Ending:
    def __init__(self, width=960, height=540):
        self.width, self.height = width, height
        self.section = load_ending()
        self.world_left, _, world_span, _ = self.section["bounds"]
        self.world_width = self.world_left + world_span
        self.floor_y = self.section["spawn"][1]
        self.spawn_pose = (*self.section["spawn"], 0)
        self.terrain = tuple(terrain({"sections": [self.section]}))
        self.art = Map2EndingArt(self.section)
        self.font = pico.load_font(str(ui_font_path()), 13)

    def enter(self, player, camera):
        player.world_left, player.world_width = self.world_left, self.world_width
        player.ground_y, player.terrain = self.floor_y, self.terrain
        if not player.recover_at(*self.spawn_pose):
            raise ValueError("문양 전당의 시작점이 지형에 겹칩니다.")
        player.facing = -1
        self.follow_camera(player, camera)

    def follow_camera(self, player, camera, dt=None):
        _, camera.y, camera.zoom = self.section["camera"]
        camera.y = max(camera.y, player.y - .62 * self.height / camera.zoom)
        camera.world_left, camera.world_width = self.world_left, self.world_width
        camera.transitioning = False
        previous_x = camera.x
        camera.follow(player.x)
        if dt is not None:
            camera.x = camera._clamp_x(previous_x + (camera.x - previous_x) * (1 - exp(-11 * dt)))

    def at_marker(self, player):
        left, floor, right, _ = self.section["marker_bounds"]
        return player.grounded and player.y == floor and left <= player.x <= right

    def update(self, player, camera, dt, now, health, travel, *, pressed_keys, direction,
               running, crouching, jump_held, relic_view_held=False):
        if health.recovering(now):
            if health.return_to_safety(player, now):
                travel.reset()
                self.follow_camera(player, camera)
            return None

        use = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
        if use and self.at_marker(player):
            return "opening_return"
        destination = None
        if use:
            destination = travel.place_or_recall(player, now)
        elif pico.SDLK_q in pressed_keys:
            destination = travel.return_pose(now)
        teleported = travel.teleport(player, camera, destination, now, reclaim=use)
        if not teleported:
            player.update(direction, running, dt, jump_pressed=pico.SDLK_SPACE in pressed_keys,
                          jump_held=jump_held, crouch_held=crouching,
                          attack_pressed=pico.SDLK_x in pressed_keys)
        if player.grounded:
            health.safe_pose = (player.x, player.y, player.crouch_time)
            if direction > 0 and player.x >= self.section["return_x"]:
                return "ascent"
        self.follow_camera(player, camera, None if teleported else dt)
        if relic_view_held and travel.anchor_position is not None:
            camera.follow(travel.anchor_position[0])
        return None

    def draw(self, player, camera, health, travel, relic_image, now, *, show_hitboxes=False):
        from main import draw_relic, relic_screen_center

        clear_frame()
        self.art.draw(camera, self.height, now)
        relic_center = None
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
        if not travel.effect.draw(player, camera, now, None):
            player.draw(camera, **health.player_draw_options(now))
        travel.draw_marks(player, camera, relic_center, now)
        health.draw_hit(camera, now)
        if show_hitboxes:
            for left, bottom, right, top in self.terrain:
                x, y = camera.world_to_screen(left, bottom)
                x2, y2 = camera.world_to_screen(right, top)
                if x2 >= 0 and x <= self.width and y2 >= 0 and y <= self.height:
                    pico.draw_rectangle(round(x), round(y), round(x2), round(y2), 108, 160, 176)
            player.draw_hitbox(camera)
        if self.at_marker(player):
            self.font.draw(18, 23, "E 문양 조사", (218, 230, 237))
        return relic_center
