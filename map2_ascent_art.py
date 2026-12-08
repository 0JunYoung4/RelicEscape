"""Draw the distant fortress and the ascent's masonry."""

from copy import copy
from math import ceil, floor

from PIL import Image
from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, load_image
from map2_facade_art import Map2FacadeArt
from map2_laser_art import Map2LaserArt
from map2_layout import MIDGROUND_AIR_COLOR, SECTION
from map2_machinery import Map2MachineryArt
from map2_summit_art import ASSET_DIRECTORY as SUMMIT_ASSETS, Map2SummitArt
from player import ASSET_ROOT


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-ascent-background-v3"
MIDGROUND_DIRECTORY = ASSET_ROOT / "terrain/map2-lower-midground-v1"
CITY_MIDGROUND_DIRECTORY = ASSET_ROOT / "terrain/map2-city-midground-v1"
PLATFORM_DIRECTORY = ASSET_ROOT / "terrain/map2-platform-masonry"
WALL_DIRECTORY = ASSET_ROOT / "terrain/map2-wall-masonry"
EXTERIOR_ROOF_PATH = ASSET_ROOT / "terrain/map2-exterior-roof-v1/dome-spikes.png"
COVER_GALLERY_PATH = ASSET_ROOT / "terrain/map2-joined-cover/cover-gallery.png"
PARALLAX = .25
DEFAULT_PLATFORM_FORM = "step"
PLATFORM_END_PIXELS = 64
MASONRY_PIXELS_PER_UNIT = 2
SUPPORT_TINT = (168, 188, 202)
SUPPORT_OVERLAP = 4
OUTER_SEAL_TINT = (104, 122, 140)
ROOT_TINT = (184, 201, 214)
ROOT_SHADOW_DEPTH = 28
FOOT_DEPTH = 44
FOOT_TINT = (168, 190, 204)
ROOF_TERRACE_DEPTH = 18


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


def _grade_midground_pixels(source, air_color, air_mix):
    """Mix only RGB with the cavern air; keep every original coverage value."""
    source = source.convert("RGBA")
    air = Image.new("RGB", source.size, tuple(air_color))
    graded = Image.blend(source.convert("RGB"), air, air_mix)
    graded.putalpha(source.getchannel("A"))
    return graded


def _load_midground_image(path, air_color, air_mix):
    if air_mix == 0:
        return load_image(path)
    with Image.open(path) as source:
        pixels = _grade_midground_pixels(source, air_color, air_mix)
    width, height = pixels.size
    texture = pico.SDL_CreateTexture(pico.renderer, pico.SDL_PIXELFORMAT_RGBA32,
                                     pico.SDL_TEXTUREACCESS_STATIC, width, height)
    if not texture:
        raise RuntimeError(pico.SDL_GetError())
    if pico.SDL_UpdateTexture(texture, None, pixels.tobytes(), width * 4) != 0:
        error = pico.SDL_GetError()
        pico.SDL_DestroyTexture(texture)
        raise RuntimeError(error)
    image = pico.Image(texture)
    pico.SDL_SetTextureScaleMode(texture, pico.SDL_ScaleModeLinear)
    return image


