"""Versioned gameplay tuning. Load once at launch, without SDL or extra packages."""

import json
from dataclasses import MISSING, asdict, dataclass, fields
from math import isfinite
from pathlib import Path


GAMEPLAY_PATH = Path(__file__).resolve().parent / "data" / "gameplay.json"


@dataclass(frozen=True)
class PlayerTuning:
    idle_flourish_delay: float
    walk_speed: float
    run_speed: float
    crouch_speed: float
    crouch_duration: float
    jump_speed: float
    gravity: float
    medium_jump_hold: float
    long_jump_hold: float
    short_jump_height: float
    medium_jump_height: float
    takeoff_frame_duration: float
    land_duration: float
    jump_buffer_duration: float
    attack_buffer_window: float
    standing_hitbox_width: float
    standing_hitbox_height: float
    attack_recoil_speed: float
    attack_recoil_duration: float
    crouch_hitbox_width: float
    crouch_hitbox_height: float
    wall_slide_speed: float
    wall_jump_speed_x: float
    wall_jump_speed_y: float
    wall_jump_push_time: float
    starting_attack_power: int
    attack_recoil_ground_friction: float = 3.0
    attack_recovery_duration: float = 0.12


@dataclass(frozen=True)
class HealthTuning:
    contact_invulnerability: float
    hit_flash_duration: float
    fade_out: float
    blackout_hold: float
    fade_in: float
    restart_delay: float
    max_health: int
    spike_damage: int
    contact_damage: int
    hud_cells: int = 10


@dataclass(frozen=True)
class PlayerHitTuning:
    hurt_duration: float = 0.30
    knockback_speed: float = 580.0
    knockback_duration: float = 0.22
    lift_speed: float = 260.0
    tilt_radians: float = 0.38
    hitstop_duration: float = 0.075
    body_flash_duration: float = 0.065
    blink_period: float = 0.12
    blink_opacity: float = 0.38
    shake_duration: float = 0.22
    shake_pixels: float = 5.0
    effect_duration: float = 0.38
    burst_radius: float = 100.0
    spark_count: int = 11
    particle_gravity: float = 360.0


@dataclass(frozen=True)
class RelicTuning:
    return_mark_duration: float


@dataclass(frozen=True)
class RelicTutorialTuning:
    fade_in_seconds: float = 0.65
    minimum_read_seconds: float = 1.2
    fade_out_seconds: float = 0.45


@dataclass(frozen=True)
class TitleCardTuning:
    area_fade_in: float = 0.8
    area_hold: float = 1.65
    area_fade_out: float = 0.9
    boss_fade_in: float = 0.4
    boss_hold: float = 1.5
    boss_fade_out: float = 0.65


@dataclass(frozen=True)
class HitStopTuning:
    hitstop_duration: float


@dataclass(frozen=True)
class CameraTuning:
    route_camera_zoom: float
    foot_line: float
    rise_line: float
    fall_line: float
    horizontal_response: float
    vertical_response: float
    b_camera_headroom: int


@dataclass(frozen=True)
class GolemTuning:
    walk_speed: float
    knockback_distance: float
    attack_range: float
    attack_release: float
    attack_duration: float
    attack_cooldown: float
    max_hp: int


@dataclass(frozen=True)
class PillbugTuning:
    crawl_speed: int
    roll_speed: int
    max_hp: int
    curl_time: float
    flip_time: float
    overturned_time: float
    righting_time: float
    attack_cooldown: float
    hurt_time: float


@dataclass(frozen=True)
class ShieldTuning:
    max_hp: int
    bash_damage: int
    bash_reach: int
    walk_speed: int
    knockback_distance: float
    rear_opening: float
    turn_cooldown: float
    block_recoil_multiplier: float = 1.25
    block_spark_scale: float = 2.0


@dataclass(frozen=True)
class BossTuning:
    boss_max_hp: int
    claw_damage: int
    jump_damage: int
    approach_speed: int
    gate_duration: float
    claw_hold: float
    claw_ground_hold: float
    claw_recovery: float
    approach_max_time: float
    jump_wait: float
    jump_tell: float
    jump_recovery: float
    jump_relaunch_delay: float
    double_jump_recovery: float
    boulder_fall: float
    reveal_recovery: float


@dataclass(frozen=True)
class RockfallTuning:
    roar_shake_time: float
    rock_damage: int


@dataclass(frozen=True)
class SealTuning:
    seal_window: float
    seal_open_duration: float
    seal_plate_half_width: int


@dataclass(frozen=True)
class RailTuning:
    rail_mount_radius: int
    rail_travel_speed: int


@dataclass(frozen=True)
class LauncherTuning:
    aim_radius: int
    launch_speed: int
    flight_gravity: int


@dataclass(frozen=True)
class SaveTuning:
    autosave_interval: float = 5.0
    write_retry_interval: float = 5.0


@dataclass(frozen=True)
class PresentationTuning:
    block_map2_entry: bool = False


@dataclass(frozen=True)
class Map2PassageTuning:
    fade_duration: float = .3


@dataclass(frozen=True)
class OpeningReturnTuning:
    pan_duration: float = .6
    tremor_duration: float = .55
    emerge_delay: float = 1.55
    emerge_duration: float = .8
    pan_distance: float = 580.0
    shake_pixels: float = 8.0


@dataclass(frozen=True)
class EndingCinematicTuning:
    shot_hold_seconds: float = .65
    bloom_seconds: float = 3.15
    white_hold_seconds: float = .85


