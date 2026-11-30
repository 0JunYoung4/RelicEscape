"""Separate distant cavern, middle ruins and physical terrain at the first landing."""

from copy import copy, deepcopy
from ctypes import byref
from math import exp, isfinite
from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config
from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT


CONFIG_PATH = Path(__file__).resolve().parent / "data/landing-chamber.json"
ART_ROOT = ASSET_ROOT / "terrain/landing-chamber-depth-v1"
NEAR_IMAGE = ASSET_ROOT / "terrain/opening-cave-depth-v1/near-small-stones.png"
CEILING_IMAGE = ASSET_ROOT / "terrain/opening-cave-stalactite-shadow-v1.png"
DEFAULTS = {
    "version": 1,
    "camera_zoom": .37,
    "reference_x": 2048,
    "descent_blend": [1250, 1390],
    "ceiling_gap": [1840, 2256],
    "layers": {
        "far": {"bounds": [-2152, -460, 6248, 2340], "parallax": .25,
                "tint": [128, 154, 167], "opacity": 255},
        "middle": {"bounds": [-240, -110, 4336, 1415.33], "parallax": .60,
                   "tint": [145, 174, 184], "opacity": 255},
        "play": {"bounds": [0, -460, 4096, 5684], "parallax": 1.0,
                 "tint": [191, 207, 210], "opacity": 255},
        "ceiling": {"bounds": [0, 500, 4096, 1400], "parallax": 1.0,
                    "tint": [170, 187, 197], "opacity": 255},
    },
    "back_fog": {"center": [2048, 570], "radius": [8000, 1900],
                 "color": [68, 104, 115], "opacity": 80},
    "rear_light": {"center": [2048, 840], "radius": [1000, 1400],
                   "color": [55, 99, 112], "opacity": 24},
    "middle_fog": {"center": [2048, 155], "radius": [6500, 520],
                   "color": [83, 122, 133], "opacity": 60},
    "foreground": [
        {"position": [120, -300], "width": 640, "parallax": 1.10,
         "tint": [33, 49, 57], "flip": False},
        {"position": [3900, -300], "width": 600, "parallax": 1.10,
         "tint": [31, 47, 55], "flip": True},
    ],
}


def _check(condition, path, description):
    if not condition:
        raise ConfigError(f"{path}: {description}")


def _merge(default, override, path):
    _check(isinstance(override, dict), path, "expected an object")
    _check(not (override.keys() - default.keys()), path, "unknown setting")
    result = deepcopy(default)
    for key, value in override.items():
        result[key] = _merge(default[key], value, f"{path}.{key}") if isinstance(default[key], dict) else value
    return result


def _number(value):
    return type(value) in (int, float) and isfinite(value) and abs(value) <= 100_000


def _vector(value, length, path):
    _check(isinstance(value, (list, tuple)) and len(value) == length and all(map(_number, value)),
           path, f"expected {length} finite coordinates")


def _color(value, path):
    _vector(value, 3, path)
    _check(all(type(channel) is int and 0 <= channel <= 255 for channel in value), path,
           "expected RGB channels from 0 to 255")


def load_landing_config(path=CONFIG_PATH):
    path = Path(path)
    data = _merge(DEFAULTS, read_config(path) if path.exists() else {}, str(path))
    _check(type(data["version"]) is int and data["version"] == 1, f"{path}.version", "expected version 1")
    _check(_number(data["camera_zoom"]) and .1 <= data["camera_zoom"] <= 2,
           f"{path}.camera_zoom", "expected zoom between 0.1 and 2")
    _check(_number(data["reference_x"]), f"{path}.reference_x", "expected a finite coordinate")
    _vector(data["ceiling_gap"], 2, f"{path}.ceiling_gap")
    _check(0 <= data["ceiling_gap"][0] < data["ceiling_gap"][1] <= 4096,
           f"{path}.ceiling_gap", "expected an opening within the chamber width")
    _vector(data["descent_blend"], 2, f"{path}.descent_blend")
    _check(0 <= data["descent_blend"][0] < data["descent_blend"][1] <= 1536,
           f"{path}.descent_blend", "expected an ordered source-pixel span within the shaft")
    for name, layer in data["layers"].items():
        label = f"{path}.layers.{name}"
        _vector(layer["bounds"], 4, label + ".bounds")
        x0, y0, x1, y1 = layer["bounds"]
        _check(x0 < x1 and y0 < y1, label + ".bounds", "expected positive area")
        _check(_number(layer["parallax"]) and 0 <= layer["parallax"] <= 1,
               label + ".parallax", "expected a factor from 0 to 1")
        _color(layer["tint"], label + ".tint")
        _check(type(layer["opacity"]) is int and 0 <= layer["opacity"] <= 255,
               label + ".opacity", "expected opacity from 0 to 255")
    _check(data["layers"]["play"]["parallax"] == 1, f"{path}.layers.play.parallax",
           "physical terrain must share the player's transform")
    _check(data["layers"]["ceiling"]["parallax"] == 1, f"{path}.layers.ceiling.parallax",
           "the attached ceiling must share the player's transform")
    for name in ("back_fog", "rear_light", "middle_fog"):
        fog, label = data[name], f"{path}.{name}"
        _vector(fog["center"], 2, label + ".center")
        _vector(fog["radius"], 2, label + ".radius")
        _check(all(radius > 0 for radius in fog["radius"]), label + ".radius", "expected positive radii")
        _color(fog["color"], label + ".color")
        _check(type(fog["opacity"]) is int and 0 <= fog["opacity"] <= 255,
               label + ".opacity", "expected opacity from 0 to 255")
    _check(isinstance(data["foreground"], list) and len(data["foreground"]) <= 12,
           f"{path}.foreground", "expected at most 12 foreground clusters")
    for index, prop in enumerate(data["foreground"]):
        label = f"{path}.foreground[{index}]"
        _check(isinstance(prop, dict) and set(prop) == {"position", "width", "parallax", "tint", "flip"},
               label, "expected position, width, parallax, tint and flip")
        _vector(prop["position"], 2, label + ".position")
        _check(_number(prop["width"]) and prop["width"] > 0, label + ".width", "expected a positive width")
        _check(_number(prop["parallax"]) and 1 <= prop["parallax"] <= 1.2,
               label + ".parallax", "expected a near factor from 1 to 1.2")
        _color(prop["tint"], label + ".tint")
        _check(type(prop["flip"]) is bool, label + ".flip", "expected true or false")
    return data


