"""Playable lower caves and the first boss passage."""

import json
from math import hypot

from pico2d import pico2d as pico
import right_bridge
from section_layout import TEST_GROUND
from render_frame import clear_frame

from combat_scenery import COMBAT_ART
from crystal_golem import CrystalGolem
from crystal_projectile import DAMAGE as CRYSTAL_DAMAGE
from game_config import GAMEPLAY
from hit_impact import HitImpact
from hit_stop import HITSTOP_DURATION
from lower_route_a import ENTRY_LEDGE, LowerRouteA
from lower_route_b import LowerRouteB
from lower_route_b_layout import WIDTH as B_ROUTE_WIDTH
from lower_route_backdrop import DEPTH
from lower_route_c import BOSS_RETURN, CHECKPOINT as C_CHECKPOINT, FLOOR as C_FLOOR, LEFT as C_LEFT, RIGHT as C_RIGHT, LowerRouteC
from lower_route_connection import A_ORIGIN, PASSAGE_ART_FADE_RIGHT, PASSAGE_CENTER, PASSAGE_FLOOR, LowerRouteConnection
from map1_layout import MAP1
from landing_chamber_art import LANDING_ZOOM, LandingChamberArt
from opening_cave import SHAFT_SCALE
from pillbug import Pillbug
from slash_effect import downward_slash_bounds, forward_slash_bounds
from shield_soldier import BLOCK_RECOIL_MULTIPLIER
from shield_block_effect import ShieldBlockImpact
from stone_wall_effects import StoneWallEffects
from moss_art import MossCaveArt
from relic_shrine import RelicShrine
from gallery_scenery import CANOPY_TINT, TERRAIN_TINT
from player import ASSET_ROOT, CONTACT_EPSILON, STANDING_HITBOX_WIDTH, WORLD_MARGIN, Animation


_GALLERY, _COMBAT = MAP1["gallery"], MAP1["combat"]
GALLERY_SECTION_WIDTH = _GALLERY["section_width"]
GALLERY_WIDTH = _GALLERY["section_count"] * GALLERY_SECTION_WIDTH
GALLERY_CEILING_Y = _GALLERY["ceiling_y"]
RELIC_X = GALLERY_SECTION_WIDTH * _GALLERY["relic_section_position"]
RELIC_Y = _GALLERY["relic_y"]
PASSAGE_TIME = _GALLERY["passage_seconds"]
PICKUP_TIME = _GALLERY["pickup_seconds"]
PILLAR = _GALLERY["pillar"]
AIR_PLATFORM = _GALLERY["air_platform"]
GALLERY_TERRAIN = (PILLAR, AIR_PLATFORM)
COMBAT_WIDTH = 1920
# Preserve the doorway, walkable width and platform datum of the original room.
COMBAT_ART_SCALE = COMBAT_WIDTH / 1402
COMBAT_LEFT_WALL = 199 * COMBAT_ART_SCALE
COMBAT_RIGHT_WALL = 1258 * COMBAT_ART_SCALE
COMBAT_DOOR_HEIGHT = (888 - 770) * COMBAT_ART_SCALE
COMBAT_CEILING_Y = (888 - 96) * COMBAT_ART_SCALE
COMBAT_CENTER_X = (COMBAT_LEFT_WALL + COMBAT_RIGHT_WALL) / 2
COMBAT_TRIGGER_RADIUS = _COMBAT["trigger_radius"]
# Keep the rising slab flush with the doorway's inner face and lintel.
COMBAT_ENTRANCE_BARRIER = (COMBAT_LEFT_WALL - 112, 0,
                           COMBAT_LEFT_WALL, COMBAT_DOOR_HEIGHT)
COMBAT_GATE_DURATION = _COMBAT["entrance_gate_seconds"]
# Both rendering and collision use these derived boxes.
_side_bottom, _side_top = _COMBAT["side_platform_heights"]
_center_bottom, _center_top = _COMBAT["center_platform_heights"]
_side_width = _COMBAT["side_platform_width"]
_center_half = _COMBAT["center_platform_half_width"]
COMBAT_PLATFORMS = (
    (COMBAT_LEFT_WALL, _side_bottom, COMBAT_LEFT_WALL + _side_width, _side_top),
    (COMBAT_CENTER_X - _center_half, _center_bottom, COMBAT_CENTER_X + _center_half, _center_top),
    (COMBAT_RIGHT_WALL - _side_width, _side_bottom, COMBAT_RIGHT_WALL, _side_top),
)
COMBAT_EXIT_LEFT = COMBAT_CENTER_X - _COMBAT["trapdoor_half_width"]
COMBAT_EXIT_RIGHT = COMBAT_CENTER_X + _COMBAT["trapdoor_half_width"]
COMBAT_SHAFT_LEFT = COMBAT_CENTER_X - _COMBAT["shaft_half_width"]
COMBAT_SHAFT_RIGHT = COMBAT_CENTER_X + _COMBAT["shaft_half_width"]
COMBAT_COVER_THICKNESS = COMBAT_ENTRANCE_BARRIER[2] - COMBAT_ENTRANCE_BARRIER[0]
COMBAT_SHAFT_FLOOR = _COMBAT["shaft_floor_y"]
COMBAT_ROUTE_SEAM = COMBAT_SHAFT_FLOOR + _COMBAT["shaft_transition_offset"]
COMBAT_EXIT_QUIET_DURATION = _COMBAT["exit_quiet_seconds"]
COMBAT_EXIT_LIGHT_DURATION = _COMBAT["exit_glow_seconds"]
COMBAT_EXIT_DELAY = COMBAT_EXIT_QUIET_DURATION + COMBAT_EXIT_LIGHT_DURATION
COMBAT_EXIT_DURATION = _COMBAT["exit_open_seconds"]
COMBAT_FLOOR_BANKS = ((0, -COMBAT_COVER_THICKNESS, COMBAT_EXIT_LEFT, 0),
                      (COMBAT_EXIT_RIGHT, -COMBAT_COVER_THICKNESS, COMBAT_WIDTH, 0),
                      (0, COMBAT_SHAFT_FLOOR, COMBAT_SHAFT_LEFT, -COMBAT_COVER_THICKNESS),
                      (COMBAT_SHAFT_RIGHT, COMBAT_SHAFT_FLOOR, COMBAT_WIDTH, -COMBAT_COVER_THICKNESS))
