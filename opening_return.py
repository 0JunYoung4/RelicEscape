"""The final walk back through the opening cave."""

from copy import copy
from math import sin

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from game_sfx import SFX
from opening_cave import (BROKEN_TERRAIN, CAVE_FLOOR_SCREEN_Y, CAVE_ZOOM, END_WALL_X,
                          GROUND_Y, PIT_LEFT, SHAFT_FLOOR, WORLD_WIDTH)
from opening_return_art import BRIDGE_IMPACT, BRIDGE_LEFT, BRIDGE_RIGHT, BRIDGE_TOP, OpeningReturnArt
from player import STANDING_HITBOX_WIDTH, WORLD_MARGIN


TUNING = GAMEPLAY.opening_return
EMERGE_AGE = max(BRIDGE_IMPACT, TUNING.emerge_delay)
SETTLED_AGE = EMERGE_AGE + TUNING.emerge_duration
EMERGENCE_X = END_WALL_X - STANDING_HITBOX_WIDTH / 2 - 8
WAITING_POSE = (PIT_LEFT - STANDING_HITBOX_WIDTH / 2 - 8, GROUND_Y, 0)
BRIDGE_SLAB = (BRIDGE_LEFT, GROUND_Y, BRIDGE_RIGHT, BRIDGE_TOP)
BRIDGED_TERRAIN = (*BROKEN_TERRAIN, BRIDGE_SLAB)
SIGIL_IDLE_LIGHT = .25
SIGIL_QUAKE_LIGHT = .9


def _ease(progress):
    progress = max(0.0, min(1.0, progress))
    return progress * progress * (3 - 2 * progress)