CONFIG = load_landing_config()
LANDING_ZOOM = CONFIG["camera_zoom"]


class LandingChamberArt:
    def __init__(self, screen_width, screen_height, world_width, *, config=None):
        self.width, self.height, self.world_width = screen_width, screen_height, world_width
        self.config = CONFIG if config is None else config
        self.images = {name: load_image(ART_ROOT / filename) for name, filename in (
            ("far", "far-chamber.png"), ("middle", "midground-ruins.png"), ("play", "play-terrain.png"))}
        self.near = load_image(NEAR_IMAGE) if self.config["foreground"] else None
        self.ceiling = load_image(CEILING_IMAGE)
        for image in (*self.images.values(), self.ceiling, *((self.near,) if self.near is not None else ())):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def layer_camera(self, camera, factor):
        view = copy(camera)
        reference = self.config["reference_x"] - camera.view_width / 2
        view.x = reference + (camera.x - reference) * factor
        return view

    def _layer(self, camera, name):
        layer = self.config["layers"][name]
        draw_layer(self.images[name], self.layer_camera(camera, layer["parallax"]), layer["bounds"],
                   tint=layer["tint"], opacity=layer["opacity"], shade=self.shade_play if name == "play" else None)

    @staticmethod
    def _fog(camera, fog):
        draw_soft_light(camera, fog["center"], fog["radius"], fog["color"], fog["opacity"])

    def shade_play(self, x, y, tint):
        # The near floor top receives reflected shaft light; its cut face remains shaded.
        exposure = exp(-((x - self.config["reference_x"]) / 1350) ** 2 - ((y - 90) / 900) ** 2)
        face = .28 + .72 * max(0.0, min(1.0, 1 + y / 260)) if y < 0 else 1.0
        return tuple(round(channel * (.70 + .30 * exposure) * face) for channel in tint)

    def draw(self, camera):
        self._layer(camera, "far")
        self._fog(self.layer_camera(camera, self.config["layers"]["far"]["parallax"]), self.config["back_fog"])
        self._fog(camera, self.config["rear_light"])
        self._layer(camera, "middle")
        self._fog(self.layer_camera(camera, self.config["layers"]["middle"]["parallax"]), self.config["middle_fog"])
        # A physical floor is opaque even when generated edge texels have alpha 254.
        left, bottom, right, _ = self.config["layers"]["play"]["bounds"]
        left, right, bottom = max(left, camera.x), min(right, camera.x + camera.view_width), max(bottom, camera.y)
        if left < right and bottom < 0:
            x0, y0 = camera.world_to_screen(left, bottom)
            x1, y1 = camera.world_to_screen(right, 0)
            previous = pico.SDL_BlendMode()
            pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
            try:
                pico.draw_rectangle(x0, y0, x1, y1, 1, 5, 8, filled=True)
            finally:
                pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)
        self._layer(camera, "play")
        roof = self.config["layers"]["ceiling"]
        left, bottom, right, top = roof["bounds"]
        gap_left, gap_right = self.config["ceiling_gap"]
        # The broken shaft remains open above the landing point.
        for x0, x1 in ((left, gap_left), (gap_right, right)):
            draw_layer(self.ceiling, camera, (x0, bottom, x1, top),
                       crop=((x0 - left) / (right - left), 0, (x1 - left) / (right - left), 1),
                       tint=roof["tint"], opacity=roof["opacity"])

    def draw_foreground(self, camera):
        if self.near is None:
            return
        for prop in self.config["foreground"]:
            center, bottom = prop["position"]
            width = prop["width"]
            height = width * self.near.h / self.near.w
            draw_layer(self.near, self.layer_camera(camera, prop["parallax"]),
                       (center - width / 2, bottom, center + width / 2, bottom + height),
                       tint=prop["tint"], crop=(1, 0, 0, 1) if prop["flip"] else None)
