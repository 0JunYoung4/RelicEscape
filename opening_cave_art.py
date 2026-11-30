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
NEAR_PARALLAX = 1.06
SMALL_NEAR_PARALLAX = 1.10
# The near bank is outside the entrance opening's light path. Preserve its alpha,
# but suppress authored bright faces instead of inheriting the background wash.
NEAR_SHADOW_TINT = (5, 9, 14)


def near_face_shade(bounds, exposure=1.0):
    """Approximate volume under dim indirect light without relighting the whole bank."""
    left, bottom, right, top = bounds

    def shade(x, y, tint):
        u = max(0, min(1, (x - left) / (right - left)))
        height = max(0, min(1, ((y - bottom) / (top - bottom) - .18) / .82))
        height = height * height * (3 - 2 * height)
        # An open upward/left face receives some ceiling bounce. Front/right
        # faces and the base remain occluded; authored rock planes supply detail.
        facing = .24 + .76 * (1 - u) ** .65
        gain = height * facing * exposure
        return tuple(round(shadow + bounce * gain)
                     for shadow, bounce in zip(NEAR_SHADOW_TINT, (80, 100, 112)))

    return shade


def entrance_exposure(x, y):
    """Static light field from the left opening; independent of the camera."""
    distance = max(0, x + 90)
    center_y = 715 - min(distance, 1500) * .12
    return exp(-distance / 1050) * exp(-((y - center_y) / 360) ** 2)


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
        self.near = load_image(ART_ROOT / "near-stalagmites.png")
        self.small_near = load_image(ART_ROOT / "near-small-stones.png")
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
        # The middle-distance rock masses were removed; keep only the thin air layer.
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
            bounds = (x - width / 2, bottom, x + width / 2, bottom + height)
            draw_layer(self.near, view, bounds, shade=near_face_shade(bounds),
                       crop=(1, 0, 0, 1) if flip else None)
        # Short clusters sit closer to the camera and overlap only the lower bank.
        # Their feet stay below the viewport or dissolve into its unlit base.
        view = layer_camera(camera, SMALL_NEAR_PARALLAX)
        for x, bottom, width, flip, exposure in (
            (560, 130, 260, False, .95),
            (1280, 145, 180, True, .80),
            (2390, 100, 300, True, 1.00),
            (3010, 135, 200, False, .86),
            (4020, 125, 260, False, .92),
            (5320, 125, 210, True, .78),
        ):
            height = width * self.small_near.h / self.small_near.w
            bounds = (x - width / 2, bottom, x + width / 2, bottom + height)
            draw_layer(self.small_near, view, bounds, shade=near_face_shade(bounds, exposure),
                       crop=(1, 0, 0, 1) if flip else None)
