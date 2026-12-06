"""Render the ascent's emitter and the beam slices used by its collision check."""

from ctypes import byref
from math import ceil, sin, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


MACHINERY = ASSET_ROOT / "terrain/map2-machinery"
EMITTER_WIDTH = 56
EMITTER_HEIGHT = 43
COVER_FACING_FRACTION = .25
WARNING_SPACING = 32
WARNING_LENGTH = 18
BEAM_PROFILE = (
    (0, (194, 31, 66, 72)),
    (.24, (246, 48, 76, 226)),
    (.40, (255, 174, 144, 255)),
    (.48, (255, 241, 205, 255)),
    (.52, (255, 241, 205, 255)),
    (.60, (255, 174, 144, 255)),
    (.76, (246, 48, 76, 226)),
    (1, (194, 31, 66, 72)),
)


def _fill_strip(camera, left, right, rows):
    if (right <= camera.x or left >= camera.x + camera.view_width or rows[-1][0] <= camera.y
            or rows[0][0] >= camera.y + pico.canvas_height / camera.zoom):
        return
    vertices = vertex_buffer(len(rows) * 2)
    for row, (y, color) in enumerate(rows):
        for column, x in enumerate((left, right)):
            sx, sy = camera.world_to_screen(x, y)
            pack_vertex(vertices, (row * 2 + column) * VERTEX_SIZE,
                        sx, pico.canvas_height - sy, *color, 0, 0)
    triangles = grid_indices(1, len(rows) - 1)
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
        self.emitter = load_image(MACHINERY / "laser-emitter.png")
        self.cover = load_image(MACHINERY / "laser-cover.png")
        for image in (self.emitter, self.cover):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_cover_facing(self, camera, bounds):
        left, bottom, right, top = bounds
        start = 1 - COVER_FACING_FRACTION
        steel_left = left + (right - left) * start
        draw_layer(self.cover, camera, (steel_left, bottom, right, top), crop=(start, 0, 1, 1))

    def draw(self, camera, laser, phase, beam, now):
        _, bottom, right, top = laser["bounds"]
        height = laser["beam_height"]
        emitter_y = bottom + height / 2
        blend = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            _fill(camera, right + 27, bottom - 18, right + 47, top + 18, (14, 24, 31, 255))
            _fill(camera, right + 29, bottom - 18, right + 32, top + 18, (72, 92, 100, 255))
            _fill(camera, right + 41, bottom - 18, right + 44, top + 18, (55, 77, 87, 255))

            if phase == "active" and beam:
                sweep_bottom = min(bounds[1] for bounds in beam)
                sweep_top = max(bounds[3] for bounds in beam)
                emitter_y = (sweep_bottom + sweep_top) / 2
                self._draw_beam(camera, beam, sweep_bottom, sweep_top)
            elif phase == "warning":
                self._draw_warning(camera, beam, now)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend)

        draw_layer(self.emitter, camera, (right, emitter_y - EMITTER_HEIGHT / 2,
                                         right + EMITTER_WIDTH, emitter_y + EMITTER_HEIGHT / 2))
        if phase == "warning":
            strength = round(167 + 50 * sin(now * tau * 6))
            draw_soft_light(camera, (right + 7, emitter_y), (7, 5), (255, 181, 76), strength)
        elif phase == "active" and beam:
            draw_soft_light(camera, (right + 7, emitter_y), (7, 5), (255, 141, 114), 240)

    @staticmethod
    def _draw_beam(camera, beam, sweep_bottom, sweep_top):
        # A split sweep keeps its original cross-section across both cover edges.
        profile = [(sweep_bottom + offset * (sweep_top - sweep_bottom), color)
                   for offset, color in BEAM_PROFILE]
        for left, bottom, right, top in beam:
            rows = [(bottom, _color_at(profile, bottom)),
                    *((y, color) for y, color in profile if bottom < y < top),
                    (top, _color_at(profile, top))]
            _fill_strip(camera, left, right, rows)

    @staticmethod
    def _draw_warning(camera, beam, now):
        strength = round(151 + 48 * sin(now * tau * 6))
        color = (255, 190, 91, strength)
        for left, bottom, right, top in beam:
            center = (bottom + top) / 2
            half_thickness = min(1.5, (top - bottom) / 2)
            for index in range(ceil((right - left) / WARNING_SPACING)):
                x = left + index * WARNING_SPACING
                _fill(camera, x, center - half_thickness, min(right, x + WARNING_LENGTH),
                      center + half_thickness, color)
