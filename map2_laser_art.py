"""Render the ascent's emitter and the beam slices used by its collision check."""

from ctypes import byref
from math import ceil, exp, sin, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


MACHINERY = ASSET_ROOT / "terrain/map2-machinery"
EMITTER_WIDTH = 180
LENS_CENTER_X = 34
LENS_HEIGHTS = (.087, .187, .288, .388, .488, .590, .692, .794, .895)
COVER_FACING_FRACTION = .25
FIELD_EDGE_WIDTH = 3
APERTURE_GLOW_RANGE = 146
CONTACT_GLOW_WIDTH = 18
CONTACT_RIM_WIDTH = 5
EMBER_SPACING = 72


def _fill_strip(camera, left, right, rows, *, hot_aperture=False, fade_right=False):
    if (right <= camera.x or left >= camera.x + camera.view_width or rows[-1][0] <= camera.y
            or rows[0][0] >= camera.y + pico.canvas_height / camera.zoom):
        return
    columns = (left, right)
    if hot_aperture:
        columns = (left, max((left + right) / 2, right - APERTURE_GLOW_RANGE), right)
    stride = len(columns)
    vertices = vertex_buffer(len(rows) * stride)
    for row, (y, color) in enumerate(rows):
        for column, x in enumerate(columns):
            sx, sy = camera.world_to_screen(x, y)
            light = color
            if column == stride - 1:
                if hot_aperture:
                    light = (255, min(255, color[1] + 40), min(255, color[2] + 18), min(255, color[3] + 56))
                elif fade_right:
                    light = (*color[:3], 0)
            pack_vertex(vertices, (row * stride + column) * VERTEX_SIZE,
                        sx, pico.canvas_height - sy, *light, 0, 0)
    triangles = grid_indices(stride - 1, len(rows) - 1)
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(vertices), triangles, len(triangles))


def _fill(camera, left, bottom, right, top, color):
    _fill_strip(camera, left, right, ((bottom, color), (top, color)))


def _color_at(profile, y):
    for (lower, low_color), (upper, top_color) in zip(profile, profile[1:]):
        if y <= upper:
            mix = (y - lower) / (upper - lower)
            return tuple(round(a + (b - a) * mix) for a, b in zip(low_color, top_color))
    return profile[-1][1]


