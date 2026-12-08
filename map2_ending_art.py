"""Open negative space and one monumental rear sigil wall."""

from math import ceil, cos, floor, pi, sin

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_parallax, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, index_buffer, pack_vertex, vertex_buffer
from section_layout import collision_bounds


TERRAIN = ASSET_ROOT / "terrain"
OPENING_SLAB_PATCH = (2044, 237, 2172, 639)
ARCH_STEPS = 20
ARCH_INDICES = index_buffer(tuple(
    index for side in range(1, ARCH_STEPS + 4)
    for index in (0, side, side + 1 if side < ARCH_STEPS + 3 else 1)
))


def _tile(image, camera, bounds, size, tint, screen_height):
    left, bottom, right, top = bounds
    width, height = size
    first_column = max(0, floor((camera.x - left) / width))
    last_column = ceil((min(right, camera.x + camera.view_width) - left) / width)
    first_row = max(0, floor((camera.y - bottom) / height))
    last_row = ceil((min(top, camera.y + screen_height / camera.zoom) - bottom) / height)
    for column in range(first_column, last_column):
        x = left + column * width
        x2 = min(right, x + width)
        for row in range(first_row, last_row):
            y = bottom + row * height
            y2 = min(top, y + height)
            draw_layer(image, camera, (x, y, x2, y2), tint=tint,
                       crop=(0, 1 - (y2 - y) / height, (x2 - x) / width, 1))


def _draw_arch_plane(camera, bounds, stone, shadow):
    left, bottom, right, top = bounds
    half = (right - left) / 2
    center = left + half
    cap = min(half, (top - bottom) * .38)
    spring = top - cap
    vertices = vertex_buffer(ARCH_STEPS + 4)
    points = [(center, bottom + (top - bottom) * .45), (left, bottom)]
    points.extend((center - half * cos(pi * step / ARCH_STEPS),
                   spring + cap * sin(pi * step / ARCH_STEPS))
                  for step in range(ARCH_STEPS + 1))
    points.append((right, bottom))
    for index, (x, y) in enumerate(points):
        sx, sy = camera.world_to_screen(x, y)
        color = stone if index == 0 or y > spring else shadow
        pack_vertex(vertices, index * VERTEX_SIZE, sx, pico.canvas_height - sy, *color, 255, 0, 0)
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(points), ARCH_INDICES, len(ARCH_INDICES))


class Map2EndingArt:
    def __init__(self, section):
        left, bottom, width, height = section["bounds"]
        self.bounds = left, bottom, left + width, bottom + height
        self.floor_y = section["spawn"][1]
        self.wall_bounds = next(collision_bounds(obj) for obj in section["objects"] if obj.get("role") == "wall")
        self.recess = section["recess_bounds"]
        self.lights = section.get("exit_lights", ())
        self.far_wall = load_image(TERRAIN / "opening-cave-depth-v1/far-wall.png")
        self.wall = load_image(TERRAIN / "map2-wall-masonry/shaft-wall.png")
        self.foundation = load_image(TERRAIN / "map2-wall-masonry/wall-course.png")
        self.floor = load_image(TERRAIN / "opening-cave-floor-v1.png")
        self.slab = load_image(TERRAIN / "opening-cave-backdrop-rune-v7.png")
        self.sigil_light = load_image(TERRAIN / "opening-sigil-emission.png")
        pico.SDL_SetTextureBlendMode(self.sigil_light.texture, pico.SDL_BLENDMODE_ADD)

    def _draw_recess(self, camera):
        left, bottom, right, top = self.recess
        if right <= camera.x or left >= camera.x + camera.view_width:
            return
        _draw_arch_plane(camera, self.recess, (60, 79, 91), (28, 43, 53))
        _draw_arch_plane(camera, (left + 13, bottom, right - 13, top - 18),
                         (29, 43, 55), (12, 22, 28))
        _draw_arch_plane(camera, (left + 26, bottom, right - 26, top - 36),
                         (11, 23, 31), (5, 13, 19))
        height = (top - bottom) * .77
        base = bottom + 14
        x0, y0, x1, y1 = OPENING_SLAB_PATCH
        half_width = height * (x1 - x0) / (2 * (y1 - y0))
        center = (left + right) / 2
        slab = (center - half_width, base, center + half_width, base + height)
        # The opposite face keeps the opening cave's carving, viewed from behind.
        draw_layer(self.slab, camera, slab, tint=(145, 174, 189),
                   crop=(x1 / self.slab.w, y0 / self.slab.h, x0 / self.slab.w, y1 / self.slab.h))
        draw_layer(self.sigil_light, camera, slab, crop=(1, 0, 0, 1), opacity=151)

    def draw(self, camera, screen_height):
        left, bottom, right, _ = self.bounds
        floor_y = self.floor_y
        pico.draw_rectangle(0, 0, camera.screen_width, screen_height, 10, 19, 27, filled=True)
        draw_parallax(self.far_wall, camera, screen_height, (left, floor_y - 50, right, 1140), (39, 63, 78))
        for light in self.lights:
            if light["layer"] == "background":
                draw_soft_light(camera, light["center"], light["radius"], light["color"], light["opacity"])

        wall_left, wall_bottom, wall_right, wall_top = self.wall_bounds
        _tile(self.wall, camera, self.wall_bounds, (wall_right - wall_left, 845),
              (175, 196, 207), screen_height)
        x, y = camera.world_to_screen(wall_right, max(wall_bottom, camera.y))
        _, y2 = camera.world_to_screen(wall_right, wall_top)
        if 0 <= x <= camera.screen_width:
            pico.draw_line(round(x) - 1, round(y), round(x) - 1, min(round(y2), screen_height), 50, 70, 82)
        self._draw_recess(camera)

        _tile(self.foundation, camera, (left, bottom, right, floor_y), (230, 288),
              (48, 68, 82), screen_height)
        _tile(self.floor, camera, (left, floor_y - 74, right, floor_y), (620, 81),
              (119, 144, 154), screen_height)
        _, y = camera.world_to_screen(left, floor_y)
        if 0 <= y <= screen_height:
            pico.draw_line(0, round(y) - 1, camera.screen_width, round(y) - 1, 90, 107, 113)
        for light in self.lights:
            if light["layer"] == "play":
                draw_soft_light(camera, light["center"], light["radius"], light["color"], light["opacity"])
