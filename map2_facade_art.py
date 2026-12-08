"""Continuous building elevations sharing the ascent's unchanged contact faces."""

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, load_image
from player import ASSET_ROOT
from section_layout import collision_bounds


ASSET_DIRECTORY = ASSET_ROOT / "terrain/map2-facade-planes-v1"


class Map2FacadeArt:
    def __init__(self, section, *, terrain=None):
        self.buildings = section.get("facade_architecture", {}).get("buildings", {})
        self.surfaces = {}
        self.wall_buildings = {}
        objects = {obj["id"]: obj for obj in section["objects"]}
        for name, settings in self.buildings.items():
            image = load_image(ASSET_DIRECTORY / f"{settings['asset']}.png")
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
            walls = [collision_bounds(objects[wall]) for wall in settings["walls"]]
            bottom = min(bounds[1] for bounds in walls)
            top = max(bounds[3] for bounds in walls)
            source_bottom = bottom - settings["base_depth"]
            width = settings["width"] or (top - source_bottom) * image.w / image.h
            edge = walls[0][2] if name == "left" else walls[0][0]
            left, right = (edge - width, edge) if name == "left" else (edge, edge + width)
            self.surfaces[name] = {
                "image": image, "bounds": (left, source_bottom, right, top),
                "wall_bottom": bottom, "tint": settings["tint"],
            }
            self.wall_buildings.update((wall, name) for wall in settings["walls"])

    def handles(self, wall):
        return wall in self.wall_buildings

    def return_width(self, building):
        return self.buildings.get(building, {}).get("return_width")

    def draw_wall(self, wall, camera, bounds):
        """Draw one collision segment from a single, non-repeating building image."""
        name = self.wall_buildings.get(wall)
        if name is None:
            return False
        surface = self.surfaces[name]
        bottom, top = bounds[1], bounds[3]
        if bottom == surface["wall_bottom"]:
            bottom = surface["bounds"][1]
        self.draw_region(name, camera, bottom, top)
        return True

    def draw_region(self, building, camera, bottom, top, *, left=None, right=None):
        """Crop the same elevation around an opening without changing its UV origin."""
        surface = self.surfaces.get(building)
        if surface is None:
            return False
        source_left, source_bottom, source_right, source_top = surface["bounds"]
        low, high = max(bottom, source_bottom), min(top, source_top)
        if low >= high:
            return False
        draw_left = source_left if left is None else max(left, source_left)
        draw_right = source_right if right is None else min(right, source_right)
        width = source_right - source_left
        height = source_top - source_bottom
        v0, v1 = (source_top - high) / height, (source_top - low) / height
        image, tint = surface["image"], surface["tint"]
        if draw_left < draw_right:
            u0, u1 = (draw_left - source_left) / width, (draw_right - source_left) / width
            draw_layer(image, camera, (draw_left, low, draw_right, high),
                       crop=(u0, v0, u1, v1), tint=tint)
        # Extend only the outward edge texel if an unusually wide view exposes it.
        # This never repeats windows or storey bands along the height.
        if building == "left":
            outer_left = camera.x if left is None else max(camera.x, left)
            outer_right = source_left if right is None else min(source_left, right)
            if outer_left < outer_right:
                draw_layer(image, camera, (outer_left, low, outer_right, high),
                           crop=(0, v0, 0, v1), tint=tint)
        else:
            outer_left = source_right if left is None else max(source_right, left)
            outer_right = camera.x + camera.view_width
            if right is not None:
                outer_right = min(outer_right, right)
            if outer_left < outer_right:
                draw_layer(image, camera, (outer_left, low, outer_right, high),
                           crop=(1, v0, 1, v1), tint=tint)
        return draw_left < draw_right or outer_left < outer_right
