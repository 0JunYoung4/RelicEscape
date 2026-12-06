"""Map 2's rail and relic controls, drawn from the live device state."""

from math import cos, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from rail import RAIL_IMAGE, draw_rail


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-machinery"
ART_PIXELS_PER_UNIT = 2
STANDBY = (97, 131, 143)
RELIC_BLUE = (126, 219, 239)
GATE_AMBER = (225, 174, 99)
GATE_OPEN = (121, 222, 183)
RECOVERY_STANDBY = (108, 157, 171)
SWITCH_STANDBY = (164, 139, 95)


def _pulse(now):
    return (1 - cos(tau * now / 1.3)) / 2


def _line(start, end, color):
    pico.draw_line(*map(round, (*start, *end)), *color)


def _path(camera, points, color):
    projected = [camera.world_to_screen(x, y) for x, y in points]
    for start, end in zip(projected, projected[1:]):
        _line(start, end, color)


def _diamond(camera, x, y, radius, color):
    _path(camera, ((x, y + radius), (x + radius, y), (x, y - radius),
                   (x - radius, y), (x, y + radius)), color)


class Map2MachineryArt:
    def __init__(self):
        names = ("rail-socket", "rail-carriage", "relic-plinth", "gate-switch", "return-socket", "gate-grate")
        self.images = {name: load_image(ASSET_DIRECTORY / f"{name}.png") for name in names}
        self.track = load_image(RAIL_IMAGE)
        for image in (*self.images.values(), self.track):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureColorMod(self.track.texture, 180, 198, 212)

    def _fixture(self, camera, name, x, surface, *, max_width=None):
        image = self.images[name]
        width, height = image.w / ART_PIXELS_PER_UNIT, image.h / ART_PIXELS_PER_UNIT
        if max_width is not None:
            width = min(width, max_width)
        draw_soft_light(camera, (x, surface - 1), (width * .49, 5), (7, 14, 22), 115)
        draw_layer(image, camera, (x - width / 2, surface, x + width / 2, surface + height))
        return height

    def draw_track(self, camera, segment, direction, now):
        draw_rail(self.track, None, camera, (segment,))
        if direction:
            for offset in (0, .33, .67):
                t = .05 + .89 * ((now * .42 * direction + offset) % 1)
                _path(camera, (segment.point_at(t), segment.point_at(min(1, t + .025))), (195, 245, 252))

    def draw_rail(self, camera, carriage, docks, ready, target, arrived, now):
        for index, (x, floor) in enumerate(docks):
            height = self._fixture(camera, "rail-socket", x, floor)
            lamp_y = floor + height * .39
            if index == ready or index == target:
                opacity = 66 if arrived else round(42 + 44 * _pulse(now))
                draw_soft_light(camera, (x, lamp_y), (37, 25), RELIC_BLUE, opacity)
                _diamond(camera, x, lamp_y, 9 if arrived else 7, RELIC_BLUE)
            if index == 1:
                # The far dock has two upright guides even when no relic is headed there.
                ink = RELIC_BLUE if index == target or index == ready else RECOVERY_STANDBY
                draw_soft_light(camera, (x, lamp_y), (28, 13), ink, 30)
                for sign in (-1, 1):
                    _path(camera, ((x + sign * 47, floor + 28), (x + sign * 47, floor + 51),
                                   (x + sign * 42, floor + 58), (x + sign * 34, floor + 58)), ink)
        x, y = carriage.position
        hw, hh = carriage.half_width, carriage.half_height
        draw_layer(self.images["rail-carriage"], camera, (x - hw, y - hh, x + hw, y + hh))
        if carriage.relic_mounted:
            draw_soft_light(camera, (x, y), (47, 39), RELIC_BLUE, 62 if carriage.direction else 47)
        else:
            _path(camera, ((x - 13, y - 5), (x - 13, y + 5), (x - 8, y + 11),
                           (x + 8, y + 11), (x + 13, y + 5)), (106, 147, 160))
            _path(camera, ((x + 13, y + 5), (x + 13, y - 5), (x + 8, y - 11),
                           (x - 8, y - 11), (x - 13, y - 5)), (66, 97, 113))

    def draw_gate(self, camera, bounds, opened, pending, now):
        left, bottom, right, top = bounds
        y = (bottom + top) / 2
        if not opened:
            draw_layer(self.images["gate-grate"], camera, bounds)
            _diamond(camera, (left + right) / 2, y, 7, GATE_AMBER)
            return
        for x in (left, right):
            draw_soft_light(camera, (x, y), (22, 17), GATE_OPEN, round(43 + 28 * _pulse(now)) if pending else 54)
            _line(camera.world_to_screen(x, bottom), camera.world_to_screen(x, top), GATE_OPEN)

    def draw_plinth(self, camera, bounds, floor, marked, highlighted, now, *, available):
        left, _, right, _ = bounds
        x = (left + right) / 2
        height = self._fixture(camera, "relic-plinth", x, floor, max_width=right - left)
        lens = floor + height * .46
        color = RELIC_BLUE if marked or highlighted else STANDBY
        if marked or highlighted:
            draw_soft_light(camera, (x, lens), (39, 16), color, 62 if marked else round(34 + 25 * _pulse(now)))
        if available and not marked:
            _diamond(camera, x, floor + height + 14 + 4 * _pulse(now), 7, color)

    def draw_control(self, camera, name, bounds, state, now):
        left, bottom, right, _ = bounds
        x = (left + right) / 2
        is_switch = name == "gate-switch"
        height = self._fixture(camera, name, x, bottom, max_width=None if is_switch else 36)
        lens = bottom + height * (.56 if is_switch else .58)
        standby = SWITCH_STANDBY if is_switch else RECOVERY_STANDBY
        color = {"standby": standby, "ready": GATE_AMBER if is_switch else RELIC_BLUE,
                 "active": GATE_OPEN}[state]
        opacity = {"standby": 30, "ready": round(57 + 26 * _pulse(now)), "active": 75}[state]
        draw_soft_light(camera, (x, lens), (35, 19) if is_switch else (18, 13), color, opacity)
        if is_switch:
            # Trace only the top facets of the handle baked into the fixture.
            _path(camera, ((x + 11, bottom + height * .83), (x + 13, bottom + height * .88),
                           (x + 19, bottom + height * .87), (x + 22, bottom + height * .84)),
                  GATE_AMBER if state == "ready" else SWITCH_STANDBY)
            _path(camera, ((x + 24, bottom + 6), (x + 30, bottom + 6)), color)
        if state == "active":
            _path(camera, ((x - 7, lens), (x - 2, lens - 4), (x + 6, lens + 4)), color)
        elif is_switch:
            _diamond(camera, x, lens, 5, color)
        else:
            _path(camera, ((x - 5, lens + 1), (x, lens - 3), (x + 5, lens + 1)), color)
