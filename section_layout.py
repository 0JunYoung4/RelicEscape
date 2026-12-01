"""Versioned section layouts, independent of the SDL canvas and game state."""

import json
import os
import re
from copy import deepcopy
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "sections"
SEED = DATA / "bridge.json"
WORKSPACE = DATA / "workspace.json"
DRAFT_EXAMPLE = DATA / "bridge-draft.json"
LAYERS = ("background", "play", "foreground")
ORIGIN_CAMERA = (-23, -315)
TEST_WORLD_RIGHT = 2720
TEST_GROUND = -600
RUNTIME_LINKS = frozenset({"runtime:b1-cleared"})
ASSETS = ROOT / "assets"
ROUTE_A = "terrain/lower-route-a-wall-v1/"
FORTRESS = "concepts/map2-fortress-bridge-v1/"

# Source rectangles are in PNG pixels from the upper left. Fades are fractions
# of the placed image width. The gate's front jamb is derived from the same crop.
RESOURCES = {
    "recess": (ROUTE_A + "recess.png", None, (137, 179, 189), 255, None),
    "cave-wall": (ROUTE_A + "wall-depth.png", (40, 32, 1260, 710), (173, 201, 198), 255, (1, 540 / 1105)),
    "bridge-corridor-wall": (FORTRESS + "bridge-corridor-wall-v1.png", (0, 0, 1418, 887), (172, 194, 208), 255, (0, .12)),
    "bridge-corridor-ceiling": (FORTRESS + "bridge-corridor-ceiling-v1.png", (0, 0, 2172, 300), (163, 187, 199), 255, (0, .10)),
    "bridge-window-wall": (FORTRESS + "bridge-window-wall-v1.png", None, (181, 209, 227), 255, (0, .18)),
    "bridge-window-bay": (FORTRESS + "bridge-window-bay-v1.png", None, (148, 174, 196), 255, None),
    "bridge-window-bay-mirror": (FORTRESS + "bridge-window-bay-v1.png", (1122, 0, 0, 1402), (148, 174, 196), 255, None),
    "bridge-window-outside": (FORTRESS + "bridge-window-cavern-v1.png", None, (155, 184, 204), 255, None),
    "bridge-corridor-entry": (FORTRESS + "bridge-corridor-wall-v1.png", (0, 0, 550, 887), (172, 194, 208), 255, (0, .20)),
    "mint-light": ("terrain/lower-route-art-v2/mint-light.png", None, (112, 171, 183), 70, None),
    "fortress-rear-wall": (FORTRESS + "temple-rear-wall-v1.png", None, (144, 179, 195), 255, None),
    "fortress-gate": (FORTRESS + "temple-entrance-v3.png", (13, 43, 1092, 1310), (225, 238, 245), 255, None),
    "stone-footing": (ROUTE_A + "wall-depth.png", (430, 266, 946, 705), (118, 134, 148), 255, None),
    "fortress-abutment": (FORTRESS + "temple-bridge-abutment-v1.png", (0, 66, 1774, 881), (167, 197, 210), 255, None),
    "bridge-deck": (FORTRESS + "bridge-deck.png", (697, 315, 1567, 511), (195, 218, 222), 255, None),
    "bridge-deck-long": (FORTRESS + "bridge-deck.png", (130, 315, 1855, 511), (195, 218, 222), 255, None),
    "bridge-deck-approach": (FORTRESS + "bridge-deck.png", (130, 315, 1713, 511), (195, 218, 222), 255, None),
    "bridge-deck-extension": (FORTRESS + "bridge-deck.png", (262, 315, 1855, 511), (195, 218, 222), 255, None),
    "bridge-deck-before-gate": (FORTRESS + "bridge-deck.png", (262, 315, 1594, 511), (195, 218, 222), 255, None),
    "bridge-deck-middle": (FORTRESS + "bridge-deck.png", (262, 315, 1713, 511), (195, 218, 222), 255, None),
    "bridge-fortress-join": (FORTRESS + "bridge-fortress-join-v1.png", (352, 47, 1774, 887), (210, 222, 231), 255, None),
    "bridge-end-pier": (FORTRESS + "bridge-deck.png", (1855, 350, 1910, 511), (195, 218, 222), 255, None),
    "threshold": (FORTRESS + "bridge-deck.png", (1614, 315, 2065, 350), (173, 192, 202), 255, None),
    "moss-rock": ("terrain/green-cavern-platform-thick-v2.png", (1570, 176, 2172, 660), (173, 201, 198), 255, None),
    "bridge-join": (FORTRESS + "map1-bridge-join-v2.png", (14, 171, 1391, 795), (173, 201, 208), 255, None),
    "hall-backwall": (FORTRESS + "map2-a-hall-backwall-v1.png", None, (223, 239, 255), 255, (0, .12)),
    "hall-vestibule": (FORTRESS + "map2-a-vestibule-v1.png", (8, 20, 1030, 1423), (175, 197, 218), 255, None),
    "hall-pillar-shadow": (FORTRESS + "map2-a-hall-pillar-v1.png", (88, 63, 637, 2101), (103, 127, 158), 255, None),
    "hall-pillar": (FORTRESS + "map2-a-hall-pillar-v1.png", (88, 63, 637, 2101), (157, 178, 207), 255, None),
    "hall-pillar-lit": (FORTRESS + "map2-a-hall-pillar-v1.png", (88, 63, 637, 2101), (193, 213, 240), 255, None),
    "hall-floor": (FORTRESS + "bridge-deck.png", (130, 315, 1855, 350), (159, 184, 214), 255, None),
    "hall-footing": (ROUTE_A + "wall-depth.png", (555, 397, 900, 708), (70, 86, 112), 255, None),
    "near-leaves": ("terrain/moss-grotto-floor-decor/near-shadow-rounded-leaves.png", None, (63, 95, 102), 226, None),
}
DEVICE = {
    "id": "bridge-seal", "type": "device", "resource": "bridge-seal",
    "position": [340, 0], "size": [60, 550], "anchor": [0, 0], "parallax": [1, 1],
    "layer": "play", "order": 90, "collision": {"offset": [0, 0], "size": [60, 550]},
    "links": {"open_when": "runtime:b1-cleared"}, "locked": True,
}
OBJECT_FIELDS = frozenset(DEVICE)
ID_PATTERN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")


