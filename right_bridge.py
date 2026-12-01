"""The separate sealed approach and the covered bridge into the second map."""

from copy import copy
from ctypes import byref, c_ubyte
from math import ceil, cos, pi, radians, sin

from pico2d import pico2d as pico

from lower_route_atmosphere import draw_layer, draw_soft_light, load_image
from player import ASSET_ROOT
from render_mesh import VERTEX_SIZE, grid_indices, index_buffer, pack_vertex, unit_circle, vertex_buffer
from section_layout import (ASSETS, DEVICE, LAYERS, ORIGIN_CAMERA, RESOURCES, SEED, TEST_WORLD_RIGHT,
                            collision_bounds, image_bounds, load, placements, terrain)


_MAIN_SECTIONS = tuple(section for section in load(SEED)["sections"]
                       if section["id"] in ("bridge-approach", "bridge", "map2-a"))
_BRIDGE, _HALL = (next((section for section in _MAIN_SECTIONS if section["id"] == name), None)
                  for name in ("bridge", "map2-a"))
if _BRIDGE is None or _HALL is None:
    raise ValueError(f"{SEED}: playable sections bridge and map2-a are required")

WORLD_WIDTH = _HALL["bounds"][0]
HALL_END = WORLD_WIDTH + _HALL["bounds"][2]
_APPROACH = next((section for section in _MAIN_SECTIONS if section["id"] == "bridge-approach"),
                 {"bounds": [0, -424, 1100, 1120], "spawn": [150, 0], "objects": []})
APPROACH_END = _APPROACH["bounds"][0] + _APPROACH["bounds"][2]
APPROACH_SPAWN = (*_APPROACH["spawn"], 0)
APPROACH_RETURN = (*_APPROACH.get("return_spawn", [APPROACH_END - 140, 0]), 0)
APPROACH_CAMERA_X, APPROACH_CAMERA_Y, APPROACH_ZOOM = _APPROACH.get("camera", [-590, -315, .42])
APPROACH_LEFT_EXIT = 72
BRIDGE_LEFT = _BRIDGE["bounds"][0]
ENTRY_SPAWN = (*_BRIDGE["spawn"], 0)
LEFT_EXIT = BRIDGE_LEFT + APPROACH_LEFT_EXIT
CAMERA_ZOOM = .42
CAMERA_LEFT, CAMERA_Y = ORIGIN_CAMERA
BRIDGE_START = BRIDGE_LEFT
BARRIER = collision_bounds(DEVICE)
TERRAIN = ((0, BARRIER[3], BARRIER[2], 1320),)
CONTACT_DURATION = .34
RELEASE_DURATION = 1.8
RELEASE_APPROACH_X = BARRIER[0] - 90

