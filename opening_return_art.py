"""The torn entrance and falling sigil stones on the final cave return."""

from ctypes import byref
from math import cos, sin

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_soft_light, load_image
from opening_cave import BACKDROP_IMAGE, END_WALL_X, GROUND_Y, WORLD_WIDTH
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


FRACTURE_ATLAS = ASSET_ROOT / "terrain/opening-return-fracture.png"
GATE_CENTER = END_WALL_X + 51
# Height above the floor and irregular offsets from the painted gate's center.
BREACH = (
    (0, -156, 149), (42, -161, 152), (91, -148, 135), (137, -163, 150),
    (209, -150, 137), (269, -162, 155), (335, -141, 147), (401, -165, 154),
    (471, -150, 141), (543, -167, 157), (608, -137, 143), (664, -158, 152),
    (706, -138, 135), (744, -115, 110),
)
BREACH_MESH = grid_indices(9, len(BREACH) - 1)
SLAB_MESH = grid_indices(3, len(BREACH) - 1)
# Atlas cell, start offset, height, width, delay, velocity (x, y), and spin.
FALLING_STONES = (
    (4, 62, 651, 129, .115, 42, 46, 1.4),
    (1, -64, 548, 182, .105, -240, 80, -1.9),
    (2, 27, 471, 165, .145, 80, 35, 2.4),
    (5, -42, 345, 196, .185, -285, 68, -2.4),
    (0, 54, 262, 160, .220, -110, 8, 1.7),
    (3, -58, 163, 171, .255, -205, 45, -3.1),
    (0, 43, 79, 108, .290, 123, 76, 3.3),
    (4, -91, 68, 83, .315, -300, 56, -4.2),
)
# Atlas cell, floor offset, width, and final angle of the low fragments along the jambs.
SETTLED_STONES = (
    (3, -181, 71, 1.2), (1, -144, 82, -.33), (5, -103, 58, .77),
    (0, 83, 66, -1.12), (3, 123, 93, 1.8), (2, 166, 71, -.78),
)
# Rough remains on the torn sides. Use fewer on the shadowed, receding face.
JAMB_STONES = (
    (2, -169, 85, 116, 1.37), (3, -155, 202, 83, -.48),
    (0, -173, 372, 116, 1.31), (1, -149, 502, 89, .21), (2, -159, 645, 96, -1.05),
    (0, 147, 145, 101, -.85), (3, 158, 348, 99, .62), (4, 146, 563, 101, 1.45),
)


def _ease(progress):
    progress = min(1.0, max(0.0, progress))
    return progress * progress * (3 - 2 * progress)