def _check(condition, path, message):
    if not condition:
        raise ValueError(f"{path}: {message}")


def _number(value):
    return type(value) in (int, float) and -100_000 <= value <= 100_000 and isfinite(value)


def _vector(value, path, count=2):
    _check(isinstance(value, list) and len(value) == count and all(map(_number, value)),
           path, f"-100000~100000 사이 숫자 {count}개가 필요합니다.")
    return value


def _id(value, path):
    _check(isinstance(value, str) and ID_PATTERN.fullmatch(value), path, "올바른 ID를 입력해 주세요.")
    return value


def validate(document, *, base=None):
    """Validate a workspace or a same-format draft against its destination."""
    _check(isinstance(document, dict), "file", "JSON 객체가 필요합니다.")
    _check(type(document.get("version")) is int and document["version"] == 1, "version", "버전 1을 사용해 주세요.")
    kind = "draft" if base is not None else "workspace"
    _check(document.get("kind") == kind, "kind", f"{kind} 형식이 필요합니다.")
    editor = document.get("editor", {})
    _check(isinstance(editor, dict), "editor", "객체가 필요합니다.")
    for key in ("hidden_layers", "locked_layers"):
        values = editor.get(key, [])
        _check(isinstance(values, list) and all(layer in LAYERS for layer in values)
               and len(set(values)) == len(values), f"editor.{key}", "중복되지 않는 레이어 이름이 필요합니다.")
    sections = document.get("sections")
    _check(isinstance(sections, list) and sections, "sections", "하나 이상의 구간이 필요합니다.")
    section_ids = set()
    object_ids = set()
    links = []
    owners = {obj["id"]: section["id"] for section, obj in placements(base)} if base is not None else {}
    base_sections = {section["id"] for section in base["sections"]} if base is not None else set()
    for index, section in enumerate(sections):
        path = f"sections[{index}]"
        _check(isinstance(section, dict), path, "구간 데이터가 필요합니다.")
        section_id = _id(section.get("id"), path + ".id")
        path = f"section {section_id}"
        _check(section_id not in section_ids, path, "중복된 구간 ID입니다.")
        section_ids.add(section_id)
        _check(base is None or section_id in base_sections, path, "현재 작업에 없는 구간입니다.")
        name = section.get("name")
        _check(isinstance(name, str) and 0 < len(name.strip()) <= 80, path + ".name", "버전 1을 사용해 주세요.–80 characters")
        bounds = _vector(section.get("bounds"), path + ".bounds", 4)
        _check(bounds[2] > 0 and bounds[3] > 0, path + ".bounds", "폭과 높이는 양수여야 합니다.")
        _vector(section.get("spawn"), path + ".spawn")
        if "return_spawn" in section:
            return_spawn = _vector(section["return_spawn"], path + ".return_spawn")
            _check(bounds[0] <= return_spawn[0] <= bounds[0] + bounds[2]
                   and bounds[1] <= return_spawn[1] <= bounds[1] + bounds[3],
                   path + ".return_spawn", "귀환 시작점은 구간 범위 안에 배치해 주세요.")
        if "camera" in section:
            camera = _vector(section["camera"], path + ".camera", 3)
            _check(0 < camera[2] <= 4, path + ".camera", "카메라 배율은 0 초과 4 이하여야 합니다.")
        lights = section.get("exit_lights", [])
        _check(isinstance(lights, list), path + ".exit_lights", "출구 조명 배열이 필요합니다.")
        for light in lights:
            label = path + ".exit_lights"
            _check(isinstance(light, dict) and light.get("layer") in ("background", "play"),
                   label, "background 또는 play 조명 정보가 필요합니다.")
            _vector(light.get("center"), label + ".center")
            _check(all(value > 0 for value in _vector(light.get("radius"), label + ".radius")),
                   label + ".radius", "양수 반경이 필요합니다.")
            angle = light.get("angle", 0)
            _check(_number(angle) and -180 <= angle <= 180, label + ".angle", "-180~180도 사이 각도가 필요합니다.")
            color = _vector(light.get("color"), label + ".color", 3)
            _check(all(type(value) is int and 0 <= value <= 255 for value in color), label + ".color", "RGB 0~255 정수가 필요합니다.")
            opacity = light.get("opacity")
            _check(type(opacity) is int and 0 <= opacity <= 255, label + ".opacity", "0~255 정수가 필요합니다.")
        if "roof" in section:
            roof = section["roof"]
            _check(isinstance(roof, list) and len(roof) >= 2, path + ".roof", "두 개 이상의 천장 경계점이 필요합니다.")
            for point in roof:
                _vector(point, path + ".roof")
            _check(all(a[0] < b[0] for a, b in zip(roof, roof[1:])), path + ".roof", "천장 경계점은 왼쪽부터 순서대로 배치해 주세요.")
        _check(type(section.get("locked")) is bool, path + ".locked", "true 또는 false 값이 필요합니다.")
        objects = section.get("objects")
        _check(isinstance(objects, list), path + ".objects", "배열이 필요합니다.")
        for index, obj in enumerate(objects):
            _check(isinstance(obj, dict), f"{path}.objects[{index}]", "객체가 필요합니다.")
            object_id = _id(obj.get("id"), f"{path}.objects[{index}].id")
            label = f"{path} / {object_id}"
            _check(object_id not in object_ids, label, "중복된 오브젝트 ID입니다.")
            object_ids.add(object_id)
            _check(owners.get(object_id, section_id) == section_id, label, "다른 구간에 속한 오브젝트 ID입니다.")
            _validate_object(obj, section_id, label)
            links.extend((f"{label}.links.{key}", target) for key, target in obj["links"].items())
        if base is not None:
            remove = section.get("remove", [])
            _check(isinstance(remove, list), path + ".remove", "ID 배열이 필요합니다.")
            for target in remove:
                _id(target, path + ".remove")
                _check(owners.get(target) == section_id, path + ".remove", f"{target}은 이 구간에 속하지 않습니다.")
            _check(len(remove) == len(set(remove)), path + ".remove", "중복된 ID입니다.")
            _check(not set(remove).intersection(obj["id"] for obj in objects),
                   path + ".remove", "같은 ID를 수정하면서 삭제할 수 없습니다.")
    for path, target in links:
        _check(isinstance(target, str) and (target in object_ids or target in owners or target in RUNTIME_LINKS),
               path, f"연결 대상 {target!r}이 없습니다.")
    return document


