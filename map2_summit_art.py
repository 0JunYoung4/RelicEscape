"""The ascent's recessed stone entrance and automatic checkpoint beacon."""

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
ENTRANCE_FRAME_TINT = (190, 210, 219)
ENTRANCE_REAR_TINT = (84, 110, 123)
ENTRANCE_COLUMN_TINT = (157, 188, 201)
ENTRANCE_APERTURE = ((.12, 0), (.88, 0), (.88, .72), (.76, .81),
                     (.50, .90), (.24, .81), (.12, .72))
ENTRANCE_SHOULDER = .72
ENTRANCE_CLEARANCE = .70
ENTRANCE_RECESS = .18


class Map2SummitArt:
    def __init__(self, section=None, *, terrain=None):
        self.plinth = load_image(ASSET_DIRECTORY / "checkpoint-plinth.png")
        self.frame = load_image(ASSET_DIRECTORY / "door-frame.png")
        self.column = load_image(ASSET_ROOT / "terrain/ruins-carved-pillar-v1.png")
        self.terrain = terrain
        self.passage_floor_name = None
        if section is not None:
            self.passage_floor_name = section["checkpoint"]["platform"]
            platform = next(obj for obj in section["objects"] if obj["id"] == self.passage_floor_name)
            _, bottom, _, top = collision_bounds(platform)
            self.passage_floor_depth = top - bottom
            self.wall_course_width = section["wall_face_width"]
        for image in (self.plinth, self.frame, self.column):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_doorway(self, camera, bounds, reached):
        left, bottom, right, top = bounds
        # The arch frames an entrance into the same leftward passage.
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
        self._draw_entrance(camera, bounds)

    def _draw_entrance(self, camera, bounds):
        _, bottom, right, top = bounds
        # Keep the sprite's curved crown above the original rectangular head clearance.
        height = (top - bottom) / ENTRANCE_CLEARANCE
        width = height * self.frame.w / self.frame.h
        front = (right - width, bottom, right, bottom + height)
        recess = width * ENTRANCE_RECESS
        rear_height = height - self.passage_floor_depth * .25
        rear_width = rear_height * self.frame.w / self.frame.h
        rear = (right - recess - rear_width, bottom, right - recess, bottom + rear_height)

        # The opening is opaque darkness, with another frame receding to the left.
        _draw_entrance_shadow(camera, bounds)
        draw_layer(self.frame, camera, rear, tint=ENTRANCE_REAR_TINT)
        draw_layer(self.frame, camera, front, tint=ENTRANCE_FRAME_TINT)

        shaft_height = height * ENTRANCE_SHOULDER
        shaft_width = shaft_height * self.column.w / self.column.h
        columns = ((front[0] - shaft_width * .30, bottom,
                    front[0] + shaft_width * .70, bottom + shaft_height),
                   (right - shaft_width, bottom, right, bottom + shaft_height))
        for column in columns:
            draw_layer(self.column, camera, column, tint=ENTRANCE_COLUMN_TINT)
            left, _, edge, shoulder = column
            cap_width = shaft_width + self.passage_floor_depth * .25
            cap_height = cap_width * self.terrain.stone_collar.h / self.terrain.stone_collar.w
            inset = (cap_width - shaft_width) / 2
            # These shallow caps sit on the masonry; they do not add a walking surface.
            draw_layer(self.terrain.stone_collar, camera,
                       (left - inset, shoulder - cap_height / 2, min(right, edge + inset), shoulder + cap_height / 2),
                       tint=ENTRANCE_COLUMN_TINT)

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


def _draw_entrance_shadow(camera, bounds):
    left, bottom, right, top = bounds
    vertices = vertex_buffer(len(ENTRANCE_APERTURE))
    for index, (u, v) in enumerate(ENTRANCE_APERTURE):
        x, y = camera.world_to_screen(left + (right - left) * u, bottom + (top - bottom) * v)
        pack_vertex(vertices, index * VERTEX_SIZE, x, pico.canvas_height - y,
                    *PASSAGE_DARK, 255, 0, 0)
    triangles = index_buffer(tuple(value for index in range(1, len(ENTRANCE_APERTURE) - 1)
                                   for value in (0, index, index + 1)))
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(ENTRANCE_APERTURE), triangles, len(triangles))


def _visible(camera, bounds):
    left, bottom, right, top = bounds
    return (left < camera.x + camera.view_width and camera.x < right
            and bottom < camera.y + pico.canvas_height / camera.zoom and camera.y < top)