class Map2LaserArt:
    def __init__(self):
        self.emitter = load_image(MACHINERY / "laser-array.png")
        self.cover = load_image(MACHINERY / "laser-cover.png")
        for image in (self.emitter, self.cover):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_cover_facing(self, camera, bounds):
        left, bottom, right, top = bounds
        start = 1 - COVER_FACING_FRACTION
        steel_left = left + (right - left) * start
        draw_layer(self.cover, camera, (steel_left, bottom, right, top), crop=(start, 0, 1, 1))

    def draw(self, camera, laser, phase, beam, now, *, impacts=()):
        _, bottom, right, top = laser["bounds"]
        emitter_bounds = (right, bottom, right + EMITTER_WIDTH, top)
        if phase == "off":
            draw_layer(self.emitter, camera, emitter_bounds)
            return

        blend = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            if phase == "active":
                timing = laser["timing"]
                fire = timing["off"] + timing["warning"]
                elapsed = now % (fire + timing["active"])
                burst = exp(-8 * max(0, elapsed - fire))
                if beam:
                    self._draw_beam(camera, beam, burst, field_span=(bottom, top))
                    self._draw_impacts(camera, beam, impacts, now, burst)
                lens_color = (255, 173, 132)
                lens_strength = round(184 + 58 * burst)
            else:
                pulse = (1 + sin(now * tau * 3)) / 2
                self._draw_warning(camera, beam, pulse)
                lens_color = (255, 175, 74)
                lens_strength = round(106 + 75 * pulse)
            draw_layer(self.emitter, camera, emitter_bounds)
            if phase == "active" and beam:
                _fill(camera, right, bottom, right + 6, top, (*lens_color, lens_strength))
            for fraction in LENS_HEIGHTS:
                y = bottom + (top - bottom) * fraction
                draw_soft_light(camera, (right + LENS_CENTER_X, y), (15, 26), lens_color, lens_strength)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend)

    @staticmethod
    def _draw_beam(camera, beam, burst, *, field_span=None):
        # The whole field ignites together. The stationary ribs line up with the lenses.
        field_bottom, field_top = field_span or (beam[0][1], beam[-1][3])
        height = field_top - field_bottom
        field = (233, 43, 51, round(73 + 30 * burst))
        rib = (255, 147, 105, round(42 + 23 * burst))
        clear = (*rib[:3], 0)
        profile = [(field_bottom, clear)]
        half_width = height * .014
        for fraction in LENS_HEIGHTS:
            y = field_bottom + height * fraction
            profile.extend(((y - half_width, clear), (y, rib), (y + half_width, clear)))
        profile.append((field_top, clear))
        for left, bottom, right, top in beam:
            # Keep a continuous base beneath the separately interpolated lens highlights.
            _fill_strip(camera, left, right, ((bottom, field), (top, field)), hot_aperture=True)
            rows = [(bottom, _color_at(profile, bottom)),
                    *((y, color) for y, color in profile if bottom < y < top),
                    (top, _color_at(profile, top))]
            _fill_strip(camera, left, right, rows)
        Map2LaserArt._draw_limits(camera, beam, (255, 165, 132, round(160 + 65 * burst)),
                                  outline_stops=False)

    @staticmethod
    def _draw_impacts(camera, beam, impacts, now, burst):
        for face, impact_bottom, impact_top in impacts:
            for left, beam_bottom, right, beam_top in beam:
                if face != left:
                    continue
                bottom, top = max(impact_bottom, beam_bottom), min(impact_top, beam_top)
                if bottom >= top:
                    continue
                glow = (255, 142, 101, round(119 + 56 * burst))
                rim = (255, 224, 171, round(177 + 52 * burst))
                for width, color in ((CONTACT_GLOW_WIDTH, glow), (CONTACT_RIM_WIDTH, rim)):
                    _fill_strip(camera, face, min(face + width, right),
                                ((bottom, color), (top, color)), fade_right=True)
                count = ceil((top - bottom) / EMBER_SPACING)
                spacing = (top - bottom) / count
                for index in range(count):
                    age = (now * 5 + index * .618 + face * .013) % 1
                    y = bottom + (index + .5) * spacing + (age - .5) * min(24, spacing)
                    ember_bottom, ember_top = max(bottom, y - 2), min(top, y + 2)
                    ember_left = face + 4 + age * 21
                    ember_right = min(right, ember_left + 7 + (1 - age) * 19)
                    if ember_left < ember_right and ember_bottom < ember_top:
                        ember = (255, 206, 137, round(210 * (1 - age)))
                        _fill_strip(camera, ember_left, ember_right,
                                    ((ember_bottom, ember), (ember_top, ember)), fade_right=True)

    @staticmethod
    def _draw_warning(camera, beam, pulse):
        for left, bottom, right, top in beam:
            _fill(camera, left, bottom, right, top, (255, 147, 62, round(13 + 11 * pulse)))
        Map2LaserArt._draw_limits(camera, beam, (255, 190, 91, round(105 + 70 * pulse)))

    @staticmethod
    def _draw_limits(camera, beam, color, *, outline_stops=True):
        for index, (left, bottom, right, top) in enumerate(beam):
            width = min(FIELD_EDGE_WIDTH, top - bottom)
            meets_previous = index > 0 and beam[index - 1][3] == bottom
            meets_next = index + 1 < len(beam) and top == beam[index + 1][1]
            if outline_stops:
                _fill(camera, left, bottom, min(left + FIELD_EDGE_WIDTH, right), top, color)
            if not meets_previous:
                _fill(camera, left, bottom, right, bottom + width, color)
            if not meets_next:
                _fill(camera, left, top - width, right, top, color)
            if outline_stops and meets_previous:
                previous_left, previous_bottom, _, _ = beam[index - 1]
                if left < previous_left:
                    _fill(camera, left, bottom, previous_left, bottom + width, color)
                elif left > previous_left:
                    _fill(camera, previous_left, max(previous_bottom, bottom - FIELD_EDGE_WIDTH),
                          left, bottom, color)
