"""Map 2 ascent, using the existing player, launcher and rail rules."""

from math import exp, radians

from pico2d import pico2d as pico

from launcher import Crossbow
from map2_ascent_art import ENTRY_WALL_ART_HEIGHT, ENTRY_WALLS, Map2AscentArt
from map2_layout import load_ascent
from player import ASSET_ROOT, STANDING_HITBOX_HEIGHT
from rail import RailCarriage, RailSegment
from render_frame import clear_frame
from save_menu import ui_font_path
from section_layout import collision_bounds, terrain


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def contains_point(bounds, x, y):
    return bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]


class Map2Ascent:
    def __init__(self, width=960, height=540, *, art=None):
        self.width, self.height = width, height
        self.section = load_ascent()
        self.art = art if art is not None else Map2AscentArt(
            midground=self.section["lower_midground"], platforms=self.section["platform_art"],
        )
        self.layout = {"version": 1, "kind": "workspace", "sections": [self.section]}
        self.terrain = tuple(terrain(self.layout))
        objects = {obj["id"]: collision_bounds(obj) for obj in self.section["objects"]}
        self.platform_walls = {
            name: (objects[name], objects[placement["support"]["wall"]])
            for name, placement in self.section["platform_art"].items()
            if "wall" in (placement.get("support") or {})
        }
        wall_bottom = objects["right-wall"][1]
        self.entry_wall_span = wall_bottom, wall_bottom + ENTRY_WALL_ART_HEIGHT
        self.arrival = objects[self.section["rail"]["end_platform"]]
        self.gate = self.section["relic_gate"]
        self.sealed_terrain = (*self.terrain, tuple(self.gate["bounds"]))
        self.laser = next(marker for marker in self.section["markers"] if marker["id"] == "upper-laser")
        self.laser_cover = objects[self.laser["cover"]]
        self.base = pico.load_image(str(ASSET_ROOT / "sprites/launcher/crossbow-base-v1.png"))
        self.body = pico.load_image(str(ASSET_ROOT / "sprites/launcher/crossbow-body-v1.png"))
        self.font = pico.load_font(str(ui_font_path()), 13)
        self.checkpoint_reached = False
        self.gate_completed = False
        self.arrival_reached = False
        self.door_reached = False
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

    def enter(self, player, camera):
        self.reset_devices()
        self.door_reached = False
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

    def _near_dock(self, player):
        if not player.grounded:
            return None
        from rail import RAIL_MOUNT_RADIUS

        for distance, point in ((0.0, self.carriage.segments[0].start),
                                (self.carriage.length, self.carriage.segments[-1].end)):
            dx, dy = player.x - point[0], player.y + STANDING_HITBOX_HEIGHT / 2 - point[1]
            if dx * dx + dy * dy <= RAIL_MOUNT_RADIUS ** 2:
                return distance
        return None

    def _retry(self, player, health, travel, pose):
        travel.reset()
        self.reset_devices()
        self._set_terrain(player)
        if not player.recover_at(*pose):
            raise ValueError("맵 2 복구 지점이 지형에 겹칩니다.")
        self.safe_pose = health.safe_pose = pose

    def laser_frame(self, now):
        """Use the same clipped rectangles for the beam and its hit test."""
        left, bottom, right, top = self.laser["bounds"]
        height = self.laser["beam_height"]
        timing = self.laser["timing"]
        time = now % sum(timing[key] for key in ("off", "warning", "active"))
        if not self.laser["implemented"] or time < timing["off"]:
            return "off", ()
        time -= timing["off"]
        if time < timing["warning"]:
            return "warning", ((left, bottom, right, bottom + height), (left, top - height, right, top))
        bottom += (top - bottom - height) * (time - timing["warning"]) / timing["active"]
        _, cover_bottom, cover_right, cover_top = self.laser_cover
        beam_top = bottom + height
        slices = ((left, bottom, right, min(beam_top, cover_bottom)),
                  (cover_right, max(bottom, cover_bottom), right, min(beam_top, cover_top)),
                  (left, max(bottom, cover_top), right, beam_top))
        return "active", tuple(rect for rect in slices if rect[1] < rect[3])

    def update(self, player, camera, dt, now, health, travel, *, pressed_keys, direction,
               running, crouching, jump_held, relic_view_held=False, aim_elevation=None):
        use = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
        attack = pico.SDLK_x in pressed_keys
        jump = pico.SDLK_SPACE in pressed_keys
        was_aiming = self.crossbow.aiming
        destination = None
        completes_gate = False
        recovered = False
        external = self.crossbow.flight is not None or self.carriage.relic_mounted or travel.anchor is not None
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
            elif not external and self._near_dock(player) is not None:
                self.carriage.distance = self._near_dock(player)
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
        self.carriage.move(dt)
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
        if player.grounded and player.y > self.section["pit"]["recovery_y"]:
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
                    health.take_enemy_hit((player.x, y), now, self.laser["damage"], source_x=bounds[2])
                    health.apply_hit_reaction(player)
                    break
        if player.grounded and overlaps(player.get_hitbox(), self.section["checkpoint"]["bounds"]):
            self.checkpoint_reached = True
        if player.grounded and overlaps(player.get_hitbox(), self.section["boss_door"]["bounds"]):
            self.door_reached = True
        if direction < 0 and player.grounded and overlaps(player.get_hitbox(), self.section["entry_return"]["bounds"]):
            return "hall"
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

    def _draw_terrain(self, camera, colors, show_hitboxes):
        terrain_art = self.art.terrain
        for obj in self.section["objects"]:
            if obj["type"] == "solid" and obj.get("role") in ("platform", "floor"):
                name = obj["id"]
                _, wall = self.platform_walls.get(name, (None, None))
                terrain_art.draw_platform_support(name, camera, collision_bounds(obj), wall)
        # Only real wall segments extend to the viewport, keeping both doorways open.
        left, right = self.section["corridor"]
        for obj in self.section["objects"]:
            if obj["type"] != "solid":
                continue
            bounds = collision_bounds(obj)
            role = obj.get("role")
            is_wall = role in ("wall", "ceiling")
            is_platform = role in ("platform", "floor")
            if is_platform:
                terrain_art.draw_platform(obj["id"], camera, bounds)
            else:
                self._rectangle(camera, bounds, colors["wall"] if is_wall else colors["platform"])
            if role == "wall" and (bounds[2] <= left or bounds[0] >= right):
                # Keep just 0.5H exposed on the playable side. Each segment
                # leaves the entry and summit doorway open at its real height.
                face = self.section["wall_face_width"]
                left_wall = bounds[2] <= left
                if left_wall:
                    core = (camera.x, bounds[1], bounds[2] - face, bounds[3])
                    rim = (bounds[2] - face, bounds[1], bounds[2], bounds[3])
                else:
                    core = (bounds[0] + face, bounds[1], camera.x + camera.view_width, bounds[3])
                    rim = (bounds[0], bounds[1], bounds[0] + face, bounds[3])
                self._rectangle(camera, core, colors["wall_core"])
                if obj["id"] in ENTRY_WALLS:
                    terrain_art.draw_wall_face(camera, rim, self.entry_wall_span, mirrored=left_wall)
            if not is_wall and not is_platform:
                x1, y = map(round, camera.world_to_screen(bounds[0], bounds[3]))
                x2, _ = map(round, camera.world_to_screen(bounds[2], bounds[3]))
                pico.draw_line(x1, y, x2, y, *colors["edge"])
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
        bounds = self.section["boss_door"]["bounds"]
        self._rectangle(camera, bounds, colors["door"], filled=False)
        self._label(camera, (bounds[0], bounds[3] + 25), "보스방 전환 위치 · 미연결", colors["door"])

    def draw(self, player, camera, health, travel, relic_image, now, *, show_hitboxes=False, show_midground=True):
        from main import draw_mount_prompt, draw_relic, relic_screen_center

        clear_frame()
        colors = self.section["render_palette"]
        self.art.background.draw(camera, self.width, self.height, self.section["camera_settings"]["bounds"])
        if show_midground:
            self.art.midground.draw(camera)
        self._draw_terrain(camera, colors, show_hitboxes)
        gate_color = colors["checkpoint"] if self.gate_open else colors["door"]
        bounds = self.gate["bounds"]
        self._rectangle(camera, bounds, gate_color, filled=not self.gate_open)
        self._label(camera, (bounds[0] + 8, bounds[3] + 26),
                    "엄폐 입구 열림" if self.gate_open else "엄폐 입구 잠김", gate_color)
        if not self.gate_completed and not self.checkpoint_reached:
            x1, _, x2, _ = self.gate["anchor_bounds"]
            y = self.gate["recovery_spawn"][1]
            self._rectangle(camera, (x1, y, x2, y + STANDING_HITBOX_HEIGHT / 3), colors["door"], filled=False)
            label = "유물 설치됨" if self.marked_anchor is not None else "E 유물 설치"
            self._label(camera, (x1, y + STANDING_HITBOX_HEIGHT + 22), label, colors["door"])
        for key, label, color in (
                ("device_bounds", "E 입구 열기", gate_color),
                ("recovery_bounds", "E 하차대 복구", colors["edge"])):
            bounds = self.gate[key]
            self._rectangle(camera, bounds, color, filled=key == "device_bounds")
            if self.in_chamber and overlaps(player.get_hitbox(), bounds):
                if key == "device_bounds" and self.gate_open:
                    label = ("E 설치한 유물로 복귀" if travel.anchor is not None and travel.anchor is self.marked_anchor
                             else "왼쪽에서 하차대로 복구")
                self._label(camera, (bounds[0], self.gate["chamber_bounds"][3] + 25), label, color)
        if show_hitboxes:
            self._draw_planned_markers(camera, colors)
        if self.laser["implemented"]:
            phase, beam = self.laser_frame(now)
            color = colors[{"off": "platform", "warning": "door", "active": "laser"}[phase]]
            for bounds in beam:
                self._rectangle(camera, bounds, color, filled=phase == "active")
            _, bottom, right, top = self.laser["bounds"]
            height = self.laser["beam_height"]
            label = {"off": "레이저 꺼짐", "warning": "레이저 예고 ↑", "active": "레이저 발사 ↑"}[phase]
            for y in (bottom, top - height):
                self._rectangle(camera, (right, y, right + 2 * height, y + height), color)
                self._label(camera, (right + 30, y + 26), label, color)
        start, end = self.carriage.segments[0].start, self.carriage.segments[-1].end
        pico.draw_line(*map(round, camera.world_to_screen(*start)),
                       *map(round, camera.world_to_screen(*end)), *colors["edge"])
        x, y = self.carriage.position
        half_w, half_h = self.carriage.half_width, self.carriage.half_height
        self._rectangle(camera, (x - half_w, y - half_h, x + half_w, y + half_h), colors["edge"], filled=False)
        self.crossbow.draw(camera, self.height)
        if self.crossbow.aiming:
            for point in self.crossbow.trajectory(self.terrain, player.world_width, ground_y=player.ground_y):
                px, py = map(round, camera.world_to_screen(*point))
                pico.draw_rectangle(px - 1, py - 1, px + 1, py + 1, *colors["edge"], filled=True)
        bounds = self.section["checkpoint"]["bounds"]
        self._rectangle(camera, bounds, colors["checkpoint"], filled=False)
        label = "체크포인트 · 활성" if self.checkpoint_reached else "체크포인트"
        self._label(camera, (bounds[0], bounds[3] + 25), label, colors["checkpoint"])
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
        travel.draw_marks(player, camera, relic_center, now)
        if show_hitboxes:
            player.draw_hitbox(camera)
        if not self.crossbow.aiming and position is None and travel.anchor is None:
            if self.crossbow.can_aim(player):
                draw_mount_prompt(camera, self.crossbow.socket_position, now)
            elif self._near_dock(player) is not None:
                draw_mount_prompt(camera, (player.x, player.y + STANDING_HITBOX_HEIGHT), now)
        hint = "E 석궁 조준 · ↑↓ 각도 · X 발사 · E 유물 이동/회수   |   R 재시작"
        if player.y >= self.section["rail"]["start"][1] - STANDING_HITBOX_HEIGHT:
            hint = "E 레일 유물 장착 · 오른쪽을 보고 X 타격 · E 유물로 이동   |   정상 왼쪽 문"
        if self.arrival_reached and not self.gate_completed:
            hint = "하차대 표시에 E 유물 설치 · 왼쪽 아래에서 E 장치 작동 · E 유물 복귀"
        if self.gate_completed:
            hint = "왼쪽 입구로 · Space로 양쪽 벽을 번갈아 차고 윗틈으로"
        if self.door_reached:
            hint = "정상 문 도달 · 1단계 끝 (보스방과 엔딩은 아직 연결하지 않음)"
        self.font.draw(18, 23, hint, (218, 230, 237))
        return relic_center
