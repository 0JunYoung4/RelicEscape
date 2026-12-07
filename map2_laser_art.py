"""Render the ascent's emitter and the beam slices used by its collision check."""

from ctypes import byref
from functools import lru_cache
from math import ceil, exp, sin, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, index_buffer, pack_vertex, vertex_buffer


MACHINERY = ASSET_ROOT / "terrain/map2-machinery"
EMITTER_WIDTH = 180
LENS_CENTER_X = 34
LENS_HEIGHTS = (.087, .187, .288, .388, .488, .590, .692, .794, .895)
COVER_FACING_FRACTION = .25
FIELD_FALLOFF = 24
APERTURE_GLOW_RANGE = 146
CONTACT_GLOW_WIDTH = 18
CONTACT_RIM_WIDTH = 5
EMBER_SPACING = 72


@lru_cache(maxsize=64)
def _field_indices(columns, rows):
    indices = grid_indices(columns, rows)
    # Keep the two halves of each quad apart so SDL software cannot pair triangles
    # from different cells into a single rectangle with the wrong vertex colors.
    order = tuple(indices[start + offset] for half in (0, 3)
                  for start in range(half, len(indices), 6) for offset in range(3))
    return index_buffer(order)


def _snap_axis(samples, project):
    pixels = {round(project(value)): value for value in samples}
    pixels[round(project(samples[0]))] = samples[0]
    return tuple(pixels.items())


def _draw_mesh(camera, columns, rows, color_at):
    if (columns[-1] <= camera.x or columns[0] >= camera.x + camera.view_width
            or rows[-1] <= camera.y or rows[0] >= camera.y + pico.canvas_height / camera.zoom):
        return
    # SDL's software path drops triangles when subpixel grid lines collapse into one pixel.
    columns = _snap_axis(columns, lambda x: camera.world_to_screen(x, 0)[0])
    rows = _snap_axis(rows, lambda y: pico.canvas_height - camera.world_to_screen(0, y)[1])
    stride = len(columns)
    if stride < 2 or len(rows) < 2:
        return
    vertices = vertex_buffer(len(rows) * stride)
    for row, (sy, y) in enumerate(rows):
        for column, (sx, x) in enumerate(columns):
            pack_vertex(vertices, (row * stride + column) * VERTEX_SIZE,
                        sx, sy, *color_at(x, y), 0, 0)
    triangles = _field_indices(stride - 1, len(rows) - 1)
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(vertices), triangles, len(triangles))


def _fill_strip(camera, left, right, rows):
    colors = dict(rows)

    def color_at(x, y):
        color = colors[y]
        return (*color[:3], 0) if x == right else color

    _draw_mesh(camera, (left, right), tuple(colors), color_at)


def _unit(value):
    return max(0, min(1, value))


def _band_edges(beam):
    for index, bounds in enumerate(beam):
        _, bottom, right, top = bounds
        previous = beam[index - 1] if index > 0 else None
        following = beam[index + 1] if index + 1 < len(beam) else None
        lower = previous[0] if previous and previous[3] == bottom else right
        upper = following[0] if following and following[1] == top else right
        yield bounds, lower, upper


def _exposure(bounds, lower, upper, x, y):
    left, bottom, _, top = bounds
    fade_y = min(FIELD_FALLOFF, (top - bottom) / 2)
    return _unit(min((x - left) / FIELD_FALLOFF,
                     max((y - bottom) / fade_y, (x - lower) / FIELD_FALLOFF),
                     max((top - y) / fade_y, (x - upper) / FIELD_FALLOFF)))


def _draw_volume(camera, bands, now, strength, *, charging):
    # Vertices share the same x positions across adjoining bands, including the ends of steps.
    field_right = max(bounds[2] for bounds, _, _ in bands)
    field_left = min(bounds[0] for bounds, _, _ in bands)
    grid = {field_left + (field_right - field_left) * slot / 12 for slot in range(13)}
    for (left, _, right, _), lower, upper in bands:
        grid.update((right - APERTURE_GLOW_RANGE, left, right, lower, upper))
        grid.update(x + offset for x in (left, lower, upper)
                    for offset in (FIELD_FALLOFF / 2, FIELD_FALLOFF))
    for bounds, lower, upper in bands:
        left, bottom, right, top = bounds
        x_samples = tuple(sorted(x for x in grid if left <= x <= right))
        fade = min(FIELD_FALLOFF, (top - bottom) / 2)
        samples = ceil((top - bottom) / 72)
        y_samples = tuple(sorted(
            {bottom, bottom + fade / 2, bottom + fade, top - fade, top - fade / 2, top}
            | {bottom + (top - bottom) * index / samples for index in range(1, samples)}
        ))

        def color_at(x, y):
            d = right - x
            aperture = _unit(1 - d / APERTURE_GLOW_RANGE)
            flow = .76 + .15 * sin(d * .018 + y * .027 - now * 11)
            flow += .09 * sin(d * .026 - y * .043 - now * 16)
            exposure = _exposure(bounds, lower, upper, x, y)
            if charging:
                return 255, 153 + round(17 * aperture), 69, round(strength * flow * exposure)
            alpha = 3 + (strength * flow + 24 * aperture) * exposure
            return 237 + round(18 * aperture), 36 + round(43 * aperture), 53, round(alpha)

        _draw_mesh(camera, x_samples, y_samples, color_at)


