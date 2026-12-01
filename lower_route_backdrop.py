"""One continuous masonry and distant corridor field for the lower passages."""

from copy import deepcopy
from math import floor, isfinite
from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config
from lower_route_atmosphere import draw_layer, load_image
from player import ASSET_ROOT


CONFIG_PATH = Path(__file__).resolve().parent / "data/lower-route-depth.json"
DEFAULTS = {
    "version": 1, "pivot": [4200, 400],
    "recess_image": "terrain/lower-route-a-wall-v1/recess.png",
    "recess_bounds": [-2300, -1600, 8000, 2600],
    "recess_parallax": [.42, .38], "recess_tint": [192, 220, 223],
    "wall_image": "terrain/lower-route-b-wall-v1/background.png",
    "wall_origin": [-1100, -990], "wall_tile_size": [7230, 2410],
    "wall_parallax": [.84, .93], "wall_tint": [186, 208, 209],
    "midground_tint": [111, 144, 146], "seam_tint": [206, 225, 227],
    "seam_feather": [.18, .8],
    "passage_tints": {"middle": [115, 145, 136], "terrain": [206, 225, 227],
                      "attached": [200, 224, 216], "near": [82, 111, 118]},
    "ab_seam_width": 660, "bc_seam_width": 360, "seam_depth": 86,
}


def load_depth_config(path=CONFIG_PATH):
    path = Path(path)
    supplied = read_config(path) if path.exists() else {}

    def check(condition, key, description):
        if not condition:
            raise ConfigError(f"{path}.{key}: {description}")

    def number(value):
        return type(value) in (int, float) and isfinite(value)

    check(isinstance(supplied, dict), "", "expected an object")
    check(not (supplied.keys() - DEFAULTS.keys()), "", "unknown setting")
    cfg = {**deepcopy(DEFAULTS), **supplied}
    check(type(cfg["version"]) is int and cfg["version"] == 1, "version", "expected version 1")
    for key in ("recess_image", "wall_image"):
        value = cfg[key]
        check(isinstance(value, str) and bool(value) and not Path(value).is_absolute()
              and ".." not in Path(value).parts, key, "expected a path inside assets")
    for key, count in (("pivot", 2), ("recess_bounds", 4), ("wall_origin", 2),
                       ("wall_tile_size", 2), ("recess_parallax", 2), ("wall_parallax", 2),
                       ("seam_feather", 2)):
        value = cfg[key]
        check(isinstance(value, (list, tuple)) and len(value) == count
              and all(number(item) for item in value), key, f"expected {count} finite coordinates")
    bounds = cfg["recess_bounds"]
    check(bounds[0] < bounds[2] and bounds[1] < bounds[3], "recess_bounds", "expected positive area")
    check(all(256 <= value <= 20000 for value in cfg["wall_tile_size"]),
          "wall_tile_size", "expected sizes from 256 to 20000")
    for key in ("recess_parallax", "wall_parallax"):
        check(all(0 <= value <= 1 for value in cfg[key]), key, "expected factors from 0 to 1")
    check(all(0 < value <= 1 for value in cfg["seam_feather"]),
          "seam_feather", "expected factors above zero and up to one")
    for key in ("recess_tint", "wall_tint", "midground_tint", "seam_tint"):
        value = cfg[key]
        check(isinstance(value, (list, tuple)) and len(value) == 3
              and all(type(item) is int and 0 <= item <= 255 for item in value),
              key, "expected three RGB channels from 0 to 255")
    for key in ("ab_seam_width", "bc_seam_width", "seam_depth"):
        check(number(cfg[key]) and 0 < cfg[key] <= 2000, key, "expected a positive size up to 2000")
    tints = cfg["passage_tints"]
    check(isinstance(tints, dict) and tints.keys() == DEFAULTS["passage_tints"].keys(),
          "passage_tints", "expected middle, terrain, attached and near colors")
    for layer, color in tints.items():
        check(isinstance(color, (list, tuple)) and len(color) == 3
              and all(type(item) is int and 0 <= item <= 255 for item in color),
              f"passage_tints.{layer}", "expected three RGB channels from 0 to 255")
    return cfg


DEPTH = load_depth_config()
MIDGROUND_TINT = tuple(DEPTH["midground_tint"])


def _offset(camera, parallax):
    pivot_x, pivot_y = DEPTH["pivot"]
    center_x = camera.x + camera.view_width / 2
    center_y = camera.y + pico.canvas_height / (2 * camera.zoom)
    return ((center_x - pivot_x) * (1 - parallax[0]),
            (center_y - pivot_y) * (1 - parallax[1]))


def backdrop_offset(camera):
    """Use the wall's one reference point for its attached reliefs, too."""
    return _offset(camera, DEPTH["wall_parallax"])


class LowerRouteBackdrop:
    def __init__(self):
        self.recess = load_image(ASSET_ROOT / DEPTH["recess_image"])
        self.wall = load_image(ASSET_ROOT / DEPTH["wall_image"])
        for image in (self.recess, self.wall):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw(self, camera):
        dx, dy = _offset(camera, DEPTH["recess_parallax"])
        left, bottom, right, top = DEPTH["recess_bounds"]
        draw_layer(self.recess, camera, (left + dx, bottom + dy, right + dx, top + dy),
                   tint=DEPTH["recess_tint"])
        dx, dy = backdrop_offset(camera)
        origin_x, origin_y = DEPTH["wall_origin"]
        origin_x, origin_y = origin_x + dx, origin_y + dy
        width, height = DEPTH["wall_tile_size"]
        # Mirrored neighboring cells share the exact same edge texels. No room
        # boundary crossfade can double the masonry joints or reveal a cut edge.
        first_column = floor((camera.x - origin_x) / width)
        last_column = floor((camera.x + camera.view_width - origin_x) / width)
        first_row = floor((camera.y - origin_y) / height)
        last_row = floor((camera.y + pico.canvas_height / camera.zoom - origin_y) / height)
        for row in range(first_row, last_row + 1):
            for column in range(first_column, last_column + 1):
                left, bottom = origin_x + column * width, origin_y + row * height
                u0, u1 = (1, 0) if column % 2 else (0, 1)
                v0, v1 = (1, 0) if row % 2 else (0, 1)
                draw_layer(self.wall, camera, (left, bottom, left + width, bottom + height),
                           crop=(u0, v0, u1, v1), tint=DEPTH["wall_tint"])