class OpeningReturn:
    spawn_pose = (END_WALL_X - 125, BRIDGE_TOP, 0)

    def __init__(self, cave):
        self.cave = cave
        self.art = OpeningReturnArt()
        self._collapse_age = None

    @property
    def collapse_active(self):
        return self._collapse_age is not None

    @property
    def collapse_elapsed(self):
        return self._collapse_age if self.collapse_active else SETTLED_AGE

    def enter(self, player, camera):
        # Loading or restarting this room always resumes after the collapse.
        self._collapse_age = None
        player.world_left, player.world_width = 0, WORLD_WIDTH
        player.ground_y, player.terrain = SHAFT_FLOOR, BRIDGED_TERRAIN
        if not player.recover_at(*self.spawn_pose) or not player.grounded:
            raise ValueError("시작 동굴 귀환 지점은 바닥 위에 있어야 합니다.")
        player.facing = -1
        self.follow_camera(player, camera)

    def start_collapse(self, player, camera):
        self._collapse_age = -TUNING.pan_duration - TUNING.tremor_duration
        # While hidden, the player stays supported on the original left edge.
        player.ground_y, player.terrain = SHAFT_FLOOR, BROKEN_TERRAIN
        if not player.recover_at(*WAITING_POSE) or not player.grounded:
            raise ValueError("붕괴 대기 지점은 동굴 바닥 위에 있어야 합니다.")
        self.follow_camera(player, camera)

    def restore_pose(self, player, pose):
        x, y, crouch_time = pose
        if player.recover_at(x, y, crouch_time) and player.grounded:
            return True
        # Existing saves used the old slab's floor-level walking surface.
        return y == GROUND_Y and player.recover_at(x, BRIDGE_TOP, crouch_time) and player.grounded

    def follow_camera(self, player, camera, dt=None):
        camera.world_left, camera.world_width = 0, WORLD_WIDTH
        camera.zoom = CAVE_ZOOM
        camera.y = GROUND_Y - CAVE_FLOOR_SCREEN_Y / camera.zoom
        camera.transitioning = False
        camera.follow(player.x)
        if self.collapse_active and self._collapse_age < -TUNING.tremor_duration:
            slide = 1 + (self._collapse_age + TUNING.tremor_duration) / TUNING.pan_duration
            camera.x = max(camera.world_left, camera.x - TUNING.pan_distance * (1 - _ease(slide)))

    def _advance_collapse(self, player, camera, health, dt):
        previous = self._collapse_age
        elapsed = min(previous + dt, SETTLED_AGE)
        if previous < -TUNING.tremor_duration <= elapsed:
            SFX.play("opening_tremor")
        if previous < 0 <= elapsed:
            SFX.play("opening_quake")
        if previous < BRIDGE_IMPACT <= elapsed:
            player.terrain = BRIDGED_TERRAIN
            if not player.recover_at(player.x, BRIDGE_TOP, 0) or not player.grounded:
                raise ValueError("문양벽이 동굴의 구멍을 덮어야 합니다.")
        if previous < EMERGE_AGE <= elapsed:
            if not player.recover_at(EMERGENCE_X, BRIDGE_TOP, 0) or not player.grounded:
                raise ValueError("문양벽이 동굴의 구멍을 덮어야 합니다.")
        walking_time = elapsed - max(previous, EMERGE_AGE)
        if walking_time > 0:
            player.update(-1, False, walking_time)
            health.safe_pose = player.x, player.y, player.crouch_time
        self._collapse_age = elapsed if elapsed < SETTLED_AGE else None
        self.follow_camera(player, camera)

    def update(self, player, camera, dt, now, health, travel, *, pressed_keys, direction,
               running, crouching, jump_held, relic_view_held=False):
        if self.collapse_active:
            self._advance_collapse(player, camera, health, dt)
            return None
        if health.recovering(now):
            if health.return_to_safety(player, now):
                travel.reset()
                self.follow_camera(player, camera)
            return None

        use = pico.SDLK_e in pressed_keys and player.hurt_remaining <= 0
        destination = None
        if use:
            destination = travel.place_or_recall(player, now)
        elif pico.SDLK_q in pressed_keys and player.hurt_remaining <= 0:
            destination = travel.return_pose(now)
        if not travel.teleport(player, camera, destination, now, reclaim=use):
            player.update(direction, running, dt, jump_pressed=pico.SDLK_SPACE in pressed_keys,
                          jump_held=jump_held, crouch_held=crouching,
                          attack_pressed=pico.SDLK_x in pressed_keys)
        if player.grounded:
            health.safe_pose = (player.x, player.y, player.crouch_time)
            if direction < 0 and player.x <= WORLD_MARGIN:
                return "ending"

        self.follow_camera(player, camera)
        if relic_view_held and travel.anchor_position is not None:
            camera.follow(travel.anchor_position[0])
        return None

    def _collapse_view(self, camera, elapsed):
        if not -TUNING.tremor_duration < elapsed < EMERGE_AGE:
            return camera
        weight = (1 + elapsed / TUNING.tremor_duration if elapsed < 0
                  else 1 - elapsed / EMERGE_AGE)
        shake = TUNING.shake_pixels * weight / camera.zoom
        phase = elapsed + TUNING.tremor_duration
        view = copy(camera)
        view.x = camera._clamp_x(camera.x + shake * .5 * (sin(51 * phase) - 1))
        view.y = camera.y + shake * (.7 * sin(62 * phase) + .2 * sin(39 * phase))
        return view

    def draw(self, player, camera, health, travel, relic_image, now, *, show_hitboxes=False):
        from main import draw_relic, relic_screen_center, shade_stone_depth

        collapse_elapsed = self.collapse_elapsed
        camera = self._collapse_view(camera, collapse_elapsed)
        sigil_light = 0
        if collapse_elapsed < 0:
            buildup = _ease(1 + collapse_elapsed / TUNING.tremor_duration)
            sigil_light = SIGIL_IDLE_LIGHT + (SIGIL_QUAKE_LIGHT - SIGIL_IDLE_LIGHT) * buildup
        self.cave.draw(camera, show_hitboxes=show_hitboxes, elapsed=now, sigil_light=sigil_light,
                       expose_return_pit=True)
        _, floor_y = camera.world_to_screen(0, GROUND_Y)
        shade_stone_depth(0, self.cave.width, self.cave.height - round(floor_y), self.cave.height)
        self.art.draw_gate(camera, collapse_elapsed)
        relic_center = None
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
        if collapse_elapsed >= EMERGE_AGE:
            if not travel.effect.draw(player, camera, now, None):
                options = health.player_draw_options(now)
                if self.collapse_active:
                    emerged = (collapse_elapsed - EMERGE_AGE) * 3 / TUNING.emerge_duration
                    options["opacity"] *= _ease(emerged)
                player.draw(camera, **options)
            health.draw_hit(camera, now)
        travel.draw_marks(player, camera, relic_center, now)
        self.cave.draw_foreground(camera)
        self.art.draw_rubble(camera, collapse_elapsed)
        if show_hitboxes:
            if BRIDGE_SLAB in player.terrain:
                left, bottom = map(round, camera.world_to_screen(*BRIDGE_SLAB[:2]))
                right, top = map(round, camera.world_to_screen(*BRIDGE_SLAB[2:]))
                pico.draw_rectangle(left, bottom, right, top, 108, 160, 176)
            if collapse_elapsed >= EMERGE_AGE:
                player.draw_hitbox(camera)
        return relic_center
