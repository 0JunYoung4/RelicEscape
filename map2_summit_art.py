"""The summit checkpoint and the ending passage through the left building."""

from math import ceil, cos, exp, floor, tau

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, index_buffer, pack_vertex, vertex_buffer
from section_layout import collision_bounds


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-summit"
OPENING_SLAB_IMAGE = ASSET_ROOT / "terrain/opening-cave-backdrop-rune-v7.png"
OPENING_SIGIL_LIGHT = ASSET_ROOT / "terrain/opening-sigil-emission.png"
# Match the opening's authored emission patch in the engraved wall painting.
OPENING_SLAB_PATCH = (2044, 237, 2172, 639)
ENDING_WALL_LIGHT = (63, 130, 153)
CHECKPOINT_TEAL = (119, 228, 191)
PLINTH_LAMP_Y = 34.5
PASSAGE_DARK = (6, 12, 18)
PASSAGE_WALL_TINT = (180, 201, 214)
PASSAGE_LIGHT_FALLOFF = .85
PASSAGE_AMBIENT = .62
PASSAGE_RIM_HEIGHT = 2
PASSAGE_RIM_COLOR = (69, 86, 96)
REVEAL_CEILING_NEAR = (220, 239, 247)
REVEAL_CEILING_FAR = (115, 145, 163)
REVEAL_FLOOR_NEAR = (235, 249, 255)
REVEAL_FLOOR_FAR = (140, 165, 182)
REVEAL_CEILING_DEPTH = .65
REVEAL_FLOOR_DEPTH = .70


