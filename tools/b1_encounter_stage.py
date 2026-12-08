"""B1 boss encounter shared by the main game and standalone rehearsal."""

from bisect import bisect_right
from itertools import accumulate
from math import cos, sin
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pico2d import pico2d as pico

from game_config import GAMEPLAY
from health import Health
from game_sfx import SFX
from guardian_audio import GuardianAudio, ROAR, BODY_SLAM, CLAW_SLAM
from enemy_hit_feedback import (advance_hit_flash, draw_flash, flash_strength,
                                register_flash_source, trigger_hit_flash)
from hit_impact import HitImpact, IMPACT_DURATION
from hit_stop import HITSTOP_DURATION
from player import Animation, WORLD_MARGIN
from slash_effect import FORWARD_SLASH_REACH, downward_slash_bounds
from tools.b1_boulder_fx import B1BoulderImpact
from tools.b1_combat_tree import Attack, B1CombatTree, Status
from tools.b1_combat_terrain import GATE_LEFT, LEDGES
from tools.b1_defeat_sequence import B1DefeatSequence, DURATION as DEFEAT_DURATION, HITSTOP_SECONDS, SHAKE_ONSETS
from tools.b1_puzzle_rails import B1PuzzleRails
from tools.b1_opening import (ROCK_RELEASE, ROCK_IMPACT, OPENING_END,
                              opening_particles, wake_pose)
from tools.b1_body_scale import RETRACT_BODY_SCALE
from tools.b1_roar_rockfall import RoarRockfall, ROAR_STUN_TIME, IMPACT_TIME as ROCK_IMPACT_TIME
from tools.b1_roar_game_stage import B1RoarStage
from tools.b1_room_art import ROOM_SIZE, WORLD_PER_ART_PIXEL, _draw_plate, _green_grade, rgba_texture
from tools.preview_b1_intro import (APPROACH_LIMIT, ART, GROUND, INTERACT_DISTANCE, LAST_TREMOR,
                                   SHELL_X, SIZE, Preview, camera_box,
                                   clamp, dust_tile, lerp, smoothstep)
from tools.render_b1_roar_preview import rgba


SCALE = WORLD_PER_ART_PIXEL
SPAWN = (2235 * SCALE, 0, 0)
EXIT_X = 2350 * SCALE
GATE_DURATION = GAMEPLAY.boss.gate_duration
CLAW_HOLD = GAMEPLAY.boss.claw_hold
CLAW_GROUND_HOLD = GAMEPLAY.boss.claw_ground_hold
CLAW_RECOVERY = GAMEPLAY.boss.claw_recovery
CLAW_OFFSET = 260 * SCALE
CLAW_HALF_WIDTH = 54 * SCALE
CLAW_HEIGHT = 116 * SCALE
CLAW_DAMAGE = GAMEPLAY.boss.claw_damage
APPROACH_SPEED = GAMEPLAY.boss.approach_speed
APPROACH_MAX_TIME = GAMEPLAY.boss.approach_max_time
JUMP_WAIT = GAMEPLAY.boss.jump_wait
JUMP_TELL = GAMEPLAY.boss.jump_tell
JUMP_RECOVERY = GAMEPLAY.boss.jump_recovery
JUMP_RELAUNCH_DELAY = GAMEPLAY.boss.jump_relaunch_delay
DOUBLE_JUMP_RECOVERY = GAMEPLAY.boss.double_jump_recovery
JUMP_HALF_WIDTH = 120 * SCALE
JUMP_HEIGHT = 80 * SCALE
JUMP_WALL_MARGIN = 60 * SCALE
JUMP_DAMAGE = GAMEPLAY.boss.jump_damage
COMBAT_WIDTH = 1264
DEFEAT_VIEW_WIDTH = 1040
DEFEAT_CAMERA_RETURN = .30
BOSS_MAX_HP = GAMEPLAY.boss.boss_max_hp
BOSS_HALF_HP = BOSS_MAX_HP // 2
CENTER_IMPACT_HOLD = .16
BOULDER_X, BOULDER_TOP, BOULDER_IMPACT_Y = SHELL_X + 5, 42, 512
BOULDER_FALL = GAMEPLAY.boss.boulder_fall
REVEAL_RECOVERY = GAMEPLAY.boss.reveal_recovery


class _Pose:
    def __init__(self, image, anchor, scale=SCALE):
        left, top, right, bottom = image.getbbox()
        cropped = image.crop((left, top, right, bottom))
        self.image = rgba_texture(cropped)
        register_flash_source(self.image, cropped.getchannel("A"))
        self.dx = ((left + right) / 2 - anchor[0]) * scale
        self.dy = (anchor[1] - (top + bottom) / 2) * scale
        self.scale = scale

    def draw(self, camera, x, y=0, facing=1, *, flash=0, opacity=1, angle=0):
        dx, dy = facing * self.dx, self.dy
        center = camera.world_to_screen(x + dx * cos(angle) - dy * sin(angle),
                                        y + dx * sin(angle) + dy * cos(angle))
        scale = self.scale * camera.zoom
        args = (angle, "h" if facing < 0 else "", *center,
                self.image.w * scale, self.image.h * scale)
        self.image.opacify(opacity)
        try:
            self.image.composite_draw(*args)
            draw_flash(self.image, "composite_draw", args, flash * opacity)
        finally:
            self.image.opacify(1)


class _Motion:
    def __init__(self, filename, anchor, hold_frame=None, hold_time=0, *, limit=None,
                 scale=SCALE, grounded=False):
        frames, durations = [], []
        with Image.open(ART.parent / filename) as source:
            for index in range(source.n_frames if limit is None else min(limit, source.n_frames)):
                source.seek(index)
                frame = source.convert("RGBA")
                bounds = frame.getbbox()
                support = (frame.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
                           .getbbox()) if grounded and bounds else None
                pivot = (anchor[0], support[3]) if support else anchor
                frames.append(_Pose(frame, pivot, scale) if bounds else None)
                durations.append(source.info["duration"] / 1000)
        if hold_frame is not None:
            durations[hold_frame] = hold_time
        self.frames = frames
        self.ends = tuple(accumulate(durations))

    def draw(self, camera, x, facing, elapsed, *, y=0, flash=0, opacity=1, angle=0):
        index = min(bisect_right(self.ends, elapsed), len(self.frames) - 1)
        frame = self.frames[index]
        if frame is not None:
            frame.draw(camera, x, y, facing=facing, flash=flash, opacity=opacity, angle=angle)


