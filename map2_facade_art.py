"""Non-colliding pilasters, recessed windows and storey trim on the ascent walls."""

from math import ceil, floor

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, load_image
from map2_layout import FACADE_SHADOW_OFFSET
from player import ASSET_ROOT


PILLAR_PATH = ASSET_ROOT / "terrain/ruins-carved-pillar-v1.png"
WINDOW_PATH = ASSET_ROOT / "terrain/map2-city-midground-v1/facade.png"
MASONRY = ASSET_ROOT / "terrain/map2-platform-masonry"
WINDOW_CROP = (.25, .252, .47, .395)
PILLAR_TINT = (124, 159, 174)
PILLAR_SIDE_TINT = (83, 117, 133)
MOLDING_TINT = (153, 183, 196)
SUPPORT_TINT = (136, 164, 180)
WINDOW_TINT = (113, 139, 154)
RECESS_TINT = (18, 29, 38)
WINDOW_BLEND_WIDTH = 14
CAP_OVERLAP = 8
FOUNDATION_CAP_DEPTH = 28


class Map2FacadeArt:
    def __init__(self, section, *, terrain):
        self.walls = section.get("facade_architecture", {}).get("walls", {})
        self.corridor = section["corridor"]
        self.terrain = terrain
        if not self.walls:
            return
        self.pillar = load_image(PILLAR_PATH)
        self.window = load_image(WINDOW_PATH)
        self.band = load_image(MASONRY / "gallery-band.png")
        self.bracket = load_image(MASONRY / "wall-bracket.png")
        self.arches = load_image(MASONRY / "gallery-arches.png")
        self.piers = load_image(MASONRY / "broken-piers.png")
        self.corbels = load_image(MASONRY / "broken-corbels.png")
        for image in (self.pillar, self.window, self.band, self.bracket,
                      self.arches, self.piers, self.corbels):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)

    @staticmethod
    def _span(edge, width, projection, mirrored):
        return ((edge - projection, edge - projection + width) if mirrored else
                (edge + projection - width, edge + projection))

    def draw_wall(self, name, camera, bounds):
        settings = self.walls.get(name)
        if settings is None:
            return
        left, bottom, right, top = bounds
        mirrored = left >= self.corridor[1]
        edge = left if mirrored else right
        width = settings["pilaster_width"]
        x1, x2 = self._span(edge, width, 0, mirrored)
        height = self.pillar.h * width / self.pillar.w
        phase = height / 3 if mirrored else 0
        low, high = max(bottom, camera.y), min(top, camera.y + pico.canvas_height / camera.zoom)
        crop_x = (1, 0) if mirrored else (0, 1)
        for row in range(floor((low - phase) / height), ceil((high - phase) / height)):
            start, end = phase + row * height, phase + (row + 1) * height
            y1, y2 = max(bottom, start), min(top, end)
            draw_layer(self.pillar, camera, (x1, y1, x2, y2), tint=PILLAR_TINT,
                       crop=(crop_x[0], (end - y2) / height, crop_x[1], (end - y1) / height))
        # An inset side face gives the contact edge a thickness without moving it.
        side_width = min(width / 4, self.terrain.wall_face.w / 4)
        sx1, sx2 = self._span(edge, side_width, 0, mirrored)
        self._draw_side(camera, (sx1, bottom, sx2, top), mirrored)
        for window in settings["windows"]:
            center = edge + window["inset"] if mirrored else edge - window["inset"]
            half, half_height = window["width"] / 2, window["height"] / 2
            crop = WINDOW_CROP
            if mirrored:
                crop = (crop[2], crop[1], crop[0], crop[3])
            draw_layer(self.window, camera,
                       (center - half, window["y"] - half_height,
                        center + half, window["y"] + half_height),
                       crop=crop, tint=WINDOW_TINT, fade_edges=WINDOW_BLEND_WIDTH)
        for band in settings["moldings"]:
            self._draw_molding(camera, edge, mirrored, settings["projection"], band)
        if settings.get("foundation"):
            self._draw_foundation(camera, edge, bottom, mirrored, settings["foundation"])

    def _draw_side(self, camera, bounds, mirrored):
        left, bottom, right, top = bounds
        image = self.terrain.wall_face
        height = image.h * (right - left) / (image.w / 3)
        for row in range(floor(max(bottom, camera.y) / height),
                         ceil(min(top, camera.y + pico.canvas_height / camera.zoom) / height)):
            start, end = row * height, (row + 1) * height
            low, high = max(bottom, start), min(top, end)
            u0, u1 = ((1, 2 / 3) if mirrored else (2 / 3, 1))
            draw_layer(image, camera, (left, low, right, high), tint=PILLAR_SIDE_TINT,
                       crop=(u0, (end - high) / height, u1, (end - low) / height))

    def _draw_molding(self, camera, edge, mirrored, projection, settings):
        left, right = self._span(edge, settings["width"], projection, mirrored)
        top, depth = settings["y"], settings["depth"]
        bottom = top - depth
        support_depth = settings["support_depth"]
        crop = None if mirrored else (1, 0, 0, 1)
        draw_layer(self.bracket, camera, (left, bottom - support_depth - FACADE_SHADOW_OFFSET,
                                         right, bottom + CAP_OVERLAP - FACADE_SHADOW_OFFSET),
                   crop=crop, tint=RECESS_TINT)
        draw_layer(self.bracket, camera, (left, bottom - support_depth, right, bottom + CAP_OVERLAP),
                   crop=crop, tint=SUPPORT_TINT)
        draw_layer(self.band, camera, (left, bottom, right, top), crop=crop, tint=MOLDING_TINT)

    def _draw_foundation(self, camera, edge, bottom, mirrored, settings):
        left, right = self._span(edge, settings["width"], 0, mirrored)
        low = bottom - settings["depth"]
        crop = None if mirrored else (1, 0, 0, 1)
        draw_layer(self.arches, camera, (left, low, right, bottom), crop=crop, tint=SUPPORT_TINT)
        middle = left + (right - left) * .35 if mirrored else right - (right - left) * .35
        support_span = (left, middle) if mirrored else (middle, right)
        draw_layer(self.piers, camera,
                   (support_span[0], low + settings["depth"] / 4, support_span[1], bottom),
                   crop=crop, tint=PILLAR_SIDE_TINT)
        draw_layer(self.corbels, camera,
                   (left, bottom - settings["depth"] * .6, right, bottom + CAP_OVERLAP),
                   crop=crop, tint=RECESS_TINT)
        draw_layer(self.band, camera,
                   (left, bottom - FOUNDATION_CAP_DEPTH, right, bottom + FOUNDATION_CAP_DEPTH / 2),
                   crop=crop, tint=MOLDING_TINT)