_CENTER_X = (BARRIER[0] + BARRIER[2]) / 2
_CENTER_Y = (BARRIER[1] + BARRIER[3]) / 2
_SEAL_ART = ASSET_ROOT / "concepts/map2-fortress-bridge-v1"
# Use the same stone crop and beam-to-mount width ratio as the concept preview.
_MOUNT_SOURCE_X, _MOUNT_SOURCE_Y = 152, 148
_MOUNT_SOURCE_WIDTH, _MOUNT_SOURCE_HEIGHT = 720, 308
_MOUNT_WIDTH = 3.4 * (BARRIER[2] - BARRIER[0])
_MOUNT_HEIGHT = _MOUNT_WIDTH * _MOUNT_SOURCE_HEIGHT / _MOUNT_SOURCE_WIDTH
_MOUNT_INSET = .26 * _MOUNT_HEIGHT
_STREAM_WIDTH = _MOUNT_WIDTH * 124 / 134
_STREAM_HALF_HEIGHT = (BARRIER[3] - BARRIER[1]) / 2 - .35 * _MOUNT_HEIGHT
_STREAM_COLUMNS, _STREAM_ROWS = 6, 4
_STREAM_FRAME_SECONDS = .05
_ENERGY = (63, 216, 249)
_BLUE = (26, 123, 223)
_CORE = (219, 247, 255)
_JAMB_CROPS = {
    "fortress-gate": (507, 875, 597, 1310),
    "hall-vestibule": (581, 805, 686, 1404),
}
_WINDOW_ART = ("bridge-window-bay", "bridge-window-bay-mirror")
# Clear glass contours in the original 1122-by-1402 bay, from its upper left.
_WINDOW_PANES = (
    ((241, 1130), (241, 473), (248, 431), (277, 390), (327, 358),
     (367, 383), (397, 420), (409, 465), (409, 1130)),
    ((462, 1130), (462, 475), (475, 423), (512, 380), (556, 341),
     (602, 378), (641, 421), (654, 473), (654, 1130)),
    ((881, 1130), (881, 473), (874, 431), (845, 390), (795, 358),
     (755, 383), (725, 420), (713, 465), (713, 1130)),
    ((449, 253), (420, 263), (398, 276), (379, 294), (358, 312),
     (391, 342), (415, 370), (436, 390), (450, 371), (466, 352),
     (484, 333), (506, 311), (524, 300), (500, 275), (478, 262)),
    ((673, 253), (702, 263), (724, 276), (743, 294), (764, 312),
     (731, 342), (707, 370), (686, 390), (672, 371), (656, 352),
     (638, 333), (616, 311), (598, 300), (622, 275), (644, 262)),
)
_DECK_ART = (
    "bridge-deck", "bridge-deck-long", "bridge-deck-approach", "bridge-deck-extension",
    "bridge-deck-before-gate", "bridge-deck-middle", "hall-floor", "threshold",
)
_ROOF_EDGE = (
    (-210, 550), (60, 557), (260, 550), (BARRIER[2], BARRIER[3]),
    (500, 608), (620, 733), (770, 939), (1010, 1136),
    (1280, 1265), (1550, 1305), (7400, 1320),
)
_EXIT_LIGHT_SEGMENTS = 32
_EXIT_LIGHT_RING = unit_circle(_EXIT_LIGHT_SEGMENTS)
_EXIT_LIGHT_INDICES = index_buffer(tuple(value for i in range(_EXIT_LIGHT_SEGMENTS)
                                        for value in (0, i + 1, (i + 1) % _EXIT_LIGHT_SEGMENTS + 1)))


def _crop(image, rectangle):
    left, top, right, bottom = rectangle
    return left / image.w, top / image.h, right / image.w, bottom / image.h


def placement_camera(camera, obj):
    """Use the same effective camera for image drawing and editor hit testing."""
    px, py = obj["parallax"]
    if (px, py) == (1, 1):
        return camera
    view = copy(camera)
    x, y = ORIGIN_CAMERA
    view.x = x + (camera.x - x) * px
    view.y = y + (camera.y - y) * py
    return view


def bridge_terrain(sealed, layout=None):
    solids = TERRAIN if layout is None else (*TERRAIN, *terrain(layout))
    return (*solids, BARRIER) if sealed else solids


def test_span(layout):
    left, right = 0, TEST_WORLD_RIGHT
    for x1, _, x2, _ in terrain(layout):
        left, right = min(left, x1), max(right, x2)
    return left, right


def _jamb_bounds(obj, crop):
    left, floor, right, top = image_bounds(obj)
    source_left, source_top, source_right, source_floor = RESOURCES[obj["resource"]][1]
    jamb_left, jamb_top, jamb_right, jamb_bottom = crop
    x_scale = (right - left) / (source_right - source_left)
    y_scale = (top - floor) / (source_floor - source_top)
    return (left + (jamb_left - source_left) * x_scale, floor + (source_floor - jamb_bottom) * y_scale,
            left + (jamb_right - source_left) * x_scale, floor + (source_floor - jamb_top) * y_scale)


def gate_guide_bounds(obj):
    left, bottom, right, top = image_bounds(obj)
    return (left + (right - left) * .55, bottom,
            left + (right - left) * .98, bottom + (top - bottom) * .34)