class _Claw(_Motion):
    def __init__(self):
        # Frame 22 holds the raised claw; frame 31 is the first contact.
        super().__init__("claw-approach-slam-animation-v2.webp", (310, 505), 22, CLAW_HOLD)
        extra_hold = CLAW_GROUND_HOLD - (self.ends[31] - self.ends[30])
        self.ends = tuple(end + (extra_hold if index >= 31 else 0)
                          for index, end in enumerate(self.ends))
        self.tell = self.ends[21]
        self.impact = self.ends[30]


class _Jump(_Motion):
    def __init__(self):
        # Hold the authored empty frame for the wait plus the ground warning.
        super().__init__("boss-jump-animation-v4.webp", (296, 504), 47, JUMP_WAIT + JUMP_TELL)
        self.offscreen = self.ends[46]
        self.tell = self.offscreen + JUMP_WAIT
        self.drop = self.ends[47]
        self.impact = self.ends[70]
        # Start the second takeoff from the crouch, after the idle lead-in.
        self.relaunch = self.ends[23]


def _scuttle():
    frames = [{
        "x": (index % 8) * 616, "y": (index // 8) * 410,
        "width": 616, "height": 410,
    } for index in range(32)]
    return Animation(ART.parent / "boss-scuttle-poses-v1.png", frames, (308, 382), SCALE, 50)


def _label(font, text):
    left, top, right, bottom = font.getbbox(text)
    height = bottom - top
    image = Image.new("RGBA", (right - left + 24, height + 14))
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((0, 0, image.width - 1, image.height - 1), 7,
                          fill=(12, 25, 28, 236), outline=(118, 114, 82, 235))
    pen.text((12 - left, 7 - top), text, font=font, fill=(245, 229, 186, 255))
    return rgba_texture(image)


def _labels():
    malgun = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
    if malgun.is_file():
        font = ImageFont.truetype(str(malgun), 16)
        words = ("E  조사", "A/D 이동 · Shift 달리기 · Space 점프 · R 다시",
                 "쓰러졌습니다 · R 재도전", "E 유물 장착",
                 "X 레일 파츠 보내기", "E 상단으로 이동", "양옆 레일로 이동",
                 "Shift + Space로 안쪽 발판으로", "X 천장 바위 타격", "전투 바닥으로 돌아가기",
                 "바위 소라게 격파 · R 다시", "바위 소라게 격파 · 오른쪽 출구",
                 "전실 석등으로 돌아갑니다")
    else:
        font = ImageFont.load_default(size=16)
        words = ("E  Inspect", "A/D Move | Shift Run | Space Jump | R Reset",
                 "Defeated | R Retry", "E Mount relic",
                 "X Strike carriage", "E Travel up", "Use either rail",
                 "Shift + Space to the inner ledge", "X Strike ceiling rock", "Return to the floor",
                 "Boss defeated | R Replay", "Boss defeated | Exit right",
                 "Returning to the antechamber checkpoint")
    names = ("inspect", "controls", "retry", "mount", "send", "travel", "rails",
             "inner", "boulder", "floor", "victory", "exit", "return")
    return {name: _label(font, word) for name, word in zip(names, words)}


def _attack_marker(half_width, height):
    image = Image.new("RGBA", (2 * half_width // SCALE, height))
    pen = ImageDraw.Draw(image)
    bounds = (0, 0, image.width - 1, image.height - 1)
    pen.ellipse(bounds, fill=(121, 63, 38, 158), outline=(217, 151, 85, 239), width=2)
    pen.line((image.width // 2 - 8, height // 2, image.width // 2 + 8, height // 2),
             fill=(239, 169, 100, 218), width=2)
    return rgba_texture(image)


def _approach_view(preview):
    left, top, right, bottom = camera_box(preview)
    near_shell = smoothstep((SHELL_X + INTERACT_DISTANCE + 180 - preview.x) / 180)
    before_widening = 1 - smoothstep((preview.elapsed or 0) / .60)
    offset = min(0, SHELL_X - 268 - (preview.x - 411)) * near_shell * before_widening
    return left + offset, top, right + offset, bottom


class B1EncounterStage(B1RoarStage):
    def __init__(self, *, player=None, health=None):
        super().__init__(gate_closed=False, show_carriages=False, player=player)
        self.gate = rgba_texture(_green_grade(rgba(ART / "right-passage-gate.png"),
                                              (7, 17, 21), (150, 169, 151), .25))
        self.ledges = tuple((x * SCALE, (GROUND - bottom) * SCALE, (x + width) * SCALE,
                             (GROUND - top) * SCALE) for _, x, top, width, bottom in LEDGES)
        rock = rgba(ART.parent / "ceiling-rock-v2/debris-v1/shard-large-01.png")
        self.rock = rgba_texture(rock.crop(rock.getbbox()))
        self.dust = rgba_texture(dust_tile(17))
        self.particles = opening_particles()
        self.claw = _Claw()
        self.jump = _Jump()
        # The next frame in the source starts revealing the old crystal weakpoint.
        self.retract = _Motion("shell-reveal-animation-v3.webp", (310, 505), limit=26,
                               scale=SCALE * RETRACT_BODY_SCALE, grounded=True)
        closed = self.retract.frames[-1]
        self.opening_contact_y = GROUND - (closed.dy + closed.image.h * closed.scale / 2) / SCALE
        self.boulder = B1BoulderImpact(self.room_art.ceiling_boulder)
        self.rails = B1PuzzleRails()
        self.scuttle = _scuttle()
        self.roar_rocks = RoarRockfall()
        self.guardian_audio = GuardianAudio()
        self.claw_hitbox_art = json.loads(
            (ART.parent / "boss-claw-hitboxes-v1.json").read_text(encoding="utf-8"))["animations"]
        self.claw_marker = _attack_marker(CLAW_HALF_WIDTH, 19)
        self.jump_marker = rgba_texture(rgba(ART.parent / "boss-landing-shadow-v2.png"))
        self.labels = _labels()
        self.combat = B1CombatTree()
        self.defeat = B1DefeatSequence()
        self.main_game = player is not None
        self.reset(health=health)

    def reset(self, *, health=None):
        self.state = "waiting"
        self.age = self.time = self.health_time = 0.0
        self.hit_flash_remaining = 0.0
        self.boss_x = SHELL_X * SCALE
        self.boss_facing = 1
        self.gate_progress = 0.0
        self.player.ground_y = 0
        self.player.world_width = ROOM_SIZE[0] * SCALE
        self.player.world_left = APPROACH_LIMIT * SCALE - WORLD_MARGIN
        self.player.terrain = self.ledges
        self.player.recover_at(*SPAWN)
        self.player.facing = -1
        self.health = Health(SPAWN) if health is None else health
        self.intro_camera = None
        self.combat_left = 0.0
        self.hit_landed = None
        self.jump_target = None
        self.jump_relaunch = False
        self.jump_recovery = JUMP_RECOVERY
        self.boss_hp = BOSS_MAX_HP
        self.phase = "first"
        self.last_player_swing = None
        self.sword_impact = None
        self.pending_hitstop = 0.0
        self.rock_hit_at = None
        self.roar_rocks.clear()
        self.roar_stun_applied = False
        self.defeat_view = None
        self.rails.reset()
        self.combat.reset()

    def enter(self, player, health, *, defeated=False):
        boss_x, boss_facing = self.boss_x, self.boss_facing
        self.player = player
        self.main_game = True
        self.reset(health=health)
        if defeated:
            self.boss_x, self.boss_facing = boss_x, boss_facing
            self.boss_hp = 0
            self.rock_hit_at = -self.boulder.duration
            self.combat_left = player.x / SCALE - 615
            player.world_left = 0
            self._enter("victory")

    @property
    def accepts_player_input(self):
        if self.state == "roar":
            return self.age >= self.apex_ms / 1000 + ROAR_STUN_TIME
        if self.roar_stunned:
            return False
        return self.state not in ("tremor", "dying", "defeated")

    @property
    def roar_stunned(self):
        return (self.state in ("roar", "combat_roar")
                and self.apex_ms / 1000 <= self.age < self.apex_ms / 1000 + ROAR_STUN_TIME)

    @property
    def _passage_open(self):
        return self.state in ("waiting", "victory") and self.gate_progress == 0

    @property
    def can_leave(self):
        return (self._passage_open and self.player.grounded and self.player.y == 0
                and self.player.x >= EXIT_X)

    def allows_relic_destination(self, destination):
        if destination is None:
            return True
        x = destination[0]
        return (self.accepts_player_input
                and self.player.world_left + WORLD_MARGIN <= x <= self.player.world_width - WORLD_MARGIN
                and (self._passage_open or x < GATE_LEFT * SCALE))

    @property
    def can_inspect(self):
        return (self.state == "waiting" and self.player.grounded and self.player.y == 0
                and APPROACH_LIMIT * SCALE <= self.player.x <= (SHELL_X + INTERACT_DISTANCE) * SCALE)

    @property
    def claw_center(self):
        return self.boss_x + CLAW_OFFSET * self.boss_facing

    @property
    def player_in_claw_range(self):
        return (abs(self.player.x - self.boss_x) <= CLAW_OFFSET + CLAW_HALF_WIDTH
                and self.player.y < CLAW_HEIGHT)

    @property
    def airborne(self):
        return self.state == "jump" and self.jump.offscreen <= self.age < self.jump.impact

    @property
    def half_health_reached(self):
        return self.phase == "first" and self.boss_hp == BOSS_HALF_HP

    @property
    def shell_event_active(self):
        return self.phase == "shell"

    @property
    def rails_enabled(self):
        return self.state in ("hidden", "boulder_fall")

    @property
    def can_use_rail(self):
        return self.rails_enabled and self.rails.can_interact(self.player)

    def _enter(self, state):
        if self.state in ("roar", "combat_roar") and state != self.state:
            self.roar_rocks.clear()
            if self.roar_stun_applied:
                self.player.crouch_time = 0
                self.roar_stun_applied = False
        self.state = state
        self.age = 0.0
        if state == "tremor":
            SFX.play("boss_tremor")
        if state == "roar":
            self.player.world_left = 0
            gate_wall = (GATE_LEFT * SCALE, 0, (GATE_LEFT + self.gate.w) * SCALE, GROUND * SCALE)
            self.player.terrain = (*self.ledges, gate_wall)
        if state in ("roar", "combat_roar"):
            self.roar_rocks.start(self.apex_ms / 1000, 0, ROOM_SIZE[0] * SCALE,
                                  (GROUND - 40) * SCALE)

    def advance(self, dt, direction=0, *, running=False, crouching=False, jump_pressed=False,
                jump_held=False, inspect_pressed=False, attack_pressed=False, now=None,
                teleported=False, teleport_rail=None):
        advance_hit_flash(self, dt)
        self.time += dt
        self.health_time = self.time if now is None else now
        if self.state == "roar" and self.health.current == 0:
            self.roar_rocks.clear()
            return
        if self.state == "dying":
            before = self.age
            self.age = min(DEFEAT_DURATION, self.age + dt)
            for onset in SHAKE_ONSETS:
                if before < onset <= self.age:
                    SFX.play("boss_shake_burst")
            if before < HITSTOP_SECONDS <= self.age:
                self.player.attack_time = self.player.slash = None
                self.sword_impact = None
            settle_step = self.age - max(before, HITSTOP_SECONDS)
            if settle_step > 0:
                self.player.update(0, False, settle_step, jump_held=False)
            if self.age >= DEFEAT_DURATION - 1e-9:
                self.defeat.play_release()
                self._enter("victory")
            return
        if inspect_pressed and self.can_inspect:
            self.player.recover_at(self.player.x, 0, 0)
            self.intro_camera = Preview(x=self.player.x / SCALE, elapsed=0.0)
            self._enter("tremor")
            return
        if inspect_pressed and self.rails_enabled:
            arrived = self.rails.interact(self.player, teleport=teleport_rail)
            teleported = teleported or (arrived and teleport_rail is not None)
        if self.roar_stunned and self.health.current > 0:
            self.player.attack_time = self.player.slash = self.player.buffered_attack_down = None
            self.player.jump_buffer_remaining = self.player.wall_jump_remaining = self.player.recoil_remaining = 0
            self.roar_stun_applied = True
            self.player.update(0, False, dt, crouch_held=self.player.grounded, jump_held=False)
        else:
            if self.roar_stun_applied:
                self.player.crouch_time = 0
                self.roar_stun_applied = False
        if self.accepts_player_input and self.health.current > 0 and not teleported:
            self.player.update(direction, running, dt, jump_pressed, crouching,
                               attack_pressed=attack_pressed, jump_held=jump_held)
        if self.state == "tremor":
            before = self.age
            self.age += dt
            if before < ROCK_IMPACT <= self.age:
                SFX.play("boss_shake_burst")
            self.gate_progress = clamp((self.age - ROCK_IMPACT) / GATE_DURATION, 0, 1)
            if self.age >= OPENING_END:
                self.intro_camera.elapsed = LAST_TREMOR
                self.combat_left = camera_box(self.intro_camera)[0]
                self._enter("roar")
        elif self.state == "roar":
            before = self.age
            self.age += dt
            if before < self.apex_ms / 1000 <= self.age:
                self.guardian_audio.play(ROAR)
                SFX.play("boss_shake_burst")
            self.roar_rocks.check_hit(before, self.age, self.player.get_hitbox(),
                                      self.health, self.health_time)
            self.health.apply_hit_reaction(self.player)
            if self.health.current == 0:
                self.roar_rocks.clear()
                return
            if self.age * 1000 >= self.duration_ms:
                self._enter("ready")
                self.combat.tick(self, 0)
        elif self.state != "waiting":
            if self.state == "victory" and self.defeat_view is not None:
                self.age += dt
                if self.age >= DEFEAT_CAMERA_RETURN:
                    self.defeat_view = None
            if self.main_game and self.state == "victory" and self.gate_progress > 0:
                self.gate_progress = max(0, self.gate_progress - dt / GATE_DURATION)
                if self.gate_progress == 0:
                    self.player.terrain = self.ledges
            if self.rails_enabled:
                self.rails.advance(self.player, dt)
            if self.sword_impact is not None:
                self.sword_impact.age += dt
                if self.sword_impact.age >= IMPACT_DURATION:
                    self.sword_impact = None
            if self.health.current > 0:
                self._check_player_strike()
            self.combat.tick(self, dt)
            self._track_combat(dt)

    def start_attack(self, attack):
        self.hit_landed = None
        self.jump_target = None
        self.jump_relaunch = attack is Attack.DOUBLE_JUMP
        self.jump_recovery = DOUBLE_JUMP_RECOVERY if self.jump_relaunch else JUMP_RECOVERY
        self.boss_facing = 1 if self.player.x >= self.boss_x else -1
        self._enter("combat_roar" if attack is Attack.ROAR else
                    "approach" if attack is Attack.CLAW else "jump")

    def advance_attack(self, dt):
        before = self.age
        self.age += dt
        if self.state == "combat_roar":
            if before < self.apex_ms / 1000 <= self.age:
                self.guardian_audio.play(ROAR)
                SFX.play("boss_shake_burst")
            self.roar_rocks.check_hit(before, self.age, self.player.get_hitbox(),
                                      self.health, self.health_time)
            self.health.apply_hit_reaction(self.player)
            if self.health.current == 0:
                self.roar_rocks.clear()
            elif self.age * 1000 >= self.duration_ms:
                self._enter("ready")
                return Status.SUCCESS
        elif self.state == "approach":
            distance = self.player.x - self.boss_x
            self.boss_facing = 1 if distance >= 0 else -1
            closing = max(0, abs(distance) - CLAW_OFFSET)
            self.boss_x += self.boss_facing * min(closing, APPROACH_SPEED * dt)
            if closing <= APPROACH_SPEED * dt or self.age >= APPROACH_MAX_TIME:
                self._enter("claw")
        elif self.state == "claw":
            if before < self.claw.impact <= self.age:
                self.guardian_audio.play(CLAW_SLAM)
                self._strike(self.claw_center - CLAW_HALF_WIDTH, self.claw_center + CLAW_HALF_WIDTH,
                             CLAW_HEIGHT, CLAW_DAMAGE)
            if self.age >= self.claw.impact + CLAW_RECOVERY:
                self._enter("ready")
                return Status.SUCCESS
        elif self.state == "jump":
            if before < self.jump.tell <= self.age:
                self.jump_target = clamp(self.player.x, JUMP_WALL_MARGIN, GATE_LEFT * SCALE - JUMP_WALL_MARGIN)
            if self.age >= self.jump.drop:
                self.boss_x = self.jump_target
            if before < self.jump.impact <= self.age:
                self.guardian_audio.play(BODY_SLAM)
                self._strike(*self._jump_bounds(), JUMP_HEIGHT, JUMP_DAMAGE)
            if self.jump_relaunch and self.age >= self.jump.impact + JUMP_RELAUNCH_DELAY:
                self.jump_relaunch = False
                self.hit_landed = self.jump_target = None
                self.age = self.jump.relaunch
            elif self.age >= self.jump.impact + self.jump_recovery:
                self._enter("ready")
                return Status.SUCCESS
        return Status.RUNNING

    def start_shell_event(self):
        self.phase = "shell"
        self.hit_landed = None
        self._enter("return_center")

    def advance_shell_event(self, dt):
        before = self.age
        self.age += dt
        if self.state == "return_center":
            center = SHELL_X * SCALE
            distance = center - self.boss_x
            self.boss_facing = 1 if distance >= 0 else -1
            self.boss_x += self.boss_facing * min(abs(distance), APPROACH_SPEED * dt)
            if abs(distance) <= APPROACH_SPEED * dt:
                self.boss_x = center
                self.boss_facing = 1 if self.player.x >= center else -1
                self._enter("center_claw")
        elif self.state == "center_claw":
            if before < self.claw.impact <= self.age:
                self.guardian_audio.play(CLAW_SLAM)
                self._strike(self.claw_center - CLAW_HALF_WIDTH, self.claw_center + CLAW_HALF_WIDTH,
                             CLAW_HEIGHT, CLAW_DAMAGE)
            if self.age >= self.claw.impact + CENTER_IMPACT_HOLD:
                self._enter("withdraw")
        elif self.state == "withdraw" and self.age >= self.retract.ends[-1]:
            self._enter("hidden")
        elif self.state == "boulder_fall" and self.age >= BOULDER_FALL:
            self.rock_hit_at = self.time
            SFX.play("boss_rock_impact")
            self.rails.reset()
            self._enter("reveal")
        elif self.state == "reveal" and self.age >= self.retract.ends[-1]:
            self._enter("wait_floor")
        elif self.state == "wait_floor" and self.player.grounded and self.player.y == 0:
            self._enter("face_open")
        elif self.state == "face_open" and self.age >= REVEAL_RECOVERY:
            self.phase = "second"
            return Status.SUCCESS
        return Status.RUNNING

    def _boulder_bounds(self):
        rock = self.room_art.ceiling_boulder
        return ((BOULDER_X - rock.w / 2) * SCALE, (GROUND - BOULDER_TOP - rock.h) * SCALE,
                (BOULDER_X + rock.w / 2) * SCALE, (GROUND - BOULDER_TOP) * SCALE)

    def _claw_hitboxes(self):
        """Expose each visible pincer at the exact pose and transform being drawn."""
        if self.phase not in ("first", "second"):
            return ()
        facing = self.boss_facing
        if self.state == "approach":
            name = "boss-scuttle-poses-v1.png"
            index = int(self.age * 50) % 16 + (16 if facing < 0 else 0)
            facing = 1  # The atlas already contains separate left/right poses.
        elif self.state == "jump":
            name = "boss-jump-animation-v4.webp"
            index = min(bisect_right(self.jump.ends, self.age), len(self.jump.frames) - 1)
        elif self.state in ("ready", "claw"):
            name = "claw-approach-slam-animation-v2.webp"
            index = (len(self.claw.frames) - 1 if self.state == "ready" else
                     min(bisect_right(self.claw.ends, self.age), len(self.claw.frames) - 1))
        elif self.state == "combat_roar":
            name = "roar-v4/boss-roar-sheet.png"
            index = self.boss.frame_at(self.age)
            facing = 1  # The front-facing roar is drawn without mirroring.
        else:
            return ()
        spec = self.claw_hitbox_art[name]
        anchor_x, anchor_y = spec["anchors"][index] if "anchors" in spec else spec["anchor"]
        scale = spec["scale"]
        result = []
        for left, top, right, bottom in spec["frames"][index]:
            x1 = self.boss_x + facing * (left - anchor_x) * scale
            x2 = self.boss_x + facing * (right - anchor_x) * scale
            result.append((min(x1, x2), (anchor_y - bottom) * scale,
                           max(x1, x2), (anchor_y - top) * scale))
        return tuple(result)

    def _recovery_bounds(self):
        """Existing exposed-face/landing opening, in addition to the claw regions."""
        if self.state == "face_open" or (self.state == "jump" and not self.jump_relaunch
                                         and self.age >= self.jump.impact):
            half = 170 * SCALE
            return self.boss_x - half, 0, self.boss_x + half, 180 * SCALE
        return None

    def take_hitstop(self):
        duration = max(self.pending_hitstop, self.health.take_hitstop())
        self.pending_hitstop = 0.0
        return duration

    def _check_player_strike(self):
        if self.player.slash is None or self.player.swing_id == self.last_player_swing:
            return
        downward = self.player.slash[2] == "air_down_attack"
        strike = (downward_slash_bounds(self.player.x, self.player.y, self.player.attack_facing)
                  if downward else self.player.get_attack_hitbox())
        if strike is None:
            return
        rock = self.state == "hidden"
        if rock:
            regions = (self._boulder_bounds(),)
        else:
            regions = self._claw_hitboxes()
            recovery = self._recovery_bounds()
            if recovery is not None:
                regions = (*regions, recovery)
        bounds = next((box for box in regions if strike[0] < box[2] and strike[2] > box[0]
                       and strike[1] < box[3] and strike[3] > box[1]), None)
        if bounds is None:
            return
        left, bottom, right, top = bounds

        self.last_player_swing = self.player.swing_id
        self.sword_impact = HitImpact.from_strike(
            strike, ((left + right) / 2, bottom, right - left, top - bottom),
            self.player.attack_facing, downward=downward, heavy=rock,
        )
        if rock:
            self._enter("boulder_fall")
        else:
            floor = BOSS_HALF_HP if self.phase == "first" else 0
            previous_hp = self.boss_hp
            self.boss_hp = max(floor, self.boss_hp - self.player.attack_power)
            if self.boss_hp < previous_hp:
                self.player.play_confirmed_hit()
                trigger_hit_flash(self)
                self.pending_hitstop = max(self.pending_hitstop, HITSTOP_DURATION)
                self.player.recoil_from_hit(self.player.attack_facing, self.player.swing_id)

    def end_combat(self, *, victory=False):
        if not victory:
            if self.state != "defeated":
                self._enter("defeated")
            return
        if self.state in ("dying", "victory"):
            return
        width = DEFEAT_VIEW_WIDTH
        left = clamp(self.boss_x / SCALE - width / 2, 0, ROOM_SIZE[0] - width)
        bottom = ROOM_SIZE[1] - 4
        self.defeat_view = left, bottom - width * SIZE[1] / SIZE[0], left + width, bottom
        self.combat_left = self.boss_x / SCALE - COMBAT_WIDTH / 2
        self.hit_landed = self.jump_target = None
        self.rails.reset()
        self.player.buffered_attack_down = None
        self.player.jump_buffer_remaining = self.player.wall_jump_remaining = self.player.recoil_remaining = 0
        self._enter("dying")

    def _track_combat(self, dt):
        player_x = self.player.x / SCALE
        if self.airborne:
            focus = player_x if self.jump_target is None else (self.player.x + self.jump_target) / (2 * SCALE)
        else:
            focus = (self.player.x + self.boss_x) / (2 * SCALE)
        left = lerp(self.combat_left, focus - 615, min(1, 3 * dt))
        self.combat_left = clamp(left, player_x - COMBAT_WIDTH + 120, player_x - 120)

    def _jump_bounds(self):
        return (max(0, self.jump_target - JUMP_HALF_WIDTH),
                min(GATE_LEFT * SCALE, self.jump_target + JUMP_HALF_WIDTH))

    def _strike(self, strike_left, strike_right, height, damage):
        left, bottom, right, top = self.player.get_hitbox()
        self.hit_landed = False
        if left < strike_right and right > strike_left and bottom < height and top > 0:
            self.hit_landed = self.health.take_enemy_hit((self.player.x, (bottom + top) / 2),
                                                        self.health_time, damage, source_x=self.boss_x)
            self.health.apply_hit_reaction(self.player)

    def _view(self):
        if self.state == "dying":
            left, top, right, bottom = self.defeat_view
            dx, dy = self.defeat.shake(self.age)
            width, height = right - left, bottom - top
            left = clamp(left + dx, 0, ROOM_SIZE[0] - width)
            top = max(0, top + dy)
            return left, top, left + width, top + height
        if self.state == "waiting":
            return _approach_view(Preview(x=self.player.x / SCALE))
        if self.state == "tremor":
            self.intro_camera.elapsed = min(self.age, LAST_TREMOR)
            view = _approach_view(self.intro_camera)
            hit_age = self.age - ROCK_IMPACT
            if 0 <= hit_age < .34:
                shake = 9 * (1 - hit_age / .34)
                dx, dy = sin(hit_age * 117) * shake, sin(hit_age * 91) * shake * .65
                return view[0] + dx, view[1] + dy, view[2] + dx, view[3] + dy
            return view
        if self.state == "roar":
            return camera_box(self.intro_camera)
        width, top = COMBAT_WIDTH, 35
        top = min(top, max(0, GROUND - (self.player.y + 250) / SCALE))
        if self.state in ("claw", "center_claw", "jump"):
            impact = self.jump.impact if self.state == "jump" else self.claw.impact
            since_impact = self.age - impact
            if 0 <= since_impact < .20:
                strength = 8 if self.state == "jump" else 4
                top += strength * sin(since_impact * 110) * (1 - since_impact / .20)
        if self.rock_hit_at is not None:
            since_impact = self.time - self.rock_hit_at
            if since_impact < .24:
                top += 8 * sin(since_impact * 94) * (1 - since_impact / .24)
        left = clamp(self.combat_left, 0, ROOM_SIZE[0] - width)
        top = max(0, top)
        view = left, top, left + width, top + width * SIZE[1] / SIZE[0]
        if self.state == "victory" and self.defeat_view is not None:
            blend = smoothstep(self.age / DEFEAT_CAMERA_RETURN)
            return tuple(lerp(start, end, blend) for start, end in zip(self.defeat_view, view))
        return view

    def _draw_gate(self):
        height = round(self.gate.h * smoothstep(self.gate_progress))
        if height == 0:
            return
        top = GROUND - self.gate.h
        x = (GATE_LEFT + self.gate.w / 2) * SCALE
        y = (GROUND - top - height / 2) * SCALE
        scale = self.camera.zoom * SCALE
        self.gate.clip_draw(0, 0, self.gate.w, height, *self.camera.world_to_screen(x, y),
                            self.gate.w * scale, height * scale)

    def _draw_opening_wake(self):
        hit_age = self.age - ROCK_IMPACT
        duration = self.retract.ends[-1]
        elapsed, angle = wake_pose(self.age, duration)
        flash = max(0, 1 - hit_age / .14)
        standing = smoothstep((self.age - (OPENING_END - .14)) / .14)
        self.retract.draw(self.camera, self.boss_x, 1, elapsed,
                          angle=angle, opacity=1 - standing, flash=flash)
        if standing > 0:
            self.boss.image.opacify(standing)
            try:
                self.boss.draw(self.boss_x, 0, 1, 0, self.camera)
            finally:
                self.boss.image.opacify(1)

    def _draw_tremor(self):
        for particle in self.particles:
            age = self.age - particle.birth
            if not 0 <= age < particle.lifetime:
                continue
            x = particle.x + particle.drift * age
            gravity = 480 if particle.is_stone else 212
            y = particle.y + (particle.speed + (0 if particle.is_stone else 44)) * age + gravity * age * age / 2
            if y >= GROUND:
                continue
            image = self.rock if particle.is_stone else self.dust
            radius = particle.radius + (0 if particle.is_stone else age * 7)
            strength = (1 - age / particle.lifetime) ** .65
            pico.SDL_SetTextureAlphaMod(image.texture, round(255 * strength))
            _draw_plate(self.camera, image, x - radius, y - radius, size=(2 * radius, 2 * radius))
        for image in (self.rock, self.dust):
            pico.SDL_SetTextureAlphaMod(image.texture, 255)
        if ROCK_RELEASE <= self.age < ROCK_IMPACT:
            fall = (self.age - ROCK_RELEASE) / (ROCK_IMPACT - ROCK_RELEASE)
            y = lerp(70, self.opening_contact_y - 24, fall ** 2)
            _draw_plate(self.camera, self.rock, SHELL_X - 50, y - 44, size=(100, 88))
        elif ROCK_IMPACT <= self.age < ROCK_IMPACT + .26:
            self._draw_dust(SHELL_X, self.opening_contact_y - 18, self.age - ROCK_IMPACT)

    def _draw_roar_rocks(self):
        for rock in self.roar_rocks.rocks:
            if not rock.birth <= self.age < rock.impact + ROCK_IMPACT_TIME:
                continue
            if self.age < rock.impact:
                # A broad soft shadow with a dark core is visible from the first
                # warning frame, even against the floor lip and boss's feet.
                center = self.camera.world_to_screen(rock.x, rock.surface)
                for width, height in ((rock.half_width * 2.48, 44),
                                      (rock.half_width * 2, 28)):
                    self.jump_marker.draw(*center, width * self.camera.zoom,
                                          height * self.camera.zoom)
                if self.age >= rock.release:
                    self.rock.draw(*self.camera.world_to_screen(rock.x, rock.center_y(self.age)),
                                   rock.half_width * 2 * self.camera.zoom,
                                   rock.height * self.camera.zoom)
            else:
                self._draw_roar_rock_impact(rock, self.age - rock.impact)

    def _draw_roar_rock_impact(self, rock, age):
        if age < .26:
            self._draw_dust(rock.x / SCALE, GROUND - rock.surface / SCALE - 18, age)
        # Larger stone chips arc upward and outward, then fade at the landing plane.
        chips = ((-460, 400, .28), (-330, 560, .42), (-210, 460, .33), (-90, 620, .46),
                 (110, 560, .38), (240, 480, .30), (355, 600, .44), (480, 400, .28))
        self.rock.opacify(max(0, 1 - age / ROCK_IMPACT_TIME) ** .7)
        try:
            for index, (vx, vy, fraction) in enumerate(chips):
                size = rock.half_width * fraction
                rise = vy * age - 2000 * age ** 2
                if rise < 0:
                    continue
                x = rock.x + vx * (age + .025)
                y = rock.surface + size / 2 + rise
                self.rock.composite_draw(index * .8 + age * vx / 45, "",
                                         *self.camera.world_to_screen(x, y),
                                         size * self.camera.zoom, size * .8 * self.camera.zoom)
        finally:
            self.rock.opacify(1)

    def _draw_dust(self, center, top, age):
        pico.SDL_SetTextureAlphaMod(self.dust.texture, round(255 * (1 - age / .26)))
        for sign in (-1, 1):
            x = center + sign * (10 + age * 165)
            _draw_plate(self.camera, self.dust, x - 30, top, size=(60 + 90 * age, 28))
        pico.SDL_SetTextureAlphaMod(self.dust.texture, 255)
        for sign, speed, rise, size in ((-1, 190, 104, 7), (-1, 80, 140, 5),
                                       (1, 120, 121, 8), (1, 225, 81, 6)):
            x = center + sign * (8 + age * speed)
            y = top + 24 - rise * age + 225 * age ** 2
            _draw_plate(self.camera, self.rock, x, y, size=(size, size))

    def draw(self, *, now=None, draw_player=None, draw_world_effects=None, show_hitboxes=False,
             show_hud=True, relic_focus=None):
        now = self.health_time if now is None else now
        self._set_camera(0, self._view())
        if relic_focus is not None and self.accepts_player_input:
            self.camera.focus_relic(relic_focus, bottom=(GROUND - ROOM_SIZE[1]) * SCALE,
                                    top=GROUND * SCALE)
        if self.state in ("roar", "combat_roar"):
            # Apply once after tracking/relic focus, so the whole scene shares it.
            dx, dy = self.roar_rocks.shake_offset(self.age)
            self.camera.x = self.camera._clamp_x(self.camera.x + dx * SCALE)
            self.camera.y -= dy * SCALE
        hit_x, hit_y = self.health.shake_offset(now)
        self.camera.x -= hit_x / self.camera.zoom
        self.camera.y -= hit_y / self.camera.zoom
        show_boulder = self.state != "boulder_fall" and self.rock_hit_at is None
        self._draw_room(self.time * 1000, airborne=self.airborne, show_boulder=show_boulder)
        self._draw_gate()
        self.rails.draw(self.camera, enabled=self.rails_enabled)
        if self.state == "dying":
            self.defeat.draw_lighting(self.camera, self.boss_x, self.boss_facing, self.age)
        if self.state == "waiting":
            self.retract.draw(self.camera, self.boss_x, 1, self.retract.ends[-1])
        elif self.state == "tremor":
            if self.age < ROCK_IMPACT:
                self.retract.draw(self.camera, self.boss_x, 1, self.retract.ends[-1])
            else:
                self._draw_opening_wake()
            self._draw_tremor()
        elif self.state in ("roar", "combat_roar"):
            self._draw_roar(self.age * 1000, flash=flash_strength(self))
            self._draw_roar_rocks()
        elif self.state in ("approach", "return_center"):
            # Both directions have their own frames in the scuttle atlas.
            index = int(self.age * 50) % 16 + (16 if self.boss_facing < 0 else 0)
            self.scuttle.draw(self.boss_x, 0, 1, 0, self.camera, frame_index=index,
                              flash=flash_strength(self))
        elif self.state in ("claw", "center_claw"):
            self._draw_claw()
        elif self.state == "jump":
            self._draw_jump()
        elif self.state in ("withdraw", "hidden", "boulder_fall", "reveal", "wait_floor"):
            self._draw_shell()
        elif self.state == "face_open":
            self.jump.draw(self.camera, self.boss_x, self.boss_facing, self.jump.impact + .12,
                           flash=flash_strength(self))
        elif self.state in ("dying", "victory"):
            self.defeat.draw_boss(self.camera, self.boss_x, self.boss_facing,
                                  self.age if self.state == "dying" else DEFEAT_DURATION,
                                  flash=flash_strength(self))
        else:
            self.claw.draw(self.camera, self.boss_x, self.boss_facing, self.claw.ends[-1],
                           flash=flash_strength(self))
        self._draw_boulder()
        if draw_player is None or not draw_player(self.camera):
            self.player.draw(self.camera, **self.health.player_draw_options(now))
        if self.sword_impact is not None:
            self.sword_impact.draw(self.camera)
        self.health.draw_hit(self.camera, now)
        if draw_world_effects is not None:
            draw_world_effects(self.camera)
        if self.state == "dying":
            self.defeat.draw_energy(self.camera, self.boss_x, self.boss_facing, self.age)
        self.room_art.draw_in_front(self.camera)
        if self.state == "dying":
            self.defeat.draw_flash(self.age)
        if show_hitboxes:
            self.player.draw_hitbox(self.camera)
            for left, bottom, right, top in self._claw_hitboxes():
                pico.draw_rectangle(*self.camera.world_to_screen(left, bottom),
                                    *self.camera.world_to_screen(right, top), 255, 185, 70)
        if show_hud:
            self.health.draw_hud(SIZE[1], now)
        self._draw_ui()

    def _draw_shell(self):
        duration = self.retract.ends[-1]
        if self.state == "withdraw":
            elapsed = self.age
        elif self.state == "reveal":
            elapsed = duration - self.age
        elif self.state == "wait_floor":
            elapsed = 0
        else:
            elapsed = duration
        self.retract.draw(self.camera, self.boss_x, self.boss_facing, max(0, elapsed),
                          flash=flash_strength(self))

    def _draw_boulder(self):
        if self.state == "boulder_fall":
            progress = min(1, self.age / BOULDER_FALL)
            impact_top = BOULDER_IMPACT_Y - self.room_art.ceiling_boulder.h
            top = lerp(BOULDER_TOP, impact_top, progress ** 2)
            self.boulder.draw_fall(self.camera, BOULDER_X, top)
        elif self.rock_hit_at is not None:
            self.boulder.draw_shatter(self.camera, BOULDER_X, BOULDER_IMPACT_Y, self.time - self.rock_hit_at)

    def _draw_claw(self):
        center = self.claw_center / SCALE
        if self.claw.tell <= self.age < self.claw.impact:
            _draw_plate(self.camera, self.claw_marker, center - self.claw_marker.w / 2, GROUND - 9)
        self.claw.draw(self.camera, self.boss_x, self.boss_facing, self.age,
                       flash=flash_strength(self))
        since_impact = self.age - self.claw.impact
        if 0 <= since_impact < .26:
            self._draw_dust(center, GROUND - 31, since_impact)

    def _draw_jump(self):
        if self.jump.tell <= self.age < self.jump.impact:
            left, right = self._jump_bounds()
            width = (right - left) / SCALE
            _draw_plate(self.camera, self.jump_marker, left / SCALE, GROUND - 13, size=(width, 27))
            age = self.age - self.jump.tell
            for fraction, delay, size in ((.28, .10, 9), (.55, .27, 7), (.74, .42, 12)):
                flight = (age - delay) / .34
                if 0 <= flight < 1:
                    x = left / SCALE + width * fraction
                    y = GROUND - size - 105 * (1 - flight ** 2)
                    _draw_plate(self.camera, self.rock, x, y, size=(size, size))
        self.jump.draw(self.camera, self.boss_x, self.boss_facing, self.age,
                       flash=flash_strength(self))
        since_impact = self.age - self.jump.impact
        if 0 <= since_impact < .26:
            self._draw_dust(self.boss_x / SCALE, GROUND - 32, since_impact)

    def _draw_ui(self):
        if self.state == "waiting":
            if not self.main_game:
                self.labels["controls"].draw(SIZE[0] / 2, 26)
            if self.can_inspect:
                self._draw_player_prompt("inspect")
        elif self.state == "hidden":
            self._draw_shell_prompt()
        elif self.state == "wait_floor":
            self.labels["floor"].draw(SIZE[0] / 2, 26)
        elif self.state == "defeated":
            self.labels["return" if self.main_game else "retry"].draw(SIZE[0] / 2, 26)
        elif self.state == "victory":
            self.labels["exit" if self.main_game else "victory"].draw(SIZE[0] / 2, 26)

    def _draw_player_prompt(self, name):
        x, y = self.camera.world_to_screen(self.player.x, self.player.get_hitbox()[3] + 42)
        self.labels[name].draw(x, min(y, SIZE[1] - 80))

    def _draw_shell_prompt(self):
        prompt = self.rails.prompt(self.player)
        if prompt is not None:
            self._draw_player_prompt(prompt)
        elif self.player.y >= min(y for _, y in self.rails.landings):
            left, _, right, _ = self._boulder_bounds()
            near = left - FORWARD_SLASH_REACH < self.player.x < right + FORWARD_SLASH_REACH
            if near:
                self._draw_player_prompt("boulder")
            else:
                self.labels["inner"].draw(SIZE[0] / 2, 26)
        else:
            self.labels["rails"].draw(SIZE[0] / 2, 26)

    def close(self):
        self.rails.close()
        self.rails = self.boulder = self.retract = None
        self.gate = self.rock = self.dust = self.claw = self.jump = self.scuttle = None
        self.claw_marker = self.jump_marker = self.labels = None
        self.roar_rocks = None
        super().close()
