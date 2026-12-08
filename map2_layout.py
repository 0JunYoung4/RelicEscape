"""Validated, texture-free layout data for the second map's ascent."""

from copy import deepcopy
from math import degrees, isfinite
from pathlib import Path

from launcher import MAX_ELEVATION
from player import STANDING_HITBOX_HEIGHT, STANDING_HITBOX_WIDTH
from section_layout import collision_bounds, load, terrain


PATH = Path(__file__).resolve().parent / "data/sections/map2-ascent.json"
H = STANDING_HITBOX_HEIGHT
SECTION_ID = "map2-ascent"
MIDGROUND_ASSETS = ("broken-arch", "broken-pillar", "collapsed-arch")
CITY_MIDGROUND_ASSETS = ("facade", "tower")
MIDGROUND_AIR_COLOR = (30, 65, 76)
PLATFORM_FORMS = ("balcony", "step", "gallery", "gallery-band", "gallery-broken")
PLATFORM_SUPPORT_ASSETS = ("wall-bracket", "broken-corbels", "gallery-arches", "broken-spring", "broken-piers")
EXTERIOR_ROOF_DEFAULTS = {
    "width": 800, "height": 416, "tint": [192, 207, 216],
}
FACADE_WALL_DEFAULTS = {
    "pilaster_width": 78, "projection": 14, "moldings": [], "windows": [], "foundation": None,
}
FACADE_SHADOW_OFFSET = 8
DEFAULTS = {
    "crossbow": {"angle_degrees": 50.0, "facing": 1},
    "rail": {"carriage_size": [72, 63]},
    "pit": {"bottom": -420.0, "recovery_y": -70.0},
    "camera_settings": {"zoom": .5, "foot_line": .22, "rise_line": .44,
                        "fall_line": .16, "response": 10.0},
}


def _require(condition, label, message):
    if not condition:
        raise ValueError(f"{SECTION_ID}.{label}: {message}")


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _vector(value, label, length=2):
    _require(isinstance(value, (list, tuple)) and len(value) == length
             and all(_number(item) for item in value), label,
             f"유한한 숫자 {length}개가 필요합니다.")
    return value


def _rectangle(value, label):
    values = _vector(value, label, 4)
    _require(values[2] > 0 and values[3] > 0, label, "폭과 높이는 양수여야 합니다.")
    return values


def _bounds(value, label):
    values = _vector(value, label, 4)
    _require(values[2] > values[0] and values[3] > values[1], label,
             "오른쪽/위쪽 경계는 왼쪽/아래쪽보다 커야 합니다.")
    return values