COMBAT_TERRAIN = (*map(tuple, COMBAT_ART["wall_colliders"]),
                  (0, COMBAT_CEILING_Y, COMBAT_WIDTH, 1280),
                  *COMBAT_PLATFORMS, *COMBAT_FLOOR_BANKS,
                  (COMBAT_EXIT_LEFT, -COMBAT_COVER_THICKNESS, COMBAT_EXIT_RIGHT, 0))
COMBAT_OPEN_TERRAIN = COMBAT_TERRAIN[:-1]
COMBAT_RIGHT_EXIT_BARRIER = next(
    tuple(box) for box in COMBAT_ART["wall_colliders"]
    if box[0] >= COMBAT_RIGHT_WALL and box[1] == 0 and box[2] == COMBAT_WIDTH
)
ROOM_EDGE = _GALLERY["door_transition_margin"]


class LowerCaves:
    def __init__(self, cave, *, section_test=None, block_map2_entry=None):
        self.section_test = section_test
        self.block_map2_entry = (GAMEPLAY.presentation.block_map2_entry
                                 if block_map2_entry is None else block_map2_entry)
        self.cave = cave
        self.art = MossCaveArt(cave.width, cave.height)
        self.shrine = RelicShrine(cave.height)
        self.attack_hints = pico.load_image(str(ASSET_ROOT / "ui/gallery-attack-hints.png"))
        self.wall_jump_hint = pico.load_image(str(ASSET_ROOT / "ui/gallery-wall-jump-hint.png"))
        self.landing_width = cave.shaft.w * SHAFT_SCALE
        self.door_x = self.landing_width * 0.965
        self.room = "landing"
        self.landing_art = None
        self.route_a = None
        self.route_b = None
        self.route_c = None
        self.route_connection = None
        self.passage_time = None
        self.pickup_time = None
        self.has_relic = False
        self.b1_cleared = False
        self.bridge = None
        self.ascent = None
        self.ending = None
        self.opening_return = None
        self.approach_return_room = "route_a"
        self.bridge_release_seen = section_test is not None and not section_test[2]
        self.bridge_release_age = None
        self.bridge_contact_age = None
        self.bridge_contact_y = 0
        self.pillbugs = [Pillbug(*_GALLERY["floor_pillbug_patrol"], 0.0), Pillbug.on_platform(AIR_PLATFORM)]
        left, bottom, right, top = COMBAT_PLATFORMS[1]
        self.golems = [CrystalGolem.on_platform((left, bottom, COMBAT_CENTER_X, top),
                                               direction=1, support_edges=(left, right)),
                       CrystalGolem.on_platform((COMBAT_CENTER_X, bottom, right, top),
                                               support_edges=(left, right))]
        # Start at opposite ends; each golem patrols its own half of the top platform.
        self.golems[0].x = self.golems[0].left
        self.golems[1].x = self.golems[1].right
        near, far = _COMBAT["pillbug_wall_offsets"]
        self.combat_pillbugs = [Pillbug(COMBAT_LEFT_WALL + near, COMBAT_LEFT_WALL + far, 0),
                               Pillbug(COMBAT_RIGHT_WALL - far, COMBAT_RIGHT_WALL - near, 0)]
        for bug, direction in zip(self.combat_pillbugs, (1, -1)):
            bug.x = (bug.left + bug.right) / 2
            bug.direction = direction
            bug.support_edges = COMBAT_LEFT_WALL, COMBAT_RIGHT_WALL
        self.combat_phase = "waiting"
        self.entrance_progress = 0.0
        self.wall_effects = StoneWallEffects(COMBAT_ENTRANCE_BARRIER[0], COMBAT_ENTRANCE_BARRIER[2])
        self.exit_cue_time = 0.0
        self.exit_progress = 0.0
        self.shaft_visibility = 0.0
        golem_path = ASSET_ROOT / "sprites/enemies/stone-crystal-golem-walk-left-v2.json"
        golem = json.loads(golem_path.read_text(encoding="utf-8"))
        self.golem_walk = Animation(golem_path.parent / golem["image"], golem["frames"],
                                    golem["foot_anchor"], golem["scale"], golem["fps"])
        attack_path = golem_path.with_name("stone-crystal-golem-attack-left-v1.json")
        attack = json.loads(attack_path.read_text(encoding="utf-8"))
        self.golem_attack = Animation(attack_path.parent / attack["image"], attack["frames"],
                                      attack["foot_anchor"], attack["scale"], attack["fps"],
                                      attack["frame_durations_ms"])
        golem_emerge_path = golem_path.with_name("stone-crystal-golem-emerge-left-v1.json")
        golem_emerge = json.loads(golem_emerge_path.read_text(encoding="utf-8"))
        self.golem_emergence = Animation(golem_emerge_path.parent / golem_emerge["image"],
                                        golem_emerge["frames"], golem_emerge["foot_anchor"],
                                        golem_emerge["scale"], golem_emerge["fps"],
                                        golem_emerge["frame_durations_ms"])
        golem_death_path = golem_path.with_name("stone-crystal-golem-death-left-v1.json")
        golem_death = json.loads(golem_death_path.read_text(encoding="utf-8"))
        self.golem_death = Animation(golem_death_path.parent / golem_death["image"],
                                    golem_death["frames"], golem_death["foot_anchor"],
                                    golem_death["scale"], golem_death["fps"],
                                    golem_death["frame_durations_ms"])
        self.crystal_image = pico.load_image(str(ASSET_ROOT / "sprites/projectiles/back-crystal-shard-v2.png"))
        self.projectiles = []
        self.hit_impacts = []
        self.pending_hitstop = 0.0
        self.attack_poses = pico.load_image(str(ASSET_ROOT / "sprites/enemies/stone-pillbug-roll-flip.png"))
        self.hurt_poses = pico.load_image(str(ASSET_ROOT / "sprites/enemies/stone-pillbug-hurt.png"))
        frames = [{"x": i % 4 * 170, "y": i // 4 * 72, "width": 170, "height": 72}
                  for i in range(8)]
        self.crawl = Animation(ASSET_ROOT / "sprites/enemies/stone-pillbug-moss-crawl-left.png",
                               frames, (85, 71), 1.0, 8)
        emerge_path = ASSET_ROOT / "sprites/enemies/stone-pillbug-emerge-left-v1.json"
        emerge = json.loads(emerge_path.read_text(encoding="utf-8"))
        self.pillbug_emergence = Animation(emerge_path.parent / emerge["image"], emerge["frames"],
                                          emerge["foot_anchor"], emerge["scale"], emerge["fps"],
                                          emerge["frame_durations_ms"])
        death_path = ASSET_ROOT / "sprites/enemies/stone-pillbug-death-curl-left-v1.json"
        death = json.loads(death_path.read_text(encoding="utf-8"))
        self.pillbug_death = Animation(death_path.parent / death["image"], death["frames"],
                                      death["foot_anchor"], death["scale"], death["fps"],
                                      death["frame_durations_ms"])

    @property
    def relic_fragments(self):
        secret_found = self.route_b is not None and self.route_b.secret_relic_collected
        return int(self.has_relic) + int(secret_found)

    @property
    def in_lower_route(self):
        return self.room in ("route_a", "route_b", "route_c")

    @property
    def in_bridge_span(self):
        return self.room in ("bridge_approach", "right_bridge")

    @property
    def bridge_sealed(self):
        """The field stays solid until its first release has completely finished."""
        return ((self.room == "bridge_approach" or self.section_test is not None)
                and not (self.b1_cleared and self.bridge_release_seen))

    @property
    def bridge_right_edge(self):
        return right_bridge.WORLD_WIDTH if self.block_map2_entry else right_bridge.HALL_END

    @property
    def restart_room(self):
        if self.room == "b1":
            return "route_c"
        if ((self.in_lower_route or self.in_bridge_span)
                and self.route_c is not None and self.route_c.checkpoint_reached):
            return "route_c"
        if self.in_bridge_span:
            return "route_a"
        return "route_b" if self.room == "route_c" else self.room

    @property
    def route(self):
        if not self.in_lower_route:
            return None
        for route in (self.route_a, self.route_b):
            if route is not None and route.mounted_carriage is not None:
                return route
        if self.room == "route_a":
            return self.route_a
        if self.room == "route_b":
            return self.route_b
        return None

    @property
    def encounter_started(self):
        return self.combat_phase != "waiting"

    @property
    def enemies(self):
        if self.room == "gallery":
            return self.pillbugs
        if self.room == "combat":
            if self.combat_phase in ("golems", "cleared"):
                return (*self.golems, *self.combat_pillbugs)
            if self.combat_phase == "pillbugs":
                return tuple(self.combat_pillbugs)
        if self.in_lower_route:
            return tuple(enemy for route in (self.route_a, self.route_b, self.route_c) if route is not None
                         for enemy in route.enemies)
        return ()

    @property
    def exit_open(self):
        return self.exit_progress >= 1.0

    @property
    def exit_seam_light(self):
        progress = max(0.0, self.exit_cue_time - COMBAT_EXIT_QUIET_DURATION) / COMBAT_EXIT_LIGHT_DURATION
        return min(1.0, progress) * max(0.0, 1 - 2 * self.exit_progress)

    @property
    def entrance_locked(self):
        return self.combat_phase not in ("waiting", "cleared") or self.entrance_progress > 0

    def combat_terrain(self):
        terrain = COMBAT_OPEN_TERRAIN if self.exit_progress > 0 else COMBAT_TERRAIN
        return (*terrain, COMBAT_ENTRANCE_BARRIER) if self.entrance_locked else terrain

    def allows_relic_destination(self, destination):
        if destination is not None and self.in_bridge_span:
            x = destination[0]
            approach = self.room == "bridge_approach"
            if self.section_test is None:
                left = 0 if approach else right_bridge.BRIDGE_LEFT
                right = right_bridge.APPROACH_END if approach else self.bridge_right_edge
                if not left + WORLD_MARGIN <= x <= right - WORLD_MARGIN:
                    return False
            if self.bridge_sealed:
                return x + STANDING_HITBOX_WIDTH / 2 <= right_bridge.BARRIER[0] + CONTACT_EPSILON
        return (destination is None or self.room != "combat" or not self.entrance_locked
                or destination[0] >= COMBAT_ENTRANCE_BARRIER[2])

    def update_relic_seal(self, player, now):
        if self.in_lower_route and self.route_a.update_seal(player, now):
            player.terrain = self.route_connection.terrain

    def can_enter_b1(self, player):
        return self.room == "route_c" and self.has_relic and self.route_c.at_boss_entrance(player)

    def leave_b1(self, player, camera, *, retry=False):
        self.room = "route_c"
        self.enter(player, camera)
        if not retry:
            player.recover_at(*BOSS_RETURN)
            player.facing = 1
            self.follow_camera(player, camera)

    def prepare_routes(self, *, seal_open=False):
        if self.route_a is None:
            self.route_a = LowerRouteA(A_ORIGIN, seal_open=seal_open)
        if self.route_b is None:
            self.route_b = LowerRouteB()
        if self.route_c is None:
            self.route_c = LowerRouteC()
        if self.route_connection is None:
            self.route_connection = LowerRouteConnection(self.route_a)

    def prepare_bridge(self):
        if self.bridge is None:
            layout = None if self.section_test is None else self.section_test[0]
            self.bridge = right_bridge.RightBridge(self.cave.height, layout, blockout=layout is not None)
        return self.bridge

    def prepare_ascent(self):
        if self.ascent is None:
            from map2_ascent import Map2Ascent

            self.ascent = Map2Ascent(self.cave.width, self.cave.height, art=self.cave.ascent_art())
        return self.ascent

    def prepare_ending(self):
        if self.ending is None:
            from map2_ending import Map2Ending

            self.ending = Map2Ending(self.cave.width, self.cave.height)
        return self.ending

    def prepare_opening_return(self):
        if self.opening_return is None:
            from opening_return import OpeningReturn

            self.opening_return = OpeningReturn(self.cave)
        return self.opening_return

    def enter(self, player, camera, *, from_right=False, shaft_offset=None, seal_open=False):
        if self.room == "map2_ascent":
            self.prepare_ascent().enter(player, camera, from_ending=from_right)
            return
        if self.room == "map2_ending":
            self.prepare_ending().enter(player, camera)
            return
        if self.room == "opening_return":
            self.prepare_opening_return().enter(player, camera)
            return
        self.shaft_visibility = 0.0
        self.wall_effects.clear()
        self.wall_effects.progress = self.entrance_progress
        self.projectiles.clear()
        self.hit_impacts.clear()
        self.pending_hitstop = 0.0
        for golem in self.golems:
            golem.attack_time = None
            golem.attack_target = None
        if self.in_bridge_span:
            approach = self.room == "bridge_approach"
            if self.section_test is None:
                layout = None
                if approach:
                    spawn = (right_bridge.APPROACH_RETURN if from_right else right_bridge.APPROACH_SPAWN)[:2]
                    world_left, world_right = 0, right_bridge.APPROACH_END
                else:
                    world_left, world_right = right_bridge.BRIDGE_LEFT, self.bridge_right_edge
                    spawn = (world_right - 140, 0) if from_right else right_bridge.ENTRY_SPAWN[:2]
                ground = 0
            else:
                layout, spawn, _ = self.section_test
                world_left, world_right = right_bridge.test_span(layout)
                ground = TEST_GROUND
            self.prepare_bridge()
            self.bridge_contact_age = None
            player.world_left = world_left
            camera.world_left = (right_bridge.APPROACH_CAMERA_X if approach else
                                 min(world_left, right_bridge.CAMERA_LEFT) if self.section_test is not None else
                                 world_left)
            player.world_width = camera.world_width = world_right
            player.ground_y = ground
            player.terrain = right_bridge.bridge_terrain(self.bridge_sealed, layout)
            if self.section_test is not None and not (world_left + WORLD_MARGIN <= spawn[0] <= world_right - WORLD_MARGIN
                                                       and ground <= spawn[1]):
                raise ValueError("시작점이 다리와 입구의 플레이 범위 밖에 있습니다.")
            if not player.recover_at(*spawn, 0) and self.section_test is not None:
                raise ValueError("시작점이 지형에 겹칩니다. 캐릭터의 발 위치를 지형 위로 옮겨 주세요.")
            player.facing = -1 if from_right else 1
            self.follow_camera(player, camera)
            return
        if self.in_lower_route:
            self.prepare_routes(seal_open=seal_open)
            self.route_b.return_docks_open = self.b1_cleared
            if self.room == "route_a":
                self.route_a.enter(player, shaft_offset=shaft_offset)
            elif self.room == "route_b":
                self.route_b.enter(player)
            player.world_left = camera.world_left = C_LEFT
            player.world_width = camera.world_width = self.route_a.world_width
            player.terrain = self.route_connection.terrain
            player.ground_y = self.route_connection.ground_y
            if self.room == "route_c":
                player.recover_at(*C_CHECKPOINT)
                player.facing = -1
            elif self.room == "route_a" and from_right:
                player.recover_at(self.route_a.world_width - 164, self.route_a.point(0, ENTRY_LEDGE[3])[1], 0)
                player.facing = -1
            self.follow_camera(player, camera)
            return
        landing = self.room == "landing"
        width = self.landing_width if landing else (COMBAT_WIDTH if self.room == "combat" else GALLERY_WIDTH)
        player.world_left = camera.world_left = 0
        player.world_width = camera.world_width = width
        player.terrain = () if landing else (self.combat_terrain() if self.room == "combat" else GALLERY_TERRAIN)
        player.ground_y = 0
        if self.room == "combat" and self.exit_progress > 0:
            player.ground_y = COMBAT_SHAFT_FLOOR
        spawn_x = width / 2 if landing else (width - 130 if from_right else 130)
        if self.room == "combat" and self.entrance_locked:
            spawn_x = max(spawn_x, COMBAT_ENTRANCE_BARRIER[2] + STANDING_HITBOX_WIDTH / 2 + 16)
        player.recover_at(spawn_x, 0, 0)
        player.facing = -1 if from_right else 1
        camera.zoom = LANDING_ZOOM if landing else camera.normal_zoom
        camera.y = -self.cave.height * 0.20 / camera.zoom
        self.follow_camera(player, camera)

    def follow_camera(self, player, camera, dt=None):
        if self.room == "map2_ascent":
            self.prepare_ascent().follow_camera(player, camera, dt)
            return
        if self.room == "map2_ending":
            self.prepare_ending().follow_camera(player, camera, dt)
            return
        if self.room == "opening_return":
            self.prepare_opening_return().follow_camera(player, camera, dt)
            return
        if self.in_bridge_span:
            if self.room == "bridge_approach":
                camera.zoom = right_bridge.APPROACH_ZOOM
                camera.y = right_bridge.APPROACH_CAMERA_Y
                camera.x = right_bridge.APPROACH_CAMERA_X
                return
            camera.zoom = right_bridge.CAMERA_ZOOM
            camera.y = right_bridge.CAMERA_Y
            if self.section_test is not None:
                # Follow out-of-frame test terrain while keeping the original bridge framing near y=0.
                view_height = self.cave.height / camera.zoom
                camera.y = min(player.y - view_height * .18, max(camera.y, player.y - view_height * .72))
            camera.follow(player.x)
            return
        if self.in_lower_route and self.route_connection is not None:
            # The section name selects a checkpoint and hazard rules, not a room load.
            if player.x < C_RIGHT:
                self.room = "route_c"
                self.route_c.check_arrival(player)
            else:
                self.room = "route_a" if player.x >= PASSAGE_CENTER else "route_b"
            camera.follow_route(player, self.cave.height, self.route_camera_bounds(player.x), dt)
            return
        if self.route is not None:
            self.route.follow_camera(player, camera, self.cave.height, dt)
            return
        camera.follow(player.x)
        if self.room in ("gallery", "combat"):
            base = -self.cave.height * 0.20 / camera.zoom
            if self.room == "combat" and self.exit_progress > 0 and player.y < 0:
                camera.y = max(COMBAT_SHAFT_FLOOR + base, player.y + base)
                return
            camera.y = max(base, player.y - self.cave.height * 0.40 / camera.zoom)
            if self.room == "combat" and self.exit_cue_time and not self.exit_open:
                pan = min(1.0, self.exit_cue_time / COMBAT_EXIT_QUIET_DURATION)
                weight = pan * pan * (3 - 2 * pan) * (1 - self.exit_progress)
                # Bring the seam into view from the upper platform while keeping the hero in frame.
                seam_view = max(base / 2, player.y - self.cave.height * .80 / camera.zoom)
                camera.y += min(0.0, seam_view - camera.y) * weight

    def route_camera_bounds(self, x):
        if self.route_connection is None:
            return self.route.camera_bottom, self.route.camera_top
        blend = self.route_connection.blend
        return (blend(x, self.route_b.camera_bottom, self.route_a.camera_bottom),
                blend(x, self.route_b.camera_top, self.route_a.camera_top))

    def start_after_relic(self, player, camera):
        self.room = "gallery"
        self.has_relic = True
        for pillbug in self.pillbugs:
            pillbug.hp = 0
        self.enter(player, camera)
        player.recover_at(RELIC_X, 0, 0)
        self.follow_camera(player, camera)

    def target(self, player):
        if not player.grounded or self.passage_time is not None or self.pickup_time is not None:
            return None
        if self.room == "landing":
            if abs(player.x - self.door_x) <= 145:
                return self.door_x
        elif self.room == "gallery" and not self.has_relic and abs(player.x - RELIC_X) <= 135:
            return RELIC_X
        return None

    def update(self, player, camera, dt, *, interact, direction, running, jump_pressed,
               jump_held, crouching, attack_pressed):
        if interact and self.target(player) is not None:
            if self.room == "landing":
                self.passage_time = 0
            else:
                self.pickup_time = 0
        if self.passage_time is not None:
            self.passage_time += dt
            player.update(1, False, dt)
            if self.passage_time >= PASSAGE_TIME:
                self.room = "gallery"
                self.passage_time = None
                self.enter(player, camera)
        elif self.pickup_time is not None:
            self.pickup_time += dt
            player.update(0, False, dt)
            if self.pickup_time >= PICKUP_TIME:
                self.has_relic = True
                self.pickup_time = None
        else:
            player.update(direction, running, dt, jump_pressed=jump_pressed, jump_held=jump_held,
                          crouch_held=crouching, attack_pressed=attack_pressed)
        if (self.room == "gallery" and self.has_relic
                and direction > 0 and player.x >= GALLERY_WIDTH - ROOM_EDGE):
            self.room = "combat"
            self.enter(player, camera)
        elif self.room == "combat" and self.exit_open and player.y <= COMBAT_ROUTE_SEAM:
            shaft_offset = player.x - COMBAT_CENTER_X
            self.room = "route_a"
            self.enter(player, camera, shaft_offset=shaft_offset)
        elif (self.room == "combat" and not self.entrance_locked
              and direction < 0 and player.x <= ROOM_EDGE):
            self.room = "gallery"
            self.enter(player, camera, from_right=True)
        elif (self.room == "route_a" and direction > 0 and player.grounded
              and player.x >= self.route_a.world_width - WORLD_MARGIN
              and abs(player.y - self.route_a.point(0, ENTRY_LEDGE[3])[1]) <= CONTACT_EPSILON):
            self.approach_return_room = "route_a"
            self.room = "bridge_approach"
            self.enter(player, camera)
        elif self.in_bridge_span:
            approach = self.room == "bridge_approach"
            if approach and direction < 0 and player.x <= right_bridge.APPROACH_LEFT_EXIT:
                self.room = self.approach_return_room
                self.enter(player, camera, from_right=True)
            elif (approach and direction > 0 and player.grounded
                  and player.x >= right_bridge.APPROACH_END - WORLD_MARGIN):
                self.room = "right_bridge"
                self.enter(player, camera)
            elif (not approach and self.section_test is None and direction < 0
                  and player.x <= right_bridge.LEFT_EXIT):
                self.room = "bridge_approach"
                self.enter(player, camera, from_right=True)
            elif (not approach and self.section_test is None and not self.block_map2_entry and direction > 0
                  and player.x >= right_bridge.HALL_END - WORLD_MARGIN):
                self.room = "map2_ascent"
                self.enter(player, camera)
            elif self.bridge_sealed and not self.b1_cleared:
                _, bottom, right, top = player.get_hitbox()
                if (direction > 0 and self.bridge_contact_age is None
                        and abs(right - right_bridge.BARRIER[0]) <= CONTACT_EPSILON
                        and bottom < right_bridge.BARRIER[3]):
                    self.bridge_contact_age = 0
                    self.bridge_contact_y = (top + bottom) / 2
                    player.recoil_from_hit(1, object())
        if self.in_lower_route:
            for route in (self.route_a, self.route_b):
                if route is not None:
                    route.update(player, dt)
        self.follow_camera(player, camera, dt)

    def draw(self, camera):
        clear_frame()
        if self.in_bridge_span:
            approach = self.room == "bridge_approach"
            self.bridge.draw(camera, sealed=self.bridge_sealed,
                             contact_age=self.bridge_contact_age, contact_y=self.bridge_contact_y,
                             release_age=self.bridge_release_age, approach=approach)
            return
        if self.room == "landing":
            self.landing_scenery().draw(camera)
            return
        if self.in_lower_route:
            self.draw_lower_route(camera)
            return
        if self.room == "combat":
            pico.draw_rectangle(0, 0, self.cave.width, self.cave.height, 0, 0, 0, filled=True)
            scenery = self.art.combat_scenery()
            scenery.draw_background(camera, COMBAT_LEFT_WALL, COMBAT_RIGHT_WALL,
                                    COMBAT_CEILING_Y, broken=self.exit_progress > 0)
            self.art.draw_motes(camera, 0, COMBAT_CEILING_Y,
                                left=COMBAT_LEFT_WALL, right=COMBAT_RIGHT_WALL,
                                count=8, opacity_scale=.45)
            scenery.draw_terrain(camera, COMBAT_PLATFORMS, COMBAT_EXIT_LEFT, COMBAT_EXIT_RIGHT, COMBAT_CEILING_Y,
                                 broken=self.exit_progress > 0)
            scenery.draw_floor_plants(camera, COMBAT_LEFT_WALL, COMBAT_RIGHT_WALL, COMBAT_CEILING_Y)
            self.draw_combat_gate(camera)
            self.wall_effects.draw(camera)
            if self.combat_phase in ("golems", "cleared"):
                for golem in self.golems:
                    golem.draw(self.golem_walk, camera, self.golem_attack,
                               self.golem_emergence, self.golem_death)
            if self.combat_phase in ("pillbugs", "golems", "cleared"):
                for bug in self.combat_pillbugs:
                    bug.draw(self.crawl, self.attack_poses, camera, self.hurt_poses,
                             self.pillbug_emergence, self.pillbug_death)
            for projectile in self.projectiles:
                projectile.draw(self.crystal_image, camera)
            return
        scenery = self.art.gallery_scenery(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X)
        elapsed = getattr(self, "gallery_elapsed", None)
        scenery.draw_background(camera, collected=self.has_relic, elapsed=elapsed)
        self.art.draw_motes(camera, 0, GALLERY_CEILING_Y, right=GALLERY_WIDTH,
                            count=16, opacity_scale=.42)
        self.shrine.draw_stone(camera, RELIC_X, tint=(172, 199, 185))
        self.art.draw_pillar(camera, PILLAR, tint=TERRAIN_TINT)
        self.art.draw_floor(camera, 0, GALLERY_WIDTH, 0, tint=TERRAIN_TINT)
        self.art.shadow_floor(camera, 0)
        self.art.draw_platform(camera, AIR_PLATFORM, tint=TERRAIN_TINT)
        # Light the scenery first so additive shafts cannot wash out the relic sprite.
        self.shrine.draw_light(camera, RELIC_X, RELIC_Y, GALLERY_CEILING_Y,
                               collected=self.has_relic, elapsed=elapsed, backlit=True)
        for bug in self.pillbugs:
            bug.draw(self.crawl, self.attack_poses, camera, self.hurt_poses, death=self.pillbug_death)

    def draw_lower_route(self, camera):
        route_a, route_b, route_c = self.route_a, self.route_b, self.route_c
        draw_a = route_a is not None and camera.x + camera.view_width > route_a.origin[0]
        backdrop_right = A_ORIGIN[0] if self.route_connection is not None else B_ROUTE_WIDTH
        draw_b = route_b is not None and camera.x < backdrop_right
        draw_c = route_c is not None and camera.x < C_RIGHT
        passage_left = C_LEFT if route_c is not None else C_RIGHT
        # The distant corridor and masonry form one field across all three rooms.
        # Every relief must precede every walk surface, even in overlapping views.
        route_a.scenery.backdrop.draw(camera)
        if draw_b:
            route_b.art.scenery.draw_background(camera, draw_base=False)
        if route_c is not None:
            route_c.scenery.draw_background(camera, draw_base=False)
        show_a = route_a is not None and camera.x + camera.view_width > route_a.origin[0] - 900
        if show_a:
            route_a.scenery.draw_background(camera, draw_base=False)
        if self.route_connection is not None:
            self.route_connection.draw_background(camera, self.cave.height)
        if draw_b:
            route_b.draw(camera, self.cave.height, passage_left=passage_left,
                         backdrop_right=backdrop_right,
                         draw_entry=self.route_connection is None, draw_depth=False)
        if route_c is not None:
            route_c.draw(camera, self.cave.height)
        if show_a:
            route_a.draw(camera, draw_depth=False)
        if self.route_connection is not None:
            self.route_connection.draw(camera, self.cave.height)
            route_b.art.draw_join(camera, (A_ORIGIN[0] + PASSAGE_ART_FADE_RIGHT) / 2,
                                 PASSAGE_FLOOR, DEPTH["ab_seam_width"])
        if route_c is not None:
            route_b.art.draw_join(camera, C_RIGHT, C_FLOOR, DEPTH["bc_seam_width"])
        for route, visible in ((route_a, draw_a), (route_c, draw_c)):
            if visible:
                for bug in route.enemies:
                    bug.draw(self.crawl, self.attack_poses, camera, self.hurt_poses,
                             self.pillbug_emergence, self.pillbug_death)
        if draw_b:
            route_b.pillbug.draw(self.crawl, self.attack_poses, camera, self.hurt_poses,
                                 self.pillbug_emergence, self.pillbug_death)
            route_b.shield.draw(camera)

    def take_hitstop(self):
        duration = getattr(self, "pending_hitstop", 0.0)
        self.pending_hitstop = 0.0
        return duration

    def update_enemies(self, player, dt):
        route_b = self.route_b if self.in_lower_route else None
        b_enemies = ()
        if route_b is not None:
            route_b.activate_enemies(player)
            b_enemies = route_b.enemies
        if self.enemies:
            strike = None
            downward = False
            facing = player.attack_facing
            if player.slash is not None:
                _, facing, kind = player.slash
                downward = kind == "air_down_attack"
                bounds = downward_slash_bounds if downward else forward_slash_bounds
                strike = bounds(player.x, player.y, facing)
            for enemy in self.enemies:
                if strike is not None:
                    body = enemy.body_bounds()
                    if route_b is not None and enemy is route_b.shield:
                        previous_swing = enemy.last_swing
                        hit = enemy.check_strike(strike, player.x, player.attack_power, player.swing_id)
                        if not hit and enemy.last_swing != previous_swing:
                            # A new frontal block also consumes the enemy's swing guard.
                            self.hit_impacts.append(ShieldBlockImpact.from_strike(
                                strike, body, enemy.direction, enemy.block_sparks))
                            player.recoil_from_hit(-enemy.direction, player.swing_id,
                                                   strength=BLOCK_RECOIL_MULTIPLIER)
                    else:
                        hit = enemy.check_strike(strike, facing, player.attack_power, player.swing_id)
                    if hit:
                        player.play_confirmed_hit()
                        self.pending_hitstop = max(getattr(self, "pending_hitstop", 0.0), HITSTOP_DURATION)
                        self.hit_impacts.append(HitImpact.from_strike(
                            strike, body, facing, downward=downward, heavy=isinstance(enemy, CrystalGolem)))
                        player.recoil_from_hit(facing, player.swing_id)
                target = route_b.enemy_target(enemy, player) if enemy in b_enemies else player.get_hitbox()
                projectile = enemy.update(dt, target, player.terrain, player.world_width)
                if projectile is not None:
                    self.projectiles.append(projectile)
        if self.room == "combat":
            self.update_combat_encounter(player, dt)
            player.terrain = self.combat_terrain()

    def update_combat_encounter(self, player, dt):
        if (self.combat_phase == "waiting"
                and abs(player.x - COMBAT_CENTER_X) <= COMBAT_TRIGGER_RADIUS):
            self.combat_phase = "closing"
        if self.combat_phase == "closing":
            self.entrance_progress = min(1.0, self.entrance_progress + dt / COMBAT_GATE_DURATION)
            if self.entrance_progress >= 1.0:
                self.combat_phase = "pillbugs"
                for bug in self.combat_pillbugs:
                    bug.begin_emergence()
        elif self.combat_phase == "pillbugs" and all(bug.hp == 0 for bug in self.combat_pillbugs):
            self.combat_phase = "golems"
            for golem in self.golems:
                golem.begin_emergence()
        elif self.combat_phase == "golems" and all(golem.hp == 0 for golem in self.golems):
            self.combat_phase = "cleared"
        if self.combat_phase == "cleared":
            cue_step = min(dt, COMBAT_EXIT_DELAY - self.exit_cue_time)
            self.exit_cue_time += cue_step
            opening_step = dt - cue_step
            self.entrance_progress = max(0.0, self.entrance_progress - opening_step / COMBAT_GATE_DURATION)
            self.exit_progress = min(1.0, self.exit_progress + opening_step / COMBAT_EXIT_DURATION)
            if self.exit_progress > 0:
                player.ground_y = COMBAT_SHAFT_FLOOR

    def update_effects(self, dt, player):
        if self.bridge_release_age is not None and self.in_bridge_span:
            self.bridge_release_age += dt
            if self.bridge_release_age >= right_bridge.RELEASE_DURATION:
                self.bridge_release_age = None
                self.bridge_release_seen = True
                layout = self.section_test[0] if self.section_test is not None else None
                player.terrain = right_bridge.bridge_terrain(self.bridge_sealed, layout)
        elif ((self.room == "bridge_approach" or self.section_test is not None and self.room == "right_bridge")
              and self.b1_cleared and not self.bridge_release_seen
              and player.x >= right_bridge.RELEASE_APPROACH_X):
            self.bridge_release_age = 0
            self.bridge_contact_age = None
        if self.in_bridge_span:
            self.bridge.time += dt
            if self.bridge_contact_age is not None:
                self.bridge_contact_age += dt
                if self.bridge_contact_age >= right_bridge.CONTACT_DURATION:
                    self.bridge_contact_age = None
        for impact in self.hit_impacts:
            impact.age += dt
        self.hit_impacts[:] = [impact for impact in self.hit_impacts if impact.age < impact.duration]
        if self.in_lower_route and self.route_a is not None:
            self.route_a.update_shadow(player, dt)
        if self.in_lower_route and self.route_b is not None:
            self.route_b.art.scenery.time += dt
        if self.in_lower_route and self.route_c is not None:
            self.route_c.scenery.time += dt
        if self.room == "combat":
            self.wall_effects.update(self.entrance_progress, dt)
        else:
            self.wall_effects.clear()
        target = 0.0
        if self.room == "combat" and self.exit_open:
            distance = hypot(max(COMBAT_EXIT_LEFT - player.x, player.x - COMBAT_EXIT_RIGHT, 0),
                             max(player.y, 0))
            proximity = max(0.0, 1 - distance / 240)
            target = proximity * proximity * (3 - 2 * proximity)
        # Light follows the player's approach after the floor collapses.
        change = dt / .7
        self.shaft_visibility += max(-change, min(change, target - self.shaft_visibility))

    def draw_hit_impacts(self, camera):
        for impact in self.hit_impacts:
            impact.draw(camera)

    def draw_combat_gate(self, camera):
        if self.room == "combat" and self.entrance_progress > 0:
            self.art.combat_scenery().draw_gate(camera, COMBAT_ENTRANCE_BARRIER, self.entrance_progress)

    def draw_combat_exit(self, camera):
        if self.room != "combat":
            return
        scenery = self.art.combat_scenery()
        if self.exit_progress > 0:
            scenery.draw_shaft(camera, COMBAT_EXIT_LEFT, self.shaft_visibility)
            if not self.exit_open:
                scenery.draw_collapse(camera, COMBAT_EXIT_LEFT, COMBAT_EXIT_RIGHT,
                                      self.exit_progress * COMBAT_EXIT_DURATION)
        light = self.exit_seam_light
        if light > 0:
            scenery.draw_exit_seam(camera, COMBAT_EXIT_LEFT, light)
            scenery.draw_exit_seam(camera, COMBAT_EXIT_RIGHT, light * .55)

    def update_projectiles(self, player, health, dt, now):
        if self.in_lower_route and self.route_b is not None:
            self.route_b.check_enemy_attack(player, health, now)
        if self.room != "combat":
            return
        target = player.get_hitbox()
        for projectile in self.projectiles:
            impact = projectile.update(dt, player.terrain, player.world_width, target,
                                        ground_y=player.ground_y)
            if impact == "player":
                health.take_enemy_hit((projectile.x, projectile.y), now, CRYSTAL_DAMAGE)
        self.projectiles[:] = [projectile for projectile in self.projectiles if projectile.active]

    @staticmethod
    def draw_stone_strip(image, left, bottom, width, height):
        image.composite_draw(0, "h", left + width / 2, bottom + height / 2, width, height)
        image.draw_to_origin(left + width, bottom, width, height)

    def draw_attack_hint(self, player):
        if self.room != "gallery" or self.has_relic:
            return
        if 450 <= player.x <= 1810 and self.pillbugs[0].hp > 0:
            row = 0
        elif PILLAR[0] - 580 <= player.x < PILLAR[2] and player.y < PILLAR[3]:
            self.wall_jump_hint.draw(self.cave.width / 2, 38)
            return
        elif PILLAR[0] - 120 <= player.x <= AIR_PLATFORM[2] + 320 and self.pillbugs[1].hp > 0:
            row = 1
        else:
            return
        height = self.attack_hints.h // 2
        self.attack_hints.clip_draw(0, (1 - row) * height, self.attack_hints.w, height,
                                    self.cave.width / 2, 38, self.attack_hints.w, height)

    def landing_scenery(self):
        if self.landing_art is None:
            self.landing_art = (self.cave.landing_scenery() if hasattr(self.cave, "landing_scenery") else
                                LandingChamberArt(self.cave.width, self.cave.height, self.landing_width))
        return self.landing_art

    def draw_foreground(self, camera):
        if self.room == "landing":
            self.landing_scenery().draw_foreground(camera)
        elif self.in_bridge_span:
            self.bridge.draw_foreground(camera, approach=self.room == "bridge_approach")
        elif self.room == "combat":
            self.art.combat_scenery().draw_foreground(camera, COMBAT_LEFT_WALL,
                                                     COMBAT_RIGHT_WALL, COMBAT_CEILING_Y)
        elif self.room == "gallery":
            self.art.draw_canopy(camera, GALLERY_CEILING_Y, tint=CANOPY_TINT)
            self.art.gallery_scenery(GALLERY_WIDTH, GALLERY_CEILING_Y, RELIC_X).draw_foreground(camera)
        elif self.in_lower_route and self.route_a is not None:
            if self.route_b is not None:
                self.route_b.art.draw_foreground(camera)
            if self.route_c is not None:
                self.route_c.draw_foreground(camera)
            self.route_a.draw_foreground(camera)
            if self.route_connection is not None:
                self.route_connection.draw_foreground(camera, self.cave.height)
        if self.passage_time is not None:
            opacity = round(255 * min(1, self.passage_time / PASSAGE_TIME))
            pico.SDL_SetRenderDrawBlendMode(pico.renderer, pico.SDL_BLENDMODE_BLEND)
            pico.SDL_SetRenderDrawColor(pico.renderer, 4, 13, 16, opacity)
            pico.SDL_RenderFillRect(pico.renderer, None)

    def relic_position(self, player):
        if self.room != "gallery" or self.has_relic:
            return None
        t = (self.pickup_time or 0) / PICKUP_TIME
        return RELIC_X + (player.x - RELIC_X) * t, RELIC_Y + (player.y + 74 - RELIC_Y) * t
