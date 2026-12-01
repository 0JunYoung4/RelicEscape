"""World-aligned pressure plate artwork and downward step-on cues."""

from copy import deepcopy
from math import isfinite, sin, tau
from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config
from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT


CONFIG_PATH = Path(__file__).resolve().parent / "data/pressure-plate-art.json"
DEFAULTS = {
    "version": 1,
    "image": "structures/map1-lower-route/pressure-plate-v1.png",
    "crop": [33 / 2172, 275 / 724, 2140 / 2172, 583 / 724],
    "height": 36,
    "contact_row": .4,
    "pressed_scale": .74,
    "idle_tint": [225, 240, 229],
    "waiting_tint": [184, 203, 209],
    "lit_tint": [235, 255, 241],
    "light_color": [80, 207, 183],
    "light_radius": [.76, 25],
    "idle_opacity": 85,
    "lit_opacity": 54,
    "pulse_period": 1.8,
    "pulse_depth": .24,
    "marker_height": 126,
    "marker_drop": 13,
    "marker_gap": 21,
    "marker_width": 50,
    "marker_depth": 15,
    "marker_stroke": 4.6,
    "marker_color": [191, 255, 226],
    "lamp_radius": 3.4,
    "lamp_gap": 16,
    "lamp_height": 3,
}


def load_plate_config(path=CONFIG_PATH):
    """Allow omitted art settings while rejecting malformed or unknown values."""
    path = Path(path)
    override = read_config(path) if path.exists() else {}

    def check(condition, key, description):
        if not condition:
            raise ConfigError(f"{path}.{key}: {description}")

    def number(value):
        return type(value) in (int, float) and isfinite(value)

    check(isinstance(override, dict), "", "expected an object")
    check(not (override.keys() - DEFAULTS.keys()), "", "unknown setting")
    data = {**deepcopy(DEFAULTS), **override}
    check(type(data["version"]) is int and data["version"] == 1, "version", "expected version 1")
    image = data["image"]
    check(isinstance(image, str) and bool(image), "image", "expected an asset-relative path")
    check(not Path(image).is_absolute() and ".." not in Path(image).parts,
          "image", "expected a path inside assets")
    for key in ("idle_tint", "waiting_tint", "lit_tint", "light_color", "marker_color"):
        color = data[key]
        check(isinstance(color, (list, tuple)) and len(color) == 3
              and all(type(channel) is int and 0 <= channel <= 255 for channel in color),
              key, "expected three RGB channels from 0 to 255")
    crop = data["crop"]
    check(isinstance(crop, (list, tuple)) and len(crop) == 4
          and all(number(value) and 0 <= value <= 1 for value in crop),
          "crop", "expected four normalized source coordinates")
    check(crop[0] < crop[2] and crop[1] < crop[3], "crop", "expected positive crop area")
    radii = data["light_radius"]
    check(isinstance(radii, (list, tuple)) and len(radii) == 2
          and all(number(value) and 0 < value <= 1000 for value in radii),
          "light_radius", "expected positive width factor and vertical radius")
    for key in ("height", "pulse_period", "marker_height", "marker_drop", "marker_gap",
                "marker_width", "marker_depth", "marker_stroke", "lamp_radius", "lamp_gap"):
        check(number(data[key]) and 0 < data[key] <= 1000, key, "expected a positive number up to 1000")
    for key in ("contact_row", "pressed_scale", "pulse_depth"):
        check(number(data[key]) and 0 < data[key] <= 1, key, "expected a factor above zero and up to one")
    check(number(data["lamp_height"]) and abs(data["lamp_height"]) <= data["height"],
          "lamp_height", "expected a lamp height within the plate")
    for key in ("idle_opacity", "lit_opacity"):
        check(type(data[key]) is int and 0 <= data[key] <= 255, key, "expected opacity from 0 to 255")
    check(data["marker_drop"] < data["marker_height"], "marker_drop", "must remain above the ground")
    return data


class PressurePlateArt:
    def __init__(self):
        self.config = load_plate_config()
        self.image = load_image(ASSET_ROOT / self.config["image"])
        pico.SDL_SetTextureBlendMode(self.image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw(self, camera, center, width, time, *, lit=False, pressed=False, guide=False, number=0):
        """Keep the housing tied to the trigger width and its ground contact line."""
        cfg = self.config
        x, ground = center
        phase = .5 + .5 * sin(tau * time / cfg["pulse_period"])
        pulse = 1 - cfg["pulse_depth"] + cfg["pulse_depth"] * phase
        opacity = cfg["idle_opacity"] * pulse if guide else cfg["lit_opacity"] if lit else 0
        if opacity:
            draw_soft_light(camera, (x, ground + cfg["lamp_height"]),
                            (width * cfg["light_radius"][0], cfg["light_radius"][1]),
                            cfg["light_color"], round(opacity))
        bottom = ground - cfg["height"] * (1 - cfg["contact_row"])
        height = cfg["height"] * (cfg["pressed_scale"] if pressed else 1)
        tint = cfg["lit_tint"] if lit else cfg["idle_tint"] if guide else cfg["waiting_tint"]
        draw_layer(self.image, camera, (x - width / 2, bottom, x + width / 2, bottom + height),
                   tint=tint, crop=cfg["crop"])
        lamp_color = cfg["lit_tint"] if lit or guide else cfg["waiting_tint"]
        for index in range(number):
            lamp_x = x + (index - (number - 1) / 2) * cfg["lamp_gap"]
            lamp_y = min(ground + cfg["lamp_height"], bottom + height - cfg["lamp_radius"])
            radius = cfg["lamp_radius"]
            left, low = camera.world_to_screen(lamp_x - radius, lamp_y - radius)
            right, high = camera.world_to_screen(lamp_x + radius, lamp_y + radius)
            pico.draw_rectangle(left, low, right, high, *lamp_color, filled=True)
        if guide:
            color = tuple(round(channel * pulse) for channel in cfg["marker_color"])
            y = ground + cfg["marker_height"] - cfg["marker_drop"] * phase
            for index in range(2):
                self._chevron(camera, x, y + index * cfg["marker_gap"], color)

    def _chevron(self, camera, x, y, color):
        cfg = self.config
        tip = camera.world_to_screen(x, y)
        left = camera.world_to_screen(x - cfg["marker_width"] / 2, y + cfg["marker_depth"])
        right = camera.world_to_screen(x + cfg["marker_width"] / 2, y + cfg["marker_depth"])
        for offset in range(max(1, round(cfg["marker_stroke"] * camera.zoom))):
            pico.draw_line(left[0], left[1] + offset, tip[0], tip[1] + offset, *color)
            pico.draw_line(tip[0], tip[1] + offset, right[0], right[1] + offset, *color)