def _validate_facade_architecture(settings, objects, corridor, markers):
    """Validate render-only relief while keeping the original contact faces readable."""
    label = "facade_architecture"
    _require(isinstance(settings, dict), label, "객체가 필요합니다.")
    walls = settings.get("walls", {})
    _require(isinstance(walls, dict), label + ".walls", "외벽별 설정 객체가 필요합니다.")
    result = {}
    laser = next((item["bounds"] for item in markers if item.get("id") == "upper-laser"), None)
    for name, properties in walls.items():
        field = label + ".walls." + name
        obj = objects.get(name, {})
        _require(obj.get("role") == "wall", field, "기존 외벽 ID가 필요합니다.")
        left, bottom, right, top = collision_bounds(obj)
        _require(right <= corridor[0] or left >= corridor[1], field, "통로 바깥 외벽이 필요합니다.")
        _require(isinstance(properties, dict), field, "객체가 필요합니다.")
        properties = {**deepcopy(FACADE_WALL_DEFAULTS), **properties}
        width, projection = properties["pilaster_width"], properties["projection"]
        _require(_number(width) and 0 < width <= right - left,
                 field + ".pilaster_width", "기둥 폭은 기존 벽의 폭 안에 있어야 합니다.")
        _require(_number(projection) and 0 <= projection <= STANDING_HITBOX_WIDTH / 2,
                 field + ".projection", "장식 돌출은 주인공 폭의 절반 이하여야 합니다.")
        _require(isinstance(properties["moldings"], list), field + ".moldings", "배열이 필요합니다.")
        for index, band in enumerate(properties["moldings"]):
            part = f"{field}.moldings[{index}]"
            _require(isinstance(band, dict), part, "객체가 필요합니다.")
            _require(all(_number(band.get(key)) and band[key] > 0
                         for key in ("y", "width", "depth", "support_depth")), part, "유한한 양수 규격이 필요합니다.")
            _require(bottom <= band["y"] - band["depth"] - band["support_depth"] < band["y"] <= top,
                     part, "몰딩과 받침은 해당 외벽 높이 안에 있어야 합니다.")
            _require(band["width"] >= width, part + ".width", "몰딩은 기둥보다 넓어야 합니다.")
            if left >= corridor[1] and laser is not None and projection:
                low = band["y"] - band["depth"] - band["support_depth"] - FACADE_SHADOW_OFFSET
                _require(band["y"] <= laser[1] or low >= laser[3], part,
                         "레이저 발사면 높이에는 통로 쪽 장식을 돌출하지 않습니다.")
        _require(isinstance(properties["windows"], list), field + ".windows", "배열이 필요합니다.")
        for index, window in enumerate(properties["windows"]):
            part = f"{field}.windows[{index}]"
            _require(isinstance(window, dict) and all(_number(window.get(key)) and window[key] > 0
                     for key in ("y", "width", "height", "inset")), part, "유한한 양수 규격이 필요합니다.")
            _require(window["width"] / 2 <= window["inset"] <= right - left - window["width"] / 2
                     and bottom <= window["y"] - window["height"] / 2
                     and window["y"] + window["height"] / 2 <= top,
                     part, "창은 기존 외벽 안에 후퇴해서 배치해야 합니다.")
        foundation = properties["foundation"]
        if foundation is not None:
            _require(isinstance(foundation, dict) and all(_number(foundation.get(key)) and foundation[key] > 0
                     for key in ("width", "depth")), field + ".foundation", "양수 규격이 필요합니다.")
        result[name] = properties
    return {"walls": result}


def _validate_midground(settings, entry_origin, *, label, assets):
    _require(isinstance(settings, dict), label, "객체가 필요합니다.")
    settings = {"anchor": entry_origin, "parallax": [.60, .60], "placements": [],
                "air_color": list(MIDGROUND_AIR_COLOR), "air_mix": 0, **settings}
    _vector(settings["anchor"], label + ".anchor")
    parallax = _vector(settings["parallax"], label + ".parallax")
    _require(all(0 <= factor <= 1 for factor in parallax), label + ".parallax", "0~1 범위가 필요합니다.")
    air_color = _vector(settings["air_color"], label + ".air_color", 3)
    _require(all(type(value) is int and 0 <= value <= 255 for value in air_color),
             label + ".air_color", "RGB 0~255 정수가 필요합니다.")
    _require(_number(settings["air_mix"]) and 0 <= settings["air_mix"] <= 1,
             label + ".air_mix", "0~1 범위가 필요합니다.")
    placements = settings["placements"]
    _require(isinstance(placements, list), label + ".placements", "배열이 필요합니다.")
    validated = []
    for index, placement in enumerate(placements):
        field = f"{label}.placements[{index}]"
        _require(isinstance(placement, dict), field, "객체가 필요합니다.")
        placement = {"tint": [255, 255, 255], "opacity": 255, "mirror": False, **placement}
        _require(placement.get("asset") in assets, field + ".asset", "등록된 중경 이미지가 필요합니다.")
        _vector(placement.get("position"), field + ".position")
        width = placement.get("width")
        _require(_number(width) and width > 0, field + ".width", "양수가 필요합니다.")
        tint = _vector(placement["tint"], field + ".tint", 3)
        _require(all(type(value) is int and 0 <= value <= 255 for value in tint),
                 field + ".tint", "RGB 0~255 정수가 필요합니다.")
        opacity = placement["opacity"]
        _require(type(opacity) is int and 0 <= opacity <= 255, field + ".opacity", "0~255 정수가 필요합니다.")
        _require(type(placement["mirror"]) is bool, field + ".mirror", "참 또는 거짓이 필요합니다.")
        validated.append(placement)
    settings["placements"] = validated
    return settings


