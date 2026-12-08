"""The sigil slab, torn passage, and rubble on the final cave return."""

from bisect import bisect_right
from ctypes import byref
import json
from math import isclose, isfinite

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_soft_light, load_image
from opening_cave import END_WALL_X, GROUND_Y, PIT_LEFT
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


FRACTURE_ATLAS = ASSET_ROOT / "terrain/opening-return-fracture.png"
WALL_FALL_ATLAS = ASSET_ROOT / "terrain/opening-return-wall-fall-v2.png"
WALL_FALL_LAYOUT = WALL_FALL_ATLAS.with_suffix(".json")
WALL_SHADOW_TINT = (135, 160, 186)
GATE_CENTER = END_WALL_X + 51
BRIDGE_IMPACT = 1.28
BRIDGE_EDGE = 120
ORIGINAL_WALL_LENGTH = 744
IMPACT_DUST_DURATION = .79
IMPACT_DUST_STAGGER = .026
# Height above the floor and irregular offsets from the painted gate's center.
BREACH = (
    (0, -156, 149), (42, -161, 152), (91, -148, 135), (137, -163, 150),
    (209, -150, 137), (269, -162, 155), (335, -141, 147), (401, -165, 154),
    (471, -150, 141), (543, -167, 157), (608, -137, 143), (664, -158, 152),
    (706, -138, 135), (744, -115, 110),
)
BREACH_MESH = grid_indices(9, len(BREACH) - 1)
# Atlas cell, start offset, height, width, delay, velocity (x, y), and spin.
FALLING_STONES = (
    (4, 114, 651, 49, .25, 44, 40, 1.4),
    (1, -134, 548, 70, .23, -164, 64, -1.9),
    (2, 107, 471, 57, .29, 74, 35, 2.4),
    (5, -132, 345, 64, .34, -171, 63, -2.4),
    (0, 124, 250, 52, .38, -76, 24, 1.7),
    (3, -135, 139, 64, .43, -107, 45, -3.1),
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


def _finite_number(value):
    return type(value) in (int, float) and isfinite(value)


def _wall_frames(atlas, layout_path):
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    frames = layout.get("frames") if isinstance(layout, dict) else None
    if not isinstance(frames, list) or len(frames) < 2:
        raise ValueError("문양벽 스프라이트에는 넘어지는 자세와 착지 자세가 필요합니다.")

    result = []
    previous_start = -1
    for frame in frames:
        if not isinstance(frame, dict):
            raise ValueError("문양벽 스프라이트의 프레임 형식이 올바르지 않습니다.")
        start, source = frame.get("start"), frame.get("source")
        position, size = frame.get("position"), frame.get("size")
        if not _finite_number(start) or not 0 <= start <= 1 or start <= previous_start:
            raise ValueError("문양벽 스프라이트의 시작 시간은 0에서 1까지 순서대로 배치해야 합니다.")
        if (not isinstance(source, list) or len(source) != 4
                or not all(type(value) is int for value in source)):
            raise ValueError("문양벽 스프라이트의 원본 범위에는 정수 좌표 네 개가 필요합니다.")
        left, top, width, height = source
        if not (0 <= left < left + width <= atlas.w and 0 <= top < top + height <= atlas.h):
            raise ValueError("문양벽 스프라이트의 원본 범위가 이미지 안에 있어야 합니다.")
        if not all(isinstance(pair, list) and len(pair) == 2 and all(map(_finite_number, pair))
                   for pair in (position, size)) or min(size) <= 0:
            raise ValueError("문양벽 스프라이트의 위치와 크기가 올바르지 않습니다.")
        clip = left, atlas.h - top - height, width, height
        result.append((start, clip, tuple(position), tuple(size)))
        previous_start = start

    last_start, _, (left, bottom), (width, height) = result[-1]
    if result[0][0] != 0 or last_start != 1:
        raise ValueError("문양벽 애니메이션은 0에서 시작하고 1에서 착지해야 합니다.")
    if left > PIT_LEFT - END_WALL_X or left + width < 0 or not isclose(bottom + height, 0, abs_tol=1e-6):
        raise ValueError("착지한 문양벽 스프라이트는 구덩이 양쪽에 닿고 바닥 높이와 맞아야 합니다.")
    upright_height = result[0][3][1]
    if (not isclose(upright_height, ORIGINAL_WALL_LENGTH, rel_tol=.035)
            or not isclose(width, upright_height, rel_tol=.025)):
        raise ValueError("문양벽은 서 있을 때와 바닥에 누웠을 때 같은 길이를 유지해야 합니다.")
    return tuple(result)


class OpeningReturnArt:
    def __init__(self):
        self.wall_atlas = load_image(WALL_FALL_ATLAS)
        self.wall_frames = _wall_frames(self.wall_atlas, WALL_FALL_LAYOUT)
        self.wall_starts = tuple(frame[0] for frame in self.wall_frames)
        self.plate_left = END_WALL_X + self.wall_frames[-1][2][0]
        moving_left = END_WALL_X + min(position[0] for _, _, position, _ in self.wall_frames)
        moving_right = END_WALL_X + max(position[0] + size[0] for _, _, position, size in self.wall_frames)
        self.visible_span = (min(GATE_CENTER - 580, moving_left - 300), max(GATE_CENTER + 580, moving_right))
        self.dust_origins = (self.plate_left + 18, self.plate_left + 56, self.plate_left + 108,
                             PIT_LEFT - 55, PIT_LEFT - 18, PIT_LEFT + 35, PIT_LEFT + 94, END_WALL_X - 35)
        self.shards = load_image(FRACTURE_ATLAS)
        pico.SDL_SetTextureBlendMode(self.wall_atlas.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.shards.texture, pico.SDL_BLENDMODE_BLEND)
        cell_width, cell_height = self.shards.w // 3, self.shards.h // 2
        # The atlas reads left to right, top to bottom; pico2d clip y is measured from the bottom.
        self.cells = tuple((column * cell_width, row * cell_height, cell_width, cell_height)
                           for row in (1, 0) for column in range(3))

    def _visible(self, camera):
        left, right = self.visible_span
        return camera.x < right and camera.x + camera.view_width > left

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

    def _draw_toppling_slab(self, camera, elapsed):
        progress = min(1, elapsed / BRIDGE_IMPACT)
        index = bisect_right(self.wall_starts, progress) - 1
        _, source, (left, bottom), (width, height) = self.wall_frames[index]
        x, y = camera.world_to_screen(END_WALL_X + left, GROUND_Y + bottom)
        # The first frame is cut from the already lit cave wall. Only the authored poses emerge from shadow.
        tint = (255, 255, 255)
        if index != 0:
            exposure = _ease(progress / .48)
            tint = tuple(round(channel + (255 - channel) * exposure) for channel in WALL_SHADOW_TINT)
        pico.SDL_SetTextureColorMod(self.wall_atlas.texture, *tint)
        self.wall_atlas.clip_draw_to_origin(*source, x, y, width * camera.zoom, height * camera.zoom)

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
        """Reveal the passage and leave the slab over the pit beneath the player."""
        if elapsed <= 0 or not self._visible(camera):
            return
        reveal = _ease(elapsed / .24)
        self._draw_breach(camera, reveal)
        draw_soft_light(camera, (GATE_CENTER, GROUND_Y + 89), (113, 103),
                        (16, 34, 47), round(106 * reveal))
        for cell, x, y, width, angle in JAMB_STONES:
            self._draw_stone(camera, cell, GATE_CENTER + x, GROUND_Y + y, width, angle,
                             (70, 93, 119), round(208 * reveal))
        self._draw_toppling_slab(camera, elapsed)
        settle = _ease((elapsed - BRIDGE_IMPACT) / .43)
        if settle:
            draw_soft_light(camera, (GATE_CENTER - 30, GROUND_Y + 3), (237, 16),
                            (4, 10, 16), round(139 * settle))
            for cell, x, width, angle in SETTLED_STONES:
                self._draw_stone(camera, cell, GATE_CENTER + x, GROUND_Y, width, angle,
                                 (102, 122, 141), round(239 * settle), clip_floor=True)
            for cell, x, width, angle in ((3, self.plate_left + 12, 49, -.16), (0, PIT_LEFT + 17, 35, .12)):
                self._draw_stone(camera, cell, x, GROUND_Y, width, angle,
                                 (84, 104, 123), round(196 * settle), clip_floor=True)

    def draw_rubble(self, camera, elapsed):
        """Cast small edge chips and impact dust in front of the silhouettes."""
        dust_end = BRIDGE_IMPACT + IMPACT_DUST_DURATION + (len(self.dust_origins) - 1) * IMPACT_DUST_STAGGER
        if not 0 < elapsed < dust_end or not self._visible(camera):
            return
        for cell, x, height, width, delay, velocity_x, velocity_y, spin in FALLING_STONES:
            age = elapsed - delay
            if not 0 < age < 1.12:
                continue
            y = GROUND_Y + height + velocity_y * age - 710 * age ** 2
            if y <= GROUND_Y - 75:
                continue
            growth = 1 + .50 * _ease(age / .65)
            fade = _ease(age / .12) * (1 - _ease((age - .76) / .36))
            self._draw_stone(camera, cell, GATE_CENTER + x + velocity_x * age,
                             y, width * growth, spin * age, (150, 172, 193), round(238 * fade))
        for index, origin in enumerate(self.dust_origins):
            age = elapsed - BRIDGE_IMPACT - index * IMPACT_DUST_STAGGER
            if not 0 < age < IMPACT_DUST_DURATION:
                continue
            spread = _ease(age / .11) * (1 - _ease((age - .24) / (IMPACT_DUST_DURATION - .24)))
            center = (origin - age * (42 + index * 13),
                      GROUND_Y + 12 + age * (37 + index * 11))
            draw_soft_light(camera, center, (48 + 115 * age, 19 + 68 * age),
                            (67, 82, 94), round((117 - 8 * index) * spread))
