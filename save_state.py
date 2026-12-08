"""Capture durable game progress and resume on safe, real collision surfaces."""

from copy import copy, deepcopy
from math import isfinite
from types import SimpleNamespace


STATE_VERSION = 1
MAP2_ROOMS = ("map2_ascent", "map2_ending")
# Grounded positions in the removed part of the former continuous summit passage.
LEGACY_ENDING_PASSAGE = (-2160, 3038, -720)
ROOM_LABELS = {"opening": "시작 동굴", "landing": "동굴 아래 착지점", "gallery": "유물 통로",
               "combat": "첫 전투방", "route_a": "하단 A · 낙하 통로", "route_b": "하단 B · 레일 협곡",
               "route_c": "하단 C · 수호자 전실", "bridge_approach": "다리 앞 봉인 통로",
               "right_bridge": "지하 다리와 입구홀", "map2_ascent": "맵 2 · 성채 상승로",
               "map2_ending": "맵 2 · 문양 벽 뒤편", "opening_return": "시작 동굴 · 귀환"}
PROGRESS_DEFAULTS = {"has_relic": False, "combat_cleared": False, "a_powered": False,
                     "a_seal_open": False, "c_checkpoint": False, "b1_cleared": False,
                     "bridge_release_seen": False, "secret_revealed": False,
                     "secret_relic_collected": False, "approach_return_room": "route_a",
                     "map2_checkpoint": False, "map2_gate_completed": False}


def new_state():
    from game_config import GAMEPLAY
    from opening_cave import SPAWN

    return {"state_version": STATE_VERSION, "room": "opening", "location": ROOM_LABELS["opening"],
            "player": {"pose": list(SPAWN), "facing": 1, "health": GAMEPLAY.health.max_health,
                       "attack_power": GAMEPLAY.player.starting_attack_power},
            "progress": dict(PROGRESS_DEFAULTS), "defeated": {name: [] for name in ("gallery", "a", "b", "c")},
            "resume_safe": True, "play_seconds": 0.0}


def _number(value):
    return type(value) in (int, float) and isfinite(value) and abs(value) <= 100_000


def validate_state(state):
    if not isinstance(state, dict) or type(state.get("state_version")) is not int or state["state_version"] != STATE_VERSION:
        raise ValueError("지원하지 않는 게임 진행 버전입니다.")
    if not isinstance(state.get("room"), str) or state["room"] not in ROOM_LABELS:
        raise ValueError("저장된 구역이 올바르지 않습니다.")
    player, progress, defeated = state.get("player"), state.get("progress"), state.get("defeated")
    if not isinstance(player, dict) or not isinstance(progress, dict) or not isinstance(defeated, dict):
        raise ValueError("게임 진행 정보가 누락되었습니다.")
    # Version 1 saves from before the ascent remain valid.
    progress = dict(progress)
    progress.setdefault("map2_checkpoint", PROGRESS_DEFAULTS["map2_checkpoint"])
    progress.setdefault("map2_gate_completed", progress["map2_checkpoint"])
    pose = player.get("pose")
    if not isinstance(pose, (list, tuple)) or len(pose) != 3 or not all(map(_number, pose)) or pose[2] < 0:
        raise ValueError("플레이어 위치가 올바르지 않습니다.")
    if player.get("facing") not in (-1, 1) or type(player.get("facing")) is not int:
        raise ValueError("플레이어 방향이 올바르지 않습니다.")
    for key in ("health", "attack_power"):
        value = player.get(key)
        if type(value) is not int or not 0 <= value <= 100_000 or (key == "attack_power" and value == 0):
            raise ValueError("플레이어 능력치가 올바르지 않습니다.")
    for key, default in PROGRESS_DEFAULTS.items():
        if key == "approach_return_room":
            if progress.get(key) not in ("combat", "route_a"):
                raise ValueError("통로 귀환 구역이 올바르지 않습니다.")
        elif type(progress.get(key)) is not bool:
            raise ValueError(f"진행 정보 {key}가 올바르지 않습니다.")
    for key in ("gallery", "a", "b", "c"):
        values = defeated.get(key)
        if not isinstance(values, list) or len(values) > 8 or any(type(value) is not bool for value in values):
            raise ValueError("적 처치 정보가 올바르지 않습니다.")
    seconds = state.get("play_seconds", 0)
    if type(seconds) not in (int, float) or not isfinite(seconds) or not 0 <= seconds <= 10_000_000_000:
        raise ValueError("플레이 시간이 올바르지 않습니다.")
    if type(state.get("resume_safe")) is not bool:
        raise ValueError("재개 위치 정보가 올바르지 않습니다.")
    result = deepcopy(state)
    result["progress"] = deepcopy(progress)
    if progress["map2_checkpoint"]:
        result["progress"]["map2_gate_completed"] = True
    # Legacy saves used the removed combat-room shortcut. The approach now
    # connects only to the lower A ledge, including when loading old slots.
    result["progress"]["approach_return_room"] = PROGRESS_DEFAULTS["approach_return_room"]
    result["player"]["pose"] = list(pose)
    result["location"] = ROOM_LABELS[state["room"]]
    result["play_seconds"] = float(seconds)
    return result