def _draw_flow(camera, bands, field_span, now, strength, *, charging):
    field_bottom, field_top = field_span
    field_left = min(bounds[0] for bounds, _, _ in bands)
    source = max(bounds[2] for bounds, _, _ in bands)
    width = source - field_left
    count = 14 if charging else 33
    spacing = (field_top - field_bottom) / count
    for index in range(count):
        length = 53 + (index * 73) % (133 if charging else 229)
        speed = (460 if charging else 780) + (index % 5) * 90
        offset = (now * speed + index * 167) % (width + length)
        head = source - offset
        tail = head + length
        y = field_bottom + spacing * (index + .5)
        y += spacing * .31 * sin(index * 1.546 + now * (3 + index % 3))
        half = (2.8 if charging else 3.5) + index % 4
        for bounds, lower, upper in bands:
            left, bottom, right, top = bounds
            l, r = max(left, head), min(right, tail)
            b, t = max(bottom, y - half), min(top, y + half)
            if l >= r or b >= t:
                continue
            x_samples = tuple(sorted({l, r, *(x for x in
                (head + length * .18, head + length * .52, left + FIELD_FALLOFF) if l < x < r)}))
            y_samples = tuple(sorted({b, t, *(row for row in
                (y - half * .35, y, y + half * .35) if b < row < t)}))

            def color_at(x, row):
                advance = (x - head) / length
                taper = min(advance / .18, (1 - advance) / .82)
                bend = half * .24 * sin(index + advance * 4)
                body = _unit(1 - abs(row - y - bend) / (half * .76))
                visible = _exposure(bounds, lower, upper, x, row)
                alpha = round(strength * taper * body * visible)
                return (255, 182, 90, alpha) if charging else (255, 127 + index % 4 * 16, 106, alpha)

            _draw_mesh(camera, x_samples, y_samples, color_at)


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
                    self._draw_beam(camera, beam, burst, now=now, field_span=(bottom, top))
                    self._draw_impacts(camera, beam, impacts, now, burst)
                lens_color = (255, 173, 132)
                lens_strength = round(184 + 58 * burst)
            else:
                pulse = (1 + sin(now * tau * 3)) / 2
                self._draw_warning(camera, beam, pulse, now=now, field_span=(bottom, top))
                lens_color = (255, 175, 74)
                lens_strength = round(106 + 75 * pulse)
            draw_layer(self.emitter, camera, emitter_bounds)
            for fraction in LENS_HEIGHTS:
                y = bottom + (top - bottom) * fraction
                draw_soft_light(camera, (right + LENS_CENTER_X, y), (15, 26), lens_color, lens_strength)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend)

    @staticmethod
    def _draw_beam(camera, beam, burst, *, now=0, field_span=None):
        bands = tuple(_band_edges(beam))
        span = field_span or (beam[0][1], beam[-1][3])
        _draw_volume(camera, bands, now, round(88 + 27 * burst), charging=False)
        _draw_flow(camera, bands, span, now, round(151 + 37 * burst), charging=False)

    @staticmethod
    def _draw_impacts(camera, beam, impacts, now, burst):
        for face, impact_bottom, impact_top in impacts:
            for left, beam_bottom, right, beam_top in beam:
                if face != left:
                    continue
                bottom, top = max(impact_bottom, beam_bottom), min(impact_top, beam_top)
                if bottom >= top:
                    continue
                glow = (255, 142, 101, round(63 + 36 * burst))
                transparent = (*glow[:3], 0)
                margin = min(14, (top - bottom) / 3)
                _fill_strip(camera, face, min(face + CONTACT_GLOW_WIDTH, right),
                            ((bottom, transparent), (bottom + margin, glow),
                             (top - margin, glow), (top, transparent)))
                count = ceil((top - bottom) / EMBER_SPACING)
                spacing = (top - bottom) / count
                for index in range(count):
                    age = (now * 5 + index * .618 + face * .013) % 1
                    y = bottom + (index + .5) * spacing + (age - .5) * min(24, spacing)
                    rim_bottom, rim_top = max(bottom, y - 9), min(top, y + 9)
                    if rim_bottom < y < rim_top:
                        rim = (255, 221, 167, round(71 + 121 * (1 - age)))
                        tip = (*rim[:3], 0)
                        _fill_strip(camera, face, min(face + CONTACT_RIM_WIDTH, right),
                                    ((rim_bottom, tip), (y, rim), (rim_top, tip)))
                    ember_bottom, ember_top = max(bottom, y - 2), min(top, y + 2)
                    ember_left = face + 4 + age * 21
                    ember_right = min(right, ember_left + 7 + (1 - age) * 19)
                    if ember_left < ember_right and ember_bottom < ember_top:
                        ember = (255, 206, 137, round(210 * (1 - age)))
                        _fill_strip(camera, ember_left, ember_right,
                                    ((ember_bottom, ember), (ember_top, ember)))

    @staticmethod
    def _draw_warning(camera, beam, pulse, *, now=0, field_span=None):
        if not beam:
            return
        bands = tuple(_band_edges(beam))
        span = field_span or (beam[0][1], beam[-1][3])
        _draw_volume(camera, bands, now, round(24 + 20 * pulse), charging=True)
        _draw_flow(camera, bands, span, now, round(68 + 29 * pulse), charging=True)