def _validate_platform_art(placements, objects):
    _require(isinstance(placements, dict), "platform_art", "객체가 필요합니다.")
    for name, placement in placements.items():
        label = f"platform_art.{name}"
        _require(name in objects and objects[name].get("role") in ("floor", "platform"),
                 label, "현재 존재하는 바닥 또는 발판 ID가 필요합니다.")
        _require(isinstance(placement, dict) and placement.get("form") in PLATFORM_FORMS,
                 label + ".form", "등록된 발판 형태가 필요합니다.")
        _require(type(placement.get("mirror", False)) is bool,
                 label + ".mirror", "참 또는 거짓이 필요합니다.")
        support = placement.get("support")
        if support is None:
            continue
        _require(isinstance(support, dict) and support.get("asset") in PLATFORM_SUPPORT_ASSETS,
                 label + ".support.asset", "등록된 받침 이미지가 필요합니다.")
        left, right = _vector(support.get("span"), label + ".support.span")
        _require(0 <= left < right <= 1, label + ".support.span", "발판 폭 내의 비율이 필요합니다.")
        depth = support.get("depth")
        _require(_number(depth) and depth > 0, label + ".support.depth", "양수가 필요합니다.")
        collar = support.get("collar", False)
        _require(type(collar) is bool and (not collar or "wall" in support),
                 label + ".support.collar", "벽에 이어진 받침에만 띠를 배치할 수 있습니다.")
        if "wall" in support:
            field = label + ".support.wall"
            wall_name = support["wall"]
            _require(isinstance(wall_name, str) and wall_name in objects
                     and objects[wall_name].get("role") == "wall", field, "기존 벽 ID가 필요합니다.")
            wall_left, wall_bottom, wall_right, wall_top = collision_bounds(objects[wall_name])
            slab_left, slab_bottom, slab_right, _ = collision_bounds(objects[name])
            mirrored = placement.get("mirror", False)
            gap = slab_left - wall_right if mirrored else wall_left - slab_right
            _require(wall_bottom <= slab_bottom <= wall_top and 0 <= gap <= STANDING_HITBOX_WIDTH / 2
                     and (left == 0 if mirrored else right == 1),
                     field, "발판 아래의 가까운 벽면까지 받침을 이어야 합니다.")
    return placements


def _validate_exterior_roof(settings, objects, corridor):
    """Attach a decorative roof to the actual top of the right-hand building."""
    if settings is None:
        return None
    label = "exterior_roof"
    _require(isinstance(settings, dict), label, "객체가 필요합니다.")
    settings = {**deepcopy(EXTERIOR_ROOF_DEFAULTS), **settings}
    wall_name = settings.get("wall")
    _require(isinstance(wall_name, str), label + ".wall", "기존 외벽 ID가 필요합니다.")
    wall = objects.get(wall_name, {})
    _require(wall.get("role") == "wall", label + ".wall", "기존 외벽 ID가 필요합니다.")
    left, _, _, _ = collision_bounds(wall)
    _require(left >= corridor[1], label + ".wall", "통로 오른쪽 외벽이 필요합니다.")
    for key in ("width", "height"):
        _require(_number(settings[key]) and settings[key] > 0, label + "." + key, "양수가 필요합니다.")
    tint = _vector(settings["tint"], label + ".tint", 3)
    _require(all(type(value) is int and 0 <= value <= 255 for value in tint),
             label + ".tint", "RGB 0~255 정수가 필요합니다.")
    return settings


