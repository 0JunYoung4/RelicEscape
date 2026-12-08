"""Upper fortress masonry and its monumental rear sigil wall."""

from copy import copy
from math import ceil, floor, sin

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from map2_ascent_art import _load_midground_image
from opening_cave import BACKDROP_IMAGE, GROUND_Y as OPENING_GROUND_Y, WORLD_WIDTH as OPENING_WORLD_WIDTH
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, pack_vertex, vertex_buffer
from section_layout import collision_bounds


TERRAIN = ASSET_ROOT / "terrain"
FORTRESS = ASSET_ROOT / "concepts/map2-fortress-bridge-v1"
MIDGROUND_DIRECTORY = TERRAIN / "map2-ending-midground-v1"
MIDGROUND_ASSETS = ("fallen-column", "shattered-statue", "fractured-arcade", "pillar-fragments", "broken-effigy")
BACK_PARALLAX = .20
RUIN_PARALLAX = {"far": .31, "near": .46, "floor": 1.0}
MASONRY_CROP = (0, 0, .85, 1)
BASEBOARD_CROP = (0, 0, 1, .43)
PAVER_SAMPLES = ((5, 9, 91, 42), (102, 8, 181, 43), (283, 8, 362, 43))
REAR_WALL_TINT = (79, 95, 108)
PILASTER_TINT = (93, 112, 126)
WINDOW_TINT = (32, 49, 65)
RUIN_AIR = (22, 39, 55)
RUIN_AIR_MIX = {"far": .61, "near": .19, "floor": .05}
FAR_RUIN_TINT = (133, 151, 169)
NEAR_RUIN_TINT = (124, 145, 165)
FLOOR_RUIN_TINT = (176, 193, 205)
RUIN_MISTS = {
    "far": (
        (.26, 214, 620, 168, (24, 39, 58), 122),
        (.48, 182, 495, 122, (16, 29, 46), 138),
        (.74, 225, 642, 186, (22, 37, 54), 119),
        (.94, 170, 480, 106, (14, 28, 44), 128),
    ),
    "near": (
        (.17, 100, 465, 82, (12, 22, 34), 151),
        (.43, 107, 545, 109, (16, 28, 42), 138),
        (.67, 98, 510, 86, (12, 23, 36), 151),
        (.90, 119, 540, 109, (12, 24, 37), 139),
    ),
}
OPENING_SLAB_PATCH = (2044, 237, 2172, 639)
# The feathered contour follows irregular stone edges and fades into the rock at its crown.
FACE_CONTOUR = (
    (0, .03, .10, .62), (.09, .08, .06, 1), (.23, .04, .04, 1),
    (.43, .01, .06, 1), (.63, .06, .01, 1), (.80, .03, .06, 1),
    (.91, .10, .11, .66), (1, .19, .20, 0),
)
FACE_COLUMNS = ((0, 0), (.035, .24), (.10, 1), (-.10, 1), (-.035, .26), (0, 0))
FACE_INDICES = grid_indices(len(FACE_COLUMNS) - 1, len(FACE_CONTOUR) - 1)
PAVER_INDICES = grid_indices(1, 1)
PAVER_BACK_EDGE = 33


def _tile(image, camera, bounds, size, tint, screen_height, *, crop=(0, 0, 1, 1), shade=None):
    left, bottom, right, top = bounds
    width, height = size
    first_column = max(0, floor((camera.x - left) / width))
    last_column = ceil((min(right, camera.x + camera.view_width) - left) / width)
    first_row = max(0, floor((camera.y - bottom) / height))
    last_row = ceil((min(top, camera.y + screen_height / camera.zoom) - bottom) / height)
    u0, v0, u1, v1 = crop
    for column in range(first_column, last_column):
        x = left + column * width
        x2 = min(right, x + width)
        for row in range(first_row, last_row):
            y = bottom + row * height
            y2 = min(top, y + height)
            draw_layer(image, camera, (x, y, x2, y2), tint=tint, shade=shade,
                       crop=(u0, v1 - (v1 - v0) * (y2 - y) / height,
                             u0 + (u1 - u0) * (x2 - x) / width, v1))


def _wall_depth(x, y, tint):
    intensity = 1 - min(.48, max(0, (y - 120) * .00058))
    return tuple(round(channel * intensity) for channel in tint)


def _layer_view(camera, room_bounds, camera_floor, factor):
    view = copy(camera)
    left, _, right, _ = room_bounds
    # Keep the projection stable at the room center and aligned at the normal foot line.
    anchor_x = left + max(0, (right - left - camera.view_width) / 2)
    view.x = anchor_x + (camera.x - anchor_x) * factor
    view.y = camera_floor + (camera.y - camera_floor) * factor
    return view


