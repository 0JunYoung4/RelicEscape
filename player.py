"""Player movement, jumping, crouching, and the approved character artwork."""

import json
from bisect import bisect_right
from ctypes import byref, c_ubyte
from itertools import accumulate
from math import cos, sin, sqrt
from pathlib import Path

from pico2d import draw_rectangle, load_image
from pico2d import pico2d as pico

from game_config import GAMEPLAY
from footsteps import StoneFootsteps, crossed_contact
from game_sfx import SFX
from enemy_hit_feedback import draw_flash, register_flash_source
from slash_effect import SLASH_DURATION, draw_slash, forward_slash_bounds


ASSET_ROOT = Path(__file__).resolve().parent / "assets"
IDLE_FLOURISH_DELAY = GAMEPLAY.player.idle_flourish_delay
WALK_SPEED = GAMEPLAY.player.walk_speed
RUN_SPEED = GAMEPLAY.player.run_speed
CROUCH_SPEED = GAMEPLAY.player.crouch_speed
CROUCH_DURATION = GAMEPLAY.player.crouch_duration
WORLD_MARGIN = 64
JUMP_SPEED = GAMEPLAY.player.jump_speed
GRAVITY = GAMEPLAY.player.gravity
MEDIUM_JUMP_HOLD = GAMEPLAY.player.medium_jump_hold
LONG_JUMP_HOLD = GAMEPLAY.player.long_jump_hold
SHORT_JUMP_HEIGHT = GAMEPLAY.player.short_jump_height
MEDIUM_JUMP_HEIGHT = GAMEPLAY.player.medium_jump_height
TAKEOFF_FRAME_DURATION = GAMEPLAY.player.takeoff_frame_duration
LAND_DURATION = GAMEPLAY.player.land_duration
JUMP_BUFFER_DURATION = GAMEPLAY.player.jump_buffer_duration
ATTACK_BUFFER_WINDOW = GAMEPLAY.player.attack_buffer_window
ATTACK_RECOVERY_DURATION = GAMEPLAY.player.attack_recovery_duration
STANDING_HITBOX_WIDTH = GAMEPLAY.player.standing_hitbox_width
STANDING_HITBOX_HEIGHT = GAMEPLAY.player.standing_hitbox_height
STARTING_ATTACK_POWER = GAMEPLAY.player.starting_attack_power
ATTACK_RECOIL_SPEED = GAMEPLAY.player.attack_recoil_speed
ATTACK_RECOIL_DURATION = GAMEPLAY.player.attack_recoil_duration
ATTACK_RECOIL_GROUND_FRICTION = GAMEPLAY.player.attack_recoil_ground_friction
CROUCH_HITBOX_WIDTH = GAMEPLAY.player.crouch_hitbox_width
CROUCH_HITBOX_HEIGHT = GAMEPLAY.player.crouch_hitbox_height
WALL_SLIDE_SPEED = GAMEPLAY.player.wall_slide_speed
WALL_JUMP_SPEED_X = GAMEPLAY.player.wall_jump_speed_x
WALL_JUMP_SPEED_Y = GAMEPLAY.player.wall_jump_speed_y
WALL_JUMP_PUSH_TIME = GAMEPLAY.player.wall_jump_push_time
CONTACT_EPSILON = 0.000001
HURT = GAMEPLAY.player_hit