def validate_ascent(section):
    """Validate gameplay metadata after the shared section format is checked."""
    _require(section.get("id") == SECTION_ID, "id", "상승로 구간 ID가 필요합니다.")
    objects = {item["id"]: item for item in section["objects"]}
    _require(objects and all(item["type"] == "solid" and item["resource"] is None
                            for item in objects.values()), "objects",
             "상승로의 지형은 solid 충돌로 정의하며 미술은 별도로 렌더링합니다.")
    section["platform_art"] = _validate_platform_art(section.get("platform_art", {}), objects)
    for key, defaults in DEFAULTS.items():
        _require(isinstance(section.get(key, {}), dict), key, "객체가 필요합니다.")
        section[key] = {**deepcopy(defaults), **section.get(key, {})}
    crossbow = section["crossbow"]
    _vector(crossbow.get("position"), "crossbow.position")
    _require(_number(crossbow["angle_degrees"])
             and 0 <= crossbow["angle_degrees"] <= degrees(MAX_ELEVATION),
             "crossbow.angle_degrees", "기존 석궁의 조준 가능 각도 범위가 필요합니다.")
    _require(type(crossbow["facing"]) is int and crossbow["facing"] in (-1, 1),
             "crossbow.facing", "방향은 -1 또는 1입니다.")
    rail = section["rail"]
    start = _vector(rail.get("start"), "rail.start")
    end = _vector(rail.get("end"), "rail.end")
    _require(start != end, "rail.end", "시작점과 끝점이 달라야 합니다.")
    _require(all(value > 0 for value in _vector(rail.get("carriage_size", [72, 63]),
                                               "rail.carriage_size")),
             "rail.carriage_size", "폭과 높이는 양수여야 합니다.")
    for key in ("start_platform", "end_platform"):
        _require(rail.get(key) in objects, "rail." + key, "존재하는 발판 ID가 필요합니다.")
    pit = section["pit"]
    _require(all(_number(pit[key]) for key in ("bottom", "recovery_y"))
             and pit["bottom"] < pit["recovery_y"] < section["spawn"][1],
             "pit.recovery_y", "지하 바닥과 시작 바닥 사이의 복귀 높이가 필요합니다.")
    camera = section["camera_settings"]
    _rectangle(camera.get("bounds"), "camera_settings.bounds")
    _require(_number(camera["zoom"]) and 0 < camera["zoom"] <= 4,
             "camera_settings.zoom", "0 초과 4 이하 배율이 필요합니다.")
    _require(all(_number(camera[key]) for key in ("fall_line", "foot_line", "rise_line"))
             and 0 < camera["fall_line"] < camera["foot_line"] < camera["rise_line"] < 1,
             "camera_settings", "0 < fall < foot < rise < 1 순서가 필요합니다.")
    _require(_number(camera["response"]) and camera["response"] > 0,
             "camera_settings.response", "양수가 필요합니다.")
    section["lower_midground"] = _validate_midground(
        section.get("lower_midground", {}), camera["bounds"][:2],
        label="lower_midground", assets=MIDGROUND_ASSETS)
    section["city_midground"] = _validate_midground(
        section.get("city_midground", {}), camera["bounds"][:2],
        label="city_midground", assets=CITY_MIDGROUND_ASSETS)
    face_width = section.setdefault("wall_face_width", H * .5)
    _require(_number(face_width) and face_width > 0, "wall_face_width", "양수가 필요합니다.")
    corridor = _vector(section.setdefault("corridor", [0, H * 8]), "corridor")
    outer = section["bounds"]
    _require(outer[0] <= corridor[0] < corridor[1] <= outer[0] + outer[2],
             "corridor", "통로의 좌우 경계는 구간 범위 안에서 증가해야 합니다.")
    section["exterior_roof"] = _validate_exterior_roof(section.get("exterior_roof"), objects, corridor)
    wall_details = section.setdefault("shaft_wall_details", {})
    _require(isinstance(wall_details, dict), "shaft_wall_details", "객체가 필요합니다.")
    for name, details in wall_details.items():
        label = f"shaft_wall_details.{name}"
        wall = objects.get(name, {})
        _require(wall.get("role") == "wall", label, "정상적인 외벽 ID가 필요합니다.")
        left, bottom, right, top = collision_bounds(wall)
        _require((right <= corridor[0] or left >= corridor[1]) and isinstance(details, dict),
                 label, "통로 바깥 벽에만 배치할 수 있습니다.")
        _require(type(details.get("foot", False)) is bool, label + ".foot", "참 또는 거짓이 필요합니다.")
        fractures = details.get("fractures", [])
        _require(isinstance(fractures, list), label + ".fractures", "배열이 필요합니다.")
        for fracture in fractures:
            x1, y1, x2, y2 = _bounds(fracture, label + ".fractures")
            _require(left <= x1 < x2 <= right and bottom <= y1 < y2 <= top,
                     label + ".fractures", "파손 장식은 외벽의 충돌 면 안에 있어야 합니다.")
    for key in ("checkpoint", "boss_door", "entry_return"):
        _require(isinstance(section.get(key), dict), key, "객체가 필요합니다.")
        _bounds(section[key].get("bounds"), key + ".bounds")
    _vector(section["checkpoint"].get("spawn"), "checkpoint.spawn", 3)
    _require(section["checkpoint"].get("platform") in objects,
             "checkpoint.platform", "존재하는 발판 ID가 필요합니다.")
    _require(section["boss_door"].get("implemented") is False,
             "boss_door.implemented", "보스방은 1단계 범위에 포함하지 않습니다.")
    gate = section.get("relic_gate")
    _require(isinstance(gate, dict), "relic_gate", "객체가 필요합니다.")
    for key in ("bounds", "anchor_bounds", "chamber_bounds", "device_bounds", "recovery_bounds"):
        _bounds(gate.get(key), "relic_gate." + key)
    x, y, crouch = _vector(gate.get("recovery_spawn"), "relic_gate.recovery_spawn", 3)
    dock = collision_bounds(objects[rail["end_platform"]])
    _require(dock[0] < x < dock[2] and y == dock[3] and crouch == 0,
             "relic_gate.recovery_spawn", "레일 하차대 위의 안전한 위치가 필요합니다.")
    anchor = gate["anchor_bounds"]
    _require(dock[0] <= anchor[0] <= x < anchor[2] <= dock[2] and anchor[1] <= y < anchor[3],
             "relic_gate.anchor_bounds", "하차대의 유물 설치 범위에 복구 위치가 필요합니다.")
    markers = section.get("markers", [])
    _require(isinstance(markers, list), "markers", "배열이 필요합니다.")
    marker_ids = set()
    for marker in markers:
        _require(isinstance(marker, dict), "markers", "표식 객체가 필요합니다.")
        label = "marker " + str(marker.get("id", ""))
        _require(isinstance(marker.get("id"), str) and marker["id"]
                 and marker["id"] not in marker_ids, label, "중복 없는 ID가 필요합니다.")
        marker_ids.add(marker["id"])
        _require(marker.get("kind") in ("blade", "laser"),
                 label + ".kind", "blade 또는 laser가 필요합니다.")
        _bounds(marker.get("bounds"), label + ".bounds")
        implemented = marker.get("implemented")
        upper_laser = marker["id"] == "upper-laser" and marker["kind"] == "laser"
        _require(type(implemented) is bool and (not implemented or upper_laser),
                 label + ".implemented", "상단 레이저만 작동할 수 있습니다.")
        if marker["kind"] == "laser":
            _require(marker.get("cover") in objects, label + ".cover", "엄폐벽 ID가 필요합니다.")
            _require(marker.get("facing") in (-1, 1), label + ".facing", "방향은 -1 또는 1입니다.")
            timing = marker.get("timing", {})
            _require(isinstance(timing, dict)
                     and all(_number(timing.get(key)) and timing[key] > 0
                             for key in ("warning", "active", "off")),
                     label + ".timing", "예고·활성·휴지 시간은 양수여야 합니다.")
            if upper_laser:
                left, bottom, right, top = marker["bounds"]
                x1, y1, x2, y2 = collision_bounds(objects[marker["cover"]])
                _require(marker["facing"] == -1 and left < x1 < x2 < right and bottom < y1 < top <= y2,
                         label, "레이저는 엄폐벽 아래 틈을 비추고 윗면을 넘지 않아야 합니다.")
                damage = marker.setdefault("damage", 20)
                _require(type(damage) is int and damage > 0,
                         label + ".damage", "피해량은 양의 정수여야 합니다.")
                recovery = marker.setdefault("recovery_platforms", [])
                _require(isinstance(recovery, list)
                         and all(isinstance(name, str) and objects.get(name, {}).get("role") in ("floor", "platform")
                                 for name in recovery),
                         label + ".recovery_platforms", "실제 복귀 발판의 ID가 필요합니다.")
                for name in recovery:
                    landing_left, _, landing_right, landing_top = collision_bounds(objects[name])
                    _require(landing_right - landing_left >= STANDING_HITBOX_WIDTH
                             and landing_top + STANDING_HITBOX_HEIGHT <= bottom,
                             label + ".recovery_platforms", "발사 범위 아래 안전한 착지면이 필요합니다.")
    _require(any(marker["id"] == "upper-laser" and marker["kind"] == "laser" for marker in markers),
             "markers", "상단 레이저 설정이 필요합니다.")
    gallery = section.get("cover_gallery")
    if gallery is not None:
        laser = next(marker for marker in markers if marker["id"] == "upper-laser")
        _require(isinstance(gallery, dict) and gallery.get("wall") == laser["cover"]
                 and objects[laser["cover"]].get("role") == "wall",
                 "cover_gallery.wall", "상단 레이저의 엄폐벽 ID가 필요합니다.")
        reach, depth = _vector(gallery.get("overhang"), "cover_gallery.overhang")
        _, bottom, right, top = collision_bounds(objects[gallery["wall"]])
        _require(0 < reach < laser["bounds"][2] - right and 0 < depth < top - bottom,
                 "cover_gallery.overhang", "오른쪽 발사대와 세로 엄폐면에 여유를 남겨야 합니다.")
    gallery_wall = gallery["wall"] if gallery is not None else None
    legacy_platforms = section.setdefault("legacy_platform_bounds", {})
    _require(isinstance(legacy_platforms, dict), "legacy_platform_bounds", "객체가 필요합니다.")
    for name, boxes in legacy_platforms.items():
        label = f"legacy_platform_bounds.{name}"
        role = objects.get(name, {}).get("role")
        _require(role in ("floor", "platform") or (role == "wall" and name == gallery_wall),
                 label, "현재 존재하는 착지 지형 ID가 필요합니다.")
        _require(isinstance(boxes, (list, tuple)) and boxes, label, "이전 발판 경계가 필요합니다.")
        if len(boxes) == 4 and all(_number(value) for value in boxes):
            boxes = [boxes]
        legacy_platforms[name] = [_bounds(bounds, f"{label}[{index}]")
                                  for index, bounds in enumerate(boxes)]
    supports = section.get("platform_supports", [])
    _require(isinstance(supports, list), "platform_supports", "배열이 필요합니다.")
    for support in supports:
        _require(isinstance(support, dict) and support.get("platform") in objects,
                 "platform_supports.platform", "존재하는 발판 ID가 필요합니다.")
        _bounds(support.get("bounds"), "platform_supports.bounds")
    palette = section.get("render_palette")
    _require(isinstance(palette, dict) and palette, "render_palette", "색상표가 필요합니다.")
    _require(set(("background", "wall", "wall_core", "platform", "edge", "support", "blade",
                  "laser", "checkpoint", "door")).issubset(palette), "render_palette",
             "블록아웃 렌더링에 필요한 색상을 모두 지정해 주세요.")
    for key, value in palette.items():
        _vector(value, "render_palette." + key, 3)
        _require(all(type(item) is int and 0 <= item <= 255 for item in value),
                 "render_palette." + key, "RGB 0~255 정수가 필요합니다.")
    route = section.get("route", [])
    _require(isinstance(route, list) and all(item in objects for item in route),
             "route", "실제 지형 ID의 순서가 필요합니다.")
    section["facade_architecture"] = _validate_facade_architecture(
        section.get("facade_architecture", {}), objects, corridor, markers)
    return section


def load_ascent(path=PATH):
    document = load(path)
    candidates = [section for section in document["sections"] if section["id"] == SECTION_ID]
    _require(len(candidates) == 1, "sections", "상승로 구간 하나가 필요합니다.")
    return validate_ascent(candidates[0])


def cover_gallery_overhang(section):
    """The gallery's horizontal arm shares the pier's top and right-hand joint."""
    gallery = section.get("cover_gallery")
    if gallery is None:
        return None
    wall = next(obj for obj in section["objects"] if obj["id"] == gallery["wall"])
    _, _, right, top = collision_bounds(wall)
    reach, depth = gallery["overhang"]
    return right, top - depth, right + reach, top


SECTION = load_ascent()
TERRAIN = terrain({"sections": [SECTION]})
_GALLERY_ARM = cover_gallery_overhang(SECTION)
if _GALLERY_ARM is not None:
    TERRAIN = (*TERRAIN, _GALLERY_ARM)