def _draw_paver_quad(image, camera, bounds, crop, tint, room_left, room_right, back):
    """Skew the joints across both rows in the same fixed ground-plane projection."""
    left, bottom, right, top = bounds
    u0, v0, u1, v1 = crop
    vertices = vertex_buffer(4)
    for index, (x, y, u, v) in enumerate((
            (left, top, u0, v0), (right, top, u1, v0),
            (left, bottom, u0, v1), (right, bottom, u1, v1))):
        sx, sy = camera.world_to_screen(max(room_left, min(room_right, x + (back - y) * .34)), y)
        pack_vertex(vertices, index * VERTEX_SIZE, sx, pico.canvas_height - sy, *tint, 255, u, v)
    pico.SDL_RenderGeometry(pico.renderer, image.texture, vertices, 4, PAVER_INDICES, len(PAVER_INDICES))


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
        self.camera_floor = section.get("camera", (0, -220, .55))[1]
        self.lights = section.get("exit_lights", ())
        self.bays = section.get("wall_bays", ())
        self.pilasters = section.get("wall_pilasters", ())
        self.debris = section.get("wall_debris", ())
        self.wall = load_image(TERRAIN / "map2-wall-masonry/shaft-wall.png")
        self.masonry = load_image(TERRAIN / "map2-wall-masonry/wall-course.png")
        self.trim = load_image(TERRAIN / "map2-wall-masonry/ceiling-course.png")
        self.window = load_image(FORTRESS / "bridge-window-bay-v1.png")
        self.floor = load_image(TERRAIN / "map2-entry-terrain-v1/cap.png")
        self.floor_support = load_image(TERRAIN / "map2-entry-terrain-v1/support.png")
        self.stone_chips = load_image(TERRAIN / "moss-grotto-floor-decor/split-slate-scrap.png")
        self.floor_samples = tuple((x0 / self.floor.w, y0 / self.floor.h,
                                    x1 / self.floor.w, y1 / self.floor.h)
                                   for x0, y0, x1, y1 in PAVER_SAMPLES)
        self.midground = self._load_midground(section.get("midground", ()))
        self.slab = load_image(BACKDROP_IMAGE)
        self.sigil_light = load_image(TERRAIN / "opening-sigil-emission.png")
        pico.SDL_SetTextureBlendMode(self.masonry.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.window.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.slab.texture, pico.SDL_BLENDMODE_BLEND)
        pico.SDL_SetTextureBlendMode(self.sigil_light.texture, pico.SDL_BLENDMODE_ADD)

    def _load_midground(self, placements):
        names = dict.fromkeys((item.get("layer", "near"), item["asset"]) for item in placements)
        images = {(layer, name): _load_midground_image(MIDGROUND_DIRECTORY / f"{name}.png",
                                                        RUIN_AIR, RUIN_AIR_MIX[layer])
                  for layer, name in names}
        for image in images.values():
            pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
        art = {layer: [] for layer in RUIN_PARALLAX}
        for item in placements:
            layer = item.get("layer", "near")
            image = images[layer, item["asset"]]
            left, bottom, right, top = item["bounds"]
            scale = min((right - left) / image.w, (top - bottom) / image.h)
            center = (left + right) / 2
            half_width = image.w * scale / 2
            bounds = (center - half_width, bottom, center + half_width, bottom + image.h * scale)
            crop = (1, 0, 0, 1) if item.get("mirror", False) else None
            art[layer].append((image, bounds, crop))
        for row in art.values():
            row.sort(key=lambda item: item[1][1], reverse=True)
        return art

    def _draw_back_wall(self, camera, screen_height):
        left, _, right, top = self.bounds
        floor_y = self.floor_y
        _tile(self.masonry, camera, (left, floor_y, right, top), (372, 540),
              REAR_WALL_TINT, screen_height, crop=MASONRY_CROP, shade=_wall_depth)
        for bounds in self.bays:
            draw_layer(self.window, camera, bounds, tint=WINDOW_TINT, opacity=208,
                       fade_edges=(bounds[2] - bounds[0]) * .22, fade_bottom=120, shade=_wall_depth)
        _tile(self.trim, camera, (left, floor_y + 20, right, floor_y + 75), (194, 55),
              (97, 112, 122), screen_height, crop=BASEBOARD_CROP)
        for center, width in self.pilasters:
            x0, x1 = center - width / 2, center + width / 2
            _tile(self.masonry, camera, (x0, floor_y + 45, x1, top), (width, 260),
                  PILASTER_TINT, screen_height, crop=(.74, 0, 1, 1), shade=_wall_depth)
            _tile(self.trim, camera, (x0 - 14, floor_y + 10, x1 + 14, floor_y + 62),
                  (width + 28, 52), PILASTER_TINT, screen_height, crop=BASEBOARD_CROP)
        for center, width in self.debris:
            bottom = self.floor_y + 23
            half_width = width / 2
            height = width * self.stone_chips.h / self.stone_chips.w
            draw_layer(self.stone_chips, camera, (center - half_width, bottom, center + half_width, bottom + height),
                       tint=(83, 106, 123), opacity=142)

    def _draw_ruin_row(self, camera, layer, tint):
        row = self.midground[layer]
        for _, (left, bottom, right, _), _ in row:
            width = right - left
            # Set the stones into recessed ledges with edges lost in shadow.
            draw_layer(self.masonry, camera, (left - 16, bottom - 53, right + 14, bottom + 7),
                       tint=(43, 60, 78), crop=MASONRY_CROP, opacity=120,
                       fade_edges=width * .19, fade_bottom=26)
            draw_soft_light(camera, ((left + right) / 2, bottom - 2), (width * .55, 17), (7, 15, 23), 134)
        for image, bounds, crop in row:
            draw_layer(image, camera, bounds, tint=tint, crop=crop, fade_bottom=38)

    def _draw_ruin_haze(self, camera, layer, now):
        left, _, right, _ = self.bounds
        for index, (position, height, width, spread, color, opacity) in enumerate(RUIN_MISTS[layer]):
            shift = sin(now * .30 + index * 1.74)
            draw_soft_light(camera, (left + (right - left) * position + shift * 29, self.floor_y + height),
                            (width, spread), color, opacity)

    def _draw_floor_ruins(self, camera):
        for image, bounds, crop in self.midground["floor"]:
            left, bottom, right, _ = bounds
            center = (left + right) / 2
            draw_soft_light(camera, (center, bottom - 1), ((right - left) * .47, 9), (6, 13, 21), 182)
            draw_layer(image, camera, bounds, tint=FLOOR_RUIN_TINT, crop=crop)

    def _draw_pavers(self, camera, left, bottom, right, top, shift, tint):
        stride = 252
        start = left + shift
        first = floor((max(camera.x, left) - start) / stride) - 1
        last = ceil((min(camera.x + camera.view_width, right) - start) / stride)
        for index in range(first, last):
            x0 = start + index * stride
            x1 = x0 + stride
            # Keep the seams slightly uneven while both courses remain continuous.
            seam0 = (index % 5 - 2) * 5
            seam1 = ((index + 1) % 5 - 2) * 5
            lo, hi = max(left, x0 + seam0 + 1.6), min(right, x1 + seam1 - 1.6)
            if hi <= lo:
                continue
            tone = (index % 4 - 2) * 7
            sample = self.floor_samples[index % len(self.floor_samples)]
            _draw_paver_quad(self.floor, camera, (lo, bottom + 1.5, hi, top - 1.5), sample,
                             tuple(value + tone for value in tint), left, right, self.floor_y + PAVER_BACK_EDGE)

    def _draw_floor(self, camera, screen_height):
        left, bottom, right, _ = self.bounds
        floor_y = self.floor_y
        front_edge = floor_y - 47
        _tile(self.masonry, camera, (left, bottom, right, front_edge - 37), (230, 300),
              (59, 74, 87), screen_height, crop=MASONRY_CROP)
        _tile(self.floor_support, camera, (left, front_edge - 56, right, front_edge - 23), (512, 33),
              (132, 148, 162), screen_height)
        _tile(self.floor, camera, (left, front_edge - 27, right, front_edge), (640, 27),
              (164, 179, 186), screen_height)

        _, surface_top = camera.world_to_screen(left, floor_y + PAVER_BACK_EDGE)
        _, surface_front = camera.world_to_screen(left, front_edge)
        y0, y1 = max(0, round(surface_front)), min(screen_height, round(surface_top))
        if y0 < y1:
            pico.draw_rectangle(0, y0, camera.screen_width, y1, 21, 28, 33, filled=True)
        self._draw_pavers(camera, left, floor_y + 4, right, floor_y + PAVER_BACK_EDGE, 0, (137, 159, 172))
        self._draw_pavers(camera, left, front_edge, right, floor_y + 4, 117, (176, 191, 201))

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

    def draw(self, camera, screen_height, now=0):
        pico.draw_rectangle(0, 0, camera.screen_width, screen_height, 10, 19, 27, filled=True)
        rear = _layer_view(camera, self.bounds, self.camera_floor, BACK_PARALLAX)
        self._draw_back_wall(rear, screen_height)
        for light in self.lights:
            if light["layer"] == "background":
                draw_soft_light(rear, light["center"], light["radius"], light["color"], light["opacity"])
        if self.midground["far"]:
            far = _layer_view(camera, self.bounds, self.camera_floor, RUIN_PARALLAX["far"])
            self._draw_ruin_row(far, "far", FAR_RUIN_TINT)
            self._draw_ruin_haze(far, "far", now)
        if self.midground["near"]:
            near = _layer_view(camera, self.bounds, self.camera_floor, RUIN_PARALLAX["near"])
            self._draw_ruin_row(near, "near", NEAR_RUIN_TINT)
            self._draw_ruin_haze(near, "near", now)

        wall_left, wall_bottom, wall_right, wall_top = self.wall_bounds
        _tile(self.wall, camera, self.wall_bounds, (wall_right - wall_left, 845),
              (175, 196, 207), screen_height)
        x, y = camera.world_to_screen(wall_right, max(wall_bottom, camera.y))
        _, y2 = camera.world_to_screen(wall_right, wall_top)
        if 0 <= x <= camera.screen_width:
            pico.draw_line(round(x) - 1, round(y), round(x) - 1, min(round(y2), screen_height), 50, 70, 82)
        self._draw_recess(camera)

        self._draw_floor(camera, screen_height)
        self._draw_floor_ruins(camera)
        for light in self.lights:
            if light["layer"] == "play":
                draw_soft_light(camera, light["center"], light["radius"], light["color"], light["opacity"])
