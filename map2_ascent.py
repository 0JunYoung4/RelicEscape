"""Map 2 ascent, using the existing player, launcher and rail rules."""

from copy import copy
from math import exp, radians

from pico2d import pico2d as pico

from launcher import Crossbow
from map2_ascent_art import Map2AscentArt
from map2_layout import cover_gallery_overhang, load_ascent
from map2_passage import PassageReveal
from map2_machinery import GATE_AMBER, GATE_OPEN, RELIC_BLUE
from map2_summit_art import CHECKPOINT_TEAL
from player import ASSET_ROOT, STANDING_HITBOX_HEIGHT, STANDING_HITBOX_WIDTH, WORLD_MARGIN
from rail import RAIL_MOUNT_RADIUS, RailCarriage, RailSegment
from render_frame import clear_frame
from save_menu import ui_font_path
from section_layout import collision_bounds, terrain
from slash_effect import forward_slash_bounds


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def contains_point(bounds, x, y):
    return bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]


def clip_laser_field(bounds, terrain):
    """Clip the leftward field to the first solid at each height."""
    left, bottom, right, top = bounds
    blockers = [(min(right, x2), max(bottom, y1), min(top, y2))
                for x1, y1, x2, y2 in terrain
                if x1 < x2 and y1 < y2 and x1 < right and x2 >= left and y1 < top and y2 > bottom]
    cuts = sorted({bottom, top, *(y for _, low, high in blockers for y in (low, high))})
    spans = []
    for low, high in zip(cuts, cuts[1:]):
        wall = max((x for x, wall_bottom, wall_top in blockers
                    if wall_bottom < high and low < wall_top), default=None)
        if wall == right:
            continue
        if spans and spans[-1][0] == wall and spans[-1][2] == low:
            spans[-1] = (wall, spans[-1][1], high)
        else:
            spans.append((wall, low, high))
    regions = tuple((left if wall is None else wall, low, right, high) for wall, low, high in spans)
    impacts = tuple((wall, low, high) for wall, low, high in spans if wall is not None)
    return regions, impacts


def ceiling_join_bounds(bounds, walls, overlap):
    left, bottom, right, top = bounds
    joined_left, joined_right = left, right
    for wall_left, wall_bottom, wall_right, wall_top in walls:
        if wall_bottom <= bottom and top <= wall_top:
            if left == wall_right:
                joined_left = max(wall_left, left - overlap)
            if right == wall_left:
                joined_right = min(wall_right, right + overlap)
    return joined_left, bottom, joined_right, top