def draw_block(camera, bounds, outline, fill_color=None):
    left, bottom = camera.world_to_screen(*bounds[:2])
    right, top = camera.world_to_screen(*bounds[2:])
    rect = tuple(map(round, (left, bottom, right, top)))
    if fill_color is not None:
        pico.draw_rectangle(*rect, *fill_color, filled=True)
    pico.draw_rectangle(*rect, *outline)


def _draw_hall_light(camera, objects):
    lit_pillar = next((obj for obj in objects if obj["resource"] == "hall-pillar-lit"
                       and obj["layer"] == "background"), None)
    if lit_pillar is None:
        return
    left, bottom, right, _ = image_bounds(lit_pillar)
    width = right - left
    draw_soft_light(placement_camera(camera, lit_pillar),
                    (left - .18 * width, bottom + 1), (1.2 * width, 22),
                    (104, 173, 220), 52)


class _SectionArt:
    def __init__(self):
        self.images = {}

    def _image(self, resource):
        path = ASSETS / RESOURCES[resource][0]
        if path not in self.images:
            image = load_image(path)
            if resource == "mint-light":
                pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_ADD)
            self.images[path] = image
        return self.images[path]

    def _draw_placement(self, camera, obj, *, shade=None):
        resource = obj["resource"]
        if resource is None or obj["type"] == "device":
            return
        _, crop, tint, opacity, fade = RESOURCES[resource]
        image = self._image(resource)
        bounds = image_bounds(obj)
        left, _, right, _ = bounds
        fade_range = tuple(left + position * (right - left) for position in fade) if fade else None
        draw_layer(image, placement_camera(camera, obj), bounds, tint=tint, opacity=opacity,
                   crop=_crop(image, crop) if crop else None, fade_range=fade_range, shade=shade)

    def _draw_layer(self, camera, objects, layer):
        for obj in objects:
            if obj["layer"] == layer:
                self._draw_placement(camera, obj)

    def _draw_foreground(self, camera, objects, visible):
        for obj in objects:
            layer = obj["layer"]
            if layer == "foreground":
                self._draw_placement(camera, obj)
            elif layer in visible and obj["resource"] in _JAMB_CROPS:
                # Redraw the near jamb over the player with the parent image's transform.
                resource = obj["resource"]
                crop = _JAMB_CROPS[resource]
                _, _, tint, _, _ = RESOURCES[resource]
                image = self._image(resource)
                draw_layer(image, placement_camera(camera, obj), _jamb_bounds(obj, crop),
                           crop=_crop(image, crop), tint=tint)