def _validate_object(obj, section_id, path):
    for field in sorted(OBJECT_FIELDS):
        _check(field in obj, path + "." + field, "필수 필드입니다.")
    kind, resource = obj["type"], obj["resource"]
    _check(kind in ("sprite", "solid", "device"), path + ".type", "sprite, solid, 읽기 전용 device만 지원합니다.")
    if kind == "device":
        _check(section_id == "bridge" and all(obj[key] == value for key, value in DEVICE.items()),
               path, "bridge-seal은 게임에서 관리하며 기존 설정을 유지해야 합니다.")
        return
    if resource is None:
        _check(kind == "solid", path + ".resource", "sprite에는 이미지가 필요합니다.")
    else:
        _check(isinstance(resource, str) and resource in RESOURCES, path + ".resource", f"등록된 리소스에 {resource!r}이 없습니다.")
        _check((ASSETS / RESOURCES[resource][0]).is_file(), path + ".resource", f"{resource}의 리소스 파일이 없습니다.")
    _vector(obj["position"], path + ".position")
    _check(all(value > 0 for value in _vector(obj["size"], path + ".size")), path + ".size", "양수여야 합니다.")
    _check(all(0 <= value <= 1 for value in _vector(obj["anchor"], path + ".anchor")), path + ".anchor", "0~1 사이 값이 필요합니다.")
    _check(all(0 <= value <= 2 for value in _vector(obj["parallax"], path + ".parallax")),
           path + ".parallax", "0~2 사이 값이 필요합니다.")
    _check(obj["layer"] in LAYERS, path + ".layer", "등록되지 않은 레이어입니다.")
    _check(type(obj["order"]) is int and _number(obj["order"]), path + ".order", "정수가 필요합니다.")
    _check(type(obj["locked"]) is bool, path + ".locked", "true 또는 false 값이 필요합니다.")
    _check(isinstance(obj["links"], dict), path + ".links", "연결 이름과 대상 ID가 필요합니다.")
    collision = obj["collision"]
    if kind == "solid":
        _check(obj["layer"] == "play" and obj["parallax"] == [1, 1], path, "solid에는 play 레이어와 parallax [1, 1]이 필요합니다.")
        _check(isinstance(collision, dict), path + ".collision", "solid에는 충돌 사각형이 필요합니다.")
        _vector(collision.get("offset"), path + ".collision.offset")
        _check(all(value > 0 for value in _vector(collision.get("size"), path + ".collision.size")),
               path + ".collision.size", "양수여야 합니다.")
    else:
        _check(collision is None, path + ".collision", "sprite의 충돌 값은 null이어야 합니다.")
    if obj["id"] == DEVICE["id"]:
        raise ValueError(f"{path}: 게임 장치용으로 예약된 ID입니다.")


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        _check(key not in result, key, "중복된 JSON 키입니다.")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"JSON 값 {value} 대신 유한한 숫자를 입력해 주세요.")