def _dead(enemies):
    return [enemy.hp <= 0 for enemy in enemies]


def capture_state(player, health, lower, approach):
    state = new_state()
    state["player"] = {"pose": [float(player.x), float(player.y), float(player.crouch_time)],
                       "facing": player.facing, "health": health.current,
                       "attack_power": player.attack_power}
    state["resume_safe"] = bool(player.grounded and health.current > 0)
    if lower is None:
        # Once the floor has broken, loading starts in the lower landing chamber.
        if approach.phase in ("collapse", "descent", "impact"):
            state["room"], state["resume_safe"] = "landing", False
        elif health.current > 0:
            from opening_cave import GROUND_Y

            state["player"]["pose"] = [float(player.x), GROUND_Y, 0.0]
            state["resume_safe"] = True
    else:
        a, b, c = lower.route_a, lower.route_b, lower.route_c
        room = lower.room
        state["room"] = "route_c" if room == "b1" else room
        if room == "b1":
            state["resume_safe"] = False
        if room == "combat" and lower.combat_phase == "cleared" and player.y < 0:
            state["room"], state["resume_safe"] = "route_a", False
        if lower.route is not None and lower.route.mounted_carriage is not None:
            state["resume_safe"] = False
        ascent = getattr(lower, "ascent", None)
        if room == "map2_ascent" and ascent is not None:
            if health.awaiting_return:
                state["player"]["pose"] = list(health.safe_pose)
                state["resume_safe"] = True
            elif ascent.in_chamber and health.current > 0:
                state["player"]["pose"] = list(ascent.spawn_pose)
                state["resume_safe"] = True
            elif ascent.carriage.relic_mounted or ascent.crossbow.flight is not None:
                state["resume_safe"] = False
        state["progress"].update(
            has_relic=bool(lower.has_relic),
            combat_cleared=bool(lower.combat_phase == "cleared"
                                or room in ("route_a", "route_b", "route_c", "b1", "bridge_approach",
                                            "right_bridge", *MAP2_ROOMS, "opening_return")),
            a_powered=bool(a is not None and a.powered),
            a_seal_open=bool(a is not None and a.seal_unlocked),
            c_checkpoint=bool(c is not None and c.checkpoint_reached or room == "b1"),
            b1_cleared=bool(lower.b1_cleared), bridge_release_seen=bool(lower.bridge_release_seen),
            secret_revealed=bool(b is not None and b.secret_revealed),
            secret_relic_collected=bool(b is not None and b.secret_relic_collected),
            approach_return_room=lower.approach_return_room,
            map2_checkpoint=bool(ascent is not None and ascent.checkpoint_reached),
            map2_gate_completed=bool(ascent is not None and ascent.gate_completed))
        state["defeated"] = {"gallery": _dead(lower.pillbugs), "a": _dead(a.enemies) if a else [],
                             "b": _dead((b.pillbug, b.shield)) if b else [], "c": _dead(c.enemies) if c else []}
        # Mid-fight snapshots resume at the entrance with a fresh attempt.
        if room == "combat" and lower.combat_phase != "cleared":
            state["resume_safe"] = False
        if room == "route_b" and not state["resume_safe"]:
            state["player"]["pose"] = list(b.safe_pose)
    state["location"] = ROOM_LABELS[state["room"]]
    return validate_state(state)


