"""Shallow depth and entrance haze for the small opening corridor."""

from copy import copy
from ctypes import byref
from math import ceil, exp, sin

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


ART_ROOT = ASSET_ROOT / "terrain/opening-cave-depth-v1"
# Modest separation: this is a narrow passage, not the open caves below it.
FAR_PARALLAX = .45
MID_PARALLAX = .75
NEAR_PARALLAX = 1.06
# The near bank is outside the entrance opening's light path. Preserve its alpha,
# but suppress authored bright faces instead of inheriting the background wash.
NEAR_SHADOW_TINT = (14, 21, 28)


def entrance_exposure(x, y):
    """Static light field from the left opening; independent of the camera."""
    distance = max(0, x + 90)
    center_y = 715 - min(distance, 1500) * .12
    return exp(-distance / 1050) * exp(-((y - center_y) / 360) ** 2)


def shade_midground(x, y, tint):
    """Exposed upper rock catches entrance light; its foot stays in cool shadow."""
    exposure = entrance_exposure(x, y)
    foot = .58 + .42 * max(0, min(1, (y - 380) / 210))
    return tuple(round((ambient + direct * exposure) * foot)
                 for ambient, direct in zip((48, 69, 84), (53, 54, 48)))


def layer_camera(camera, factor):
    """Apply horizontal camera displacement from x=0; keep roof/floor height stable."""
    view = copy(camera)
    view.x = camera.x * factor
    return view


class OpeningCaveArt:
    def __init__(self, width, height, ground_y, world_width):
        self.width, self.height = width, height
        self.ground_y, self.world_width = ground_y, world_width
        self.far = load_image(ART_ROOT / "far-wall.png")
        self.rock = load_image(ART_ROOT / "midground-rock.png")
        self.near = load_image(ART_ROOT / "near-stalagmites.png")
        # SDL geometry reads vertex colors rather than texture color modulation.
        self.far_tint = (110, 126, 139)

    def draw_far(self, camera):
        view = layer_camera(camera, FAR_PARALLAX)
        # Overscan covers both limits and the approach zoom without repeating motifs.
        width = self.world_width + 320
        draw_layer(self.far, view, (-160, 0, width - 160, width * self.far.h / self.far.w),
                   tint=self.far_tint, shade=self.shade_far)

    @staticmethod
    def shade_far(x, y, tint):
        exposure = entrance_exposure(x, y)
        return tuple(round(channel * (ambient + .30 * exposure))
                     for channel, ambient in zip(tint, (.62, .68, .72)))

    def shade_surface(self, x, y, tint=(255, 255, 255)):
        exposure = entrance_exposure(x, self.ground_y)
        # Light reaches the walking lip, not the deep cutaway under it.
        depth = max(.18, min(1, 1 - (self.ground_y - y) / 240))
        return tuple(round((ambient + direct * exposure) * depth)
                     for ambient, direct in zip((118, 134, 150), (54, 52, 42)))

    @staticmethod
    def shade_ceiling(x, y):
        exposure = entrance_exposure(x, y) * .55
        return tuple(round(ambient + direct * exposure)
                     for ambient, direct in zip((40, 55, 69), (30, 35, 35)))

    @staticmethod
    def shade_wall(x, y, tint):
        exposure = entrance_exposure(x, y)
        return tuple(round(channel * (.82 + .18 * exposure)) for channel in tint)

    def draw_fog(self, camera, elapsed=0, *, strength=1.0):
        """A low-alpha air band behind terrain and actors, with no screen-wide wash."""
        left = max(-180, camera.x)
        right = min(self.world_width + 180, camera.x + camera.view_width)
        if left >= right:
            return
        profile = ((-40, 0), (30, .3), (145, 1), (300, .76), (460, .15), (540, 0))
        columns = max(1, ceil((right - left) * camera.zoom / 85))
        geometry = vertex_buffer((columns + 1) * len(profile))
        offset = 0
        for above, density in reversed(profile):
            y = self.ground_y + above
            for column in range(columns + 1):
                x = left + (right - left) * column / columns
                # Entrance humidity catches daylight; it gently thins deeper inside.
                entrance = exp(-max(0, x) / 1150)
                wisp = .88 + .12 * sin(x / 310 + above / 155 - elapsed * .13)
                alpha = round((8 + 25 * entrance) * density * strength * wisp)
                sx, sy = camera.world_to_screen(x, y)
                pack_vertex(geometry, offset, sx, self.height - sy,
                            77, 106, 119, alpha, 0, 0)
                offset += VERTEX_SIZE
        triangles = grid_indices(columns, len(profile) - 1)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            pico.SDL_RenderGeometry(pico.renderer, None, geometry, len(geometry),
                                    triangles, len(triangles))
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def draw_entrance_light(self, camera):
        # Soft overlapping lobes replace the old hard-edged quadrilateral. All are
        # fixed to the entrance, so scrolling cannot switch the light off suddenly.
        for center, radius, opacity in (
            ((-90, 715), (1470, 390), 78),
            ((180, 650), (1080, 265), 48),
            ((630, 540), (1180, 175), 22),
        ):
            draw_soft_light(camera, center, radius, (103, 148, 164), opacity)

    def draw_midground(self, camera, elapsed=0):
        view = layer_camera(camera, MID_PARALLAX)
        # Small overlapping buttresses remain immediately behind the path. Their
        # bases are hidden by the real floor; these shapes never suggest platforms.
        for x, bottom, width, flip in (
            (-240, 380, 670, False),
            (1260, 380, 600, True),
            (2740, 380, 780, False),
            (4100, 380, 640, True),
        ):
            height = width * self.rock.h / self.rock.w
            draw_layer(self.rock, view, (x, bottom, x + width, bottom + height),
                       shade=shade_midground, crop=(1, 0, 0, 1) if flip else None)
        self.draw_fog(camera, elapsed, strength=.30)

    def draw_near(self, camera):
        view = layer_camera(camera, NEAR_PARALLAX)
        # These grow from a separate near bank below the walking plane. Their
        # hidden bases cannot be mistaken for props attached to the playable floor.
        for x, width, flip in (
            (30, 650, False),
            (1830, 450, True),
            (3240, 610, False),
            (4580, 420, True),
        ):
            height = width * self.near.h / self.near.w
            bottom = self.ground_y - 340
            draw_layer(self.near, view,
                       (x - width / 2, bottom, x + width / 2, bottom + height),
                       tint=NEAR_SHADOW_TINT, crop=(1, 0, 0, 1) if flip else None)
