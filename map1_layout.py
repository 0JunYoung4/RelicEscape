"""Validated Map 1 layout, shared by production and preview code (no SDL)."""

from math import hypot
from pathlib import Path
from types import MappingProxyType

from game_config import ConfigError, read_config, require_fields, validate_version


MAP1_PATH = Path(__file__).resolve().parent / "data" / "map1-layout.json"

ROUTE_A_ART_ZOOM = .4

# Optional decoration placement keeps older layout files loadable.
DEFAULTS = {"route_a": {"landing_sign_position": [2028, 409], "landing_sign_width": 100}}

# Rectangles are [left, bottom, right, top] in world coordinates, or
# [left, top, right, bottom] in Route A's authored image coordinates.
SCHEMA = {
    "gallery": {
        "section_width": "positive", "section_count": "count", "ceiling_y": "positive",
        "relic_section_position": "positive", "relic_y": "positive", "pillar": "box",
        "air_platform": "box", "floor_pillbug_patrol": "span",
        "door_transition_margin": "positive", "passage_seconds": "positive", "pickup_seconds": "positive",
    },
    "combat": {
        "trigger_radius": "positive", "side_platform_width": "positive", "side_platform_heights": "span",
        "center_platform_half_width": "positive", "center_platform_heights": "span",
        "trapdoor_half_width": "positive", "shaft_half_width": "positive", "shaft_floor_y": "number",
        "shaft_transition_offset": "positive", "entrance_gate_seconds": "positive",
        "exit_quiet_seconds": "positive", "exit_glow_seconds": "positive", "exit_open_seconds": "positive",
        "pillbug_wall_offsets": "span",
    },
    "route_a": {
        "ground_row": "positive", "exit_ledge": "box", "entry_ledge": "box", "entry_step": "box",
        "recess_back": "box", "overhangs": "boxes", "ceiling_lips": "boxes", "entry_spawn": "point",
        "landing_sign_position": "point", "landing_sign_width": "positive",
        "button_columns": "span", "button_center": "point", "recovery": "point",
        "recovery_radius": "positive", "lower_dock": "point", "upper_dock": "point",
        "rail_column": "positive", "rail_bend_radius": "positive", "seal_gate": "box",
        "seal_lower_column": "positive", "seal_upper_column": "positive",
    },
    "route_b": {
        "c_passage": "box", "c_passage_left": "number", "c_approach_ledge": "box", "shield_ledge": "box",
        "left_wall": "box", "pillbug_ledge": "box", "right_wall": "box", "a_entry": "box",
        "vertical_bounds": "span", "stone_surface": "number", "secret_levels": "span",
        "secret_rock_face_x": "number", "secret_relic_x": "number", "rail_one": "rail", "rail_two": "rail",
    },
    "route_c": {
        "entrance_x": "number", "entrance_width": "positive", "boss_return_x": "number",
        "checkpoint_x": "number", "checkpoint_radius": "positive",
    },
}


def _check(ok, path, description):
    if not ok:
        raise ConfigError(f"{path}: {description}")


def _number(value):
    return type(value) in (int, float) and -100_000 <= value <= 100_000


def _coords(value, lengths, path):
    _check(isinstance(value, list) and len(value) in lengths and all(map(_number, value)),
           path, f"expected coordinates with length in {lengths}")
    return tuple(value)


def _rail(items, path):
    _check(isinstance(items, list) and items, path, "expected a nonempty rail path")
    pieces = []
    for index, item in enumerate(items):
        location = f"{path}[{index}]"
        coords = _coords(item, (4, 6), location)
        start, end, center = coords[:2], coords[2:4], coords[4:] or None
        _check(start != end and (not pieces or start == pieces[-1][1]), location,
               "segments must have length and meet end to start")
        if center:
            ax, ay = start[0] - center[0], start[1] - center[1]
            bx, by = end[0] - center[0], end[1] - center[1]
            _check(hypot(ax, ay) > 0 and abs(hypot(ax, ay) - hypot(bx, by)) < 1e-6
                   and abs(ax * bx + ay * by) < 1e-6, location, "bend must be a quarter circle")
        pieces.append((start, end, center))
    return tuple(pieces)


def _parse(value, rule, path):
    if rule in ("number", "positive", "count"):
        _check(_number(value) and (rule == "number" or value > 0)
               and (rule != "count" or type(value) is int), path, f"expected {rule}")
        return value
    if rule == "rail":
        return _rail(value, path)
    if rule == "boxes":
        _check(isinstance(value, list) and value, path, "expected rectangles")
        return tuple(_parse(box, "box", f"{path}[{i}]") for i, box in enumerate(value))
    coords = _coords(value, (4,) if rule == "box" else (2,), path)
    if rule == "box":
        _check(coords[0] < coords[2] and coords[1] < coords[3], path, "rectangle must have positive area")
    elif rule == "span":
        _check(coords[0] < coords[1], path, "expected start < end")
    return coords


def load_map1(path=MAP1_PATH):
    raw = read_config(path)
    validate_version(raw, SCHEMA, path)
    sections = {}
    for name, spec in SCHEMA.items():
        section = raw[name]
        if isinstance(section, dict):
            section = {**DEFAULTS.get(name, {}), **section}
        require_fields(section, spec, f"{path}.{name}")
        sections[name] = MappingProxyType({
            key: _parse(section[key], rule, f"{path}.{name}.{key}") for key, rule in spec.items()
        })
    gallery, combat = sections["gallery"], sections["combat"]
    a, b, c = sections["route_a"], sections["route_b"], sections["route_c"]
    _check(gallery["relic_section_position"] < gallery["section_count"]
           and gallery["relic_y"] < gallery["ceiling_y"], f"{path}.gallery", "relic is outside the gallery")
    _check(combat["side_platform_width"] <= 300 and combat["center_platform_half_width"] <= 350
           and combat["side_platform_heights"][0] > 0 and combat["center_platform_heights"][0] > 0,
           f"{path}.combat", "platforms exceed the room's supported range")
    _check(combat["shaft_floor_y"] + combat["shaft_transition_offset"] < 0
           and combat["shaft_half_width"] < combat["trapdoor_half_width"],
           f"{path}.combat", "shaft must fit beneath the trapdoor")
    radius = a["rail_bend_radius"]
    _check(max(a["lower_dock"][0], a["upper_dock"][0]) < a["rail_column"] - radius * ROUTE_A_ART_ZOOM
           and a["lower_dock"][1] - a["upper_dock"][1] > 2 * radius * ROUTE_A_ART_ZOOM,
           f"{path}.route_a", "rail docks must fit both bends")
    _check(len(b["rail_two"]) >= 5 and b["rail_two"][4][2] is None
           and b["rail_two"][4][0][1] == b["rail_two"][4][1][1],
           f"{path}.route_b.rail_two", "the fifth segment must remain a horizontal secret dock")
    _check(b["c_passage_left"] < c["entrance_x"] < c["boss_return_x"] < c["checkpoint_x"] < b["c_passage"][0],
           f"{path}.route_c", "boss door, return and checkpoint must stay in order within the passage")
    return MappingProxyType(sections)


MAP1 = load_map1()
