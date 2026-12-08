"""Run the opening cave or the original movement and device test room."""

from copy import copy
from ctypes import byref, c_int
from dataclasses import dataclass
from math import ceil, cos, exp, hypot, inf, radians, tau
from time import perf_counter, sleep

from PIL import Image
from pico2d import pico2d as pico

from autosave import AutosaveSession
from game_sfx import SFX
import right_bridge
import opening_cave
from opening_cutscene import SigilApproach
from health import Health, SpikeBed
from hit_stop import HitStopClock
from input_events import poll_events
from launcher import FLIGHT_RADIUS, Crossbow
from lower_caves import GALLERY_CEILING_Y, GALLERY_WIDTH, RELIC_X, LowerCaves
from lighting import Lighting
from player import ASSET_ROOT, STANDING_HITBOX_HEIGHT, Player
from rail import (RAIL_ART_SCALE, RAIL_BEND_IMAGE, RAIL_CARRIAGE_IMAGE, RAIL_IMAGE,
                  RailCarriage, RailSegment, draw_rail)
from return_effect import ReturnEffect, ReturnMark, ReturnMarkArt
from render_frame import clear_frame
from relic_tutorial import RelicTutorial
from route_camera import RouteCamera
from save_game import SaveError, SaveStore
from save_menu import run_save_menu, ui_font_path
from menu_audio import MenuAudio
from save_state import MAP2_ROOMS, capture_state, restore_state
from title_card import forgotten_guardian_title, green_cavern_title


SCREEN_WIDTH = 960
SCREEN_HEIGHT = 540
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
REGION_LOAD_STEPS = 7
ENDGAME_STAGES = {"map2_ascent": "ascent", "map2_ending": "ending", "opening_return": "opening_return"}
TITLE_ANIMATION = ASSET_ROOT / "concepts/opening-cave-rune-loop-v4.png"
TITLE_PROMPT = ASSET_ROOT / "ui/title-enter-prompt.png"
TITLE_PROMPT_Y = 52
TITLE_BLINK_PERIOD = 2.6
GROUND_Y = 200
WORLD_WIDTH = 9000
CAMERA_ZOOM = 1 / 3  # Wide view for the relic/device test room.
EXPLORATION_CAMERA_ZOOM = 0.5
CAVE_FLOOR_SCREEN_Y = opening_cave.CAVE_FLOOR_SCREEN_Y
AIM_CAMERA_ZOOM = 0.26
AIM_CAMERA_LOOKAHEAD = 650
FLIGHT_CAMERA_ZOOM = 0.30
FLIGHT_CAMERA_LOOKAHEAD = 0.20
GROUND_IMAGE = ASSET_ROOT / "terrain/ruins-floor-blue-fissures-v1.png"
GROUND_ART_HEIGHT = 362  # The lower half of the source is stone.
PILLAR_IMAGE = ASSET_ROOT / "terrain/ruins-carved-pillar-v1.png"
PILLAR_FOOT_DEPTH = 6
BACKGROUND_WALL_IMAGES = (
    ASSET_ROOT / "terrain/ruins-background-wall-tile-v2.png",
    ASSET_ROOT / "terrain/ruins-background-wall-left-edge-v1.png",
    ASSET_ROOT / "terrain/ruins-background-wall-right-edge-v1.png",
    ASSET_ROOT / "terrain/ruins-background-wall-outer-corner-v1.png",
)
# Bring the brighter interior bricks into the same slate palette as the edge tiles.
BACKGROUND_WALL_INTERIOR_TINT = (226, 221, 225)
BACKGROUND_WALL_TILE_WIDTH = 360
BACKGROUND_WALL_TILE_HEIGHT = 180
TEST_WALL_LEFT = 6520
TEST_WALL_COLUMNS = 5
TEST_WALL_ROWS = 2
TEST_CEILING_OVERHANG = 80
# The ceiling covers the top of the background wall and has no traversable upper edge.
TEST_CEILING_Y = GROUND_Y + TEST_WALL_ROWS * BACKGROUND_WALL_TILE_HEIGHT - 30
TEST_CEILING = (
    TEST_WALL_LEFT - TEST_CEILING_OVERHANG,
    TEST_CEILING_Y,
    TEST_WALL_LEFT + TEST_WALL_COLUMNS * BACKGROUND_WALL_TILE_WIDTH + TEST_CEILING_OVERHANG,
    inf,
)
TEST_BACKGROUND_WALLS = (
    # Left, columns, rows, joined rows on the left and right, whether the top is exposed.
    (170, 7, 4, 0, 0, True),
    (2920, 10, 5, 0, TEST_WALL_ROWS, True),
    (TEST_WALL_LEFT, TEST_WALL_COLUMNS, TEST_WALL_ROWS, TEST_WALL_ROWS, 0, False),
)
RAIL_LOW_Y = GROUND_Y + STANDING_HITBOX_HEIGHT / 2
RAIL_MIDDLE_Y = RAIL_LOW_Y + 216
RAIL_HIGH_Y = RAIL_MIDDLE_Y + 216
TEST_RAIL_PATH = (
    RailSegment((440, RAIL_LOW_Y), (836, RAIL_LOW_Y)),
    RailSegment((836, RAIL_LOW_Y), (1052, RAIL_MIDDLE_Y), center=(836, RAIL_MIDDLE_Y)),
    RailSegment((1052, RAIL_MIDDLE_Y), (1268, RAIL_HIGH_Y), center=(1268, RAIL_MIDDLE_Y)),
    RailSegment((1268, RAIL_HIGH_Y), (1592, RAIL_HIGH_Y)),
    RailSegment((1592, RAIL_HIGH_Y), (1808, RAIL_MIDDLE_Y), center=(1592, RAIL_MIDDLE_Y)),
    RailSegment((1808, RAIL_MIDDLE_Y), (2024, RAIL_LOW_Y), center=(2024, RAIL_MIDDLE_Y)),
    RailSegment((2024, RAIL_LOW_Y), (2420, RAIL_LOW_Y)),
)
RELIC_IMAGE = ASSET_ROOT / "sprites/relic/teleport-relic-v1.png"
RELIC_DEPARTURE_SIGIL = ASSET_ROOT / "sprites/relic/relic-departure-sigil-v3.png"
RELIC_GLOW_IMAGE = ASSET_ROOT / "sprites/relic/relic-blue-glow-v1.png"
RELIC_HOVER_FRAMES = 24
RELIC_HOVER_FPS = 20
RELIC_ARROW_MARGIN = 22
RELIC_ARROW_TOP_MARGIN = 54  # Leave space for the health bar.
CROSSBOW_BASE_IMAGE = ASSET_ROOT / "sprites/launcher/crossbow-base-v1.png"
CROSSBOW_BODY_IMAGE = ASSET_ROOT / "sprites/launcher/crossbow-body-v1.png"
TEST_CROSSBOW_X = 3300
TEST_CROSSBOW_ANGLE = radians(40)
TEST_SPAWN = (400, GROUND_Y, 0.0)
SPIKE_IMAGE = ASSET_ROOT / "sprites/hazards/mutant-floor-spikes-v1.png"
TEST_SPIKE_FLOOR_Y = GROUND_Y - 18
TEST_SPIKE_BED = SpikeBed(3600, 5100, TEST_SPIKE_FLOOR_Y, art_margin=18)
TEST_SPIKES = (TEST_SPIKE_BED,)
TEST_FLOOR = (
    (0, 0, TEST_SPIKE_BED.left, GROUND_Y),
    (TEST_SPIKE_BED.left, 0, TEST_SPIKE_BED.right, TEST_SPIKE_FLOOR_Y),
    (TEST_SPIKE_BED.right, 0, WORLD_WIDTH, GROUND_Y),
)
TEST_LOW_PASSAGE = (7220, GROUND_Y + 106, 7500, inf)
# The wider walls grow outward from the two wall-jump faces.
TEST_PILLARS = (
    (5540, GROUND_Y, 5700, 620),
    (5960, GROUND_Y, 6120, 700),
)
TEST_TERRAIN = (
    *TEST_PILLARS,
    TEST_CEILING,
    TEST_LOW_PASSAGE,
    *TEST_FLOOR,
)


@dataclass(frozen=True)
class RelicAnchor:
    x: float
    feet_y: float
    crouch_time: float
    display_y: float
    placed_at: float


