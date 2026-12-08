"""The final walk back through the opening cave."""

from copy import copy
from math import sin

from pico2d import pico2d as pico

from game_config import GAMEPLAY
from game_sfx import SFX
from opening_cave import CAVE_FLOOR_SCREEN_Y, CAVE_ZOOM, END_WALL_X, GROUND_Y, TERRAIN, WORLD_WIDTH
from player import STANDING_HITBOX_WIDTH, WORLD_MARGIN


TUNING = GAMEPLAY.opening_return
SETTLED_AGE = TUNING.emerge_delay + TUNING.emerge_duration
EMERGENCE_X = END_WALL_X - STANDING_HITBOX_WIDTH / 2 - 8
SIGIL_IDLE_LIGHT = .25
SIGIL_QUAKE_LIGHT = .9


def _ease(progress):
    progress = max(0.0, min(1.0, progress))
    return progress * progress * (3 - 2 * progress)


class OpeningReturn:
    spawn_pose = (END_WALL_X - 125, GROUND_Y, 0)

    def __init__(self, cave):
        from opening_return_art import OpeningReturnArt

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
        player.ground_y, player.terrain = GROUND_Y, TERRAIN
        if not player.recover_at(*self.spawn_pose) or not player.grounded:
            raise ValueError("시작 동굴 귀환 지점은 바닥 위에 있어야 합니다.")
        player.facing = -1
        self.follow_camera(player, camera)

    def start_collapse(self, player, camera):
        self._collapse_age = -TUNING.pan_duration - TUNING.tremor_duration
        self.follow_camera(player, camera)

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
        if previous < TUNING.emerge_delay <= elapsed:
            player.recover_at(EMERGENCE_X, GROUND_Y, 0)
        walking_time = elapsed - max(previous, TUNING.emerge_delay)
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
        if not -TUNING.tremor_duration < elapsed < TUNING.emerge_delay:
            return camera
        weight = (1 + elapsed / TUNING.tremor_duration if elapsed < 0
                  else 1 - elapsed / TUNING.emerge_delay)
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
        self.cave.draw(camera, show_hitboxes=show_hitboxes, elapsed=now, sigil_light=sigil_light)
        _, floor_y = camera.world_to_screen(0, GROUND_Y)
        shade_stone_depth(0, self.cave.width, self.cave.height - round(floor_y), self.cave.height)
        self.art.draw_gate(camera, collapse_elapsed)
        relic_center = None
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
        if collapse_elapsed >= TUNING.emerge_delay:
            if not travel.effect.draw(player, camera, now, None):
                options = health.player_draw_options(now)
                if self.collapse_active:
                    emerged = (collapse_elapsed - TUNING.emerge_delay) * 3 / TUNING.emerge_duration
                    options["opacity"] *= _ease(emerged)
                player.draw(camera, **options)
            health.draw_hit(camera, now)
        travel.draw_marks(player, camera, relic_center, now)
        self.cave.draw_foreground(camera)
        self.art.draw_rubble(camera, collapse_elapsed)
        if show_hitboxes and collapse_elapsed >= TUNING.emerge_delay:
            player.draw_hitbox(camera)
        return relic_center