class OpeningReturnArt:
    def __init__(self):
        self.slab = load_image(BACKDROP_IMAGE)
        self.slab_height = WORLD_WIDTH * self.slab.h / self.slab.w
        self.shards = load_image(FRACTURE_ATLAS)
        pico.SDL_SetTextureBlendMode(self.slab.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.shards.texture, pico.SDL_BLENDMODE_BLEND)
        cell_width, cell_height = self.shards.w // 3, self.shards.h // 2
        # The atlas reads left to right, top to bottom; pico2d clip y is measured from the bottom.
        self.cells = tuple((column * cell_width, row * cell_height, cell_width, cell_height)
                           for row in (1, 0) for column in range(3))

    def _visible(self, camera):
        return camera.x - 580 < GATE_CENTER < camera.x + camera.view_width + 580

    def _draw_breach(self, camera, amount):
        vertices = vertex_buffer(len(BREACH) * 10)
        offset = 0
        for row, (height, left, right) in enumerate(BREACH):
            rock = (row * 9) % 17 - 6
            lip = (17 + rock, 27 + rock, 36 + rock)
            recess = (6, 12, 18)
            floor_light = max(0, round((116 - height) / 27))
            interior = (4 + floor_light, 10 + floor_light, 17 + floor_light)
            columns = (
                (left - 32, lip, 0), (left - 14, lip, 110), (left, lip, 206),
                (left + 17, recess, 252), (left + 42, interior, 255),
                (right - 44, interior, 255), (right - 13, recess, 253),
                (right, (12 + rock, 21 + rock, 29 + rock), 211),
                (right + 11, (14, 22, 30), 125), (right + 24, lip, 0),
            )
            for x, color, alpha in columns:
                sx, sy = camera.world_to_screen(GATE_CENTER + x, GROUND_Y + height)
                pack_vertex(vertices, offset, sx, pico.canvas_height - sy, *color,
                            round(alpha * amount), 0, 0)
                offset += VERTEX_SIZE
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(vertices),
                                    BREACH_MESH, len(BREACH_MESH))
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def _draw_detaching_slab(self, camera, elapsed):
        progress = elapsed / .39
        if not 0 < progress < 1:
            return
        fade = 1 - _ease((progress - .43) / .57)
        zoom = 1 + progress * .30
        tilt = progress * .26
        c, s = cos(tilt), sin(tilt)
        tint = (round(72 + 36 * progress), round(86 + 30 * progress), round(102 + 28 * progress))
        vertices = vertex_buffer(len(BREACH) * 4)
        offset = 0
        for height, left, right in BREACH:
            for x, opacity in ((left + 4, 0), (left + 23, 255), (right - 19, 255), (right - 3, 0)):
                dx, dy = x * zoom, (height - 362) * zoom
                sx, sy = camera.world_to_screen(GATE_CENTER + dx * c - dy * s - progress * 68,
                                                GROUND_Y + 362 + dx * s + dy * c - 96 * progress ** 2)
                pack_vertex(vertices, offset, sx, pico.canvas_height - sy, *tint, round(opacity * fade),
                            (GATE_CENTER + x) / WORLD_WIDTH, 1 - (GROUND_Y + height) / self.slab_height)
                offset += VERTEX_SIZE
        pico.SDL_RenderGeometry(pico.renderer, self.slab.texture, vertices, len(vertices),
                                SLAB_MESH, len(SLAB_MESH))

    def _draw_stone(self, camera, cell, x, y, width, angle, tint, alpha, *, clip_floor=False):
        frame = self.cells[cell]
        height = width * frame[3] / frame[2]
        if clip_floor:
            y = max(y, GROUND_Y + height * .21)
        sx, sy = camera.world_to_screen(x, y)
        pico.SDL_SetTextureColorMod(self.shards.texture, *tint)
        pico.SDL_SetTextureAlphaMod(self.shards.texture, alpha)
        self.shards.clip_composite_draw(*frame, angle, "", sx, sy,
                                        width * camera.zoom, height * camera.zoom)

    def draw_gate(self, camera, elapsed):
        """Draw the opened passage behind the actor, leaving the original floor intact."""
        if elapsed <= 0 or not self._visible(camera):
            return
        reveal = _ease(elapsed / .35)
        self._draw_breach(camera, reveal)
        draw_soft_light(camera, (GATE_CENTER, GROUND_Y + 89), (113, 103),
                        (16, 34, 47), round(106 * reveal))
        for cell, x, y, width, angle in JAMB_STONES:
            self._draw_stone(camera, cell, GATE_CENTER + x, GROUND_Y + y, width, angle,
                             (70, 93, 119), round(208 * reveal))
        settle = _ease((elapsed - .54) / .44)
        if settle:
            draw_soft_light(camera, (GATE_CENTER - 30, GROUND_Y + 3), (237, 16),
                            (4, 10, 16), round(139 * settle))
            for cell, x, width, angle in SETTLED_STONES:
                self._draw_stone(camera, cell, GATE_CENTER + x, GROUND_Y, width, angle,
                                 (102, 122, 141), round(239 * settle), clip_floor=True)

    def draw_rubble(self, camera, elapsed):
        """Throw the slab and dust forward during the collapse, in front of the silhouettes."""
        if not 0 < elapsed < 1.72 or not self._visible(camera):
            return
        self._draw_detaching_slab(camera, elapsed)
        for cell, x, height, width, delay, velocity_x, velocity_y, spin in FALLING_STONES:
            age = elapsed - delay
            if not 0 < age < 1.12:
                continue
            y = GROUND_Y + height + velocity_y * age - 710 * age ** 2
            if y <= GROUND_Y - 75:
                continue
            growth = 1 + 1.05 * _ease(age / .65)
            fade = _ease(age / .12) * (1 - _ease((age - .76) / .36))
            self._draw_stone(camera, cell, GATE_CENTER + x + velocity_x * age,
                             y, width * growth, spin * age, (150, 172, 193), round(238 * fade))
        for index in range(8):
            age = elapsed - .15 - index * .054
            if not 0 < age < 1.23:
                continue
            spread = _ease(age / .26) * (1 - _ease((age - .40) / .83))
            center = (GATE_CENTER + (78 - index * 35) - age * (68 + index * 19),
                      GROUND_Y + (37 + 29 * (index % 3)) + age * (15 + index * 8))
            draw_soft_light(camera, center, (87 + 131 * age, 42 + 39 * age),
                            (56, 69, 80), round((83 - 4 * index) * spread))
