"""The last view from inside the opening cave."""

from ctypes import byref
from math import hypot

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from lower_route_atmosphere import load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


ART_ROOT = ASSET_ROOT / "cinematics"
TUNING = GAMEPLAY.ending_cinematic
LIGHT_ORIGIN = (.50, .43)
PLAYER_FEET = (.50, .845)
PLAYER_HEIGHT = .24
CAMERA_PUSH = .055
LIGHT_COLUMNS, LIGHT_ROWS = 36, 24
LIGHT_INDICES = grid_indices(LIGHT_COLUMNS, LIGHT_ROWS)


def _smooth(value):
    value = min(1., max(0., value))
    return value * value * (3. - 2. * value)


def _draw_light(width, height, radius, color, strength, *, veil=0.):
    """Spread diffused light from the mouth over the logical viewport."""
    rx, ry = radius
    origin_x, origin_y = LIGHT_ORIGIN
    vertices = vertex_buffer((LIGHT_COLUMNS + 1) * (LIGHT_ROWS + 1))
    offset = 0
    for row in range(LIGHT_ROWS + 1):
        y = row / LIGHT_ROWS
        dy = (y - origin_y) / ry
        for column in range(LIGHT_COLUMNS + 1):
            x = column / LIGHT_COLUMNS
            radius_distance = hypot((x - origin_x) / rx, dy)
            local_light = strength * _smooth(1. - radius_distance)
            alpha = round(255 * (veil + (1. - veil) * local_light))
            pack_vertex(vertices, offset, x * width, y * height, *color, alpha, 0, 0)
            offset += VERTEX_SIZE
    previous = pico.SDL_BlendMode()
    pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
    pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
    try:
        pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(vertices), LIGHT_INDICES, len(LIGHT_INDICES))
    finally:
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)


class EndingCinematic:
    def __init__(self):
        self.cave = load_image(ART_ROOT / "ending-cave-mouth.png")
        self.player = load_image(ART_ROOT / "ending-player-rear.png")
        pico.SDL_SetTextureBlendMode(self.player.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureColorMod(self.player.texture, 0, 0, 0)
        self.white_at = TUNING.shot_hold_seconds + TUNING.bloom_seconds
        self.duration = self.white_at + TUNING.white_hold_seconds

    def draw(self, width, height, elapsed):
        if elapsed >= self.white_at:
            pico.SDL_SetRenderDrawColor(pico.renderer, 255, 255, 255, 255)
            pico.SDL_RenderFillRect(pico.renderer, None)
            return

        zoom = 1. + CAMERA_PUSH * _smooth(elapsed / self.white_at)
        cave_scale = zoom * max(width / self.cave.w, height / self.cave.h)
        cave_width, cave_height = self.cave.w * cave_scale, self.cave.h * cave_scale
        origin_x, origin_y = LIGHT_ORIGIN
        bounds = pico.SDL_FRect(
            origin_x * (width - cave_width), origin_y * (height - cave_height),
            cave_width, cave_height,
        )
        pico.SDL_RenderCopyF(pico.renderer, self.cave.texture, None, bounds)

        glow = _smooth((elapsed - TUNING.shot_hold_seconds) / TUNING.bloom_seconds)
        if glow > 0.:
            _draw_light(width, height, (.20 + .66 * glow, .32 + .62 * glow),
                        (255, 249, 234), .95 * glow)

        feet_x, feet_y = PLAYER_FEET
        feet_x = width * (origin_x + (feet_x - origin_x) * zoom)
        feet_y = height * (origin_y + (feet_y - origin_y) * zoom)
        player_height = PLAYER_HEIGHT * height * zoom
        player_width = player_height * self.player.w / self.player.h
        bounds = pico.SDL_FRect(feet_x - player_width / 2, feet_y - player_height,
                                player_width, player_height)
        pico.SDL_RenderCopyF(pico.renderer, self.player.texture, None, bounds)

        glare = _smooth((glow - .24) / .76)
        if glare > 0.:
            veil = _smooth((glare - .42) / .58)
            _draw_light(width, height, (.24 + 1.02 * glare, .36 + .91 * glare),
                        (255, 255, 255), glare, veil=veil)