def load(path, *, base=None):
    try:
        with Path(path).open(encoding="utf-8-sig") as stream:
            document = json.load(stream, object_pairs_hook=_unique_keys, parse_constant=_invalid_constant)
    except json.JSONDecodeError as error:
        raise ValueError(f"JSON 문법에 문제가 있습니다. {error.lineno}행 {error.colno}열을 확인해 주세요.") from error
    except UnicodeDecodeError as error:
        raise ValueError("UTF-8 인코딩으로 저장한 JSON 파일을 열어 주세요.") from error
    return validate(document, base=base)


def save(path, document):
    """Write beside the destination so replace is atomic on the same volume."""
    validate(document)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(document, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def find_section(document, section_id):
    return next(section for section in document["sections"] if section["id"] == section_id)


def placements(document):
    for section in document["sections"]:
        for obj in section["objects"]:
            yield section, obj


def new_id(document, prefix):
    used = {obj["id"] for _, obj in placements(document)}
    used.update(section["id"] for section in document["sections"])
    while True:
        value = f"{prefix}-{uuid4().hex[:10]}"
        if value not in used:
            return value


def image_bounds(obj):
    x, y = obj["position"]
    width, height = obj["size"]
    ax, ay = obj["anchor"]
    left, bottom = x - ax * width, y - ay * height
    return left, bottom, left + width, bottom + height


def collision_bounds(obj):
    x, y = obj["position"]
    dx, dy = obj["collision"]["offset"]
    width, height = obj["collision"]["size"]
    return x + dx, y + dy, x + dx + width, y + dy + height


def terrain(document):
    return tuple(collision_bounds(obj) for _, obj in placements(document) if obj["type"] == "solid")


def lock_reason(section, obj, layer_locks=()):
    if obj["type"] == "device":
        return "게임에서 관리하는 장벽입니다. B1 격파 조건을 유지합니다."
    if section["locked"] or obj["locked"] or obj["layer"] in layer_locks:
        return "구간, 항목 또는 레이어가 잠겨 있습니다."
    return ""


def linked(document, obj):
    return obj["links"] or any(obj["id"] in other["links"].values() for _, other in placements(document))


def apply_draft(document, draft, section_id, ids):
    """Apply an explicit subset. Missing draft objects never delete workspace objects."""
    validate(draft, base=document)
    result = deepcopy(document)
    layer_locks = document.get("editor", {}).get("locked_layers", ())
    destination = find_section(result, section_id)
    source = find_section(draft, section_id)
    existing = {obj["id"]: obj for obj in destination["objects"]}
    skipped = []
    applied = []
    for obj in source["objects"]:
        object_id = obj["id"]
        if object_id not in ids:
            continue
        current = existing.get(object_id)
        reason = lock_reason(destination, current if current is not None else obj, layer_locks)
        # A newly inserted locked object may keep its authored lock.
        if current is None and obj["type"] != "device" and not destination["locked"] and obj["layer"] not in layer_locks:
            reason = ""
        if reason or obj["layer"] in layer_locks:
            skipped.append(object_id)
            continue
        if current is None:
            destination["objects"].append(deepcopy(obj))
        else:
            if current["type"] != obj["type"]:
                raise ValueError(f"{object_id}: 기존 항목의 유형은 유지해야 합니다.")
            for key in OBJECT_FIELDS - {"id", "locked", "type", "links"}:
                value = deepcopy(obj[key])
                if key == "collision" and current[key] is not None and value is not None:
                    value = {**current[key], **{name: value[name] for name in ("offset", "size")}}
                current[key] = value
        applied.append(object_id)
    for object_id in source.get("remove", []):
        if object_id not in ids:
            continue
        current = existing[object_id]
        if lock_reason(destination, current, layer_locks) or linked(result, current):
            skipped.append(object_id)
            continue
        destination["objects"].remove(current)
        applied.append(object_id)
    return validate(result), applied, skipped
