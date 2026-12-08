"""The ascent's leftward summit passage and automatic checkpoint beacon."""

from math import ceil, cos, exp, floor, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, index_buffer, pack_vertex, vertex_buffer
from section_layout import collision_bounds


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-summit"
CHECKPOINT_TEAL = (119, 228, 191)
PLINTH_LAMP_Y = 34.5
PASSAGE_DARK = (6, 12, 18)
PASSAGE_WALL_TINT = (86, 107, 119)
PASSAGE_LIGHT_FALLOFF = .85
PASSAGE_AMBIENT = .3


class Map2SummitArt:
    def __init__(self, section=None, *, terrain=None):
        self.plinth = load_image(ASSET_DIRECTORY / "checkpoint-plinth.png")
        self.terrain = terrain
        self.passage_floor_name = None
        if section is not None:
            self.passage_floor_name = section["checkpoint"]["platform"]
            platform = next(obj for obj in section["objects"] if obj["id"] == self.passage_floor_name)
            _, bottom, _, top = collision_bounds(platform)
            self.passage_floor_depth = top - bottom
            self.wall_course_width = section["wall_face_width"]
        pico.SDL_SetTextureBlendMode(self.plinth.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_doorway(self, camera, bounds, reached):
        left, bottom, right, top = bounds
        # A continuous section through the left building, rather than a front-facing door.
        passage = (min(left, camera.x), bottom, right, top)
        if not _visible(camera, passage):
            return
        _draw_passage_backdrop(camera, passage)
        if self.terrain is None or self.passage_floor_name is None:
            return
        self._draw_passage_wall(camera, passage)
        depth = self.passage_floor_depth
        # Both visible walking/ceiling lines remain on the existing collision edges.
        self.terrain.draw_platform(self.passage_floor_name, camera,
                                   (passage[0], bottom - depth, right, bottom))
        self.terrain.draw_ceiling(camera, (passage[0], top, right, top + depth), outside=False)

    def _draw_passage_wall(self, camera, bounds):
        left, bottom, right, top = bounds
        image = self.terrain.wall_face
        course_width = self.wall_course_width
        course_height = image.h * course_width / image.w

        def shade(x, y, tint):
            weight = PASSAGE_AMBIENT + (1 - PASSAGE_AMBIENT) * exp(
                (x - right) / ((top - bottom) * PASSAGE_LIGHT_FALLOFF))
            return tuple(round(channel * weight) for channel in tint)

        for column in range(floor(left / course_width), ceil(right / course_width)):
            x0, x1 = column * course_width, (column + 1) * course_width
            low_x, high_x = max(left, x0), min(right, x1)
            for row in range(floor(bottom / course_height), ceil(top / course_height)):
                y0, y1 = row * course_height, (row + 1) * course_height
                low_y, high_y = max(bottom, y0), min(top, y1)
                crop = ((low_x - x0) / course_width, (y1 - high_y) / course_height,
                        (high_x - x0) / course_width, (y1 - low_y) / course_height)
                draw_layer(image, camera, (low_x, low_y, high_x, high_y), crop=crop,
                           tint=PASSAGE_WALL_TINT, shade=shade)

    def draw_checkpoint(self, camera, bounds, active, now):
        left, floor, right, _ = bounds
        x = (left + right) / 2
        half_width, height = self.plinth.w / 4, self.plinth.h / 2
        fixture = (x - half_width, floor, x + half_width, floor + height)
        if not _visible(camera, fixture):
            return
        draw_layer(self.plinth, camera, fixture)
        lens = (x, floor + PLINTH_LAMP_Y)
        if active:
            pulse = .5 - .5 * cos(tau * now / 1.8)
            draw_soft_light(camera, (x, floor + 5), (30, 8), CHECKPOINT_TEAL, 47)
            draw_soft_light(camera, lens, (26, 27), CHECKPOINT_TEAL, round(61 + 18 * pulse))
        glow = (202, 255, 222) if active else (137, 207, 192)
        draw_soft_light(camera, lens, (7, 9), glow, 215 if active else 82)


def _draw_passage_backdrop(camera, bounds):
    """Occlude the exterior painting throughout the open horizontal corridor."""
    left, bottom, right, top = bounds
    points = ((left, bottom), (right, bottom), (right, top), (left, top))
    vertices = vertex_buffer(len(points))
    for index, (x, y) in enumerate(points):
        x, y = camera.world_to_screen(x, y)
        pack_vertex(vertices, index * VERTEX_SIZE, x, pico.canvas_height - y, *PASSAGE_DARK, 255, 0, 0)
    triangles = index_buffer((0, 1, 2, 0, 2, 3))
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(points), triangles, len(triangles))


def _visible(camera, bounds):
    left, bottom, right, top = bounds
    return (left < camera.x + camera.view_width and camera.x < right
            and bottom < camera.y + pico.canvas_height / camera.zoom and camera.y < top)
