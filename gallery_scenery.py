"""Independent root-cave planes and rear illumination for the relic corridor."""

from copy import copy
from ctypes import byref
from math import ceil, exp, sin
from time import perf_counter

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


ART_ROOT = ASSET_ROOT / "terrain/relic-gallery-depth-v1"
DECOR_ROOT = ASSET_ROOT / "terrain/moss-grotto-floor-decor"
FAR_PARALLAX = .25
MID_PARALLAX = .60
NEAR_PARALLAX = 1.10
TERRAIN_TINT = (160, 188, 178)
CANOPY_TINT = (112, 145, 138)


class GalleryScenery:
    def __init__(self, width, height, world_width, ceiling, relic_x):
        self.width, self.height = width, height
        self.world_width, self.ceiling, self.relic_x = world_width, ceiling, relic_x
        # All planes share this fixed composition at the normal shrine view.
        self.reference_x = relic_x - 960
        self.light_x = relic_x + 180
        self.far = load_image(ART_ROOT / "far-cavern.png")
        self.root = load_image(ART_ROOT / "midground-root.png")
        self.near = {name: load_image(DECOR_ROOT / f"{name}.png") for name in (
            "shadow-wall-root-hook", "near-shadow-rounded-leaves",
            "shadow-fern-scroll", "shadow-low-moss-lobes",
        )}
        self.started = perf_counter()

    def layer_camera(self, camera, factor):
        view = copy(camera)
        view.x = self.reference_x + (camera.x - self.reference_x) * factor
        return view

    def draw_far(self, camera):
        view = self.layer_camera(camera, FAR_PARALLAX)
        draw_layer(self.far, view,
                   (self.light_x - 2400, -400, self.light_x + 2400, 1200),
                   tint=(142, 178, 181))

    def _fog(self, camera, elapsed, strength):
        view = self.layer_camera(camera, .40)
        left, right = view.x, view.x + view.view_width
        profile = ((-80, 0), (20, .38), (170, 1), (380, .64), (690, 0))
        columns = max(1, ceil(self.width / 85))
        geometry = vertex_buffer((columns + 1) * len(profile))
        offset = 0
        for y, density in reversed(profile):
            for column in range(columns + 1):
                x = left + (right - left) * column / columns
                distance = exp(-((x - self.light_x) / 1050) ** 2)
                wisp = .9 + .1 * sin(x / 330 + y / 180 - elapsed * .10)
                alpha = round((8 + 15 * distance) * density * strength * wisp)
                sx, sy = view.world_to_screen(x, y)
                pack_vertex(geometry, offset, sx, self.height - sy,
                            58, 99, 108, alpha, 0, 0)
                offset += VERTEX_SIZE
        triangles = grid_indices(columns, len(profile) - 1)
        pico.SDL_RenderGeometry(pico.renderer, None, geometry, len(geometry), triangles, len(triangles))

    def draw_backlight(self, camera, *, collected=False, elapsed=None):
        elapsed = perf_counter() - self.started if elapsed is None else elapsed
        strength = (.55 if collected else 1) * (.97 + .03 * sin(elapsed * .9))
        view = self.layer_camera(camera, FAR_PARALLAX)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        try:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
            self._fog(camera, elapsed, 1.0)
            draw_soft_light(view, (self.light_x, 540), (680, 470), (94, 155, 165), round(36 * strength))
            draw_soft_light(view, (self.light_x + 50, 670), (95, 125),
                            (170, 215, 225), round(90 * strength))
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
            for shift, width, opacity in ((-85, 240, 24), (60, 170, 40)):
                rows = ((740, .22, 0), (660, .35, .65), (470, .72, 1),
                        (110, 1.1, .30), (-60, 1.2, 0))
                geometry = vertex_buffer(25)
                offset = 0
                for y, spread, fade in rows:
                    center = self.light_x + shift + (y - 110) * .22
                    for across, weight in ((-1, 0), (-.5, .64), (0, 1), (.5, .64), (1, 0)):
                        sx, sy = view.world_to_screen(center + width * spread * across, y)
                        pack_vertex(geometry, offset, sx, self.height - sy, 132, 198, 217,
                                    round(opacity * fade * weight * strength), 0, 0)
                        offset += VERTEX_SIZE
                triangles = grid_indices(4, 4)
                pico.SDL_RenderGeometry(pico.renderer, None, geometry, 25, triangles, len(triangles))
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def draw_midground(self, camera, elapsed=None):
        elapsed = perf_counter() - self.started if elapsed is None else elapsed
        view = self.layer_camera(camera, MID_PARALLAX)
        for x, bottom, width, height, flip in (
            (1650, -50, 700, 1150, False),
            (3300, -35, 650, 1000, True),
            (4080, -40, 640, 960, False),
            (6060, -60, 800, 1200, True),
        ):
            bounds = (x, bottom, x + width, bottom + height)

            def shade(px, py, tint, bounds=bounds):
                left, low, right, top = bounds
                u = max(0, min(1, (px - left) / (right - left)))
                height = max(.30, min(1, (py - low) / 280))
                # Light passes behind the root. Only its side planes catch bounce.
                edge = abs(u - .5) * 2
                return tuple(round((ambient + rim * edge) * height)
                             for ambient, rim in zip((55, 88, 86), (35, 39, 40)))

            draw_layer(self.root, view, bounds, shade=shade,
                       crop=(1, 0, 0, 1) if flip else None)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            self._fog(camera, elapsed, .35)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def draw_background(self, camera, *, collected=False, elapsed=None):
        pico.draw_rectangle(0, 0, self.width, self.height, 5, 16, 21, filled=True)
        self.draw_far(camera)
        self.draw_backlight(camera, collected=collected, elapsed=elapsed)
        self.draw_midground(camera, elapsed=elapsed)

    def draw_foreground(self, camera):
        view = self.layer_camera(camera, NEAR_PARALLAX)
        for name, x, bottom, width, flip in (
            ("shadow-wall-root-hook", -400, -260, 520, False),
            ("near-shadow-rounded-leaves", 720, -225, 340, True),
            ("shadow-fern-scroll", 2050, -230, 340, True),
            ("shadow-low-moss-lobes", 3550, -205, 470, False),
            ("shadow-wall-root-hook", 4480, -260, 480, True),
            ("near-shadow-rounded-leaves", 6100, -235, 360, False),
        ):
            image = self.near[name]
            height = width * image.h / image.w
            # Independent plants can overlap the feet, not the player's head or relic.
            bottom = min(bottom, 80 - height)
            bounds = (x - width / 2, bottom, x + width / 2, bottom + height)

            def shade(px, py, tint, bounds=bounds):
                left, low, right, top = bounds
                h = max(0, min(1, ((py - low) / (top - low) - .15) / .85))
                side = .35 + .65 * abs((px - left) / (right - left) - .5) * 2
                gain = h * side
                return tuple(round(dark + bounce * gain)
                             for dark, bounce in zip((9, 17, 20), (48, 66, 65)))

            draw_layer(image, view, bounds, shade=shade,
                       crop=(1, 0, 0, 1) if flip else None)