def _restore_enemies(enemies, values):
    for enemy, dead in zip(enemies, values):
        if dead:
            enemy.hp = 0


def _restore_progress(lower, player, state):
    from lower_caves import COMBAT_EXIT_DELAY
    from lower_route_a import BUTTON_LEFT, BUTTON_RIGHT
    from player import STANDING_HITBOX_HEIGHT

    progress = state["progress"]
    lower.has_relic = progress["has_relic"]
    lower.b1_cleared = progress["b1_cleared"]
    lower.bridge_release_seen = progress["bridge_release_seen"]
    lower.approach_return_room = progress["approach_return_room"]
    if lower.room in MAP2_ROOMS or progress["map2_gate_completed"]:
        ascent = lower.prepare_ascent()
        ascent.checkpoint_reached = progress["map2_checkpoint"]
        ascent.gate_completed = progress["map2_gate_completed"]
    if progress["combat_cleared"]:
        lower.combat_phase = "cleared"
        lower.exit_cue_time, lower.exit_progress, lower.entrance_progress = COMBAT_EXIT_DELAY, 1.0, 0.0
        for enemy in (*lower.combat_pillbugs, *lower.golems):
            enemy.hp = 0
    _restore_enemies(lower.pillbugs, state["defeated"]["gallery"])
    if (lower.room in ("route_a", "route_b", "route_c") or any(
            progress[key] for key in ("a_powered", "a_seal_open", "c_checkpoint", "secret_revealed", "secret_relic_collected"))
            or any(any(state["defeated"][key]) for key in ("a", "b", "c"))):
        lower.prepare_routes(seal_open=progress["a_seal_open"])
        a, b, c = lower.route_a, lower.route_b, lower.route_c
        if progress["a_seal_open"]:
            # A preloaded route was built before its saved progress was known.
            a.seal_height = 0
        if progress["a_powered"]:
            # Use the actual button activation path to create its two enemies.
            left, right = a.origin[0] + BUTTON_LEFT, a.origin[0] + BUTTON_RIGHT
            probe = SimpleNamespace(grounded=True, ground_y=a.ground_y,
                                    get_hitbox=lambda: (left, a.ground_y, right, a.ground_y + STANDING_HITBOX_HEIGHT))
            a.update(probe, 0)
        b.secret_revealed, b.secret_relic_collected = progress["secret_revealed"], progress["secret_relic_collected"]
        b.return_docks_open = lower.b1_cleared
        c.checkpoint_reached = progress["c_checkpoint"]
        _restore_enemies(a.enemies, state["defeated"]["a"])
        _restore_enemies((b.pillbug, b.shield), state["defeated"]["b"])
        _restore_enemies(c.enemies, state["defeated"]["c"])


def _restore_ascent_legacy_pose(ascent, player, pose):
    from player import CONTACT_EPSILON, WORLD_MARGIN
    from section_layout import collision_bounds

    old_platforms = ascent.section.get("legacy_platform_bounds", {})
    if not old_platforms:
        return False
    gallery_wall = (ascent.section.get("cover_gallery") or {}).get("wall")
    probe = copy(player)
    probe.x, probe.y, probe.crouch_time = pose
    body_left, feet, body_right, _ = probe.get_hitbox()
    half_width = (body_right - body_left) / 2
    for name, history in old_platforms.items():
        if not any(abs(feet - top) <= CONTACT_EPSILON and body_left < right - CONTACT_EPSILON
                   and body_right > left + CONTACT_EPSILON for left, _, right, top in history):
            continue
        if name == gallery_wall:
            left, _, right, top = ascent.cover_gallery_bounds
        else:
            platform = next(obj for obj in ascent.section["objects"] if obj["id"] == name)
            left, _, right, top = collision_bounds(platform)
        if not ascent.gate_open and top >= ascent.gate["bounds"][3]:
            return False
        safe_left = max(left + half_width, player.world_left + WORLD_MARGIN)
        safe_right = min(right - half_width, player.world_width - WORLD_MARGIN)
        if safe_left > safe_right:
            return False
        x = max(safe_left, min(probe.x, safe_right))
        if player.recover_at(x, top, probe.crouch_time) and player.grounded:
            return True
        # A cover wall can occupy the preferred spot on an otherwise safe slab.
        probe.y = top
        _, _, _, head = probe.get_hitbox()
        edges = {
            edge for obstacle_left, obstacle_bottom, obstacle_right, obstacle_top in player.terrain
            if top < obstacle_top - CONTACT_EPSILON and head > obstacle_bottom + CONTACT_EPSILON
            for edge in (obstacle_left - half_width, obstacle_right + half_width)
            if safe_left <= edge <= safe_right
        }
        return any(player.recover_at(edge, top, probe.crouch_time) and player.grounded
                   for edge in sorted(edges, key=lambda edge: (abs(edge - x), edge)))
    return False