class Animation:
    def __init__(self, image_path, frames, foot_anchor, scale, fps, frame_durations_ms=()):
        self.image = load_image(str(image_path))
        register_flash_source(self.image, image_path)
        self.frames = frames
        self.foot_anchor = foot_anchor
        self.scale = scale
        self.fps = fps
        self.frame_ends_ms = tuple(accumulate(frame_durations_ms))
        self.duration = len(frames) / fps if fps else float("inf")
        if self.frame_ends_ms:
            self.duration = self.frame_ends_ms[-1] / 1000

    def frame_at(self, elapsed):
        if self.frame_ends_ms:
            return min(bisect_right(self.frame_ends_ms, elapsed * 1000), len(self.frames) - 1)
        return int(elapsed * self.fps) % len(self.frames)

    def draw(
        self, x, y, facing, elapsed, camera, frame_index=None, *, tint=None, flash=0,
        opacity=1, rotation=0,
    ):
        if frame_index is None:
            frame_index = self.frame_at(elapsed)
        frame = self.frames[frame_index]
        width, height = frame["width"], frame["height"]
        anchor_x, anchor_y = frame.get("foot_anchor", self.foot_anchor)
        # Anchor ground contact or the projected foot position of an airborne pose.
        offset_x = facing * (width / 2 - anchor_x) * self.scale
        offset_y = (anchor_y - height / 2) * self.scale
        center_x = x + offset_x * cos(rotation) - offset_y * sin(rotation)
        center_y = y + offset_x * sin(rotation) + offset_y * cos(rotation)
        screen_x, screen_y = camera.world_to_screen(center_x, center_y)
        display_scale = self.scale * camera.zoom
        # Asset metadata uses top-left coordinates; pico2D clips from bottom-left.
        if tint is not None:
            pico.SDL_SetTextureColorMod(self.image.texture, *tint)
        opacity = min(1.0, max(0.0, opacity))
        original_alpha = c_ubyte(255)
        if opacity != 1 or flash > 0:
            pico.SDL_GetTextureAlphaMod(self.image.texture, byref(original_alpha))
        if opacity != 1:
            pico.SDL_SetTextureAlphaMod(self.image.texture, round(original_alpha.value * opacity))
        try:
            self.image.clip_composite_draw(
                frame["x"], self.image.h - frame["y"] - height,
                width, height, rotation, "h" if facing < 0 else "",
                screen_x, screen_y, width * display_scale, height * display_scale,
            )
        finally:
            if tint is not None:
                pico.SDL_SetTextureColorMod(self.image.texture, 255, 255, 255)
            if opacity != 1:
                pico.SDL_SetTextureAlphaMod(self.image.texture, original_alpha.value)
        draw_flash(self.image, "clip_composite_draw", (
            frame["x"], self.image.h - frame["y"] - height,
            width, height, rotation, "h" if facing < 0 else "",
            screen_x, screen_y, width * display_scale, height * display_scale,
        ), flash * opacity * original_alpha.value / 255)


