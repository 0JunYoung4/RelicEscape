"""Open negative space and one monumental rear sigil wall."""

from math import ceil, floor

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_parallax, draw_soft_light, load_image
from opening_cave import BACKDROP_IMAGE, GROUND_Y as OPENING_GROUND_Y, WORLD_WIDTH as OPENING_WORLD_WIDTH
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer
from section_layout import collision_bounds


TERRAIN = ASSET_ROOT / "terrain"
OPENING_SLAB_PATCH = (2044, 237, 2172, 639)
# The feathered contour follows irregular stone edges and fades into the rock at its crown.
FACE_CONTOUR = (
    (0, .03, .10, .62), (.09, .08, .06, 1), (.23, .04, .04, 1),
    (.43, .01, .06, 1), (.63, .06, .01, 1), (.80, .03, .06, 1),
    (.91, .10, .11, .66), (1, .19, .20, 0),
)
FACE_COLUMNS = ((0, 0), (.035, .24), (.10, 1), (-.10, 1), (-.035, .26), (0, 0))
FACE_INDICES = grid_indices(len(FACE_COLUMNS) - 1, len(FACE_CONTOUR) - 1)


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


def _draw_sigil_surface(image, camera, bounds, crop, tint, opacity):
    left, bottom, right, top = bounds
    u0, v0, u1, v1 = crop
    width, height = right - left, top - bottom
    count = len(FACE_COLUMNS) * len(FACE_CONTOUR)
    vertices = vertex_buffer(count)
    offset = 0
    for fraction, inset_left, inset_right, vertical in FACE_CONTOUR:
        y = bottom + fraction * height
        v = max(0, min(1, v1 + fraction * (v0 - v1)))
        edge_left, edge_right = left + inset_left * width, right - inset_right * width
        for column, (margin, feather) in enumerate(FACE_COLUMNS):
            x = (edge_left if column < len(FACE_COLUMNS) // 2 else edge_right) + margin * width
            u = max(0, min(1, u0 + (x - left) / width * (u1 - u0)))
            sx, sy = camera.world_to_screen(x, y)
            alpha = round(opacity * feather * vertical)
            pack_vertex(vertices, offset, sx, pico.canvas_height - sy, *tint, alpha, u, v)
            offset += VERTEX_SIZE
    pico.SDL_RenderGeometry(pico.renderer, image.texture, vertices, count, FACE_INDICES, len(FACE_INDICES))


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
        self.slab = load_image(BACKDROP_IMAGE)
        self.sigil_light = load_image(TERRAIN / "opening-sigil-emission.png")
        pico.SDL_SetTextureBlendMode(self.slab.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.sigil_light.texture, pico.SDL_BLENDMODE_ADD)

    def _draw_recess(self, camera):
        left, bottom, right, top = self.recess
        if right <= camera.x or left >= camera.x + camera.view_width:
            return
        x0, y0, x1, y1 = OPENING_SLAB_PATCH
        scale = OPENING_WORLD_WIDTH / self.slab.w
        source_floor = self.slab.h - OPENING_GROUND_Y / scale
        source_top = source_floor - (top - self.floor_y) / scale
        source_bottom = source_floor - (bottom - self.floor_y) / scale
        center = (left + right) / 2
        source_center = (x0 + x1) / 2
        source_left = source_center + (center - left) / scale
        source_right = source_center - (right - center) / scale
        # Use the same world units per texel as the first cave, with mirrored horizontal samples.
        bounds = self.recess
        draw_soft_light(camera, (center, bottom + (top - bottom) * .48),
                        ((right - left) * .61, (top - bottom) * .66), (3, 11, 16), 49)
        _draw_sigil_surface(self.slab, camera, bounds,
                            (source_left / self.slab.w, source_top / self.slab.h,
                             source_right / self.slab.w, source_bottom / self.slab.h),
                            (156, 183, 194), 240)
        _draw_sigil_surface(self.sigil_light, camera, bounds,
                            ((source_left - x0) / (x1 - x0), (source_top - y0) / (y1 - y0),
                             (source_right - x0) / (x1 - x0), (source_bottom - y0) / (y1 - y0)),
                            (153, 203, 233), 100)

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