def restore_state(state, player, camera, cave, approach, *, now=0, lower_factory=None):
    from health import Health, MAX_HEALTH
    from lower_caves import LowerCaves
    import opening_cave
    from player import WORLD_MARGIN

    state = validate_state(state)
    room, progress, actor = state["room"], state["progress"], state["player"]
    pose = actor["pose"]
    if room == "right_bridge" and not (progress["b1_cleared"] and progress["bridge_release_seen"]):
        # Older snapshots could cross the field before its release was finished.
        room = "bridge_approach"
    old_left, old_floor, connector_left = LEGACY_ENDING_PASSAGE
    moved_to_ending = (room == "map2_ascent" and progress["map2_checkpoint"] and state["resume_safe"]
                       and old_left <= pose[0] < connector_left and pose[1] == old_floor)
    if moved_to_ending:
        room = "map2_ending"
    approach.reset(player)
    camera.zoom = camera.normal_zoom
    lower = None
    if room == "opening":
        player.world_left = camera.world_left = 0
        player.world_width = camera.world_width = opening_cave.WORLD_WIDTH
        player.ground_y, player.terrain = opening_cave.GROUND_Y, opening_cave.TERRAIN
        player.recover_at(*opening_cave.SPAWN)
        camera.y = opening_cave.GROUND_Y - cave.height * .20 / camera.zoom
    else:
        lower = LowerCaves(cave) if lower_factory is None else lower_factory()
        lower.room = room
        _restore_progress(lower, player, state)
        lower.enter(player, camera, seal_open=progress["a_seal_open"])
    fallback = (player.x, player.y, player.crouch_time)
    # A moving rail is intentionally reset. B keeps its last safe ledge instead.
    use_pose = (state["resume_safe"] and not moved_to_ending) or room == "route_b"
    if room == "map2_ascent" and not progress["map2_gate_completed"]:
        # Old upper-step coordinates cannot resume beyond the new locked gate.
        use_pose = use_pose and pose[1] < lower.ascent.gate["bounds"][3]
    if lower is not None and lower.in_bridge_span and lower.bridge_sealed:
        # An interrupted release restarts at the front, never beyond the sealed field.
        use_pose = use_pose and lower.allows_relic_destination(pose)
    if room == "map2_ascent":
        lower.ascent.apply_player_bounds(player, pose if use_pose else None)
    if use_pose and player.world_left + WORLD_MARGIN <= pose[0] <= player.world_width - WORLD_MARGIN:
        if room == "opening_return":
            recovered = lower.opening_return.restore_pose(player, pose)
        else:
            recovered = player.recover_at(*pose) and player.grounded
        if not recovered:
            if room != "map2_ascent" or not _restore_ascent_legacy_pose(lower.ascent, player, pose):
                player.recover_at(*fallback)
    if not moved_to_ending:
        player.facing = actor["facing"]
    player.attack_power = actor["attack_power"]
    health = Health((player.x, player.y, player.crouch_time))
    health.current = min(MAX_HEALTH, actor["health"]) if actor["health"] > 0 else MAX_HEALTH
    if lower is not None:
        if lower.room == "route_b":
            from lower_route_b import SPIKES

            if any(bed.overlaps(player.get_hitbox()) for bed in SPIKES):
                player.recover_at(*fallback)
            lower.route_b.safe_pose = (player.x, player.y, player.crouch_time)
        lower.follow_camera(player, camera)
    else:
        camera.follow(player.x)
    health.spawn_pose = health.safe_pose = (player.x, player.y, player.crouch_time)
    return lower, health