class Map2LowerMidground:
    def __init__(self, settings, *, directory=MIDGROUND_DIRECTORY):
        self.anchor = settings["anchor"]
        self.parallax = settings["parallax"]
        names = dict.fromkeys(placement["asset"] for placement in settings["placements"])
        air_color = settings.get("air_color", MIDGROUND_AIR_COLOR)
        air_mix = settings.get("air_mix", 0)
        images = {name: _load_midground_image(directory / f"{name}.png", air_color, air_mix)
                  for name in names}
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
    def __init__(self, placements, *, cover_gallery=False, exterior_roof=None):
        self.placements = placements
        self.exterior_roof_settings = exterior_roof
        self.exterior_roof = load_image(EXTERIOR_ROOF_PATH) if exterior_roof else None
        if self.exterior_roof is not None:
            pico.SDL_SetTextureBlendMode(self.exterior_roof.texture, pico.SDL_BLENDMODE_BLEND)
        forms = dict.fromkeys((DEFAULT_PLATFORM_FORM, *(item["form"] for item in placements.values())))
        supports = dict.fromkeys(item["support"]["asset"] for item in placements.values() if item.get("support"))
        self.platforms = {form: load_image(PLATFORM_DIRECTORY / f"{form}.png") for form in forms}
        self.supports = {name: load_image(PLATFORM_DIRECTORY / f"{name}.png") for name in supports}
        if any(image.w <= 2 * PLATFORM_END_PIXELS for image in self.platforms.values()):
            raise ValueError("The map 2 platform image must contain two ends and a repeating center.")
        self.wall_face = load_image(WALL_DIRECTORY / "wall-course.png")
        self.shaft_wall = load_image(WALL_DIRECTORY / "shaft-wall.png")
        self.shaft_fracture = load_image(WALL_DIRECTORY / "shaft-fracture.png")
        self.ceiling_face = load_image(WALL_DIRECTORY / "ceiling-course.png")
        self.stone_collar = load_image(SUMMIT_ASSETS / "stone-collar.png")
        self.wall_joint = (
            load_image(PLATFORM_DIRECTORY / "wall-joint.png")
            if any("wall" in (item.get("support") or {}) for item in placements.values()) else None
        )
        for image in (*self.platforms.values(), *self.supports.values(),
                      self.wall_face, self.shaft_wall, self.shaft_fracture, self.ceiling_face, self.stone_collar):
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
        if self.wall_joint is not None:
            pico.SDL_SetTextureBlendMode(self.wall_joint.texture, pico.SDL_BLENDMODE_BLEND)
        self.cover_gallery = load_image(COVER_GALLERY_PATH) if cover_gallery else None
        if self.cover_gallery is not None:
            pico.SDL_SetTextureBlendMode(self.cover_gallery.texture, pico.SDL_BLENDMODE_BLEND)

    def draw_cover_gallery(self, camera, bounds):
        image = self.cover_gallery
        _, bottom, _, top = bounds
        # Trim upward from the foot so the overhang lip stays aligned with collision.
        bottom_v = min(1, (top - bottom) * MASONRY_PIXELS_PER_UNIT / image.h)
        draw_layer(image, camera, bounds, crop=(0, 0, 1, bottom_v))

    def draw_platform(self, name, camera, bounds):
        placement = self.placements.get(name, {})
        image = self.platforms[placement.get("form", DEFAULT_PLATFORM_FORM)]
        left, bottom, right, top = bounds
        if (right <= camera.x or left >= camera.x + camera.view_width
                or top <= camera.y or bottom >= camera.y + pico.canvas_height / camera.zoom):
            return
        # Keep the masonry ends at a consistent scale and repeat the center
        # across wider galleries. The whole rectangle is the collision body.
        end = min(PLATFORM_END_PIXELS / MASONRY_PIXELS_PER_UNIT, (right - left) / 3)
        u_end = PLATFORM_END_PIXELS / image.w
        center_left, center_right = left + end, right - end
        center_width = center_right - center_left
        tile_width = (image.w - 2 * PLATFORM_END_PIXELS) / MASONRY_PIXELS_PER_UNIT
        tiles = ceil(center_width / tile_width)
        breaks = [center_left + center_width * index / tiles for index in range(tiles)]
        edges = (left, *breaks, center_right, right)
        regions = [(0, u_end), *[(u_end, 1 - u_end)] * tiles, (1 - u_end, 1)]
        mirror = placement.get("mirror", False)
        for x1, x2, (u1, u2) in zip(edges, edges[1:], regions):
            if mirror:
                u1, u2 = 1 - u1, 1 - u2
            draw_layer(image, camera, (x1, bottom, x2, top), crop=(u1, 0, u2, 1))

    def draw_platform_support(self, name, camera, bounds, wall=None):
        placement = self.placements.get(name, {})
        support = placement.get("support")
        if support is None:
            return
        left, bottom, right, top = bounds
        width = right - left
        start, end = support["span"]
        x1, x2 = left + width * start, left + width * end
        mirrored = placement.get("mirror", False)
        if wall is not None:
            if mirrored:
                x1 = wall[2]
            else:
                x2 = wall[0]
        crop = (1, 0, 0, 1) if mirrored else None
        draw_layer(self.supports[support["asset"]], camera,
                   (x1, bottom - support["depth"], x2, min(top, bottom + SUPPORT_OVERLAP)),
                   tint=SUPPORT_TINT, crop=crop)

    def draw_wall_joint(self, name, camera, bounds, wall, face_width):
        # Recess a continuation of the slab and its support inside the wall face.
        placement = self.placements[name]
        _, bottom, _, top = bounds
        left, wall_bottom, right, wall_top = wall
        mirrored = placement.get("mirror", False)
        joint_width = min(face_width, self.wall_joint.w / MASONRY_PIXELS_PER_UNIT)
        if mirrored:
            left = max(left, right - joint_width)
        else:
            right = min(right, left + joint_width)
        crop = None if mirrored else (1, 0, 0, 1)
        low = max(wall_bottom, bottom - placement["support"]["depth"])
        high = min(wall_top, top)
        fade = (left, right) if mirrored else (right, left)
        draw_layer(self.wall_joint, camera, (left, low, right, high), crop=crop,
                   tint=ROOT_TINT, fade_range=fade)
        if placement["support"].get("collar", False):
            collar_top = min(high, bottom + self.stone_collar.h / (2 * MASONRY_PIXELS_PER_UNIT))
            self.draw_stone_collar(camera, (left, low, right, collar_top), mirrored=not mirrored)

        root_width = min(right - left, PLATFORM_END_PIXELS / MASONRY_PIXELS_PER_UNIT)
        root_left, root_right = (right - root_width, right) if mirrored else (left, left + root_width)
        root_fade = (root_left, root_right) if mirrored else (root_right, root_left)
        shadow_bottom = max(low, bottom - ROOT_SHADOW_DEPTH)
        if shadow_bottom < bottom:
            draw_layer(self.wall_joint, camera, (root_left, shadow_bottom, root_right, bottom),
                       crop=crop, tint=(14, 22, 30), opacity=154, fade_range=root_fade,
                       fade_bottom=bottom - shadow_bottom)

        slab_bottom = max(bottom, wall_bottom)
        if slab_bottom < high:
            image = self.platforms[placement["form"]]
            end_u = 1 - PLATFORM_END_PIXELS / image.w
            u0, u1 = (end_u, 1) if mirrored else (1, end_u)
            depth = top - bottom
            draw_layer(image, camera, (root_left, slab_bottom, root_right, high),
                       crop=(u0, (top - high) / depth, u1, (top - slab_bottom) / depth),
                       tint=ROOT_TINT, fade_range=root_fade)

    def draw_stone_collar(self, camera, bounds, *, mirrored):
        left, bottom, right, top = bounds
        width = self.stone_collar.w / MASONRY_PIXELS_PER_UNIT
        height = self.stone_collar.h / MASONRY_PIXELS_PER_UNIT
        x1, x2 = (left, min(right, left + width)) if mirrored else (max(left, right - width), right)
        crop = (1, 0, 0, 1) if mirrored else None
        draw_layer(self.stone_collar, camera, (x1, max(bottom, top - height), x2, top), crop=crop)

    @staticmethod
    def _draw_wall_courses(image, camera, bounds, u_span, *, phase=0):
        left, bottom, right, top = bounds
        visible_bottom = max(bottom, camera.y)
        visible_top = min(top, camera.y + pico.canvas_height / camera.zoom)
        if visible_bottom >= visible_top:
            return
        course = image.h / MASONRY_PIXELS_PER_UNIT
        # Use world height as the phase so openings and viewport clipping keep the same courses.
        for tile in range(floor((visible_bottom - phase) / course), ceil((visible_top - phase) / course)):
            tile_bottom = phase + tile * course
            tile_top = tile_bottom + course
            low, high = max(bottom, tile_bottom), min(top, tile_top)
            crop = (u_span[0], (tile_top - high) / course, u_span[1], (tile_top - low) / course)
            draw_layer(image, camera, (left, low, right, high), crop=crop)

    def draw_wall_face(self, camera, bounds, *, mirrored):
        left, _, right, _ = bounds
        image = self.wall_face
        trim = max(0, 1 - (right - left) * MASONRY_PIXELS_PER_UNIT / image.w)
        self._draw_wall_courses(image, camera, bounds, (1, trim) if mirrored else (trim, 1))

    def draw_shaft_wall(self, camera, bounds, *, mirrored):
        left, bottom, right, top = bounds
        image = self.shaft_wall
        width = image.w / MASONRY_PIXELS_PER_UNIT
        # Offset the mirrored course so the two walls do not repeat the same stones at the same height.
        phase = (image.h * 3 // 8) / MASONRY_PIXELS_PER_UNIT if mirrored else 0
        if mirrored:
            right = left + width
            outside = (right, camera.x + camera.view_width)
        else:
            left = right - width
            outside = (camera.x, left)
        self._draw_wall_courses(image, camera, (left, bottom, right, top), (1, 0) if mirrored else (0, 1),
                                phase=phase)
        if outside[0] < outside[1]:
            # Widen the darkest texel from the same artwork for views beyond the tile's width.
            self._draw_wall_courses(image, camera, (outside[0], bottom, outside[1], top), (0, 0), phase=phase)

    def draw_exterior_roof(self, camera, bounds):
        settings = self.exterior_roof_settings
        left, bottom, right, top = bounds
        draw_layer(self.exterior_roof, camera,
                   (right, top, right + settings["width"], top + settings["height"]),
                   tint=settings["tint"])

    def draw_roof_terrace(self, camera, bounds):
        left, bottom, right, top = bounds
        # The bright terrace edge ends at the collider, before the wall's dark texture extension.
        depth = min(ROOF_TERRACE_DEPTH, top - bottom)
        self.draw_ceiling(camera, (left, top - depth, right, top), outside=False)

    def draw_exterior_roof_wall(self, camera, bounds):
        """Retain the old wall fallback for sections without integrated elevations."""
        self.draw_exterior_roof(camera, bounds)
        self.draw_shaft_wall(camera, bounds, mirrored=True)
        self.draw_roof_terrace(camera, bounds)

    def draw_shaft_details(self, camera, bounds, details, *, mirrored):
        crop = (1, 0, 0, 1) if mirrored else None
        for fracture in details.get("fractures", ()):
            draw_layer(self.shaft_fracture, camera, fracture, crop=crop,
                       tint=SUPPORT_TINT, opacity=140, fade_edges=19)
        if details.get("foot", False):
            self._draw_shaft_foot(camera, bounds, mirrored=mirrored)

    def _draw_shaft_foot(self, camera, bounds, *, mirrored):
        left, bottom, right, top = bounds
        image = self.ceiling_face
        width = image.w / MASONRY_PIXELS_PER_UNIT
        depth = min(FOOT_DEPTH, top - bottom)
        v0 = 1 - depth * MASONRY_PIXELS_PER_UNIT / image.h
        if mirrored:
            right = min(right, left + width)
            u0, u1, fade = 1, 1 - (right - left) / width, (right, left + (right - left) / 2)
        else:
            left = max(left, right - width)
            u0, u1, fade = 1 - (right - left) / width, 1, (left, left + (right - left) / 2)
        draw_layer(image, camera, (left, bottom, right, bottom + depth),
                   crop=(u0, v0, u1, 1), tint=FOOT_TINT, fade_range=fade)

    def draw_ceiling(self, camera, bounds, *, outside):
        left, bottom, right, top = bounds
        visible_left = max(left, camera.x)
        visible_right = min(right, camera.x + camera.view_width)
        if visible_left >= visible_right:
            return
        image = self.ceiling_face
        course = image.w / MASONRY_PIXELS_PER_UNIT
        tint = OUTER_SEAL_TINT if outside else (255, 255, 255)
        for tile in range(floor(visible_left / course), ceil(visible_right / course)):
            start = tile * course
            x1, x2 = max(left, start), min(right, start + course)
            draw_layer(image, camera, (x1, bottom, x2, top),
                       crop=((x1 - start) / course, 0, (x2 - start) / course, 1), tint=tint)


class Map2AscentArt:
    def __init__(self, section=SECTION):
        self.background = Map2AscentBackground()
        self.city_midground = Map2LowerMidground(section["city_midground"], directory=CITY_MIDGROUND_DIRECTORY)
        self.midground = Map2LowerMidground(section["lower_midground"])
        self.terrain = Map2TerrainArt(section["platform_art"], cover_gallery=section.get("cover_gallery") is not None,
                                     exterior_roof=section.get("exterior_roof"))
        self.facade = Map2FacadeArt(section, terrain=self.terrain)
        self.machinery = Map2MachineryArt()
        self.laser = Map2LaserArt()
        self.summit = Map2SummitArt(section, terrain=self.terrain, facade=self.facade)