class RelicTravel:
    def __init__(self):
        self.art = ReturnMarkArt(RELIC_DEPARTURE_SIGIL)
        self.reset()

    def reset(self):
        self.anchor = None
        self.effect = ReturnEffect()
        self.marks = []

    @property
    def anchor_position(self):
        if self.anchor is not None:
            return self.anchor.x, self.anchor.display_y
        return None

    def place_or_recall(self, player, now):
        if self.anchor is not None:
            return self.anchor.x, self.anchor.feet_y, self.anchor.crouch_time
        _, bottom, _, top = player.get_hitbox()
        self.anchor = RelicAnchor(player.x, player.y, player.crouch_time, (bottom + top) / 2, now)
        return None

    def return_pose(self, now):
        if self.anchor is None and self.marks and self.marks[-1].can_return(now):
            return self.marks[-1].pose
        return None

    def teleport(self, player, camera, destination, now, *, reclaim):
        if destination is None:
            return False
        departure = copy(player)
        if not player.teleport_to(*destination):
            return False
        if self.marks:
            self.marks[-1].finish(now)
        if reclaim:
            self.anchor = None
            self.marks.append(ReturnMark(departure, now, self.art))
        self.effect.start(departure, player, camera, now)
        return True

    def draw_marks(self, player, camera, target, now):
        self.marks = [mark for mark in self.marks if mark.visible(now)]
        if self.marks and target is None:
            _, bottom, _, top = player.get_hitbox()
            target = camera.world_to_screen(player.x, (bottom + top) / 2)
        for mark in self.marks:
            mark.draw(camera, target, now)


class Camera:
    def __init__(self, screen_width, world_width, zoom=EXPLORATION_CAMERA_ZOOM, *, y=0.0):
        self.screen_width = screen_width
        self.normal_zoom = zoom
        self.zoom = zoom
        self.world_left = 0
        self.world_width = world_width
        self.x = 0.0
        self.y = y
        self.transitioning = False
        self.route_tracking = RouteCamera()

    @property
    def view_width(self):
        return self.screen_width / self.zoom

    def _clamp_x(self, x):
        return max(self.world_left, min(self.world_width - self.view_width, x))

    def follow(self, player_x):
        self.x = self._clamp_x(player_x - self.view_width / 2)

    def follow_route(self, player, screen_height, bounds, dt=None):
        self.route_tracking.follow(player, self, screen_height, bounds, dt)

    def focus_relic(self, position, *, bottom, top=inf):
        self.follow(position[0])
        view_height = SCREEN_HEIGHT / self.zoom
        self.y = max(bottom, min(top - view_height, position[1] - view_height / 2))

    def update(self, player_x, delta_time, *, view_target=None, view_zoom=None):
        if view_target is None and not self.transitioning:
            self.follow(player_x)
            return
        target_zoom = self.normal_zoom if view_zoom is None else view_zoom
        target_focus = player_x if view_target is None else view_target
        blend = 1 - exp(-7 * delta_time)
        self.zoom += (target_zoom - self.zoom) * blend
        if abs(self.zoom - target_zoom) < 0.0001:
            self.zoom = target_zoom
        target_x = self._clamp_x(target_focus - self.view_width / 2)
        self.x = self._clamp_x(self.x + (target_x - self.x) * blend)
        if abs(self.x - target_x) < 1:
            self.x = target_x
        self.transitioning = view_target is not None or self.zoom != target_zoom or self.x != target_x

    def world_to_screen(self, x, y):
        return (x - self.x) * self.zoom, (y - self.y) * self.zoom


def read_movement():
    # Read held keys after pumping events. Losing focus immediately stops movement.
    if not pico.SDL_GetKeyboardFocus():
        return 0, False, False
    keys = pico.SDL_GetKeyboardState(None)
    left = bool(keys[pico.SDL_SCANCODE_A] or keys[pico.SDL_SCANCODE_LEFT])
    right = bool(keys[pico.SDL_SCANCODE_D] or keys[pico.SDL_SCANCODE_RIGHT])
    running = bool(keys[pico.SDL_SCANCODE_LSHIFT] or keys[pico.SDL_SCANCODE_RSHIFT])
    crouching = bool(keys[pico.SDL_SCANCODE_S] or keys[pico.SDL_SCANCODE_DOWN])
    return int(right) - int(left), running, crouching


def update_hitbox_visibility(events, visible):
    if not pico.SDL_GetKeyboardFocus():
        return visible
    control_keys = {pico.SDLK_LCTRL: pico.KMOD_LCTRL, pico.SDLK_RCTRL: pico.KMOD_RCTRL}
    control_mask = pico.SDL_GetModState() & pico.KMOD_CTRL
    # SDL's modifier query reflects the end of the event batch. Rewind Ctrl
    # events so a quick Ctrl+H release in the same frame still counts.
    for event in reversed(events):
        flag = control_keys.get(event.key, 0)
        if event.type == pico.SDL_KEYDOWN:
            control_mask &= ~flag
        elif event.type == pico.SDL_KEYUP:
            control_mask |= flag
    for event in events:
        flag = control_keys.get(event.key, 0)
        if event.type == pico.SDL_KEYDOWN:
            control_mask |= flag
            if event.key == pico.SDLK_h and control_mask:
                visible = not visible
        elif event.type == pico.SDL_KEYUP:
            control_mask &= ~flag
    return visible


def shade_stone_depth(left, right, surface_y, deep_y, *, fade_fraction=0.8):
    if left >= right or surface_y == deep_y:
        return
    fade_end_y = round(surface_y + (deep_y - surface_y) * fade_fraction)
    clear = (0, 0, 0, 0)
    black = (0, 0, 0, 255)
    vertices = (pico.SDL_Vertex * 4)(
        pico.SDL_Vertex((left, surface_y), clear),
        pico.SDL_Vertex((right, surface_y), clear),
        pico.SDL_Vertex((left, fade_end_y), black),
        pico.SDL_Vertex((right, fade_end_y), black),
    )
    triangles = (c_int * 6)(0, 1, 2, 1, 3, 2)
    blend_mode = pico.SDL_BlendMode()
    pico.SDL_GetRenderDrawBlendMode(pico.renderer, byref(blend_mode))
    pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
    try:
        pico.SDL_RenderGeometry(pico.renderer, None, vertices, 4, triangles, 6)
    finally:
        pico.SDL_SetRenderDrawBlendMode(pico.renderer, blend_mode)
    dark_bounds = pico.SDL_Rect(left, min(fade_end_y, deep_y), right - left, abs(deep_y - fade_end_y))
    pico.SDL_SetRenderDrawColor(pico.renderer, *black)
    pico.SDL_RenderFillRect(pico.renderer, dark_bounds)


