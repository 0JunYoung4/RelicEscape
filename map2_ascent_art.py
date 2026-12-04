"""Draw the distant fortress and the ascent's masonry."""

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, load_image
from player import ASSET_ROOT


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-ascent-background-v1"
PLATFORM_DIRECTORY = ASSET_ROOT / "terrain/map2-stone-platforms-v3"
ENTRY_WALL_PATH = ASSET_ROOT / "terrain/map2-entry-terrain-v1/wall-face.png"
PARALLAX = .25
ENTRY_WALLS = frozenset(("left-wall-lower", "right-wall"))
ENTRY_WALL_ART_HEIGHT = 950
PLATFORM_BODY_ROWS = 240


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


class Map2TerrainArt:
    def __init__(self):
        self.wide = load_image(PLATFORM_DIRECTORY / "platform-wide.png")
        self.compact = load_image(PLATFORM_DIRECTORY / "platform-compact.png")
        self.ledge = load_image(PLATFORM_DIRECTORY / "platform-compact-ledge.png")
        self.wall_face = load_image(ENTRY_WALL_PATH)
        for image in (self.wide, self.compact, self.ledge, self.wall_face):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_platform(self, camera, bounds, *, alternate):
        left, bottom, right, top = bounds
        height = top - bottom
        aspect = (right - left) / height
        narrow = self.ledge if alternate else self.compact
        image = min((self.wide, narrow), key=lambda slab: abs(slab.w / PLATFORM_BODY_ROWS - aspect))
        # The full-width body has the same bounds as the collider. The shallow relief is decorative.
        underside_height = height * (image.h - PLATFORM_BODY_ROWS) / PLATFORM_BODY_ROWS
        draw_layer(image, camera, (left, bottom - underside_height, right, top))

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
    def __init__(self):
        self.background = Map2AscentBackground()
        self.terrain = Map2TerrainArt()
