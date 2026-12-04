"""Draw the distant fortress and the ascent's masonry."""

from copy import copy

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, load_image
from map2_layout import SECTION
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-ascent-background-v1"
MIDGROUND_DIRECTORY = ASSET_ROOT / "terrain/map2-lower-midground-v1"
PLATFORM_DIRECTORY = ASSET_ROOT / "terrain/map2-platform-forms-v4"
ENTRY_WALL_PATH = ASSET_ROOT / "terrain/map2-entry-terrain-v1/wall-face.png"
PARALLAX = .25
ENTRY_WALLS = frozenset(("left-wall-lower", "right-wall"))
ENTRY_WALL_ART_HEIGHT = 950
PLATFORM_BODY_ROWS = 240
PLATFORM_FORMS = {
    "entry-floor": ("arcade", 72),
    "first-landing": ("cantilever", 62),
    "lower-step-a": ("stepped", 36),
    "lower-step-b": ("corbel", 38),
    "lower-cover-platform": ("balcony", 55),
    "lower-landing": ("dock", 48),
    "rail-dock": ("dock", 58),
    "rail-arrival": ("balcony", 22),
    "summit-platform": ("balcony", 16),
    "device-room-floor": ("balcony", 16),
    "cover-approach": ("balcony", 15),
    "cover-exit": ("corbel", 48),
}


class Map2AscentBackground:
    def __init__(self):
        self.slices = tuple(load_image(ASSET_DIRECTORY / f"{part}.png")
                            for part in ("lower", "middle", "upper"))
        self.source_width = self.slices[0].w
        self.source_height = sum(image.h for image in self.slices)
        if any(image.w != self.source_width for image in self.slices):
            raise ValueError("The map 2 background slices must have equal widths.")

    def draw(self, camera, width, height, camera_bounds):
        left, bottom, world_width, world_height = camera_bounds
        zoom = camera.zoom
        x_span = world_width - width / zoom
        # A wide viewport centers on the shaft while tracking the player.
        # Relic focus can still place its origin at the left camera bound.
        min_x = left + min(0, x_span / 2)
        max_x = left + max(0, x_span)
        y_span = max(0, world_height - height / zoom)
        anchor_x = (min_x + max_x) / 2
        anchor_y = bottom + y_span / 2
        travel_x = (max_x - min_x) * PARALLAX * zoom
        travel_y = y_span * PARALLAX * zoom
        scale = max((width + travel_x) / self.source_width,
                    (height + travel_y) / self.source_height)
        image_width = self.source_width * scale
        image_height = self.source_height * scale
        x = (width - image_width) / 2 - (camera.x - anchor_x) * PARALLAX * zoom
        y = (height - image_height) / 2 - (camera.y - anchor_y) * PARALLAX * zoom
        draw_left, draw_right = round(x), round(x + image_width)

        # Derive every edge from the shared source position so rounding leaves no gaps.
        source_y = 0
        draw_bottom = round(y)
        for image in self.slices:
            source_y += image.h
            draw_top = round(y + source_y * scale)
            if draw_bottom < height and draw_top > max(0, draw_bottom):
                image.draw_to_origin(draw_left, draw_bottom, draw_right - draw_left,
                                     draw_top - draw_bottom)
            draw_bottom = draw_top


class Map2LowerMidground:
    def __init__(self, settings):
        self.anchor = settings["anchor"]
        self.parallax = settings["parallax"]
        names = dict.fromkeys(placement["asset"] for placement in settings["placements"])
        images = {name: load_image(MIDGROUND_DIRECTORY / f"{name}.png") for name in names}
        for image in images.values():
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
        self.placements = []
        for placement in settings["placements"]:
            image = images[placement["asset"]]
            center, bottom = placement["position"]
            width = placement["width"]
            bounds = (center - width / 2, bottom, center + width / 2, bottom + width * image.h / image.w)
            crop = (1, 0, 0, 1) if placement["mirror"] else None
            self.placements.append((image, bounds, placement["tint"], placement["opacity"], crop))

    def draw(self, camera):
        if not self.placements:
            return
        view = copy(camera)
        origin_x, origin_y = self.anchor
        x_factor, y_factor = self.parallax
        view.x = origin_x + (camera.x - origin_x) * x_factor
        view.y = origin_y + (camera.y - origin_y) * y_factor
        for image, bounds, tint, opacity, crop in self.placements:
            draw_layer(image, view, bounds, tint=tint, opacity=opacity, crop=crop)


class Map2TerrainArt:
    def __init__(self):
        names = dict.fromkeys(form for form, _ in PLATFORM_FORMS.values())
        self.platforms = {form: load_image(PLATFORM_DIRECTORY / f"{form}.png") for form in names}
        if any(image.h <= PLATFORM_BODY_ROWS for image in self.platforms.values()):
            raise ValueError("The map 2 platform image is missing its underside.")
        self.wall_face = load_image(ENTRY_WALL_PATH)
        for image in (*self.platforms.values(), self.wall_face):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_platform(self, name, camera, bounds):
        form, depth = PLATFORM_FORMS.get(name, ("stepped", 0))
        image = self.platforms[form]
        left, bottom, right, top = bounds
        screen_height = pico.canvas_height
        visible_left = max(camera.x, left)
        visible_right = min(camera.x + camera.view_width, right)
        visible_bottom = max(camera.y, bottom - depth)
        visible_top = min(camera.y + screen_height / camera.zoom, top)
        if visible_left >= visible_right or visible_bottom >= visible_top:
            return

        # The collision bottom is a shared mesh row. The opaque body above it
        # keeps the collision height and the artwork below it has its own depth.
        rows = [visible_top]
        if visible_bottom < bottom < visible_top:
            rows.append(bottom)
        rows.append(visible_bottom)
        vertices = vertex_buffer(len(rows) * 2)
        body_v = PLATFORM_BODY_ROWS / image.h
        offset = 0
        for y in rows:
            if y >= bottom:
                v = body_v * (top - y) / (top - bottom)
            else:
                v = body_v + (1 - body_v) * (bottom - y) / depth
            for x in (visible_left, visible_right):
                screen_x, screen_y = camera.world_to_screen(x, y)
                u = (x - left) / (right - left)
                pack_vertex(vertices, offset, screen_x, screen_height - screen_y,
                            255, 255, 255, 255, u, v)
                offset += VERTEX_SIZE
        indices = grid_indices(1, len(rows) - 1)
        pico.SDL_RenderGeometry(pico.renderer, image.texture, vertices, len(vertices), indices, len(indices))

    def draw_wall_face(self, camera, bounds, source_span, *, mirrored):
        left, bottom, right, top = bounds
        source_bottom, source_top = source_span
        bottom, top = max(bottom, source_bottom), min(top, source_top)
        if bottom >= top:
            return
        # Both sides sample the same vertical image position; its top fades into the base wall.
        height = source_top - source_bottom
        u0, u1 = (1, 0) if mirrored else (0, 1)
        crop = (u0, (source_top - top) / height, u1, (source_top - bottom) / height)
        draw_layer(self.wall_face, camera, (left, bottom, right, top), crop=crop)


class Map2AscentArt:
    def __init__(self, *, midground=None):
        self.background = Map2AscentBackground()
        self.midground = Map2LowerMidground(SECTION["lower_midground"] if midground is None else midground)
        self.terrain = Map2TerrainArt()