@dataclass(frozen=True)
class GameplayConfig:
    player: PlayerTuning
    health: HealthTuning
    player_hit: PlayerHitTuning
    relic: RelicTuning
    relic_tutorial: RelicTutorialTuning
    title_cards: TitleCardTuning
    hit_stop: HitStopTuning
    route_camera: CameraTuning
    golem: GolemTuning
    pillbug: PillbugTuning
    shield: ShieldTuning
    boss: BossTuning
    rockfall: RockfallTuning
    seal: SealTuning
    rail: RailTuning
    launcher: LauncherTuning
    save: SaveTuning
    presentation: PresentationTuning
    map2_passage: Map2PassageTuning
    opening_return: OpeningReturnTuning
    ending_cinematic: EndingCinematicTuning

class ConfigError(ValueError):
    """A shipped configuration is missing or invalid."""


def read_config(path):
    path = Path(path)

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ConfigError(f"{path}: duplicate key {key!r}")
            result[key] = value
        return result

    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ConfigError(f"{path}: {error}") from error


def require_fields(value, expected, path):
    if not isinstance(value, dict):
        raise ConfigError(f"{path}: expected an object")
    missing, extra = set(expected) - value.keys(), value.keys() - set(expected)
    if missing or extra:
        raise ConfigError(f"{path}: missing {sorted(missing)}, unknown {sorted(extra)}")


def validate_version(value, expected, path):
    require_fields(value, {*expected, "version"}, path)
    if type(value["version"]) is not int or value["version"] != 1:
        raise ConfigError(f"{path}.version: expected version 1")


def _read_section(kind, raw, path):
    if isinstance(raw, dict):
        defaults = {field.name: field.default for field in fields(kind) if field.default is not MISSING}
        raw = {**defaults, **raw}
    require_fields(raw, [field.name for field in fields(kind)], path)
    values = {}
    for field in fields(kind):
        key, value = field.name, raw[field.name]
        if field.type is bool:
            if type(value) is not bool:
                raise ConfigError(f"{path}.{key}: expected a boolean")
            values[key] = value
            continue
        types = (int,) if field.type is int else (int, float)
        if type(value) not in types or not (0 < value <= 100_000) or not isfinite(value):
            expected = "integer" if field.type is int else "number"
            raise ConfigError(f"{path}.{key}: expected a positive finite {expected} up to 100000")
        values[key] = field.type(value)
    return kind(**values)


def load_gameplay(path=GAMEPLAY_PATH):
    data = read_config(path)
    # Later additions to version 1 retain defaults in older configurations.
    if isinstance(data, dict):
        for name, defaults in (("save", SaveTuning()), ("relic_tutorial", RelicTutorialTuning()),
                               ("title_cards", TitleCardTuning()),
                               ("player_hit", PlayerHitTuning()),
                               ("presentation", PresentationTuning()),
                               ("map2_passage", Map2PassageTuning()),
                               ("opening_return", OpeningReturnTuning()),
                               ("ending_cinematic", EndingCinematicTuning())):
            section = data.get(name, {})
            if isinstance(section, dict):
                data = {**data, name: {**asdict(defaults), **section}}
    schema = fields(GameplayConfig)
    validate_version(data, [field.name for field in schema], path)
    cfg = GameplayConfig(**{
        field.name: _read_section(field.type, data[field.name], f"{path}.{field.name}")
        for field in schema
    })
    p, c, g = cfg.player, cfg.route_camera, cfg.golem
    rules = (
        (cfg.health.hud_cells <= cfg.health.max_health,
         "health.hud_cells must not exceed max_health"),
        (p.attack_recoil_ground_friction >= 1,
         "player.attack_recoil_ground_friction must be at least 1"),
        (cfg.shield.block_recoil_multiplier >= 1,
         "shield.block_recoil_multiplier must be at least 1"),
        (p.crouch_speed <= p.walk_speed <= p.run_speed, "player: expected crouch ≤ walk ≤ run speed"),
        (p.medium_jump_hold <= p.long_jump_hold, "player: medium hold must not exceed long hold"),
        (p.short_jump_height <= p.medium_jump_height <= p.jump_speed ** 2 / (2 * p.gravity),
         "player: jump heights must fit the jump speed and gravity"),
        (p.crouch_hitbox_height < p.standing_hitbox_height,
         "player.crouch_hitbox_height must be smaller than the standing height"),
        (c.fall_line < c.foot_line < c.rise_line < 1, "route_camera: expected 0 < fall < foot < rise < 1"),
        (g.attack_release < g.attack_duration, "golem.attack_release must precede the end of the attack"),
        (cfg.boss.boss_max_hp >= 2, "boss.boss_max_hp must be at least 2"),
        (cfg.player_hit.knockback_duration <= cfg.player_hit.hurt_duration < cfg.health.contact_invulnerability,
         "player_hit: expected knockback ≤ hurt duration < contact invulnerability"),
        (cfg.player_hit.body_flash_duration < cfg.player_hit.hurt_duration,
         "player_hit.body_flash_duration must precede recovery"),
        (cfg.player_hit.blink_opacity <= 1, "player_hit.blink_opacity must not exceed 1"),
        (cfg.player_hit.tilt_radians <= 1, "player_hit.tilt_radians must not exceed 1"),
        (cfg.player_hit.spark_count <= 32, "player_hit.spark_count must not exceed 32"),
    )
    for valid, message in rules:
        if not valid:
            raise ConfigError(f"{path}.{message}")
    return cfg


GAMEPLAY = load_gameplay()