class Map2Ascent:
    def __init__(self, width=960, height=540, *, art=None):
        self.width, self.height = width, height
        self.section = load_ascent()
        self.art = art if art is not None else Map2AscentArt(self.section)
        self.layout = {"version": 1, "kind": "workspace", "sections": [self.section]}
        self.terrain = tuple(terrain(self.layout))
        objects = {obj["id"]: collision_bounds(obj) for obj in self.section["objects"]}
        gallery = self.section.get("cover_gallery")
        self.cover_gallery_wall = None if gallery is None else gallery["wall"]
        self.cover_gallery_arm = cover_gallery_overhang(self.section)
        self.cover_gallery_bounds = None
        if self.cover_gallery_arm is not None:
            pier = objects[self.cover_gallery_wall]
            self.cover_gallery_bounds = (*pier[:2], *self.cover_gallery_arm[2:])
            self.terrain = (*self.terrain, self.cover_gallery_arm)
        self.platform_walls = {
            name: (objects[name], objects[placement["support"]["wall"]])
            for name, placement in self.section["platform_art"].items()
            if "wall" in (placement.get("support") or {})
        }
        left, right = self.section["corridor"]
        walls = [objects[obj["id"]] for obj in self.section["objects"] if obj.get("role") == "wall"]
        shaft_walls = [bounds for bounds in walls if bounds[2] <= left or bounds[0] >= right]
        ceilings = (objects[obj["id"]] for obj in self.section["objects"] if obj.get("role") == "ceiling")
        self.ceiling_faces = [
            (ceiling_join_bounds(bounds, shaft_walls, self.section["wall_face_width"] / 2),
             bounds[2] <= left or bounds[0] >= right)
            for bounds in ceilings
        ]
        rail = self.section["rail"]
        self.arrival = objects[rail["end_platform"]]
        self.rail_docks = ((rail["start"][0], objects[rail["start_platform"]][3]),
                           (rail["end"][0], self.arrival[3]))
        self.gate = self.section["relic_gate"]
        self.sealed_terrain = (*self.terrain, tuple(self.gate["bounds"]))
        self.laser = next(marker for marker in self.section["markers"] if marker["id"] == "upper-laser")
        self.laser_cover = objects[self.laser["cover"]]
        self._open_laser_field = clip_laser_field(self.laser["bounds"], self.terrain)
        self._sealed_laser_field = clip_laser_field(self.laser["bounds"], self.sealed_terrain)
        self.laser_recovery_ledges = tuple(objects[name] for name in self.laser["recovery_platforms"])
        self.base = pico.load_image(str(ASSET_ROOT / "sprites/launcher/crossbow-base-v1.png"))
        self.body = pico.load_image(str(ASSET_ROOT / "sprites/launcher/crossbow-body-v1.png"))
        self.font = pico.load_font(str(ui_font_path()), 13)
        self.checkpoint_reached = False
        self.gate_completed = False
        self.arrival_reached = False
        self.passage = self.section["ending_passage"]
        self.passage_reveal = PassageReveal(self.passage)
        self.safe_pose = self.spawn_pose
        self.fall_recoveries = 0
        self._camera_target_y = None
        self.reset_devices()

    @property
    def spawn_pose(self):
        if self.checkpoint_reached:
            return tuple(self.section["checkpoint"]["spawn"])
        if self.gate_completed or self.arrival_reached:
            return tuple(self.gate["recovery_spawn"])
        return (*self.section["spawn"], 0.0)

    @property
    def gate_open(self):
        return self.gate_completed or self.checkpoint_reached or self.gate_pending

    def _set_terrain(self, player):
        player.terrain = self.terrain if self.gate_open else self.sealed_terrain

    def reset_devices(self):
        self.gate_pending = False
        self.marked_anchor = None
        self.in_chamber = False
        self.upper_attempt = False
        config = self.section["crossbow"]
        self.crossbow = Crossbow(*config["position"], self.base, self.body)
        self.crossbow.angle = radians(config["angle_degrees"])
        self.crossbow.facing = config["facing"]
        config = self.section["rail"]
        self.carriage = RailCarriage((RailSegment(tuple(config["start"]), tuple(config["end"])),),
                                     *config["carriage_size"])
        self.rail_traveled = False

    def enter(self, player, camera):
        self.reset_devices()
        self.safe_pose = self.spawn_pose
        left, bottom, width, _ = self.section["bounds"]
        player.world_left, player.world_width = left, left + width
        player.ground_y = self.section["pit"]["bottom"]
        self._set_terrain(player)
        if not player.recover_at(*self.spawn_pose):
            raise ValueError("맵 2 시작점이 지형에 겹칩니다.")
        player.facing = 1
        self._camera_target_y = None
        self.follow_camera(player, camera)

    def follow_camera(self, player, camera, dt=None):
        self.apply_player_bounds(player)
        if dt is None:
            self.passage_reveal.reset(player.get_hitbox())
        config = self.section["camera_settings"]
        left, bottom, width, height = config["bounds"]
        camera.world_left, camera.world_width = left, left + width
        camera.zoom = config["zoom"]
        camera.transitioning = False
        view_height = self.height / camera.zoom
        ceiling = max(bottom, bottom + height - view_height)
        target_x = max(left, min(left + width - camera.view_width, player.x - camera.view_width / 2))
        # The shaft is narrower than the screen; its solid black sides fill the spare width.
        if width <= camera.view_width:
            target_x = left + (width - camera.view_width) / 2
        if self.in_passage(player.x, player.y):
            # Only this connection can scroll beyond the original shaft view.
            target_x += min(0, player.x - self.passage["bounds"][2])
            camera.world_left = min(left, target_x)
        if dt is None or self._camera_target_y is None:
            self._camera_target_y = max(bottom, min(ceiling, player.y - view_height * config["foot_line"]))
            camera.x, camera.y = target_x, self._camera_target_y
            return
        if player.grounded:
            target_y = player.y - view_height * config["foot_line"]
        else:
            target_y = max(self._camera_target_y, player.y - view_height * config["rise_line"])
            target_y = min(target_y, player.y - view_height * config["fall_line"])
        self._camera_target_y = max(bottom, min(ceiling, target_y))
        blend = 1 - exp(-config["response"] * max(0, dt))
        camera.x += (target_x - camera.x) * blend
        camera.y += (self._camera_target_y - camera.y) * blend
        camera.y = max(bottom, min(ceiling, camera.y))

    def in_passage(self, x, y):
        if self.passage is None:
            return False
        left, floor, right, ceiling = self.passage["bounds"]
        return left <= x <= right and floor <= y < ceiling

    def at_ending_marker(self, player):
        return (self.passage is not None and player.grounded
                and overlaps(player.get_hitbox(), self.passage["marker_bounds"]))

    def apply_player_bounds(self, player, pose=None):
        """Open the connection locally, leaving every lower floor's old boundary intact."""
        x, y = (player.x, player.y) if pose is None else pose[:2]
        left, _, width, _ = self.section["bounds"]
        player.world_left, player.world_width = left, left + width
        if self.in_passage(x, y):
            player.world_left = min(left, self.passage["bounds"][0] - WORLD_MARGIN)

    def _near_dock(self, player):
        if not player.grounded:
            return None
        for distance, point in ((0.0, self.carriage.segments[0].start),
                                (self.carriage.length, self.carriage.segments[-1].end)):
            dx, dy = player.x - point[0], player.y + STANDING_HITBOX_HEIGHT / 2 - point[1]
            if dx * dx + dy * dy <= RAIL_MOUNT_RADIUS ** 2:
                return distance
        return None

    def _relic_is_external(self, travel):
        return self.crossbow.flight is not None or self.carriage.relic_mounted or travel.anchor is not None

    def _reset_attempt(self, player, travel):
        travel.reset()
        self.reset_devices()
        self._set_terrain(player)

    def _retry(self, player, health, travel, pose):
        self._reset_attempt(player, travel)
        if not player.recover_at(*pose):
            raise ValueError("맵 2 복구 지점이 지형에 겹칩니다.")
        self.safe_pose = health.safe_pose = pose

    @property
    def laser_field(self):
        return self._open_laser_field if self.gate_open else self._sealed_laser_field

    def laser_frame(self, now):
        """Use the same exposed region for the warning, flash, and hit test."""
        timing = self.laser["timing"]
        charge = timing["off"]
        fire = charge + timing["warning"]
        elapsed = now % (fire + timing["active"])
        if not self.laser["implemented"] or elapsed < charge:
            return "off", ()
        return ("warning" if elapsed < fire else "active"), self.laser_field[0]

    def _laser_recovery_pose(self, player):
        """Find the closest standable ledge without advancing the player's progress."""
        candidates = [self.spawn_pose, (*self.safe_pose[:2], 0)]
        if self.gate_completed or self.checkpoint_reached:
            half_width = STANDING_HITBOX_WIDTH / 2
            for left, _, right, top in self.laser_recovery_ledges:
                x = max(left + half_width, min(player.x, right - half_width))
                candidates.append((x, top, 0))
        probe = copy(player)
        field = self.laser_field[0]
        candidates.sort(key=lambda pose: (pose[0] - player.x) ** 2 + (pose[1] - player.y) ** 2)
        for pose in candidates:
            if probe.recover_at(*pose) and probe.grounded and not any(
                    overlaps(probe.get_hitbox(), bounds) for bounds in field):
                return pose
        return self.spawn_pose

    def update(self, player, camera, dt, now, health, travel, *, pressed_keys, direction,
               running, crouching, jump_held, relic_view_held=False, aim_elevation=None):
        self.apply_player_bounds(player)
        if health.recovering(now):
            if health.return_to_safety(player, now):
                self._reset_attempt(player, travel)
                self.safe_pose = health.safe_pose = (player.x, player.y, player.crouch_time)
                self.follow_camera(player, camera)
            return None

        use = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
        if use and not self.crossbow.aiming and self.at_ending_marker(player):
            return "ending"
        attack = pico.SDLK_x in pressed_keys
        jump = pico.SDLK_SPACE in pressed_keys
        was_aiming = self.crossbow.aiming
        destination = None
        completes_gate = False
        recovered = False
        external = self._relic_is_external(travel)
        if was_aiming:
            if use:
                self.crossbow.aiming = False
            else:
                if aim_elevation is None:
                    keys = pico.SDL_GetKeyboardState(None)
                    aim_elevation = int(bool(keys[pico.SDL_SCANCODE_UP])) - int(bool(keys[pico.SDL_SCANCODE_DOWN]))
                self.crossbow.adjust_aim(direction, aim_elevation, dt)
                if attack:
                    self.crossbow.fire()
        elif use:
            if self.in_chamber:
                hitbox = player.get_hitbox()
                if player.grounded and overlaps(hitbox, self.gate["recovery_bounds"]):
                    self._retry(player, health, travel, self.spawn_pose)
                    recovered = True
                elif not self.gate_open and player.grounded and overlaps(hitbox, self.gate["device_bounds"]):
                    self.gate_pending = True
                    self._set_terrain(player)
                elif self.gate_pending and travel.anchor is not None and travel.anchor is self.marked_anchor:
                    destination = travel.place_or_recall(player, now)
                    completes_gate = True
            elif self.carriage.relic_mounted:
                x, y = self.carriage.position
                destination = x, y - STANDING_HITBOX_HEIGHT / 2, 0.0
            elif self.crossbow.flight is not None:
                flight = self.crossbow.flight
                if flight.landed and flight.y <= player.ground_y + STANDING_HITBOX_HEIGHT:
                    # A missed shot in the pit returns the relic without moving the player there.
                    self.crossbow.flight = None
                else:
                    destination = flight.return_pose(player.ground_y)
            elif not external and self.crossbow.can_aim(player):
                self.crossbow.aiming = True
            elif not external and (dock := self._near_dock(player)) is not None:
                self.carriage.distance = dock
                self.rail_traveled = False
                self.carriage.direction = 0
                self.carriage.hit_by_swing = False
                self.carriage.relic_mounted = True
            else:
                destination = travel.place_or_recall(player, now)
                if destination is None and player.grounded and contains_point(self.gate["anchor_bounds"], player.x, player.y):
                    self.marked_anchor = travel.anchor
        elif pico.SDLK_q in pressed_keys and not external and not self.in_chamber:
            destination = travel.return_pose(now)
        teleported = travel.teleport(player, camera, destination, now, reclaim=use)
        if teleported and use:
            self.crossbow.flight = None
            self.carriage.relic_mounted = False
            self.marked_anchor = None
            if completes_gate:
                self.gate_completed = True
                self.gate_pending = self.in_chamber = False
        if was_aiming or self.crossbow.aiming:
            direction, running, crouching, jump_held, jump, attack = 0, False, False, False, False, False
        if not teleported and not recovered:
            player.update(direction, running, dt, jump_pressed=jump, jump_held=jump_held,
                          crouch_held=crouching, attack_pressed=attack)
        if self.carriage.relic_mounted:
            self.carriage.check_attack(player)
        distance_before = self.carriage.distance
        self.carriage.move(dt)
        if self.carriage.relic_mounted and self.carriage.distance != distance_before:
            self.rail_traveled = True
        if self.crossbow.flight is not None:
            self.crossbow.flight.update(dt, player.terrain, player.ground_y, player.world_width)
        dock_left, _, dock_right, dock_top = self.arrival
        if player.grounded and player.y == dock_top and dock_left <= player.x <= dock_right:
            self.arrival_reached = True
        gate_top = self.gate["bounds"][3]
        inside = contains_point(self.gate["chamber_bounds"], player.x, player.y)
        fell_from_upper = self.upper_attempt and (player.y < dock_top or (
            player.grounded and player.y == gate_top and player.x >= self.gate["bounds"][2]))
        if ((self.in_chamber and not inside) or fell_from_upper
                or (not self.gate_completed and not self.checkpoint_reached and player.y >= gate_top)):
            self._retry(player, health, travel, self.spawn_pose)
            self.fall_recoveries += 1
            recovered = True
        self.in_chamber = inside and self.arrival_reached and not recovered
        self.upper_attempt = self.upper_attempt or player.y > gate_top
        hitbox = player.get_hitbox()
        if (player.grounded and player.y > self.section["pit"]["recovery_y"]
                and not any(overlaps(hitbox, bounds) for bounds in self.laser_field[0])):
            self.safe_pose = player.x, player.y, player.crouch_time
            health.safe_pose = self.safe_pose
        if player.y <= self.section["pit"]["recovery_y"]:
            self._retry(player, health, travel, self.spawn_pose if self.arrival_reached else self.safe_pose)
            self.fall_recoveries += 1
            recovered = True
        phase, beam = self.laser_frame(now)
        if phase == "active":
            hitbox = player.get_hitbox()
            for bounds in beam:
                if overlaps(hitbox, bounds):
                    y = (max(bounds[1], hitbox[1]) + min(bounds[3], hitbox[3])) / 2
                    health.safe_pose = self._laser_recovery_pose(player)
                    health.take_hazard_hit(player, (player.x, y), now, self.laser["damage"], source_x=bounds[2])
                    return None
        if player.grounded and overlaps(player.get_hitbox(), self.section["checkpoint"]["bounds"]):
            self.checkpoint_reached = True
        if direction < 0 and player.grounded and overlaps(player.get_hitbox(), self.section["entry_return"]["bounds"]):
            return "hall"
        self.passage_reveal.update(player.get_hitbox(), dt)
        self.follow_camera(player, camera, None if teleported or recovered else dt)
        if relic_view_held:
            target = (self.carriage.position if self.carriage.relic_mounted else
                      self.crossbow.relic_position or travel.anchor_position)
            if target is not None:
                bottom = self.section["camera_settings"]["bounds"][1]
                top = bottom + self.section["camera_settings"]["bounds"][3]
                camera.focus_relic(target, bottom=bottom, top=top)
        return None

    def _rectangle(self, camera, bounds, color, *, filled=True):
        left, bottom = map(round, camera.world_to_screen(*bounds[:2]))
        right, top = map(round, camera.world_to_screen(*bounds[2:]))
        if right < 0 or left > self.width or top < 0 or bottom > self.height:
            return
        pico.draw_rectangle(left, bottom, right, top, *color, filled=filled)

    def _label(self, camera, position, text, color):
        x, y = camera.world_to_screen(*position)
        if -30 < x < self.width and -15 < y < self.height - 45:
            self.font.draw(x, y, text, color)

    def _draw_wall(self, name, camera, bounds):
        terrain_art = self.art.terrain
        left, right = self.section["corridor"]
        x1, bottom, x2, _ = bounds
        if x2 <= left or x1 >= right:
            mirrored = x1 >= right
            roof = self.section.get("exterior_roof")
            roof_wall = roof is not None and name == roof["wall"]
            if self.art.facade.handles(name):
                if roof_wall:
                    terrain_art.draw_exterior_roof(camera, bounds)
                self.art.facade.draw_wall(name, camera, bounds)
                if roof_wall:
                    terrain_art.draw_roof_terrace(camera, bounds)
            else:
                if roof_wall:
                    terrain_art.draw_exterior_roof_wall(camera, bounds)
                else:
                    terrain_art.draw_shaft_wall(camera, bounds, mirrored=mirrored)
                details = self.section["shaft_wall_details"].get(name)
                if details:
                    terrain_art.draw_shaft_details(camera, bounds, details, mirrored=mirrored)
        else:
            chamber_left, chamber_bottom, chamber_right, chamber_top = self.gate["chamber_bounds"]
            if chamber_left <= x1 and x2 <= chamber_right and chamber_bottom <= bottom < chamber_top:
                left, right = chamber_left, chamber_right
            is_laser_cover = name == self.laser["cover"]
            terrain_art.draw_wall_face(camera, bounds, mirrored=is_laser_cover or x1 + x2 > left + right)
            if is_laser_cover:
                self.art.laser.draw_cover_facing(camera, bounds)

    def _draw_terrain(self, camera, colors, show_hitboxes):
        terrain_art = self.art.terrain
        for obj in self.section["objects"]:
            if obj["type"] == "solid" and obj.get("role") in ("platform", "floor"):
                name = obj["id"]
                _, wall = self.platform_walls.get(name, (None, None))
                terrain_art.draw_platform_support(name, camera, collision_bounds(obj), wall)
        for obj in self.section["objects"]:
            if obj["type"] != "solid" or obj["id"] == self.cover_gallery_wall:
                continue
            bounds = collision_bounds(obj)
            role = obj.get("role")
            if role in ("platform", "floor"):
                terrain_art.draw_platform(obj["id"], camera, bounds)
            elif role == "wall":
                self._draw_wall(obj["id"], camera, bounds)
            elif role != "ceiling":
                self._rectangle(camera, bounds, colors["platform"])
                x1, y = map(round, camera.world_to_screen(bounds[0], bounds[3]))
                x2, _ = map(round, camera.world_to_screen(bounds[2], bounds[3]))
                pico.draw_line(x1, y, x2, y, *colors["edge"])
        if self.cover_gallery_bounds is not None:
            terrain_art.draw_cover_gallery(camera, self.cover_gallery_bounds)
        # Lintel ends are drawn over the blocks they key into, inside the two solid faces.
        shaft_left, shaft_right = self.section["corridor"]
        for bounds, outside in self.ceiling_faces:
            terrain_art.draw_ceiling(camera, bounds, outside=outside)
            if outside:
                self.art.facade.restore_solid_face(camera, bounds)
            if not outside:
                left, bottom, right, top = bounds
                if left < shaft_left:
                    terrain_art.draw_stone_collar(camera, (left, bottom, shaft_left, top), mirrored=False)
                if shaft_right < right:
                    terrain_art.draw_stone_collar(camera, (shaft_right, bottom, right, top), mirrored=True)
        for name, (slab, wall) in self.platform_walls.items():
            terrain_art.draw_wall_joint(name, camera, slab, wall, self.section["wall_face_width"])
        if show_hitboxes:
            for bounds in self.terrain:
                self._rectangle(camera, bounds, colors["edge"], filled=False)

    def _draw_planned_markers(self, camera, colors):
        left, _ = self.section["corridor"]
        for marker in self.section["markers"]:
            if marker is self.laser:
                continue
            bounds, kind = marker["bounds"], marker["kind"]
            color = colors["laser"] if kind == "laser" else colors["blade"]
            self._rectangle(camera, bounds, color, filled=False)
            if kind == "laser":
                x1, y1 = camera.world_to_screen(bounds[0], (bounds[1] + bounds[3]) / 2)
                x2, _ = camera.world_to_screen(bounds[2], (bounds[1] + bounds[3]) / 2)
                for x in range(round(x1), round(x2), 14):
                    pico.draw_line(x, round(y1), min(x + 7, round(x2)), round(y1), *color)
            else:
                x1, y1 = camera.world_to_screen(bounds[0], bounds[1])
                x2, y2 = camera.world_to_screen(bounds[2], bounds[3])
                tip_right = bounds[0] <= left
                root_x, tip_x = (x1, x2) if tip_right else (x2, x1)
                for y in range(round(y1), round(y2), 14):
                    pico.draw_line(round(root_x), y, round(tip_x), y + 7, *color)
                    pico.draw_line(round(tip_x), y + 7, round(root_x), y + 14, *color)
            self._label(camera, (bounds[0] + 10, bounds[3] + 24), "함정 위치 · 판정 없음", color)
        if self.passage is not None:
            bounds = self.passage["marker_bounds"]
            self._rectangle(camera, bounds, colors["door"], filled=False)
            self._label(camera, (bounds[0], bounds[3] + 25), "엔딩 문양 조사 범위", colors["door"])

    def _carriage_bounds(self):
        x, y = self.carriage.position
        hw, hh = self.carriage.half_width, self.carriage.half_height
        return x - hw, y - hh, x + hw, y + hh

    def _draw_rail_machinery(self, player, camera, can_mount, now):
        carriage = self.carriage
        nearby = self._near_dock(player) if can_mount else None
        ready = None if nearby is None else int(nearby == carriage.length)
        arrived = carriage.relic_mounted and not carriage.direction and self.rail_traveled
        target = None
        if carriage.relic_mounted:
            if arrived:
                target = int(carriage.distance == carriage.length)
            else:
                target = int(carriage.direction > 0) if carriage.direction else int(carriage.distance == 0)
        self.art.machinery.draw_rail(camera, carriage, self.rail_docks, ready, target, arrived, now)

        for index, (x, y) in enumerate(self.rail_docks):
            if index == ready:
                self._label(camera, (x - 51, y + 164), "E 유물 장착", RELIC_BLUE)
            elif index == 1 and not arrived:
                self._label(camera, (x - 46, y + 134), "도착 소켓", RELIC_BLUE)
            elif index == 0 and not carriage.relic_mounted:
                self._label(camera, (x - 46, y + 134), "출발 소켓", RELIC_BLUE)
        if not carriage.relic_mounted:
            return
        x, y = carriage.position
        if carriage.direction:
            text = "이동 중 · 도착 후 E"
        elif arrived:
            text = "E 유물로 이동"
        else:
            direction = 1 if target == 1 else -1
            slash = forward_slash_bounds(player.x, player.y, direction)
            if overlaps(slash, self._carriage_bounds()):
                text = "오른쪽을 보고 X" if direction > 0 else "왼쪽을 보고 X"
            else:
                text = "받침 왼쪽에서 X" if direction > 0 else "받침 오른쪽에서 X"
        self._label(camera, (x - 56, y + 94), text, RELIC_BLUE)

    def _draw_gate_machinery(self, player, camera, travel, can_use, free_relic, now):
        art = self.art.machinery
        gate = self.gate
        opened = self.gate_open
        art.draw_gate(camera, gate["bounds"], opened, self.gate_pending, now)

        marked = travel.anchor is not None and travel.anchor is self.marked_anchor
        finished = self.gate_completed or self.checkpoint_reached
        plinth = gate["anchor_bounds"]
        on_dock = player.grounded and player.y == self.arrival[3] and self.arrival[0] <= player.x <= self.arrival[2]
        guide_plinth = free_relic and not finished and on_dock
        plinth_ready = can_use and guide_plinth and contains_point(plinth, player.x, player.y)
        art.draw_plinth(camera, plinth, self.arrival[3], marked, guide_plinth, now, available=not finished)
        if plinth_ready or marked:
            text = "유물 설치됨" if marked else "E 유물 설치"
            self._label(camera, (plinth[0] - 9, self.arrival[3] + 164), text, RELIC_BLUE)
        elif guide_plinth:
            self._label(camera, (plinth[0] - 9, self.arrival[3] + 104), "유물 설치 지점", RELIC_BLUE)

        grounded_in_chamber = can_use and self.in_chamber and player.grounded
        recover, switch = gate["recovery_bounds"], gate["device_bounds"]
        hitbox = player.get_hitbox()
        recover_ready = grounded_in_chamber and overlaps(hitbox, recover)
        switch_ready = grounded_in_chamber and not recover_ready and not opened and overlaps(hitbox, switch)
        art.draw_control(camera, "return-socket", recover, "ready" if recover_ready else "standby", now)
        art.draw_control(camera, "gate-switch", switch,
                         "active" if opened else "ready" if switch_ready else "standby", now)
        if recover_ready:
            self._label(camera, (recover[0] - 32, recover[1] + 159), "E 하차대 복구", RELIC_BLUE)
        elif switch_ready:
            self._label(camera, (switch[0] - 28, switch[1] + 159), "E 차폐문 열기", GATE_AMBER)
        elif can_use and self.in_chamber and self.gate_pending:
            text = "E 유물로 복귀" if marked else "왼쪽 장치로 복구"
            self._label(camera, (switch[0] - 28, switch[1] + 159), text, GATE_OPEN)

    def _draw_device_hitboxes(self, camera, colors, beam):
        self._draw_planned_markers(camera, colors)
        for name in ("bounds", "anchor_bounds", "device_bounds", "recovery_bounds"):
            self._rectangle(camera, self.gate[name], colors["edge"], filled=False)
        self._rectangle(camera, self._carriage_bounds(), colors["edge"], filled=False)
        self._rectangle(camera, self.section["checkpoint"]["bounds"], colors["checkpoint"], filled=False)
        for bounds in beam:
            self._rectangle(camera, bounds, colors["laser"], filled=False)

    def draw(self, player, camera, health, travel, relic_image, now, *, show_hitboxes=False, show_midground=True):
        from main import draw_mount_prompt, draw_relic, relic_screen_center

        clear_frame()
        colors = self.section["render_palette"]
        self.art.background.draw(camera, self.width, self.height, self.section["camera_settings"]["bounds"])
        if show_midground:
            self.art.city_midground.draw(camera)
            self.art.midground.draw(camera)
        self.art.machinery.draw_track(camera, self.carriage.segments[0], self.carriage.direction, now)
        self._draw_terrain(camera, colors, show_hitboxes)
        can_use = not self.crossbow.aiming and player.hurt_remaining <= 0
        free_relic = not self._relic_is_external(travel)
        self._draw_rail_machinery(player, camera, can_use and free_relic and not self.in_chamber, now)
        self._draw_gate_machinery(player, camera, travel, can_use, free_relic, now)
        phase, beam = self.laser_frame(now)
        if self.laser["implemented"]:
            self.art.laser.draw(camera, self.laser, phase, beam, now, impacts=self.laser_field[1])
        summit = self.art.summit
        checkpoint = self.section["checkpoint"]["bounds"]
        if self.passage is not None:
            summit.draw_ending_passage(camera, self.passage["entrance_bounds"],
                                       self.passage["bounds"], self.passage["marker_bounds"])
        summit.draw_checkpoint(camera, checkpoint, self.checkpoint_reached, now)
        if show_hitboxes:
            self._draw_device_hitboxes(camera, colors, beam)
        self.crossbow.draw(camera, self.height)
        if self.crossbow.aiming:
            for point in self.crossbow.trajectory(self.terrain, player.world_width, ground_y=player.ground_y):
                px, py = map(round, camera.world_to_screen(*point))
                pico.draw_rectangle(px - 1, py - 1, px + 1, py + 1, *colors["edge"], filled=True)
        if player.y >= checkpoint[1]:
            label = "체크포인트 활성" if self.checkpoint_reached else "체크포인트"
            self._label(camera, (checkpoint[0], checkpoint[1] + 154), label, CHECKPOINT_TEAL)
        relic_center = None
        position = self.carriage.position if self.carriage.relic_mounted else self.crossbow.relic_position
        if position is not None:
            draw_relic(relic_image, camera, *position, None)
            relic_center = camera.world_to_screen(*position)
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
        if not travel.effect.draw(player, camera, now, None):
            player.draw(camera, **health.player_draw_options(now))
        health.draw_hit(camera, now)
        travel.draw_marks(player, camera, relic_center, now)
        if self.passage is not None:
            summit.draw_passage_foreground(camera, self.passage["entrance_bounds"], self.passage_reveal.opacity,
                                           corridor_bounds=self.passage["bounds"])
        if show_hitboxes:
            player.draw_hitbox(camera)
        if not self.crossbow.aiming and position is None and travel.anchor is None:
            if self.crossbow.can_aim(player):
                draw_mount_prompt(camera, self.crossbow.socket_position, now)
        hint = "E 석궁 조준 · ↑↓ 각도 · X 발사 · E 유물 이동/회수   |   R 재시작"
        if player.y >= self.section["rail"]["start"][1] - STANDING_HITBOX_HEIGHT:
            hint = "소켓에 유물 장착 → X로 운반부 타격 → 도착하면 E"
        if self.arrival_reached and not self.gate_completed:
            hint = "하차대에 유물 설치 → 아래 레버로 차폐문 열기 → 유물로 복귀"
        if self.gate_completed:
            hint = ""
            if player.grounded and self.arrival[0] <= player.x <= self.arrival[2] and player.y == self.arrival[3]:
                hint = "하차대 왼쪽 끝에서 짧게 점프 · 열린 입구로 이동"
        if self.passage is not None and player.y >= checkpoint[1]:
            hint = "" if self.in_passage(player.x, player.y) else "정상 왼쪽 통로로 이동"
        if can_use and self.at_ending_marker(player):
            hint = "E 문양 조사"
        if hint:
            self.font.draw(18, 23, hint, (218, 230, 237))
        return relic_center