class Map2SummitArt:
    def __init__(self, section=None, *, terrain=None, facade=None):
        self.plinth = load_image(ASSET_DIRECTORY / "checkpoint-plinth.png")
        self.terrain = terrain
        self.facade = facade
        self.passage_floor_name = None
        self.passage_depth = None
        self.ending_slab = self.ending_sigil_light = None
        if section is not None:
            ending_passage = section.get("ending_passage")
            self.passage_floor_name = section["checkpoint"]["platform"]
            platform = next(obj for obj in section["objects"] if obj["id"] == self.passage_floor_name)
            _, bottom, _, top = collision_bounds(platform)
            self.passage_floor_depth = top - bottom
            self.wall_course_width = section["wall_face_width"]
            if ending_passage is not None:
                self.passage_depth = ending_passage["depth"]
                self.ending_slab = load_image(OPENING_SLAB_IMAGE)
                self.ending_sigil_light = load_image(OPENING_SIGIL_LIGHT)
                pico.SDL_SetTextureBlendMode(self.ending_sigil_light.texture, pico.SDL_BLENDMODE_ADD)
        pico.SDL_SetTextureBlendMode(self.plinth.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_ending_passage(self, camera, entrance, passage, marker):
        if not _visible(camera, passage):
            return
        facade_left = self._draw_extended_facade(camera, passage)
        facade_drawn = False
        facade_crop = {} if facade_left is None else {"left": facade_left}
        _, bottom, _, top = entrance
        if self.facade is not None and self.passage_floor_name is not None:
            facade_drawn = self.facade.draw_region("left", camera, bottom - self.passage_floor_depth,
                                                  top + self.wall_course_width, **facade_crop)
        _draw_passage_backdrop(camera, passage)
        if self.terrain is None or self.passage_floor_name is None:
            return
        self._draw_passage_wall(camera, passage)
        self._draw_entrance_reveal(camera, entrance)
        depth = self.passage_floor_depth
        passage_left, passage_bottom, passage_right, passage_top = passage
        # Both visible walking/ceiling lines remain on the existing collision edges.
        self.terrain.draw_platform(self.passage_floor_name, camera,
                                   (passage_left, passage_bottom - depth, passage_right, passage_bottom))
        self.terrain.draw_ceiling(camera, (passage_left, passage_top, passage_right, passage_top + depth),
                                  outside=False)
        if facade_drawn:
            opening_left = _passage_aperture(entrance, self._return_depth(entrance))[0]
            _draw_floor_rim(camera, passage_left, opening_left, passage_bottom)
        if self.ending_slab is not None and _visible(camera, marker):
            self._draw_ending_sigil(camera, marker)

    def _draw_extended_facade(self, camera, corridor):
        """Use a continuous masonry face where the corridor scrolls past the original building."""
        surface = getattr(self.facade, "surfaces", {}).get("left")
        if surface is None:
            return None
        edge = surface["bounds"][0]
        join = edge + self.wall_course_width
        if camera.x >= edge:
            return None
        left, floor_y, _, ceiling_y = corridor
        corridor_height = ceiling_y - floor_y
        fill_left = left - 2 * corridor_height
        middle_y = (floor_y + ceiling_y) / 2
        image = self.terrain.shaft_wall
        half_height = (join - fill_left) * image.h / image.w / 2
        draw_layer(image, camera, (fill_left, middle_y - half_height, join, middle_y + half_height),
                   fade_range=(join, edge))
        return join

    def _draw_ending_sigil(self, camera, bounds):
        left, bottom, right, top = bounds
        x0, y0, x1, y1 = OPENING_SLAB_PATCH
        aspect = (x1 - x0) / (y1 - y0)
        center = (left + right) / 2
        height = min(top - bottom, (right - left) / aspect)
        half_width = height * aspect / 2
        slab = (center - half_width, bottom, center + half_width, bottom + height)
        image = self.ending_slab
        crop = (x0 / image.w, y0 / image.h, x1 / image.w, y1 / image.h)
        draw_soft_light(camera, (center, bottom + height * .5),
                        ((right - left) * .49, height * .48), ENDING_WALL_LIGHT, 48)
        draw_layer(image, camera, slab, crop=crop)
        draw_layer(self.ending_sigil_light, camera, slab, opacity=206)

    def draw_passage_foreground(self, camera, bounds, opacity=1.0, *, corridor_bounds=None):
        """Fade only the cover between the fixed floor and ceiling, leaving the interior intact."""
        opacity = round(max(0.0, min(1.0, opacity)) * 255)
        if not opacity or self.facade is None or self.passage_floor_name is None:
            return
        if self.facade.return_width("left") is None:
            return
        left, bottom, _, top = _passage_aperture(bounds, self._return_depth(bounds))
        if camera.x >= left:
            return
        crop = {} if corridor_bounds is None else {"left": corridor_bounds[0]}
        self.facade.draw_region("left", camera, bottom, top, right=left, opacity=opacity, **crop)

    def _return_depth(self, bounds):
        if getattr(self, "passage_depth", None) is not None:
            return self.passage_depth
        depth = self.facade.return_width("left") if self.facade is not None else None
        return (depth if depth is not None
                else min(getattr(self, "wall_course_width", bounds[2] - bounds[0]),
                         bounds[2] - bounds[0]))

    def _draw_entrance_reveal(self, camera, bounds):
        depth = self._return_depth(bounds)
        faces = _entrance_faces(bounds, depth)
        image = self.terrain.ceiling_face
        pixels_per_unit = self.terrain.wall_face.w / self.wall_course_width
        for name, near, far in (("ceiling", REVEAL_CEILING_NEAR, REVEAL_CEILING_FAR),
                                ("floor", REVEAL_FLOOR_NEAR, REVEAL_FLOOR_FAR)):
            points = faces[name]
            height = max(point[1] for point in points) - min(point[1] for point in points)
            extent = (min(1, depth * pixels_per_unit / image.w),
                      min(1, height * pixels_per_unit / image.h))
            # The rear edge is darker; the outer cut belongs to the same masonry as the facade.
            _draw_material_quad(image, camera, points, extent, (far, near, near, far))

    def _draw_passage_wall(self, camera, bounds):
        left, bottom, right, top = bounds
        image = self.terrain.wall_face
        course_width = self.wall_course_width
        course_height = image.h * course_width / image.w
        visible_left = max(left, camera.x)
        visible_right = min(right, camera.x + camera.view_width)

        def shade(x, y, tint):
            return _passage_shade(x, right, top - bottom, tint)

        for column in range(floor(visible_left / course_width), ceil(visible_right / course_width)):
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


def _draw_floor_rim(camera, left, right, floor):
    """Keep the covered walking edge readable after the front wall reveals the interior."""
    if left >= right:
        return
    points = ((left, floor + PASSAGE_RIM_HEIGHT), (right, floor + PASSAGE_RIM_HEIGHT),
              (right, floor), (left, floor))
    _draw_material_quad(None, camera, points, (0, 0), (PASSAGE_RIM_COLOR,) * 4)


def _entrance_faces(bounds, depth):
    """Keep both reveal solids outside the complete, unchanged walking/headroom band."""
    _, bottom, right, top = bounds
    inner = right - depth
    return {
        "ceiling": ((inner, top + depth * REVEAL_CEILING_DEPTH),
                    (right, top + depth * REVEAL_CEILING_DEPTH * .55),
                    (right, top), (inner, top)),
        "floor": ((inner, bottom), (right, bottom),
                  (right, bottom - depth * REVEAL_FLOOR_DEPTH * .55),
                  (inner, bottom - depth * REVEAL_FLOOR_DEPTH)),
    }


def _passage_aperture(bounds, depth):
    """Use the existing arrival span plus the facade's return, rather than a screen-wide cut."""
    left, bottom, right, top = bounds
    return left - depth, bottom, right, top


def _passage_shade(x, mouth, height, tint):
    weight = PASSAGE_AMBIENT + (1 - PASSAGE_AMBIENT) * exp(
        min(0, x - mouth) / (height * PASSAGE_LIGHT_FALLOFF))
    return tuple(round(channel * weight) for channel in tint)


def _draw_material_quad(image, camera, points, extent, colors):
    """Draw a stone plane or a flat masonry edge without a new sprite."""
    u, v = extent
    coordinates = ((0, 0), (u, 0), (u, v), (0, v))
    vertices = vertex_buffer(4)
    for index, ((x, y), uv, color) in enumerate(zip(points, coordinates, colors)):
        x, y = camera.world_to_screen(x, y)
        pack_vertex(vertices, index * VERTEX_SIZE, x, pico.canvas_height - y,
                    *color, 255, *uv)
    triangles = index_buffer((0, 1, 2, 0, 2, 3))
    texture = None if image is None else image.texture
    pico.SDL_RenderGeometry(pico.renderer, texture, vertices, 4, triangles, len(triangles))


def _visible(camera, bounds):
    left, bottom, right, top = bounds
    return (left < camera.x + camera.view_width and camera.x < right
            and bottom < camera.y + pico.canvas_height / camera.zoom and camera.y < top)