def draw_stone_strip(image, camera, bounds, *, flip=""):
    left, bottom, right, top = bounds
    tile_width = image.w * (top - bottom) / GROUND_ART_HEIGHT
    first_tile = max(0, int((camera.x - left) // tile_width))
    view_right = min(right, camera.x + camera.view_width)
    last_tile = ceil((view_right - left) / tile_width)
    screen_bottom = round(camera.world_to_screen(left, bottom)[1])
    screen_top = round(camera.world_to_screen(left, top)[1])
    for index in range(first_tile, last_tile):
        tile_left = left + index * tile_width
        tile_right = min(right, left + (index + 1) * tile_width)
        # Round shared edges and crop the final tile at the end of the strip.
        screen_left = round((tile_left - camera.x) * camera.zoom)
        screen_right = round((tile_right - camera.x) * camera.zoom)
        source_width = round(image.w * (tile_right - tile_left) / tile_width)
        image.clip_composite_draw(
            0, 0, source_width, GROUND_ART_HEIGHT, 0, flip,
            (screen_left + screen_right) / 2, (screen_bottom + screen_top) / 2,
            screen_right - screen_left, screen_top - screen_bottom,
        )
    surface, deep = (screen_bottom, screen_top) if flip == "v" else (screen_top, screen_bottom)
    shade_stone_depth(
        max(0, round((left - camera.x) * camera.zoom)),
        min(SCREEN_WIDTH, round((right - camera.x) * camera.zoom)),
        SCREEN_HEIGHT - surface, SCREEN_HEIGHT - deep,
    )


def draw_background_wall(tiles, camera, ground_screen_y, layout):
    interior, left_edge, right_edge, corner = tiles
    wall_left, columns, rows, left_join, right_join, exposed_top = layout
    tile_width = BACKGROUND_WALL_TILE_WIDTH
    view_left = camera.x - wall_left
    first_column = max(0, int(view_left // tile_width))
    last_column = min(columns, ceil((view_left + camera.view_width) / tile_width))
    tile_screen_height = BACKGROUND_WALL_TILE_HEIGHT * camera.zoom
    for column in range(first_column, last_column):
        # Round shared tile edges so neighboring tiles stay flush.
        left = round((column * tile_width - view_left) * camera.zoom)
        right = round(((column + 1) * tile_width - view_left) * camera.zoom)
        for row in range(rows):
            bottom = ground_screen_y + round(row * tile_screen_height)
            top = ground_screen_y + round((row + 1) * tile_screen_height)
            is_left = column == 0 and row >= left_join
            is_right = column == columns - 1 and row >= right_join
            width, height = right - left, top - bottom
            if exposed_top and row == rows - 1:
                # Away from the corners, use just the unbroken width of the cap.
                cap_width = corner.w - 20 if is_left or is_right else 1450
                flip = "h" if is_left or (not is_right and column % 2) else ""
                corner.clip_composite_draw(
                    20, 15, cap_width, corner.h - 15, 0, flip,
                    (left + right) / 2, (bottom + top) / 2, width, height,
                )
            elif is_left:
                # Trim export padding from the sides that meet another tile.
                left_edge.clip_draw_to_origin(0, 12, 1750, 864, left, bottom, width, height)
            elif is_right:
                right_edge.clip_draw_to_origin(20, 15, right_edge.w - 20, 864, left, bottom, width, height)
            else:
                interior.draw_to_origin(left, bottom, width, height)


def draw_mount_prompt(camera, position, time, *, launch=False):
    x, y = map(round, camera.world_to_screen(*position))
    pulse = (1 - cos(tau * time / 1.2)) / 2
    y += 24 + round(2 * pulse)
    outline = (round(64 + 47 * pulse), round(155 + 66 * pulse), round(188 + 58 * pulse))
    pale_blue = (220, 249, 255)

    pico.draw_line(x - 3, y - 7, x, y - 11, *outline)
    pico.draw_line(x, y - 11, x + 3, y - 7, *outline)
    pico.draw_rectangle(x - 7, y - 7, x + 7, y + 7, *outline, filled=True)
    pico.draw_rectangle(x - 6, y - 6, x + 6, y + 6, 14, 25, 37, filled=True)
    if launch:
        pico.draw_line(x - 3, y - 4, x + 3, y + 4, *pale_blue)
        pico.draw_line(x - 3, y + 4, x + 3, y - 4, *pale_blue)
        pico.draw_line(x + 10, y, x + 19, y, *pale_blue)
        pico.draw_line(x + 16, y + 3, x + 19, y, *pale_blue)
        pico.draw_line(x + 16, y - 3, x + 19, y, *pale_blue)
        return
    pico.draw_rectangle(x - 3, y - 4, x - 2, y + 4, *pale_blue, filled=True)
    pico.draw_rectangle(x - 1, y + 3, x + 3, y + 4, *pale_blue, filled=True)
    pico.draw_rectangle(x - 1, y, x + 2, y + 1, *pale_blue, filled=True)
    pico.draw_rectangle(x - 1, y - 4, x + 3, y - 3, *pale_blue, filled=True)


def draw_scene(
    player, camera, show_hitboxes=False, *, ground_image=None, background_wall=None, spike_image=None,
    pillar_image=None,
    rail_image=None, rail_bend_image=None, carriage_image=None, carriage_position=None,
    rail_relic_image=None, show_mount_prompt=False, crossbow=None, crossbow_relic_image=None,
    show_crossbow_prompt=False, lighting=None, relic_center=None, return_effect=None, frame_start=0.0,
    health=None,
):
    clear_frame()
    ground_screen_y = round(camera.world_to_screen(0, GROUND_Y)[1])
    pico.draw_rectangle(
        0, 0, SCREEN_WIDTH - 1, SCREEN_HEIGHT - 1, 22, 26, 34, filled=True,
    )
    if background_wall is not None:
        for layout in TEST_BACKGROUND_WALLS:
            draw_background_wall(background_wall, camera, ground_screen_y, layout)
    for bounds in TEST_FLOOR:
        left, bottom, right, top = bounds
        x1, y1 = map(round, camera.world_to_screen(left, bottom))
        x2, y2 = map(round, camera.world_to_screen(right, top))
        if x1 >= SCREEN_WIDTH or x2 <= 0:
            continue
        if ground_image is None:
            pico.draw_rectangle(x1, y1, x2 - 1, y2 - 1, 38, 44, 52, filled=True)
        else:
            draw_stone_strip(ground_image, camera, bounds)
        if show_hitboxes:
            pico.draw_rectangle(x1, y1, x2 - 1, y2, 76, 220, 220)
    for bounds in player.terrain:
        if bounds in TEST_FLOOR:
            continue
        left, bottom, right, top = bounds
        if right <= camera.x or left >= camera.x + camera.view_width:
            continue
        x1, y1 = camera.world_to_screen(left, bottom)
        if y1 >= SCREEN_HEIGHT:
            continue
        x2, y2 = camera.world_to_screen(right, top)
        if top == inf:
            y2 = SCREEN_HEIGHT - 1
            pico.draw_rectangle(round(x1), round(y1), round(x2) - 1, y2, 0, 0, 0, filled=True)
            if ground_image is not None:
                draw_stone_strip(ground_image, camera, (left, bottom, right, bottom + GROUND_Y), flip="v")
        elif pillar_image is not None and bounds in TEST_PILLARS:
            screen_left, screen_right = round(x1), round(x2)
            foot = round(camera.world_to_screen(left, bottom - PILLAR_FOOT_DEPTH)[1])
            pillar_image.draw_to_origin(screen_left, foot, screen_right - screen_left, round(y2) - foot)
        else:
            pico.draw_rectangle(x1, y1, x2, y2, 66, 75, 85, filled=True)
            pico.draw_line(x1, y2, x2, y2, 124, 157, 164)
        if show_hitboxes:
            pico.draw_rectangle(x1, y1, x2, y2, 76, 220, 220)
    for spikes in TEST_SPIKES:
        spikes.draw(spike_image, camera, show_hitboxes)
    if lighting is not None:
        lighting.apply(relic_center)
    if rail_image is not None and rail_bend_image is not None:
        # The track's illuminated path stays readable in the dark.
        draw_rail(rail_image, rail_bend_image, camera, TEST_RAIL_PATH)
    if carriage_position is not None:
        scale = RAIL_ART_SCALE * camera.zoom
        carriage_image.draw(
            *camera.world_to_screen(*carriage_position), carriage_image.w * scale, carriage_image.h * scale,
        )
        if rail_relic_image is not None:
            draw_relic(rail_relic_image, camera, *carriage_position, None)
    if crossbow is not None:
        crossbow.draw(camera, SCREEN_HEIGHT)
        if crossbow.aiming:
            for point in crossbow.trajectory(player.terrain, camera.world_width, ground_y=player.ground_y):
                x, y = map(round, camera.world_to_screen(*point))
                pico.draw_rectangle(x - 1, y - 1, x + 1, y + 1, 120, 216, 247, filled=True)
        if crossbow_relic_image is not None:
            draw_relic(crossbow_relic_image, camera, *crossbow.relic_position, None)
    if return_effect is None or not return_effect.draw(player, camera, frame_start, lighting):
        player.draw(camera, **health.player_draw_options(frame_start) if health is not None else {})
    if health is not None:
        health.draw_hit(camera, frame_start)
    if show_hitboxes:
        player.draw_hitbox(camera)
    if show_mount_prompt and carriage_position is not None:
        draw_mount_prompt(camera, carriage_position, frame_start)
    if show_crossbow_prompt and crossbow is not None:
        draw_mount_prompt(camera, crossbow.socket_position, frame_start)


def relic_screen_center(camera, x, y, elapsed):
    screen_x, screen_y = camera.world_to_screen(x, y)
    if elapsed is None:
        return screen_x, screen_y
    frame = int(elapsed * RELIC_HOVER_FPS) % RELIC_HOVER_FRAMES
    hover = 1 - cos(tau * frame / RELIC_HOVER_FRAMES)
    return screen_x, screen_y + hover * camera.zoom / CAMERA_ZOOM


def draw_relic(image, camera, x, y, elapsed):
    screen_x, screen_y = relic_screen_center(camera, x, y, elapsed)
    scale = camera.zoom / CAMERA_ZOOM
    width, height = image.w * scale, image.h * scale
    bounds = pico.SDL_FRect(
        screen_x - width / 2, SCREEN_HEIGHT - screen_y - height / 2, width, height,
    )
    pico.SDL_RenderCopyF(pico.renderer, image.texture, None, bounds)


def draw_relic_indicator(relic_center):
    if relic_center is None:
        return
    x, y = relic_center
    if 0 <= x < SCREEN_WIDTH and 0 <= y < SCREEN_HEIGHT:
        return

    center_x, center_y = SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2
    dx, dy = x - center_x, y - center_y
    distance = hypot(dx, dy)
    unit_x, unit_y = dx / distance, dy / distance
    vertical_margin = RELIC_ARROW_TOP_MARGIN if unit_y > 0 else RELIC_ARROW_MARGIN
    # Intersect the direction ray with the inset screen edges.
    edge_distance = min(
        (center_x - RELIC_ARROW_MARGIN) / abs(unit_x) if unit_x else inf,
        (center_y - vertical_margin) / abs(unit_y) if unit_y else inf,
    )
    edge_x = center_x + edge_distance * unit_x
    edge_y = center_y + edge_distance * unit_y

    shape = ((10, 0), (0, 7), (0, 3), (-9, 3), (-9, -3), (0, -3), (0, -7))
    points = [
        (edge_x + forward * unit_x - side * unit_y, edge_y + forward * unit_y + side * unit_x)
        for forward, side in shape
    ]
    vertices = (pico.SDL_Vertex * len(points))(*(
        pico.SDL_Vertex((px, SCREEN_HEIGHT - 1 - py), (128, 231, 255, 255))
        for px, py in points
    ))
    triangles = (c_int * 9)(0, 1, 6, 2, 3, 4, 2, 4, 5)
    pico.SDL_RenderGeometry(pico.renderer, None, vertices, len(vertices), triangles, len(triangles))
    for start, end in zip(points, points[1:] + points[:1]):
        pico.draw_line(*map(round, start), *map(round, end), 11, 32, 45)


def set_fullscreen(enabled):
    flags = pico.SDL_WINDOW_FULLSCREEN_DESKTOP if enabled else 0
    if pico.SDL_SetWindowFullscreen(pico.window, flags) != 0:
        print("Display mode change failed:", pico.SDL_GetError())
    if not enabled:
        pico.SDL_SetWindowSize(pico.window, WINDOW_WIDTH, WINDOW_HEIGHT)
        pico.SDL_SetWindowPosition(pico.window, pico.SDL_WINDOWPOS_CENTERED, pico.SDL_WINDOWPOS_CENTERED)
    return bool(pico.SDL_GetWindowFlags(pico.window) & pico.SDL_WINDOW_FULLSCREEN)


def configure_display():
    # Keep the camera composition consistent across monitor sizes and modes.
    if pico.SDL_RenderSetLogicalSize(pico.renderer, SCREEN_WIDTH, SCREEN_HEIGHT) != 0:
        raise RuntimeError(pico.SDL_GetError())
    pico.SDL_SetWindowSize(pico.window, WINDOW_WIDTH, WINDOW_HEIGHT)
    return set_fullscreen(True)


def quit_requested(events):
    return any(event.type == pico.SDL_QUIT for event in events)


def run_title(fullscreen):
    prompt = pico.load_image(str(TITLE_PROMPT))
    with Image.open(TITLE_ANIMATION) as animation:
        width, height = animation.size
        texture = pico.SDL_CreateTexture(
            pico.renderer, pico.SDL_PIXELFORMAT_RGBA32, pico.SDL_TEXTUREACCESS_STREAMING, width, height,
        )
        if not texture:
            raise RuntimeError(pico.SDL_GetError())
        try:
            if pico.SDL_SetTextureScaleMode(texture, pico.SDL_ScaleModeLinear) != 0:
                raise RuntimeError(pico.SDL_GetError())
            # The exported APNG has a constant frame duration. Decode on demand and reuse one texture.
            frame_duration = animation.info["duration"] / 1000
            frame_count = animation.n_frames
            started_at = perf_counter()
            previous_frame = -1
            while True:
                frame_start = perf_counter()
                events = poll_events()
                keys = {event.key for event in events if event.type == pico.SDL_KEYDOWN}
                if quit_requested(events) or pico.SDLK_ESCAPE in keys:
                    return None
                if pico.SDLK_F11 in keys:
                    fullscreen = set_fullscreen(not fullscreen)
                if pico.SDLK_RETURN in keys or pico.SDLK_KP_ENTER in keys:
                    return fullscreen

                elapsed = frame_start - started_at
                frame = int(elapsed / frame_duration) % frame_count
                if frame != previous_frame:
                    animation.seek(frame)
                    pixels = animation.convert("RGBA").tobytes()
                    if pico.SDL_UpdateTexture(texture, None, pixels, width * 4) != 0:
                        raise RuntimeError(pico.SDL_GetError())
                    previous_frame = frame

                clear_frame()
                pico.SDL_RenderCopy(pico.renderer, texture, None, None)
                pulse = cos(tau * elapsed / TITLE_BLINK_PERIOD)
                alpha = round(255 * max(0, (pulse + 0.55) / 1.55))
                if alpha:
                    pico.SDL_SetTextureAlphaMod(prompt.texture, alpha)
                    prompt.draw(SCREEN_WIDTH / 2, TITLE_PROMPT_Y)
                pico.update_canvas()
                sleep(max(0, 1 / 60 - (perf_counter() - frame_start)))
        finally:
            pico.SDL_DestroyTexture(texture)


def run_ending(fullscreen):
    path = str(ui_font_path())
    title = pico.load_font(path, 30)
    try:
        hint = pico.load_font(path, 15)
        try:
            title_text, hint_text = "끝", "Enter / Esc  계속"
            title_width, hint_width, height = c_int(), c_int(), c_int()
            pico.TTF_SizeUTF8(title.font, title_text.encode("utf-8"), byref(title_width), byref(height))
            pico.TTF_SizeUTF8(hint.font, hint_text.encode("utf-8"), byref(hint_width), byref(height))
            while True:
                frame_start = perf_counter()
                events = poll_events()
                if quit_requested(events):
                    return None
                keys = {event.key for event in events if event.type == pico.SDL_KEYDOWN}
                if keys & {pico.SDLK_RETURN, pico.SDLK_KP_ENTER, pico.SDLK_ESCAPE}:
                    return fullscreen
                if pico.SDLK_F11 in keys:
                    fullscreen = set_fullscreen(not fullscreen)
                clear_frame()
                title.draw((SCREEN_WIDTH - title_width.value) / 2, SCREEN_HEIGHT / 2, title_text, (218, 230, 237))
                hint.draw((SCREEN_WIDTH - hint_width.value) / 2, SCREEN_HEIGHT / 2 - 52, hint_text, (157, 180, 187))
                pico.update_canvas()
                sleep(max(0, 1 / 60 - (perf_counter() - frame_start)))
        finally:
            pico.TTF_CloseFont(hint.font)
    finally:
        pico.TTF_CloseFont(title.font)


def run_game(fullscreen):
    ground_image = pico.load_image(str(GROUND_IMAGE))
    pillar_image = pico.load_image(str(PILLAR_IMAGE))
    background_wall = tuple(pico.load_image(str(path)) for path in BACKGROUND_WALL_IMAGES)
    if pico.SDL_SetTextureColorMod(background_wall[0].texture, *BACKGROUND_WALL_INTERIOR_TINT) != 0:
        raise RuntimeError(pico.SDL_GetError())
    spike_image = pico.load_image(str(SPIKE_IMAGE))
    rail_image = pico.load_image(str(RAIL_IMAGE))
    rail_bend_image = pico.load_image(str(RAIL_BEND_IMAGE))
    carriage_image = pico.load_image(str(RAIL_CARRIAGE_IMAGE))
    initial_carriage = RailCarriage(
        TEST_RAIL_PATH, carriage_image.w * RAIL_ART_SCALE, carriage_image.h * RAIL_ART_SCALE,
    )
    initial_crossbow = Crossbow(
        TEST_CROSSBOW_X, GROUND_Y,
        pico.load_image(str(CROSSBOW_BASE_IMAGE)), pico.load_image(str(CROSSBOW_BODY_IMAGE)),
    )
    initial_crossbow.angle = TEST_CROSSBOW_ANGLE
    relic_image = pico.load_image(str(RELIC_IMAGE))
    travel = RelicTravel()
    lighting = Lighting(SCREEN_WIDTH, SCREEN_HEIGHT, RELIC_GLOW_IMAGE)
    carriage = copy(initial_carriage)
    crossbow = copy(initial_crossbow)
    player = Player(
        TEST_SPAWN[0], TEST_SPIKE_FLOOR_Y, WORLD_WIDTH, terrain=TEST_TERRAIN, spawn_y=TEST_SPAWN[1],
    )
    health = Health(TEST_SPAWN, relic_fragments=1)
    camera = Camera(SCREEN_WIDTH, WORLD_WIDTH, CAMERA_ZOOM)
    camera.follow(player.x)
    show_hitboxes = False
    previous_time = perf_counter()
    clock = HitStopClock(previous_time)

    while True:
        frame_start = perf_counter()
        real_delta = max(0.0, frame_start - previous_time)
        previous_time = frame_start
        clock.request(health.take_hitstop())
        delta_time = min(clock.advance(real_delta), 0.05)
        now = clock.now
        events = poll_events()
        if quit_requested(events):
            return None

        pressed_keys = {event.key for event in events if event.type == pico.SDL_KEYDOWN}
        if pico.SDLK_ESCAPE in pressed_keys:
            return fullscreen
        if pico.SDLK_F11 in pressed_keys:
            fullscreen = set_fullscreen(not fullscreen)
        show_hitboxes = update_hitbox_visibility(events, show_hitboxes)
        direction, running, crouching = read_movement()
        manual_restart = pico.SDLK_r in pressed_keys
        if manual_restart or health.ready_to_restart(now):
            clock.reset()
            player.recover_at(*TEST_SPAWN)
            player.facing = 1
            health = Health(TEST_SPAWN, returned_at=None if manual_restart else now, relic_fragments=1)
            carriage = copy(initial_carriage)
            crossbow = copy(initial_crossbow)
            travel.reset()
            camera = Camera(SCREEN_WIDTH, WORLD_WIDTH, CAMERA_ZOOM)
            camera.follow(player.x)
            pressed_keys.clear()
            direction, running, crouching = 0, False, False
        jump_held = False
        relic_view_held = False
        has_focus = bool(pico.SDL_GetKeyboardFocus())
        if has_focus:
            keys = pico.SDL_GetKeyboardState(None)
            jump_held = bool(keys[pico.SDL_SCANCODE_SPACE])
            relic_view_held = bool(keys[pico.SDL_SCANCODE_C])
        if not has_focus or health.recovering(now):
            pressed_keys.clear()
            clock.clear_keys()
        clock.buffer_keys(pressed_keys - {pico.SDLK_r, pico.SDLK_F11})
        pressed_keys = clock.take_keys() if delta_time > 0 else set()
        was_aiming = crossbow.aiming
        relic_elsewhere = travel.anchor is not None or crossbow.flight is not None
        carrying_relic = not relic_elsewhere and not carriage.relic_mounted
        use_relic = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
        destination = None
        if crossbow.aiming:
            if use_relic:
                crossbow.aiming = False
            elif has_focus:
                aim_direction = keys[pico.SDL_SCANCODE_RIGHT] - keys[pico.SDL_SCANCODE_LEFT]
                aim_elevation = keys[pico.SDL_SCANCODE_UP] - keys[pico.SDL_SCANCODE_DOWN]
                crossbow.adjust_aim(aim_direction, aim_elevation, delta_time)
                if pico.SDLK_x in pressed_keys:
                    crossbow.fire()
        elif use_relic and carrying_relic and crossbow.can_aim(player):
            crossbow.aiming = True
        elif use_relic and carriage.can_mount(player, relic_elsewhere):
            carriage.relic_mounted = True
        elif use_relic:
            if carriage.relic_mounted:
                x, y = carriage.position
                destination = (x, y - STANDING_HITBOX_HEIGHT / 2, 0.0)
            elif crossbow.flight is not None:
                flight_x = crossbow.flight.x
                floor_y = max(
                    top for left, _, right, top in TEST_FLOOR
                    if left < flight_x + FLIGHT_RADIUS and right > flight_x - FLIGHT_RADIUS
                )
                destination = crossbow.flight.return_pose(floor_y)
            else:
                destination = travel.place_or_recall(player, now)
        elif pico.SDLK_q in pressed_keys and carrying_relic and player.hurt_remaining <= 0:
            destination = travel.return_pose(now)
        teleported = travel.teleport(player, camera, destination, now, reclaim=use_relic)
        if teleported and use_relic:
            carriage.relic_mounted = False
            crossbow.flight = None
        if was_aiming or crossbow.aiming:
            direction, running, crouching = 0, False, False
            jump_held = False
            pressed_keys.clear()
        if delta_time > 0 and not teleported and not health.recovering(now):
            player.update(
                direction, running, delta_time,
                jump_pressed=pico.SDLK_SPACE in pressed_keys,
                jump_held=jump_held,
                crouch_held=crouching,
                attack_pressed=pico.SDLK_x in pressed_keys,
            )
        if health.check_spikes(player, TEST_SPIKES, now):
            crossbow.aiming = False
            travel.effect = ReturnEffect()
        elif not teleported and not health.recovering(now):
            carriage.check_attack(player)
        if health.return_to_safety(player, now):
            camera.zoom = camera.normal_zoom
            camera.transitioning = False
        carriage.move(delta_time)
        flight = crossbow.flight
        if flight is not None:
            flight.update(delta_time, player.terrain, player.ground_y, WORLD_WIDTH)
        if health.recovering(now):
            camera.update(player.x, delta_time)
        elif crossbow.aiming:
            focus = crossbow.x + crossbow.facing * AIM_CAMERA_LOOKAHEAD
            camera.update(player.x, delta_time, view_target=focus, view_zoom=AIM_CAMERA_ZOOM)
        elif flight is not None and not flight.landed:
            focus = flight.x + flight.vx * FLIGHT_CAMERA_LOOKAHEAD
            camera.update(player.x, delta_time, view_target=focus, view_zoom=FLIGHT_CAMERA_ZOOM)
        else:
            camera.update(player.x, delta_time)
        carriage_position = carriage.position
        crossbow_relic_position = crossbow.relic_position
        relic_anchor = travel.anchor
        relic_elsewhere = relic_anchor is not None or crossbow_relic_position is not None
        can_interact = has_focus and not health.recovering(now)
        show_crossbow_prompt = (
            can_interact and not relic_elsewhere and not carriage.relic_mounted and crossbow.can_aim(player)
        )
        render_origin = camera.x, camera.y
        if relic_view_held and can_interact and not crossbow.aiming:
            target = carriage_position if carriage.relic_mounted else crossbow_relic_position or travel.anchor_position
            if target is not None:
                camera.focus_relic(target, bottom=0)
        hit_x, hit_y = health.shake_offset(now)
        camera.x -= hit_x / camera.zoom
        camera.y -= hit_y / camera.zoom
        relic_center = None
        if carriage.relic_mounted:
            relic_center = camera.world_to_screen(*carriage_position)
        elif crossbow_relic_position is not None:
            relic_center = camera.world_to_screen(*crossbow_relic_position)
        elif relic_anchor is not None:
            relic_position = travel.anchor_position
            relic_elapsed = now - relic_anchor.placed_at
            relic_center = relic_screen_center(camera, *relic_position, relic_elapsed)
        draw_scene(
            player, camera, show_hitboxes, ground_image=ground_image, spike_image=spike_image,
            pillar_image=pillar_image,
            background_wall=background_wall, rail_image=rail_image, rail_bend_image=rail_bend_image,
            carriage_image=carriage_image,
            carriage_position=carriage_position,
            rail_relic_image=relic_image if carriage.relic_mounted else None,
            show_mount_prompt=(
                can_interact and not show_crossbow_prompt and carriage.can_mount(player, relic_elsewhere)
            ),
            crossbow=crossbow, crossbow_relic_image=relic_image if crossbow_relic_position is not None else None,
            show_crossbow_prompt=show_crossbow_prompt,
            lighting=lighting, relic_center=relic_center,
            return_effect=travel.effect, frame_start=now, health=health,
        )
        travel.draw_marks(player, camera, relic_center, now)
        if relic_anchor is not None:
            draw_relic(relic_image, camera, *relic_position, relic_elapsed)
        camera.x, camera.y = render_origin
        health.draw_hud(SCREEN_HEIGHT, now)
        draw_relic_indicator(relic_center)
        health.draw_blackout(SCREEN_WIDTH, SCREEN_HEIGHT, now)
        pico.update_canvas()
        sleep(max(0, 1 / 60 - (perf_counter() - frame_start)))


def update_b1(stage, travel, dt, now, *, pressed_keys, direction, running, crouching, jump_held):
    use = pico.SDLK_e in pressed_keys
    inspect = teleported = False
    if (stage.accepts_player_input and not stage.health.recovering(now)
            and stage.player.hurt_remaining <= 0):
        if use and stage.can_inspect:
            travel.reset()
            inspect = True
        elif use and travel.anchor is None and stage.can_use_rail:
            inspect = True
        elif stage.rails.active is None:
            destination = None
            if use:
                destination = travel.place_or_recall(stage.player, now)
            elif pico.SDLK_q in pressed_keys:
                destination = travel.return_pose(now)
            if stage.allows_relic_destination(destination):
                teleported = travel.teleport(stage.player, stage.camera, destination, now, reclaim=use)

    def teleport_rail(destination):
        return travel.teleport(stage.player, stage.camera, destination, now, reclaim=True)

    stage.advance(dt, direction, running=running, crouching=crouching, jump_held=jump_held,
                  jump_pressed=pico.SDLK_SPACE in pressed_keys, inspect_pressed=inspect,
                  attack_pressed=pico.SDLK_x in pressed_keys, now=now, teleported=teleported,
                  teleport_rail=teleport_rail)


def draw_b1(stage, travel, relic_image, now, *, show_hitboxes, relic_view_held):
    relic_center = None
    mounted = stage.rails.active
    relic_focus = mounted.position if mounted is not None else travel.anchor_position

    def draw_player(camera):
        return travel.effect.draw(stage.player, camera, now, None)

    def draw_world_effects(camera):
        nonlocal relic_center
        if mounted is not None:
            relic_center = camera.world_to_screen(*mounted.position)
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
        travel.draw_marks(stage.player, camera, relic_center, now)

    stage.draw(now=now, draw_player=draw_player, draw_world_effects=draw_world_effects,
               show_hitboxes=show_hitboxes, show_hud=False, relic_focus=relic_focus if relic_view_held else None)
    return relic_center


def present_cave_frame(health, relic_center, frame_start, *, now=None, save_session=None, save_font=None,
                       overlay=None, title_card=None):
    now = frame_start if now is None else now
    if title_card is not None:
        title_card.draw(SCREEN_WIDTH, SCREEN_HEIGHT, now)
    health.draw_hud(SCREEN_HEIGHT, now)
    draw_relic_indicator(relic_center)
    if save_session is not None and save_font is not None:
        if save_session.last_error:
            save_font.draw(SCREEN_WIDTH - 255, 18, "자동 저장 실패 · 다시 시도 중", (229, 171, 130))
        elif (save_session.last_saved_at is not None
              and save_session.play_seconds - save_session.last_saved_at < 2):
            save_font.draw(SCREEN_WIDTH - 110, 18, "자동 저장됨", (174, 212, 211))
    health.draw_blackout(SCREEN_WIDTH, SCREEN_HEIGHT, now)
    if overlay is not None:
        overlay.draw(SCREEN_WIDTH, SCREEN_HEIGHT)
    pico.update_canvas()
    sleep(max(0, 1 / 60 - (perf_counter() - frame_start)))


def show_loading_progress(completed, total):
    # Keep SDL work on the render thread, and show progress before each expensive stage.
    if quit_requested(poll_events()):
        return False
    pico.SDL_SetWindowTitle(pico.window, f"RelicEscape - Loading ({completed}/{total})".encode())
    clear_frame()
    left, bottom, width = SCREEN_WIDTH // 2 - 144, SCREEN_HEIGHT // 2 - 5, 288
    pico.draw_rectangle(left, bottom, left + width, bottom + 10, 41, 56, 68, filled=True)
    if completed:
        pico.draw_rectangle(left, bottom, left + round(width * completed / total),
                            bottom + 10, 111, 218, 215, filled=True)
    pico.update_canvas()
    return True


def prepare_main_rooms(cave, *, progress):
    if not progress(1, REGION_LOAD_STEPS):
        return None
    lower = LowerCaves(cave)
    if not progress(2, REGION_LOAD_STEPS):
        return None
    lower.landing_scenery()
    if not progress(3, REGION_LOAD_STEPS):
        return None
    lower.art.gallery_scenery(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X)
    if not progress(4, REGION_LOAD_STEPS):
        return None
    lower.art.combat_scenery()
    lower.prepare_routes()
    if not progress(5, REGION_LOAD_STEPS):
        return None
    lower.prepare_bridge().prepare_placement_art()
    cave.ascent_art()
    if not progress(6, REGION_LOAD_STEPS):
        return None
    from tools.b1_encounter_stage import B1EncounterStage

    # Build with a private preview player. Only enter() may bind the live player
    # and move it to the actual boss spawn.
    stage = B1EncounterStage()
    if not progress(7, REGION_LOAD_STEPS):
        stage.close()
        return None
    return lower, stage


def sync_gameplay_audio(lower, player, now=None, *, opening_cutscene=False, dt=0.0):
    room = lower.room if lower is not None else None
    in_map2 = room in MAP2_ROOMS or (
        room == "right_bridge" and player.x >= right_bridge.WORLD_WIDTH
    )
    SFX.set_exploring(room != "b1" and not in_map2,
                      opening_cutscene=room is None and opening_cutscene, dt=dt)
    ascent = getattr(lower, "ascent", None) if room == "map2_ascent" else None
    SFX.update_map2(ascent, player, now)
    if not in_map2 and lower is not None and lower.in_bridge_span and lower.bridge_sealed:
        distance = abs(player.x - right_bridge.BARRIER[0])
        release = (lower.bridge_release_age or 0.0) / right_bridge.RELEASE_DURATION
        SFX.update_barrier(distance, release=release)
    else:
        SFX.update_barrier()


def run_opening_cave(fullscreen, *, after_relic=False, start_in_combat=False, start_in_map2=False, section_test=None,
                     preload=False, save_session=None, initial_state=None):
    preload = preload and section_test is None
    if preload and not show_loading_progress(0, REGION_LOAD_STEPS):
        return None
    cave = opening_cave.OpeningCave(SCREEN_WIDTH, SCREEN_HEIGHT)
    approach = SigilApproach()
    lower = None
    b1_stage = None
    travel = RelicTravel()
    relic_image = pico.load_image(str(RELIC_IMAGE))
    player = Player(*opening_cave.SPAWN[:2], opening_cave.WORLD_WIDTH, terrain=opening_cave.TERRAIN)
    tutorial = RelicTutorial()
    area_title = green_cavern_title()
    boss_title = forgotten_guardian_title()
    # Keep the floor low in the frame when zooming in, rather than magnifying the underground rock.
    camera = Camera(
        SCREEN_WIDTH, opening_cave.WORLD_WIDTH,
        y=opening_cave.GROUND_Y - CAVE_FLOOR_SCREEN_Y / EXPLORATION_CAMERA_ZOOM,
    )
    prepared_lower = None
    if preload:
        try:
            prepared = prepare_main_rooms(cave, progress=show_loading_progress)
            if prepared is None:
                return None
            prepared_lower, b1_stage = prepared
            del prepared
        finally:
            pico.SDL_SetWindowTitle(pico.window, b"RelicEscape")

    def make_lower():
        nonlocal prepared_lower
        if prepared_lower is not None:
            room, prepared_lower = prepared_lower, None
            return room
        return LowerCaves(cave) if section_test is None else LowerCaves(cave, section_test=section_test)

    def start_checkpoint():
        room = make_lower()
        if section_test is not None:
            room.room, room.has_relic = "right_bridge", True
            room.b1_cleared = not section_test[2]
            room.enter(player, camera)
        elif start_in_map2:
            room.room, room.has_relic = "map2_ascent", True
            room.b1_cleared = room.bridge_release_seen = True
            room.enter(player, camera)
        elif start_in_combat:
            room.room, room.has_relic = "combat", True
            room.enter(player, camera)
        else:
            room.start_after_relic(player, camera)
        return room, Health((player.x, player.y, player.crouch_time))

    def restore_progress(state):
        room, restored_health = restore_state(state, player, camera, cave, approach,
                                              lower_factory=make_lower)
        if room is None:
            camera.y = opening_cave.GROUND_Y - CAVE_FLOOR_SCREEN_Y / camera.zoom
        return room, restored_health

    health = Health(opening_cave.SPAWN)
    if initial_state is not None:
        lower, health = restore_progress(initial_state)
    elif start_in_combat or start_in_map2 or after_relic or section_test is not None:
        lower, health = start_checkpoint()
    save_font = pico.load_font(str(ui_font_path()), 13) if save_session is not None else None

    def save_current():
        if save_session is not None:
            save_session.flush(capture_state(player, health, lower, approach))

    def finish_game(result):
        SFX.leave_gameplay()
        save_current()
        tutorial.close()
        if save_font is not None:
            pico.TTF_CloseFont(save_font.font)
        return result

    save_current()
    sync_gameplay_audio(lower, player)
    show_hitboxes = False
    previous_time = perf_counter()
    clock = HitStopClock(previous_time)
    while True:
        frame_start = perf_counter()
        real_delta = max(0.0, frame_start - previous_time)
        delta_time = min(real_delta, 0.05)
        active_delta = delta_time
        previous_time = frame_start
        events = poll_events()
        if quit_requested(events):
            return finish_game(None)
        pressed_keys = {event.key for event in events if event.type == pico.SDL_KEYDOWN}
        if pico.SDLK_ESCAPE in pressed_keys:
            return finish_game(fullscreen)
        if pico.SDLK_F11 in pressed_keys:
            fullscreen = set_fullscreen(not fullscreen)
        show_hitboxes = update_hitbox_visibility(events, show_hitboxes)
        direction, running, crouching = read_movement()
        has_focus = bool(pico.SDL_GetKeyboardFocus())
        jump_held = False
        relic_view_held = False
        if has_focus:
            keys = pico.SDL_GetKeyboardState(None)
            jump_held = bool(keys[pico.SDL_SCANCODE_SPACE])
            relic_view_held = bool(keys[pico.SDL_SCANCODE_C])
        else:
            pressed_keys.clear()
            clock.clear_keys()
        # The closing frame remains paused too: its X must never reach attack input.
        tutorial_paused = tutorial.active
        if tutorial_paused:
            tutorial.update(real_delta if has_focus else 0,
                            dismiss_pressed=has_focus and pico.SDLK_x in pressed_keys)
            pressed_keys.clear()
            clock.clear_keys()
            delta_time = active_delta = 0.0
            direction, running, crouching, jump_held, relic_view_held = 0, False, False, False, False
        if lower is not None and not tutorial_paused:
            clock.request(health.take_hitstop())
            clock.request(lower.take_hitstop())
            if lower.room == "b1":
                clock.request(b1_stage.take_hitstop())
        clock.buffer_keys(pressed_keys - {pico.SDLK_r, pico.SDLK_F11})
        delta_time = clock.advance(delta_time)
        now = clock.now
        simulation_paused = delta_time <= 0
        pressed_keys = (clock.take_keys() if not simulation_paused else set()) | (pressed_keys & {pico.SDLK_r})
        restart_ready = not tutorial_paused and health.ready_to_restart(now)
        if pico.SDLK_r in pressed_keys or restart_ready:
            area_title.reset()
            boss_title.reset()
        if save_session is not None and (pico.SDLK_r in pressed_keys or restart_ready):
            # Retrying a saved game keeps milestones; a fresh adventure is a menu action.
            state = capture_state(player, health, lower, approach)
            if state["room"] in ENDGAME_STAGES:
                stage = getattr(lower, ENDGAME_STAGES[state["room"]])
                state["player"]["pose"] = list(stage.spawn_pose)
                state["resume_safe"] = True
            elif pico.SDLK_r in pressed_keys:
                try:
                    state = save_session.store.read(save_session.slot)
                except SaveError:
                    pass
            clock.reset()
            lower, health = restore_progress(state)
            travel.reset()
            save_current()
            pressed_keys.clear()
            direction, running, crouching, jump_held = 0, False, False, False
        elif (lower is not None and lower.room in ENDGAME_STAGES
              and (pico.SDLK_r in pressed_keys or restart_ready)):
            clock.reset()
            lower.enter(player, camera)
            travel.reset()
            health = Health((player.x, player.y, player.crouch_time), returned_at=now)
            pressed_keys.clear()
            direction, running, crouching, jump_held = 0, False, False, False
        elif pico.SDLK_r in pressed_keys or (section_test is not None and restart_ready):
            clock.reset()
            lower = None
            travel.reset()
            health = Health(opening_cave.SPAWN)
            camera.world_left = player.world_left = 0
            camera.world_width = player.world_width = opening_cave.WORLD_WIDTH
            approach.reset(player)
            camera.zoom = camera.normal_zoom
            player.recover_at(*opening_cave.SPAWN)
            player.facing = 1
            if start_in_combat or start_in_map2 or after_relic or section_test is not None:
                lower, health = start_checkpoint()
            pressed_keys.clear()
            direction, running, crouching = 0, False, False
            jump_held = False
        elif lower is not None and restart_ready:
            clock.reset()
            if lower.room == "b1":
                lower.leave_b1(player, camera, retry=True)
            else:
                room = lower.restart_room
                has_relic = lower.has_relic
                seal_open = lower.route_a is not None and lower.route_a.seal_unlocked
                b1_cleared = lower.b1_cleared
                bridge_release_seen = lower.bridge_release_seen
                lower = LowerCaves(cave)
                lower.room = room
                lower.b1_cleared = b1_cleared
                lower.bridge_release_seen = bridge_release_seen
                if room == "combat" or lower.in_lower_route:
                    lower.has_relic = has_relic
                if after_relic and room == "gallery":
                    lower.start_after_relic(player, camera)
                else:
                    lower.enter(player, camera, seal_open=seal_open)
            travel.reset()
            health = Health((player.x, player.y, player.crouch_time), returned_at=now)
            pressed_keys.clear()
        if not simulation_paused and lower is None and pico.SDLK_e in pressed_keys:
            approach.start(player)
        if simulation_paused:
            pass
        elif lower is not None and lower.room in ENDGAME_STAGES:
            stage = getattr(lower, ENDGAME_STAGES[lower.room])
            transition = stage.update(
                player, camera, delta_time, now, health, travel, pressed_keys=pressed_keys,
                direction=direction, running=running, crouching=crouching,
                jump_held=jump_held, relic_view_held=relic_view_held,
            )
            if transition == "ending":
                return run_ending(finish_game(fullscreen))
            if transition is not None:
                lower.room, from_right = {
                    "hall": ("right_bridge", True),
                    "ending_room": ("map2_ending", False),
                    "ascent": ("map2_ascent", True),
                    "opening_return": ("opening_return", False),
                }[transition]
                lower.enter(player, camera, from_right=from_right)
                health.safe_pose = player.x, player.y, player.crouch_time
                travel.reset()
                if transition == "opening_return":
                    clock.clear_keys()
                    lower.opening_return.start_collapse(player, camera)
        elif lower is not None and lower.room == "b1":
            previous_state = b1_stage.state
            update_b1(b1_stage, travel, delta_time, now, pressed_keys=pressed_keys,
                      direction=direction, running=running, crouching=crouching, jump_held=jump_held)
            if previous_state == "tremor" and b1_stage.state == "roar":
                boss_title.start(now)
            if b1_stage.state == "victory" and not lower.b1_cleared:
                lower.b1_cleared = True
            if direction > 0 and b1_stage.can_leave:
                lower.leave_b1(player, camera)
                travel.reset()
        elif lower is not None and not health.recovering(now):
            use = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
            destination = None
            route = lower.route
            if lower.has_relic:
                if use:
                    handled = False
                    if route is not None:
                        handled, destination = route.use_relic(player, relic_placed=travel.anchor is not None)
                    if not handled:
                        destination = travel.place_or_recall(player, now)
                elif (pico.SDLK_q in pressed_keys and player.hurt_remaining <= 0
                      and (route is None or route.mounted_carriage is None)):
                    destination = travel.return_pose(now)
            if not lower.allows_relic_destination(destination):
                destination = None
            if travel.teleport(player, camera, destination, now, reclaim=use):
                if route is not None and use and route.mounted_carriage is not None:
                    route.mounted_carriage.relic_mounted = False
                lower.follow_camera(player, camera)
            else:
                previous_room = lower.room
                was_on_lower_route = lower.in_lower_route
                had_relic = lower.has_relic
                lower.update(player, camera, delta_time, interact=use and not lower.has_relic,
                             direction=direction, running=running, jump_pressed=pico.SDLK_SPACE in pressed_keys,
                             jump_held=jump_held, crouching=crouching, attack_pressed=pico.SDLK_x in pressed_keys)
                if lower.room != previous_room and not (was_on_lower_route and lower.in_lower_route):
                    travel.reset()
                if not had_relic and lower.has_relic:
                    tutorial.start()
                    clock.clear_keys()
                    delta_time = active_delta = 0.0
            if not tutorial.active:
                lower.update_relic_seal(player, now)
            if tutorial.active:
                pass
            elif direction < 0 and lower.can_enter_b1(player):
                if route is not None and route.mounted_carriage is not None:
                    route.mounted_carriage.relic_mounted = False
                travel.reset()
                if b1_stage is None:
                    from tools.b1_encounter_stage import B1EncounterStage

                    b1_stage = B1EncounterStage(player=player, health=health)
                else:
                    b1_stage.enter(player, health, defeated=lower.b1_cleared)
                lower.room = "b1"
            elif lower.room == "route_b" and lower.route_b.check_spikes(player, health, now):
                travel.reset()
                lower.projectiles.clear()
            else:
                encounter_started = lower.encounter_started
                lower.update_enemies(player, delta_time)
                if not encounter_started and lower.encounter_started:
                    travel.reset()
                health.check_contact(player, lower.enemies, now)
                lower.update_projectiles(player, health, delta_time, now)
        elif lower is not None and lower.room == "route_b" and health.return_to_safety(player, now):
            lower.follow_camera(player, camera)
        elif lower is None and approach.active:
            approach.update(player, delta_time)
            if approach.stood_up:
                lower = make_lower()
                lower.enter(player, camera)
                area_title.start(now)
        elif lower is None:
            player.update(
                direction, running, delta_time,
                jump_pressed=pico.SDLK_SPACE in pressed_keys, jump_held=jump_held,
                crouch_held=crouching, attack_pressed=pico.SDLK_x in pressed_keys,
            )
        health.apply_hit_reaction(player)
        sync_gameplay_audio(lower, player, now,
                            opening_cutscene=lower is None and approach.active, dt=delta_time)
        if save_session is not None:
            save_session.update(active_delta if has_focus else 0,
                                capture_state(player, health, lower, approach))
        health.relic_fragments = lower.relic_fragments if lower is not None else 0
        if tutorial_paused:
            # Reuse the frozen pickup frame underneath both fades, including particles.
            present_cave_frame(health, None, frame_start, now=now,
                               save_session=save_session, save_font=save_font, overlay=tutorial)
            continue
        if lower is not None and lower.room in ENDGAME_STAGES:
            stage = getattr(lower, ENDGAME_STAGES[lower.room])
            relic_center = stage.draw(
                player, camera, health, travel, relic_image, now, show_hitboxes=show_hitboxes,
            )
            present_cave_frame(health, relic_center, frame_start, now=now,
                               save_session=save_session, save_font=save_font)
            continue
        if lower is not None and lower.room == "b1":
            relic_center = draw_b1(b1_stage, travel, relic_image, now,
                                   show_hitboxes=show_hitboxes, relic_view_held=relic_view_held)
            present_cave_frame(health, relic_center, frame_start, now=now,
                               save_session=save_session, save_font=save_font, title_card=boss_title)
            continue
        shaft_cut = approach.phase in ("descent", "impact")
        relic_center = None
        render_origin = camera.x, camera.y
        if lower is not None:
            route = lower.route
            carriage = route.mounted_carriage if route is not None else None
            mounted_position = carriage.position if carriage is not None else None
            if relic_view_held and not lower.in_bridge_span and not health.recovering(now):
                target = mounted_position or travel.anchor_position
                if target is not None:
                    if lower.in_lower_route:
                        bottom, top = lower.route_camera_bounds(target[0])
                        camera.focus_relic(target, bottom=bottom, top=top)
                    else:
                        bottom = min(0, target[1]) - SCREEN_HEIGHT * .20 / camera.zoom
                        camera.focus_relic(target, bottom=bottom)
            if not tutorial.active:
                lower.update_effects(delta_time, player)
            shake_x, shake_y = lower.wall_effects.shake()
            hit_x, hit_y = health.shake_offset(now)
            shake_x += hit_x
            shake_y += hit_y
            camera.x -= shake_x / camera.zoom
            camera.y -= shake_y / camera.zoom
            lower.draw(camera)
            if lower.room == "combat":
                lower.draw_combat_exit(camera)
            relic = lower.relic_position(player)
            if relic is not None:
                draw_relic(relic_image, camera, *relic, now)
            if mounted_position is not None:
                relic_center = camera.world_to_screen(*mounted_position)
                draw_relic(relic_image, camera, *mounted_position, None)
        elif shaft_cut:
            cave.draw_descent(camera, player)
        else:
            camera.follow(player.x)
            shake_x, shake_y = approach.shake()
            camera.x += shake_x / camera.zoom
            camera.y = opening_cave.GROUND_Y - (CAVE_FLOOR_SCREEN_Y + shake_y) / camera.zoom
            cave.draw(camera, show_hitboxes=show_hitboxes, sigil_light=approach.sigil_light,
                      collapse_time=approach.collapse_time, elapsed=now)
            shade_stone_depth(
                0, SCREEN_WIDTH, SCREEN_HEIGHT - round(CAVE_FLOOR_SCREEN_Y + shake_y), SCREEN_HEIGHT,
            )
        if lower is not None:
            if not travel.effect.draw(player, camera, now, None):
                player.draw(camera, **health.player_draw_options(now))
            lower.draw_hit_impacts(camera)
            health.draw_hit(camera, now)
            if travel.anchor is not None:
                anchor = travel.anchor
                elapsed = now - anchor.placed_at
                relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
                draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            travel.draw_marks(player, camera, relic_center, now)
            lower.draw_foreground(camera)
            lower.draw_attack_hint(player)
        else:
            if not approach.draw(player, camera):
                player.draw(camera)
            if not shaft_cut:
                cave.draw_foreground(camera)
        if show_hitboxes:
            player.draw_hitbox(camera)
        if lower is not None and has_focus and route is not None:
            prompt = route.prompt(player, travel.anchor is not None)
            if prompt is not None:
                position, launch = prompt
                draw_mount_prompt(camera, position, now, launch=launch)
        elif lower is not None and has_focus and lower.target(player) is not None:
            draw_mount_prompt(camera, (lower.target(player), STANDING_HITBOX_HEIGHT), now)
        elif lower is None and has_focus and approach.can_start(player):
            draw_mount_prompt(camera, (player.x, player.y + STANDING_HITBOX_HEIGHT), now)
        if lower is not None:
            # Shake only the world render; keep tracking, collision and HUD stable.
            camera.x, camera.y = render_origin
        present_cave_frame(health, relic_center, frame_start, now=now,
                           save_session=save_session, save_font=save_font, overlay=tutorial, title_card=area_title)


def main(*, test_room=False, after_relic=False, opening=False, combat=False,
         map2_blockout=False, map_editor=None, preload_regions=True):
    pico.SDL_SetHint(pico.SDL_HINT_RENDER_SCALE_QUALITY, b"0")
    pico.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    menu_audio = None
    try:
        SFX.preload()
        pico.SDL_SetWindowTitle(pico.window, b"RelicEscape")
        if map_editor is not None:
            from section_editor import run_editor

            if pico.SDL_RenderSetLogicalSize(pico.renderer, SCREEN_WIDTH, SCREEN_HEIGHT) != 0:
                raise RuntimeError(pico.SDL_GetError())
            set_fullscreen(False)
            pico.SDL_SetWindowTitle(pico.window, "RelicEscape ― 구간 맵 편집기".encode("utf-8"))
            run_editor(map_editor, Camera, poll_events, run_opening_cave, set_fullscreen)
            return
        fullscreen = configure_display()
        if map2_blockout:
            run_opening_cave(fullscreen, start_in_map2=True, preload=False)
            return
        store = SaveStore() if not (test_room or after_relic or opening or combat) else None
        notice = ""
        menu_audio = MenuAudio()
        while fullscreen is not None:
            menu_audio.enter_title()
            try:
                fullscreen = run_title(fullscreen)
            finally:
                menu_audio.leave_title()
            if fullscreen is not None:
                menu_audio.accept()
                if test_room:
                    fullscreen = run_game(fullscreen)
                elif store is None:
                    fullscreen = run_opening_cave(fullscreen, after_relic=after_relic,
                                                  start_in_combat=combat,
                                                  preload=preload_regions)
                else:
                    while fullscreen is not None:
                        choice = run_save_menu(fullscreen, store, notice=notice,
                                               toggle_fullscreen=set_fullscreen)
                        fullscreen, notice = choice.fullscreen, ""
                        if choice.action == "quit":
                            fullscreen = None
                            break
                        if choice.action == "back":
                            break
                        state = None
                        if choice.action == "load":
                            try:
                                state = store.read(choice.slot)
                            except SaveError as error:
                                notice = f"불러오지 못했습니다: {error}"
                                continue
                        menu_audio.accept()
                        session = AutosaveSession(store, choice.slot,
                                                  play_seconds=state.get("play_seconds", 0) if state else 0)
                        try:
                            fullscreen = run_opening_cave(fullscreen, initial_state=state,
                                                          save_session=session, preload=preload_regions)
                        finally:
                            session.flush_latest()
                        if session.last_error:
                            notice = f"저장하지 못했습니다: {session.last_error}"
                            print(notice)
                        break
    finally:
        SFX.close()
        if menu_audio is not None:
            menu_audio.close()
        pico.close_canvas()


if __name__ == "__main__":
    from argparse import ArgumentParser, BooleanOptionalAction

    parser = ArgumentParser(description="RelicEscape")
    starts = parser.add_mutually_exclusive_group()
    starts.add_argument("--test-room", action="store_true", help="Start the original movement/device test room")
    starts.add_argument("--after-relic", action="store_true", help="Start just after acquiring the first relic; R restarts here")
    starts.add_argument("--opening", action="store_true", help="Start the original opening cave")
    starts.add_argument("--combat", action="store_true", help="Start the first combat room without a save slot (debug)")
    starts.add_argument("--map2-blockout", action="store_true", help="Start the map 2 ascent blockout without a save slot")
    starts.add_argument("--map-editor", nargs="?", const="", metavar="WORKSPACE",
                        help="Open the section map editor, optionally with a saved workspace")
    parser.add_argument("--preload-regions", action=BooleanOptionalAction, default=True,
                        help="Load main-game rooms before play (default); disable for quick debug startup")
    args = parser.parse_args()
    main(test_room=args.test_room, after_relic=args.after_relic, opening=args.opening, combat=args.combat,
         map2_blockout=args.map2_blockout, map_editor=args.map_editor, preload_regions=args.preload_regions)