class RightBridge(_SectionArt):
    """Draw the continuous covered bridge, hall scenery and seal effects."""

    def __init__(self, screen_height, layout=None, *, blockout=False):
        super().__init__()
        self.screen_height = screen_height
        self.layout = layout
        self.blockout = blockout
        self.base_objects = () if layout is not None else [
            obj for section in _MAIN_SECTIONS
            if section["id"] != "bridge-approach"
            for obj in section["objects"]
            if obj["id"] != DEVICE["id"]
        ]
        self.approach_objects = _APPROACH["objects"]
        self.time = 0.0
        self.masonry = self._image("cave-wall")
        if not self.blockout:
            self.seal_mounts = load_image(_SEAL_ART / "energy-mounts-v4.png")
            self.seal_stream = load_image(_SEAL_ART / "energy-stream-v9-mono-sheet.png")
        self.orb = load_image(ASSET_ROOT / "concepts/b1-hermit-crab/defeat-orb-v4/energy-orb-sheet.png")
        self.drape = load_image(ASSET_ROOT / "terrain/moss-grotto-floor-decor/ceiling-moss-drip.png")
        self._geometry_image = None
        info = pico.SDL_RendererInfo()
        pico.SDL_GetRendererInfo(pico.renderer, byref(info))
        if info.flags & pico.SDL_RENDERER_SOFTWARE:
            # Match the existing combat-room workaround for thin clipped triangles.
            texture = pico.SDL_CreateTexture(pico.renderer, pico.SDL_PIXELFORMAT_RGBA32,
                                             pico.SDL_TEXTUREACCESS_STATIC, 1, 1)
            if not texture:
                raise RuntimeError(pico.SDL_GetError())
            self._geometry_image = pico.Image(texture)
            if pico.SDL_UpdateTexture(texture, None, (c_ubyte * 4)(255, 255, 255, 255), 4) != 0:
                raise RuntimeError(pico.SDL_GetError())

    def _objects(self, layout, *, approach=False):
        layout = self.layout if layout is None else layout
        if layout is not None:
            return [obj for _, obj in placements(layout)]
        return self.approach_objects if approach else self.base_objects

    def prepare_placement_art(self):
        if not self.blockout:
            for resource in dict.fromkeys(
                obj["resource"] for obj in (*self.base_objects, *self.approach_objects) if obj["type"] != "device"
            ):
                if resource is not None:
                    self._image(resource)

    def draw(self, camera, *, sealed, contact_age=None, contact_y=75, release_age=None,
             layout=None, visible=LAYERS, approach=False):
        objects = sorted(self._objects(layout, approach=approach), key=lambda obj: obj["order"])
        if self.blockout:
            if "play" in visible:
                self._draw_blockout(camera, objects, sealed)
            return
        windows = self._window_bounds(camera, objects) if "background" in visible else []
        if "background" in visible:
            self._draw_materials(camera, objects, "background", windows)
            self._draw_window_fog(camera, objects)
            self._draw_window_rays(camera, windows, objects)
            if approach:
                self._draw_exit_lights(camera, "background")
        if "play" not in visible:
            return
        self._draw_roof(camera, approach=approach)
        self._draw_materials(camera, objects, "play", windows)
        if approach:
            self._draw_exit_lights(camera, "play")
        if "background" in visible:
            _draw_hall_light(camera, objects)
            self._draw_window_shadows(camera, windows, objects)
        if not approach and self.layout is None and layout is None:
            return
        if release_age is not None and 0 <= release_age < RELEASE_DURATION:
            self._draw_release(camera, release_age)
        elif sealed:
            self._draw_seal(camera, extent=1.0, strength=1.0)
        self._draw_seal_mounts(camera)
        if sealed and release_age is None and contact_age is not None and 0 <= contact_age < CONTACT_DURATION:
            self._draw_impact(camera, contact_age / CONTACT_DURATION, contact_y)

    def _window_bounds(self, camera, objects):
        bays = []
        for obj in objects:
            if obj["layer"] == "background" and obj["resource"] in _WINDOW_ART:
                left, bottom, right, top = image_bounds(obj)
                view = placement_camera(camera, obj)
                bays.append((left + camera.x - view.x, bottom + camera.y - view.y,
                             right - left, top - bottom))
        return bays

    def _colored_geometry(self, geometry, indices, blend_mode):
        texture = self._geometry_image.texture if self._geometry_image is not None else None
        if texture is not None:
            pico.SDL_SetTextureBlendMode(texture, blend_mode)
        pico.SDL_RenderGeometry(pico.renderer, texture, geometry, len(geometry), indices, len(indices))

    def _draw_exit_lights(self, camera, layer):
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            for light in _APPROACH.get("exit_lights", ()):
                if light["layer"] != layer:
                    continue
                x, y = light["center"]
                rx, ry = light["radius"]
                angle = radians(light.get("angle", 0))
                axis_x, axis_y = cos(angle), sin(angle)
                geometry = vertex_buffer(_EXIT_LIGHT_SEGMENTS + 1)
                sx, sy = camera.world_to_screen(x, y)
                pack_vertex(geometry, 0, sx, self.screen_height - sy,
                            *light["color"], light["opacity"], 0, 0)
                for index, (cosine, sine) in enumerate(_EXIT_LIGHT_RING, 1):
                    dx, dy = rx * cosine, ry * sine
                    sx, sy = camera.world_to_screen(x + dx * axis_x - dy * axis_y,
                                                    y + dx * axis_y + dy * axis_x)
                    pack_vertex(geometry, index * VERTEX_SIZE, sx, self.screen_height - sy,
                                *light["color"], 0, 0, 0)
                self._colored_geometry(geometry, _EXIT_LIGHT_INDICES, pico.SDL_BLENDMODE_BLEND)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def _draw_materials(self, camera, objects, layer, windows):
        outside = next((obj for obj in objects
                        if obj["layer"] == layer and obj["resource"] == "bridge-window-outside"), None)
        for obj in objects:
            if obj["layer"] != layer:
                continue
            shade = None
            if windows and obj["resource"] == "bridge-corridor-ceiling":
                left, bottom, right, top = image_bounds(obj)
                def shade(x, y, tint):
                    exposure = max(0.0, min(1.0, (y - bottom) / (top - bottom)))
                    return tuple(round(channel * (.47 + .28 * exposure)) for channel in tint)
            elif windows and obj["resource"] in _DECK_ART:
                view = placement_camera(camera, obj)
                offset_x, offset_y = camera.x - view.x, camera.y - view.y
                def shade(x, y, tint):
                    x, y = x + offset_x, y + offset_y
                    pool = max(max(0.0, 1 - abs(x - (left + .74 * width)) / (.35 * width)) ** 2
                               for left, _, width, _ in windows)
                    surface = max(0.0, min(1.0, (y + 110) / 117))
                    strength = .71 + .13 * surface + .32 * pool * surface
                    return tuple(min(255, round(channel * strength)) for channel in tint)
            self._draw_placement(camera, obj, shade=shade)
            if outside is not None and obj["resource"] in _WINDOW_ART:
                self._draw_window_transmission(camera, obj, outside)

    def _draw_window_transmission(self, camera, window, outside):
        left, bottom, right, top = image_bounds(window)
        view = placement_camera(camera, window)
        if (right < view.x or left > view.x + view.view_width
                or top < view.y or bottom > view.y + self.screen_height / view.zoom):
            return
        window_image = self._image(window["resource"])
        source_left, source_top, source_right, source_bottom = (
            RESOURCES[window["resource"]][1] or (0, 0, window_image.w, window_image.h)
        )
        far_left, far_bottom, far_right, far_top = image_bounds(outside)
        far_view = placement_camera(camera, outside)
        _, far_crop, tint, opacity, _ = RESOURCES[outside["resource"]]
        image = self._image(outside["resource"])
        u0, v0, u1, v1 = _crop(image, far_crop) if far_crop else (0, 0, 1, 1)
        clear_alpha = round(64 * opacity / 255)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetTextureBlendMode(image.texture, byref(previous))
        pico.SDL_SetTextureBlendMode(image.texture, pico.SDL_BLENDMODE_BLEND)
        try:
            for pane in _WINDOW_PANES:
                count = len(pane)
                center_x = sum(point[0] for point in pane) / count
                center_y = sum(point[1] for point in pane) / count
                points = [(center_x, center_y, clear_alpha)]
                for scale, alpha in ((.92, clear_alpha), (1, 0)):
                    points.extend((center_x + (x - center_x) * scale,
                                   center_y + (y - center_y) * scale, alpha) for x, y in pane)
                geometry = vertex_buffer(len(points))
                for index, (x, y, alpha) in enumerate(points):
                    x = left + (x - source_left) / (source_right - source_left) * (right - left)
                    y = top - (y - source_top) / (source_bottom - source_top) * (top - bottom)
                    far_x = x + far_view.x - view.x
                    far_y = y + far_view.y - view.y
                    u = u0 + (far_x - far_left) / (far_right - far_left) * (u1 - u0)
                    v = v0 + (far_top - far_y) / (far_top - far_bottom) * (v1 - v0)
                    sx, sy = view.world_to_screen(x, y)
                    pack_vertex(geometry, index * VERTEX_SIZE, sx, self.screen_height - sy,
                                *tint, alpha, max(0, min(1, u)), max(0, min(1, v)))
                indices = []
                for index in range(count):
                    following = (index + 1) % count
                    indices.extend((0, index + 1, following + 1,
                                    index + 1, count + index + 1, following + 1,
                                    following + 1, count + index + 1, count + following + 1))
                triangles = index_buffer(tuple(indices))
                pico.SDL_RenderGeometry(pico.renderer, image.texture, geometry, len(geometry),
                                        triangles, len(triangles))
        finally:
            pico.SDL_SetTextureBlendMode(image.texture, previous)

    def _draw_window_quad(self, camera, left, right, bottom, top, shift, color, opacity,
                          *, end_opacity=None, spread=0, soft_ends=False,
                          blend_mode=pico.SDL_BLENDMODE_BLEND):
        if (right + shift + spread < camera.x or left - spread > camera.x + camera.view_width
                or top < camera.y or bottom > camera.y + self.screen_height / camera.zoom):
            return
        columns = max(2, ceil((right - left) * camera.zoom / 150))
        rows = max(1, ceil((top - bottom) * camera.zoom / 150))
        if soft_ends:
            rows = max(8, rows)
        geometry = vertex_buffer((columns + 1) * (rows + 1))
        offset = 0
        end_opacity = opacity if end_opacity is None else end_opacity
        for row in range(rows + 1):
            depth = row / rows
            y = top - (top - bottom) * depth
            row_opacity = opacity + (end_opacity - opacity) * depth
            if soft_ends:
                row_opacity *= min(1, depth / .12, (1 - depth) / .08)
            for column in range(columns + 1):
                part = column / columns
                x = left + (right - left) * part + shift * depth + spread * depth * (2 * part - 1)
                alpha = round(row_opacity * min(1.0, part * 5, (1 - part) * 5))
                sx, sy = camera.world_to_screen(x, y)
                pack_vertex(geometry, offset, sx, self.screen_height - sy, *color, alpha, 0, 0)
                offset += VERTEX_SIZE
        indices = grid_indices(columns, rows)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend_mode)
        try:
            self._colored_geometry(geometry, indices, blend_mode)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def _draw_window_fog(self, camera, objects):
        bays = [image_bounds(obj) for obj in objects
                if obj["layer"] == "background" and obj["resource"] in _WINDOW_ART]
        if not bays:
            return
        view = copy(camera)
        view.x = CAMERA_LEFT + (camera.x - CAMERA_LEFT) * .86
        drift = 22 * sin(self.time * .32)
        left = min(bounds[0] for bounds in bays) - 240 + drift
        right = max(bounds[2] for bounds in bays) + 240 + drift
        view_left, view_right = max(left, view.x), min(right, view.x + view.view_width)
        if view_left >= view_right:
            return
        profile = ((20, 0), (90, .4), (210, 1), (330, .82), (470, .34), (620, 0))
        columns = max(1, ceil((view_right - view_left) * view.zoom / 70))
        geometry = vertex_buffer((columns + 1) * len(profile))
        offset = 0
        for y, density in reversed(profile):
            for column in range(columns + 1):
                x = view_left + (view_right - view_left) * column / columns
                edge = max(0, min(1, (x - left) / 420, (right - x) / 420))
                wisp = .82 + .18 * sin((x - drift) / 380 + self.time * .14 + y / 180)
                alpha = round(14 * density * edge * wisp)
                sx, sy = view.world_to_screen(x, y)
                pack_vertex(geometry, offset, sx, self.screen_height - sy, 62, 91, 105, alpha, 0, 0)
                offset += VERTEX_SIZE
        triangles = grid_indices(columns, len(profile) - 1)
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
        try:
            self._colored_geometry(geometry, triangles, pico.SDL_BLENDMODE_BLEND)
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def _draw_window_rays(self, camera, windows, objects):
        ceiling_bottom = min((image_bounds(obj)[1] for obj in objects
                              if obj["resource"] == "bridge-corridor-ceiling"
                              and obj["layer"] == "background"), default=695)
        for left, bottom, width, height in windows:
            glass_y = bottom + .78 * height
            source_y = min(glass_y, ceiling_bottom - 6)
            hidden_shift = .238 * width * (glass_y - source_y) / (glass_y - 5)
            for pane_left, pane_right in ((.22, .36), (.42, .58), (.64, .78)):
                self._draw_window_quad(camera, left + pane_left * width + hidden_shift,
                                       left + pane_right * width + hidden_shift, 5, source_y,
                                       .238 * width - hidden_shift, (104, 167, 198), 10,
                                       end_opacity=3, spread=.06 * width, soft_ends=True,
                                       blend_mode=pico.SDL_BLENDMODE_ADD)
                self._draw_window_quad(camera, left + pane_left * width + hidden_shift,
                                       left + pane_right * width + hidden_shift, 5, source_y,
                                       .238 * width - hidden_shift, (110, 180, 218), 30,
                                       end_opacity=8, soft_ends=True, blend_mode=pico.SDL_BLENDMODE_ADD)

    def _draw_window_shadows(self, camera, windows, objects):
        slabs = [image_bounds(obj) for obj in objects
                 if obj["layer"] == "play" and obj["resource"] in _DECK_ART]
        for left, _, width, _ in windows:
            for mullion in (.39, .606):
                center = left + (mullion + .238) * width
                half_width = .014 * width
                for slab_left, slab_bottom, slab_right, slab_top in slabs:
                    x1, x2 = max(center - half_width, slab_left), min(center + half_width, slab_right)
                    y1, y2 = max(-22, slab_bottom), min(0, slab_top)
                    if x1 < x2 and y1 < y2:
                        self._draw_window_quad(camera, x1, x2, y1, y2, 0, (5, 14, 21), 100)

    def _draw_blockout(self, camera, objects, sealed):
        for bounds in TERRAIN:
            draw_block(camera, bounds, (68, 93, 108), (35, 48, 58))
        for obj in objects:
            if obj["type"] == "solid":
                draw_block(camera, collision_bounds(obj), (119, 175, 188), (43, 78, 89))
            elif obj["resource"] == "fortress-gate" and obj["layer"] == "play":
                draw_block(placement_camera(camera, obj), gate_guide_bounds(obj), (201, 177, 103))
        if sealed:
            draw_block(camera, BARRIER, (87, 176, 225), (31, 83, 114))

    def _draw_roof(self, camera, *, approach=False):
        edge = _APPROACH.get("roof", _ROOF_EDGE) if approach else _ROOF_EDGE
        geometry = vertex_buffer(3 * len(edge))
        roof_left, roof_right = edge[0][0], edge[-1][0]
        offset = 0
        for depth, tint in ((1, (35, 47, 50)), (.26, (70, 91, 93)), (0, (103, 127, 130))):
            if approach:
                tint = tuple(round(channel * .72) for channel in tint)
            for x, edge_y in edge:
                sx, sy = camera.world_to_screen(x, edge_y + (1350 - edge_y) * depth)
                u = .015 + .50 * (x - roof_left) / (roof_right - roof_left)
                v = .03 + .50 * (1 - depth)
                pack_vertex(geometry, offset, sx, self.screen_height - sy, *tint, 255, u, v)
                offset += VERTEX_SIZE
        indices = grid_indices(len(edge) - 1, 2)
        pico.SDL_RenderGeometry(pico.renderer, self.masonry.texture, geometry, len(geometry),
                                indices, len(indices))
        for left, top, width, height in ((-48, 571, 278, 126), (203, 556, 108, 70)):
            draw_layer(self.drape, camera, (left, top - height, left + width, top), tint=(100, 134, 137))

    def _draw_seal_mounts(self, camera):
        half_width = _MOUNT_WIDTH / 2
        left, right = _CENTER_X - half_width, _CENTER_X + half_width
        roof_top = BARRIER[3] + _MOUNT_INSET
        floor_bottom = BARRIER[1] - _MOUNT_INSET
        x1, y1 = _MOUNT_SOURCE_X, _MOUNT_SOURCE_Y
        x2, y2 = x1 + _MOUNT_SOURCE_WIDTH, y1 + _MOUNT_SOURCE_HEIGHT
        draw_layer(self.seal_mounts, camera, (left, roof_top - _MOUNT_HEIGHT, right, roof_top),
                   crop=_crop(self.seal_mounts, (x1, y1, x2, y2)))
        lower_crop = (x1, self.seal_mounts.h - y2, x2, self.seal_mounts.h - y1)
        draw_layer(self.seal_mounts, camera, (left, floor_bottom, right, floor_bottom + _MOUNT_HEIGHT),
                   crop=_crop(self.seal_mounts, lower_crop))

    def _draw_seal(self, camera, *, extent, strength):
        frame = int(self.time / _STREAM_FRAME_SECONDS) % (_STREAM_COLUMNS * _STREAM_ROWS)
        row, column = divmod(frame, _STREAM_COLUMNS)
        crop = (column / _STREAM_COLUMNS, row / _STREAM_ROWS,
                (column + 1) / _STREAM_COLUMNS, (row + 1) / _STREAM_ROWS)
        half_width = _STREAM_WIDTH / 2 * extent
        half_height = _STREAM_HALF_HEIGHT * extent
        draw_layer(self.seal_stream, camera,
                   (_CENTER_X - half_width, _CENTER_Y - half_height,
                    _CENTER_X + half_width, _CENTER_Y + half_height),
                   crop=crop, opacity=round(255 * strength))

    def _draw_impact(self, camera, part, y):
        fade = (1 - part) ** 1.4
        x = BARRIER[0]
        draw_soft_light(camera, (x, y), (42 + 92 * part, 25 + 57 * part), _ENERGY, round(176 * fade))
        previous = pico.SDL_BlendMode()
        pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(previous))
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_ADD)
        try:
            arc = [camera.world_to_screen(x - (25 + 104 * part) * cos(theta),
                                          y + (22 + 69 * part) * sin(theta))
                   for theta in (-pi / 2 + index * pi / 12 for index in range(13))]
            for start, end in zip(arc, arc[1:]):
                pico.draw_line(*start, *end, *_ENERGY, round(214 * fade))
        finally:
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, previous)

    def _draw_release(self, camera, age):
        gather = max(0, (age - .45) / (RELEASE_DURATION - .45))
        extent = 1 - gather * gather * (3 - 2 * gather)
        self._draw_seal(camera, extent=extent, strength=.54 * extent)
        burst = sin(pi * gather) ** 2
        draw_soft_light(camera, (_CENTER_X, _CENTER_Y), (93, 90), _BLUE, round(160 * burst))
        if burst > .02:
            # Reuse the same four-by-four atlas as the B1 release.
            row, column = divmod(int(age / .075) % 16, 4)
            cell = self.orb.w // 4
            size = (83 + 88 * burst) * camera.zoom
            self.orb.opacify(.82 * burst)
            self.orb.clip_draw(column * cell, (3 - row) * cell, cell, cell,
                               *camera.world_to_screen(_CENTER_X, _CENTER_Y), size, size)
            self.orb.opacify(1)
        flash = (age - 1.18) / .35
        if 0 <= flash < 1:
            draw_soft_light(camera, (_CENTER_X, _CENTER_Y), (17, 19 + 240 * flash),
                            _CORE, round(133 * (1 - flash) ** 1.4))

    def draw_foreground(self, camera, *, layout=None, visible=LAYERS, approach=False):
        if self.blockout or "foreground" not in visible:
            return
        self._draw_foreground(camera, sorted(self._objects(layout, approach=approach), key=lambda obj: obj["order"]), visible)