class Player:
    def __init__(self, x, ground_y, world_width, terrain=(), *, spawn_y=None):
        self.x = x
        self.y = ground_y if spawn_y is None else spawn_y
        self.ground_y = ground_y
        self.vertical_speed = 0.0
        self.world_left = 0
        self.world_width = world_width
        self.facing = 1
        self.state = "idle"
        self.animation_time = 0.0
        self.attack_time = None
        self.attack_cooldown_remaining = 0.0
        self.buffered_attack_down = None
        self.attack_animation_key = "attack"
        self.attack_facing = self.facing
        self.attack_power = STARTING_ATTACK_POWER
        self.swing_id = 0
        self._last_audible_hit = None
        self.recoil_swing = None
        self.recoil_remaining = 0.0
        self.recoil_direction = 0
        self.recoil_strength = 1.0
        self.slash_starts = {}
        self.footsteps = StoneFootsteps()
        self.walk_foot_contacts = ()
        self.slash = None
        self.crouch_time = 0.0
        self.look_down_held = False
        self.terrain = tuple(terrain)
        self.grounded = self._has_support()
        self.wall_direction = 0
        self.jump_buffer_remaining = 0.0
        self.jump_origin_y = None
        self.wall_jump_remaining = 0.0
        self.wall_jump_speed = 0.0
        self.hurt_remaining = 0.0
        self.hurt_direction = 0

        # Use the approved source directly, rather than the old 64x64 export.
        idle_frame = {"x": 472, "y": 202, "width": 355, "height": 1011}
        self.animations = {
            "idle": Animation(
                ASSET_ROOT / "concepts/player-sd-idle-right-source-v3.png",
                [idle_frame], (178, 1011), 140 / 1011, 0,
            ),
        }
        for state, filename, scale in (
            ("idle_sword_dust", "idle-sword-dust-right-draft-v3", 140 / 288),
            ("walk", "walk-right-v1", 1.5),
            ("run", "run-right-v1", 0.5),
            ("jump", "jump-right-draft-v1", 140 / 388),
            ("crouch", "crouch-right-fast-v1", 140 / 411),
            ("crawl", "crawl-right-draft-v2", 0.29),
            ("wall_slide", "wall-slide-right-draft-v4", 140 / 665),
            ("attack", "attack-sweep-right-v2", 140 / 578),
            ("air_attack", "air-attack-right-draft-v3", 140 / 582),
            ("air_down_attack", "air-down-attack-right-draft-v4", 140 / 620),
        ):
            metadata_path = ASSET_ROOT / "sprites/player" / f"{filename}.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.animations[state] = Animation(
                metadata_path.parent / metadata["image"], metadata["frames"],
                metadata["foot_anchor"], scale, metadata["fps"],
                metadata.get("frame_durations_ms", ()),
            )
            if state == "walk":
                self.walk_foot_contacts = tuple(
                    frame / metadata["fps"] for frame in metadata.get("footstep_frames", ())
                )
            if "look_down_image" in metadata:
                self.animations["jump_look_down"] = Animation(
                    metadata_path.parent / metadata["look_down_image"], metadata["frames"],
                    metadata["foot_anchor"], scale, metadata["fps"],
                )
            if "slash_frame" in metadata:
                windup = metadata["frame_durations_ms"][:metadata["slash_frame"]]
                self.slash_starts[state] = sum(windup) / 1000

    def update(
        self, direction, running, delta_time, jump_pressed=False, crouch_held=False,
        *, attack_pressed=False, jump_held=True,
    ):
        if self.hurt_remaining > 0:
            hurt_dt = min(max(0.0, delta_time), self.hurt_remaining)
            self._advance_hurt(hurt_dt)
            if delta_time > hurt_dt:
                self.update(
                    direction, running, delta_time - hurt_dt, crouch_held=crouch_held,
                    jump_held=jump_held,
                )
            return
        self.attack_cooldown_remaining = max(0.0, self.attack_cooldown_remaining - delta_time)
        next_state = "idle"
        previous_x = self.x
        walking_before = self.animation_time if self.state == "walk" else None
        recoiling = self.recoil_remaining > 0
        self.look_down_held = crouch_held
        attack_down = crouch_held
        self.grounded = self.vertical_speed <= 0 and self._has_support()
        self.wall_direction = 0 if self.grounded else self._touching_wall()

        if self.slash is not None:
            age, facing, attack_key = self.slash
            age += delta_time
            self.slash = (age, facing, attack_key) if age < SLASH_DURATION else None

        if self.attack_time is not None:
            attack = self.animations[self.attack_animation_key]
            previous_attack_time = self.attack_time
            self.attack_time += delta_time
            slash_start = self.slash_starts.get(self.attack_animation_key)
            if slash_start is not None and previous_attack_time < slash_start <= self.attack_time:
                slash_age = self.attack_time - slash_start
                if slash_age < SLASH_DURATION:
                    self.swing_id += 1
                    SFX.play("sword_swing")
                    self.slash = (slash_age, self.attack_facing, self.attack_animation_key)
            if self.attack_time >= attack.duration:
                self.attack_time = None
            else:
                if attack_pressed and attack.duration - self.attack_time <= ATTACK_BUFFER_WINDOW:
                    self.buffered_attack_down = attack_down
                attack_pressed = False

        if self.attack_time is None:
            if self.attack_cooldown_remaining > CONTACT_EPSILON:
                if attack_pressed and self.attack_cooldown_remaining <= ATTACK_BUFFER_WINDOW:
                    self.buffered_attack_down = attack_down
                attack_pressed = False
            else:
                if not attack_pressed and self.buffered_attack_down is not None:
                    attack_pressed = True
                    attack_down = self.buffered_attack_down
                self.buffered_attack_down = None

        if jump_pressed:
            self.jump_buffer_remaining = JUMP_BUFFER_DURATION

        if self.jump_buffer_remaining > 0:
            if self.grounded:
                self._start_jump()
            elif jump_pressed and self.wall_direction:
                self.wall_jump_speed = -self.wall_direction * WALL_JUMP_SPEED_X
                self.wall_jump_remaining = WALL_JUMP_PUSH_TIME
                self.facing = -self.wall_direction
                self._start_jump(from_wall=True)
        self.jump_buffer_remaining = max(0.0, self.jump_buffer_remaining - delta_time)

        crouching = self.state not in ("jump", "land", "wall_slide") and (crouch_held or self.crouch_time > 0)
        speed = CROUCH_SPEED if crouching else (RUN_SPEED if running else WALK_SPEED)
        horizontal_delta = direction * speed * delta_time
        if direction:
            self.facing = direction
            next_state = "run" if running else "walk"
        if self.wall_jump_remaining > 0:
            push_time = min(delta_time, self.wall_jump_remaining)
            horizontal_delta = self.wall_jump_speed * push_time + direction * speed * (delta_time - push_time)
            self.wall_jump_remaining = max(0.0, self.wall_jump_remaining - delta_time)
            self.facing = 1 if self.wall_jump_speed > 0 else -1
        if self.recoil_remaining > 0:
            # One impact velocity, with stronger deceleration while touching the ground.
            # Keeping the same remaining velocity avoids a fresh impulse on landing.
            friction = ATTACK_RECOIL_GROUND_FRICTION if self.grounded else 1.0
            push_time = min(delta_time, self.recoil_remaining / friction)
            distance = (ATTACK_RECOIL_SPEED * self.recoil_strength * push_time
                        * (self.recoil_remaining - friction * push_time / 2) / ATTACK_RECOIL_DURATION)
            horizontal_delta = self.recoil_direction * distance + direction * speed * (delta_time - push_time)
            self.recoil_remaining = max(0.0, self.recoil_remaining - friction * delta_time)
        recoil_x = self.x
        self._move_horizontal(horizontal_delta)
        if self.recoil_remaining > 0 and abs(self.x - recoil_x - horizontal_delta) > CONTACT_EPSILON:
            self.recoil_remaining = 0.0
        self.grounded = self.vertical_speed <= 0 and self._has_support()
        self.wall_direction = 0 if self.grounded else self._touching_wall()
        if (
            attack_pressed and self.crouch_time == 0 and self.state != "wall_slide"
            and not (self.grounded and crouch_held)
        ):
            # Keep the swing pose and direction fixed while movement and gravity continue.
            self.attack_time = 0.0
            if self.grounded:
                self.attack_animation_key = "attack"
            else:
                self.attack_animation_key = "air_down_attack" if attack_down else "air_attack"
            self.attack_cooldown_remaining = self.animations[self.attack_animation_key].duration + ATTACK_RECOVERY_DURATION
            self.attack_facing = self.facing

        if not self.grounded and self.state not in ("jump", "wall_slide"):
            # Walking off a platform begins falling immediately, without jump anticipation.
            self.state = "jump"
            self.animation_time = TAKEOFF_FRAME_DURATION
        if self.state in ("jump", "wall_slide"):
            self._advance_air(delta_time, direction, jump_held)
            if self.state == "wall_slide":
                self.attack_time = None
                self.buffered_attack_down = None
            return

        if self.state == "land":
            self.animation_time += delta_time
            if self.animation_time < LAND_DURATION:
                return

        # Preserve transition progress when the key is released or pressed again.
        previous_crouch_time = self.crouch_time
        self.crouch_time = max(0.0, min(
            CROUCH_DURATION, self.crouch_time + (delta_time if crouch_held else -delta_time),
        ))
        if self._overlaps_terrain():
            self.crouch_time = previous_crouch_time
        if crouch_held or self.crouch_time > 0:
            self.attack_time = None
            self.buffered_attack_down = None
            # Keep the transition/hold pose unless the body is fully lowered and moving.
            next_crouch_state = "crouch"
            if crouch_held and self.crouch_time >= CROUCH_DURATION and self.x != previous_x:
                next_crouch_state = "crawl"
            if self.state != next_crouch_state:
                self.animation_time = 0.0
            elif next_crouch_state == "crawl":
                self.animation_time += delta_time
            self.state = next_crouch_state
            return

        if self.state != next_state or (next_state == "idle" and self.attack_time is not None):
            self.state = next_state
            self.animation_time = 0.0
        else:
            self.animation_time += delta_time

        if (self.state == "walk" and self.grounded and direction * (self.x - previous_x) > CONTACT_EPSILON
                and not recoiling and self.attack_time is None
                and crossed_contact(walking_before, self.animation_time,
                                    self.animations["walk"].duration, self.walk_foot_contacts)):
            self.footsteps.play()

        if self.state == "idle":
            idle_cycle = IDLE_FLOURISH_DELAY + self.animations["idle_sword_dust"].duration
            if self.animation_time >= idle_cycle:
                self.animation_time = 0.0

    def take_hit(self, direction):
        """Interrupt combat and give the body a brief collision-aware damage recoil."""
        self.hurt_direction = 1 if direction > 0 else -1
        self.facing = -self.hurt_direction
        self.attack_time = None
        self.attack_cooldown_remaining = 0.0
        self.buffered_attack_down = None
        self.slash = None
        self.recoil_remaining = 0.0
        self.recoil_direction = 0
        self.wall_jump_remaining = 0.0
        self.wall_jump_speed = 0.0
        self.wall_direction = 0
        self.jump_buffer_remaining = 0.0
        self.jump_origin_y = None
        self.look_down_held = False
        self._try_stand()
        self.vertical_speed = HURT.lift_speed
        self.grounded = False
        self.state = "hurt"
        self.animation_time = 0.0
        self.hurt_remaining = HURT.hurt_duration

    def _advance_hurt(self, delta_time):
        elapsed = HURT.hurt_duration - self.hurt_remaining
        push_time = min(delta_time, max(0.0, HURT.knockback_duration - elapsed))
        distance = HURT.knockback_speed * push_time * (
            1 - (elapsed + push_time / 2) / HURT.knockback_duration
        )
        self._move_horizontal(self.hurt_direction * distance)
        self._try_stand()
        # Split the trajectory at its apex, so a long frame still sees a low ceiling.
        ascending_time = min(delta_time, max(0.0, self.vertical_speed / GRAVITY))
        for step in (ascending_time, delta_time - ascending_time):
            if step <= 0:
                continue
            distance = self.vertical_speed * step - GRAVITY * step ** 2 / 2
            self.vertical_speed -= GRAVITY * step
            self._move_vertical(distance)
        self.animation_time += delta_time
        self.hurt_remaining = max(0.0, self.hurt_remaining - delta_time)
        if self.hurt_remaining <= CONTACT_EPSILON:
            self.hurt_remaining = 0.0
            self.grounded = self.vertical_speed <= 0 and self._has_support()
            self.wall_direction = 0 if self.grounded else self._touching_wall()
            self.state = ("crouch" if self.crouch_time > 0 else "idle") if self.grounded else "jump"
            self.animation_time = 0.0 if self.grounded else TAKEOFF_FRAME_DURATION

    def play_confirmed_hit(self):
        if self._last_audible_hit != self.swing_id:
            self._last_audible_hit = self.swing_id
            SFX.play("monster_hit")

    def recoil_from_hit(self, facing, swing_id, *, strength=1.0):
        if self.hurt_remaining > 0:
            return
        if self.recoil_swing == swing_id:
            # A shield can strengthen this swing's active impact without restarting it.
            if self.recoil_remaining > 0 and strength > self.recoil_strength:
                self.recoil_strength = strength
                self.recoil_direction = -facing
            return
        self.recoil_swing = swing_id
        self.recoil_direction = -facing
        self.recoil_remaining = ATTACK_RECOIL_DURATION
        self.recoil_strength = strength

    def teleport_to(self, x, y, crouch_time):
        previous_pose = self.x, self.y, self.crouch_time
        self.x, self.y, self.crouch_time = x, y, crouch_time
        if self._overlaps_terrain():
            self.x, self.y, self.crouch_time = previous_pose
            return False

        self.vertical_speed = 0.0
        self.wall_jump_speed = 0.0
        self.wall_jump_remaining = 0.0
        self.recoil_remaining = 0.0
        self.recoil_direction = 0
        self.hurt_remaining = 0.0
        self.hurt_direction = 0
        self.jump_buffer_remaining = 0.0
        self.jump_origin_y = None
        self.grounded = self._has_support()
        self.wall_direction = 0 if self.grounded else self._touching_wall()
        if self.grounded:
            self.state = "crouch" if self.crouch_time > 0 else "idle"
            self.animation_time = 0.0
        else:
            self.state = "jump"
            self.animation_time = TAKEOFF_FRAME_DURATION
        return True

    def recover_at(self, x, y, crouch_time):
        if not self.teleport_to(x, y, crouch_time):
            return False
        self.attack_time = None
        self.attack_cooldown_remaining = 0.0
        self.buffered_attack_down = None
        self.slash = None
        self.look_down_held = False
        return True

    def _has_support(self):
        left, bottom, right, _ = self.get_hitbox()
        if abs(bottom - self.ground_y) <= CONTACT_EPSILON:
            return True
        return any(
            abs(bottom - top) <= CONTACT_EPSILON
            and right > x1 + CONTACT_EPSILON and left < x2 - CONTACT_EPSILON
            for x1, _, x2, top in self.terrain
        )

    def _touching_wall(self):
        left, bottom, right, top = self.get_hitbox()
        for x1, y1, x2, y2 in self.terrain:
            if bottom >= y2 - CONTACT_EPSILON or top <= y1 + CONTACT_EPSILON:
                continue
            if abs(right - x1) <= CONTACT_EPSILON:
                return 1
            if abs(left - x2) <= CONTACT_EPSILON:
                return -1
        return 0

    def _overlaps_terrain(self):
        left, bottom, right, top = self.get_hitbox()
        return any(
            left < x2 - CONTACT_EPSILON and right > x1 + CONTACT_EPSILON
            and bottom < y2 - CONTACT_EPSILON and top > y1 + CONTACT_EPSILON
            for x1, y1, x2, y2 in self.terrain
        )

    def _can_wall_slide(self, direction):
        if self.crouch_time > 0 or not direction or self.wall_direction != direction:
            return False
        left, bottom, right, _ = self.get_hitbox()
        # The raised hand and the lower foot both need solid wall behind them.
        return any(
            bottom >= y1 - CONTACT_EPSILON
            and bottom + STANDING_HITBOX_HEIGHT <= y2 + CONTACT_EPSILON
            and abs((right - x1) if direction > 0 else (left - x2)) <= CONTACT_EPSILON
            for x1, y1, x2, y2 in self.terrain
        )

    def _move_horizontal(self, distance):
        left, bottom, right, top = self.get_hitbox()
        for x1, y1, x2, y2 in self.terrain:
            if bottom >= y2 - CONTACT_EPSILON or top <= y1 + CONTACT_EPSILON:
                continue
            # Check crossed faces, not just final overlap, to avoid tunneling.
            if distance > 0 and right <= x1 + CONTACT_EPSILON and right + distance >= x1:
                distance = min(distance, x1 - right)
            elif distance < 0 and left >= x2 - CONTACT_EPSILON and left + distance <= x2:
                distance = max(distance, x2 - left)
        self.x = max(self.world_left + WORLD_MARGIN, min(self.world_width - WORLD_MARGIN, self.x + distance))

    def _move_vertical(self, distance):
        left, bottom, right, top = self.get_hitbox()
        landed = False
        if distance <= 0:
            destination = self.y + distance
            if destination <= self.ground_y:
                destination = self.ground_y
                landed = True
            for x1, _, x2, y2 in self.terrain:
                if right <= x1 + CONTACT_EPSILON or left >= x2 - CONTACT_EPSILON:
                    continue
                if bottom >= y2 - CONTACT_EPSILON and self.y + distance <= y2:
                    destination = max(destination, y2)
                    landed = True
            self.y = destination
            if landed:
                self.vertical_speed = 0.0
        else:
            for x1, y1, x2, _ in self.terrain:
                if right <= x1 + CONTACT_EPSILON or left >= x2 - CONTACT_EPSILON:
                    continue
                if top <= y1 + CONTACT_EPSILON and top + distance >= y1:
                    distance = min(distance, y1 - top)
                    self.vertical_speed = 0.0
            self.y += distance
        self.grounded = landed
        return landed

    def _start_jump(self, *, from_wall=False):
        if from_wall:
            self.recoil_remaining = 0.0
            self.recoil_direction = 0
        if self.crouch_time > 0:
            self._try_stand()
        self.state = "jump"
        self.animation_time = 0.0
        self.vertical_speed = WALL_JUMP_SPEED_Y if from_wall else JUMP_SPEED
        self.jump_origin_y = None if from_wall else self.y
        self.grounded = False
        self.jump_buffer_remaining = 0.0

    def _try_stand(self):
        previous_crouch_time = self.crouch_time
        self.crouch_time = 0.0
        if self._overlaps_terrain():
            self.crouch_time = previous_crouch_time

    def _advance_air(self, delta_time, direction, jump_held):
        if self.crouch_time > 0:
            self._try_stand()
            self.wall_direction = 0 if self.grounded else self._touching_wall()
        if self.jump_origin_y is not None:
            if self.vertical_speed <= 0 or self.animation_time >= LONG_JUMP_HOLD:
                self.jump_origin_y = None
            elif not jump_held:
                # Match the chosen apex even when Space is released later within the same tier.
                height = SHORT_JUMP_HEIGHT if self.animation_time < MEDIUM_JUMP_HOLD else MEDIUM_JUMP_HEIGHT
                remaining_height = max(0.0, self.jump_origin_y + height - self.y)
                self.vertical_speed = min(self.vertical_speed, sqrt(2 * GRAVITY * remaining_height))
                self.jump_origin_y = None
        self.animation_time += delta_time
        if delta_time <= 0:
            return

        sliding = self._can_wall_slide(direction) and self.vertical_speed <= 0
        if sliding:
            self.vertical_speed = max(self.vertical_speed, -WALL_SLIDE_SPEED)
            acceleration_time = min(delta_time, (self.vertical_speed + WALL_SLIDE_SPEED) / GRAVITY)
            distance = self.vertical_speed * acceleration_time - 0.5 * GRAVITY * acceleration_time ** 2
            distance -= WALL_SLIDE_SPEED * (delta_time - acceleration_time)
            self.vertical_speed = max(-WALL_SLIDE_SPEED, self.vertical_speed - GRAVITY * delta_time)
        else:
            distance = self.vertical_speed * delta_time - 0.5 * GRAVITY * delta_time ** 2
            self.vertical_speed -= GRAVITY * delta_time
        if self._move_vertical(distance):
            self.wall_direction = 0
            self.wall_jump_remaining = 0.0
            if self.jump_buffer_remaining > 0:
                self._start_jump()
            else:
                self.state = "land"
                self.animation_time = 0.0
                self.jump_buffer_remaining = 0.0
            return
        self.wall_direction = self._touching_wall()
        if self._can_wall_slide(direction) and self.vertical_speed <= 0:
            if self.state != "wall_slide":
                self.animation_time = 0.0
            self.state = "wall_slide"
            self.vertical_speed = max(self.vertical_speed, -WALL_SLIDE_SPEED)
            self.facing = self.wall_direction
        else:
            if self.state == "wall_slide":
                # Leaving the wall resumes falling, without ground takeoff frames.
                self.animation_time = TAKEOFF_FRAME_DURATION
            self.state = "jump"

    def get_jump_frame(self):
        if self.state == "land":
            return 6 if self.animation_time < 0.08 else 7
        if self.animation_time < TAKEOFF_FRAME_DURATION:
            return 1
        if self.vertical_speed > JUMP_SPEED * 0.25:
            return 2
        if self.vertical_speed > -JUMP_SPEED * 0.15:
            return 3
        if self.vertical_speed > -JUMP_SPEED * 0.65:
            return 4
        return 5

    def get_wall_slide_frame(self):
        animation = self.animations["wall_slide"]
        return min(len(animation.frames) - 1, int(self.animation_time * animation.fps))

    def get_crouch_frame(self):
        last_frame = len(self.animations["crouch"].frames) - 1
        return min(last_frame, int(self.crouch_time / CROUCH_DURATION * last_frame))

    def get_hitbox(self):
        # Use body dimensions, independent of the weapon and animation frame.
        crouch_ratio = self.crouch_time / CROUCH_DURATION
        width = STANDING_HITBOX_WIDTH + (CROUCH_HITBOX_WIDTH - STANDING_HITBOX_WIDTH) * crouch_ratio
        height = STANDING_HITBOX_HEIGHT + (CROUCH_HITBOX_HEIGHT - STANDING_HITBOX_HEIGHT) * crouch_ratio
        return self.x - width / 2, self.y, self.x + width / 2, self.y + height

    def get_attack_hitbox(self):
        if self.attack_time is None or self.attack_animation_key not in ("attack", "air_attack"):
            return None
        slash_start = self.slash_starts.get(self.attack_animation_key)
        if slash_start is None or self.attack_time < slash_start:
            return None
        return forward_slash_bounds(self.x, self.y, self.attack_facing)

    def draw_hitbox(self, camera):
        left, bottom, right, top = self.get_hitbox()
        screen_left, screen_bottom = camera.world_to_screen(left, bottom)
        screen_right, screen_top = camera.world_to_screen(right, top)
        draw_rectangle(screen_left, screen_bottom, screen_right, screen_top, 255, 96, 80)

        attack_hitbox = self.get_attack_hitbox()
        if attack_hitbox is not None:
            left, bottom, right, top = attack_hitbox
            draw_rectangle(
                *camera.world_to_screen(left, bottom), *camera.world_to_screen(right, top),
                90, 210, 255,
            )

    def draw(self, camera, *, show_body=True, tint=None, flash=0, opacity=1):
        if self.slash is not None:
            age, facing, attack_key = self.slash
            draw_slash(
                self.x, self.y, facing, age, camera,
                downward=attack_key == "air_down_attack",
            )
        if show_body:
            self.draw_body(camera, tint=tint, flash=flash, opacity=opacity)

    def draw_body(self, camera, *, tint=None, flash=0, opacity=1):
        draw_options = {} if tint is None else {"tint": tint}
        if flash:
            draw_options["flash"] = flash
        if opacity != 1:
            draw_options["opacity"] = opacity
        if self.hurt_remaining > 0:
            remaining_ratio = self.hurt_remaining / HURT.hurt_duration
            if self.crouch_time > 0:
                animation, frame_index = self.animations["crouch"], self.get_crouch_frame()
            else:
                # The tucked limbs read as a recoil pose; rotate around the virtual foot.
                animation, frame_index = self.animations["jump"], 3 if remaining_ratio > .45 else 5
            animation.draw(
                self.x, self.y, self.facing, self.animation_time, camera, frame_index,
                rotation=-self.hurt_direction * HURT.tilt_radians * remaining_ratio ** 2,
                **draw_options,
            )
            return
        if self.attack_time is not None:
            attack = self.animations[self.attack_animation_key]
            frame_index = attack.frame_at(self.attack_time)
            if self.state == "idle" or not attack.frames[frame_index].get("movement_pose"):
                attack.draw(
                    self.x, self.y, self.attack_facing, self.attack_time, camera, frame_index, **draw_options,
                )
                return

        jumping = self.state in ("jump", "land")
        animation = self.animations["jump" if jumping else self.state]
        elapsed = self.animation_time
        if self.state == "idle" and elapsed >= IDLE_FLOURISH_DELAY:
            animation = self.animations["idle_sword_dust"]
            elapsed -= IDLE_FLOURISH_DELAY
        frame_index = self.get_jump_frame() if jumping else None
        if self.state == "jump" and (self.look_down_held or self.vertical_speed < 0):
            animation = self.animations.get("jump_look_down", animation)
        if self.state == "wall_slide":
            frame_index = self.get_wall_slide_frame()
        elif self.state == "crouch" or (self.state == "land" and self.crouch_time > 0):
            animation = self.animations["crouch"]
            frame_index = self.get_crouch_frame()
        facing = self.facing if self.attack_time is None else self.attack_facing
        animation.draw(
            self.x, self.y, facing, elapsed, camera,
            frame_index, **draw_options,
        )
