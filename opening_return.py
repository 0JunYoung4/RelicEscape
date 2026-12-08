"""The final walk back through the opening cave."""

from pico2d import pico2d as pico

from opening_cave import CAVE_FLOOR_SCREEN_Y, CAVE_ZOOM, END_WALL_X, GROUND_Y, TERRAIN, WORLD_WIDTH
from player import WORLD_MARGIN


class OpeningReturn:
    spawn_pose = (END_WALL_X - 125, GROUND_Y, 0)

    def __init__(self, cave):
        self.cave = cave

    def enter(self, player, camera):
        player.world_left, player.world_width = 0, WORLD_WIDTH
        player.ground_y, player.terrain = GROUND_Y, TERRAIN
        if not player.recover_at(*self.spawn_pose) or not player.grounded:
            raise ValueError("시작 동굴 귀환 지점은 바닥 위에 있어야 합니다.")
        player.facing = -1
        self.follow_camera(player, camera)

    def follow_camera(self, player, camera, dt=None):
        camera.world_left, camera.world_width = 0, WORLD_WIDTH
        camera.zoom = CAVE_ZOOM
        camera.y = GROUND_Y - CAVE_FLOOR_SCREEN_Y / camera.zoom
        camera.transitioning = False
        camera.follow(player.x)

    def update(self, player, camera, dt, now, health, travel, *, pressed_keys, direction,
               running, crouching, jump_held, relic_view_held=False):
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

    def draw(self, player, camera, health, travel, relic_image, now, *, show_hitboxes=False):
        from main import draw_relic, relic_screen_center, shade_stone_depth

        self.cave.draw(camera, show_hitboxes=show_hitboxes, elapsed=now)
        shade_stone_depth(0, self.cave.width, self.cave.height - CAVE_FLOOR_SCREEN_Y, self.cave.height)
        relic_center = None
        if travel.anchor is not None:
            anchor = travel.anchor
            elapsed = now - anchor.placed_at
            draw_relic(relic_image, camera, anchor.x, anchor.display_y, elapsed)
            relic_center = relic_screen_center(camera, anchor.x, anchor.display_y, elapsed)
        if not travel.effect.draw(player, camera, now, None):
            player.draw(camera, **health.player_draw_options(now))
        health.draw_hit(camera, now)
        travel.draw_marks(player, camera, relic_center, now)
        self.cave.draw_foreground(camera)
        if show_hitboxes:
            player.draw_hitbox(camera)
        return relic_center
