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
            source_return = settings["source_return_width"]
            return_width = settings["return_width"]
            front_width = width - source_return
            edge = walls[0][2] if name == "left" else walls[0][0]
            if name == "left":
                corner = edge - return_width
                left, right = corner - front_width, edge
                split = 1 - source_return / width
                planes = ((left, corner, 0, split),
                          (corner, right, split, split + return_width / width))
            else:
                corner = edge + return_width
                left, right = edge, corner + front_width
                split = source_return / width
                planes = ((left, corner, split - return_width / width, split),
                          (corner, right, split, 1))
            self.surfaces[name] = {
                "image": image, "bounds": (left, source_bottom, right, top),
                "wall_bottom": bottom, "tint": settings["tint"], "planes": planes,
                "solid_bands": tuple((source_bottom if wall[1] == bottom else wall[1], wall[3])
                                     for wall in walls),
            }
            self.wall_buildings.update((wall, name) for wall in settings["walls"])

    def handles(self, wall):
        return wall in self.wall_buildings

    def return_width(self, building):
        return self.buildings.get(building, {}).get("return_width")

    def restore_solid_face(self, camera, bounds):
        """Bury an exterior ceiling face only when the elevation already encloses it."""
        left, bottom, right, top = bounds
        for name, surface in self.surfaces.items():
            face_left, _, face_right, _ = surface["bounds"]
            if (face_left <= left and right <= face_right
                    and any(low <= bottom and top <= high for low, high in surface["solid_bands"])):
                return self.draw_region(name, camera, bottom, top, left=left, right=right)
        return False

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

    def draw_region(self, building, camera, bottom, top, *, left=None, right=None, opacity=255):
        """Keep native stone scale while cropping away the return's deep outer portion."""
        surface = self.surfaces.get(building)
        if surface is None:
            return False
        source_left, source_bottom, source_right, source_top = surface["bounds"]
        low, high = max(bottom, source_bottom), min(top, source_top)
        if low >= high:
            return False
        height = source_top - source_bottom
        v0, v1 = (source_top - high) / height, (source_top - low) / height
        image, tint = surface["image"], surface["tint"]
        drawn = False
        for plane_left, plane_right, u0, u1 in surface["planes"]:
            draw_left = plane_left if left is None else max(left, plane_left)
            draw_right = plane_right if right is None else min(right, plane_right)
            if draw_left >= draw_right:
                continue
            uv_per_world = (u1 - u0) / (plane_right - plane_left)
            crop_left = u0 + (draw_left - plane_left) * uv_per_world
            crop_right = u1 - (plane_right - draw_right) * uv_per_world
            draw_layer(image, camera, (draw_left, low, draw_right, high),
                       crop=(crop_left, v0, crop_right, v1), tint=tint, opacity=opacity)
            drawn = True
        # Extend only the outward edge texel if an unusually wide view exposes it.
        # This never repeats windows or storey bands along the height.
        if building == "left":
            outer_left = camera.x if left is None else max(camera.x, left)
            outer_right = source_left if right is None else min(source_left, right)
            if outer_left < outer_right:
                draw_layer(image, camera, (outer_left, low, outer_right, high),
                           crop=(0, v0, 0, v1), tint=tint, opacity=opacity)
        else:
            outer_left = source_right if left is None else max(source_right, left)
            outer_right = camera.x + camera.view_width
            if right is not None:
                outer_right = min(outer_right, right)
            if outer_left < outer_right:
                draw_layer(image, camera, (outer_left, low, outer_right, high),
                           crop=(1, v0, 1, v1), tint=tint, opacity=opacity)
        return drawn or outer_left < outer_right
