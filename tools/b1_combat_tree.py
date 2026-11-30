"""Priority behavior tree for B1's attacks and shell transition."""

from enum import Enum, auto
from random import Random


class Status(Enum):
    FAILURE = auto()
    RUNNING = auto()
    SUCCESS = auto()


class Attack(Enum):
    CLAW = auto()
    JUMP = auto()
    DOUBLE_JUMP = auto()
    ROAR = auto()


OPENING = (Attack.CLAW, Attack.JUMP)
SECOND_PHASE = (Attack.DOUBLE_JUMP, Attack.CLAW, Attack.JUMP, Attack.CLAW)


def _selector(*children):
    def tick(stage, dt):
        for child in children:
            result = child(stage, dt)
            if result is not Status.FAILURE:
                return result
        return Status.FAILURE
    return tick


def _guard(condition, action):
    def tick(stage, dt):
        return action(stage, dt) if condition(stage) else Status.FAILURE
    return tick


class B1CombatTree:
    def __init__(self, rng=None):
        self.rng = Random() if rng is None else rng
        self.root = _selector(
            _guard(lambda stage: stage.health.current == 0, self._defeat),
            _guard(lambda stage: stage.boss_hp == 0, self._victory),
            _guard(lambda stage: self.attack is not None, self._continue_attack),
            _guard(lambda stage: stage.shell_event_active, self._continue_shell_event),
            _guard(lambda stage: self.completed >= len(OPENING) and stage.half_health_reached,
                   self._start_shell_event),
            _guard(lambda stage: self.completed >= self.next_roar_at, self._start_roar),
            _guard(lambda stage: stage.phase == "second", self._second_phase_attack),
            _selector(
                _guard(lambda stage: self.completed < len(OPENING), self._opening_attack),
                _guard(lambda stage: self.streak >= 2, self._switch_attack),
                _guard(lambda stage: stage.player_in_claw_range, self._start_claw),
                self._start_jump,
            ),
        )
        self.reset()

    def reset(self):
        self.attack = self.last_attack = None
        self.completed = self.streak = 0
        self.second_attack_index = 0
        self.next_roar_at = self.rng.randint(3, 5)

    def tick(self, stage, dt):
        return self.root(stage, dt)

    def _defeat(self, stage, dt):
        self.attack = None
        stage.end_combat()
        return Status.RUNNING

    def _victory(self, stage, dt):
        self.attack = None
        stage.end_combat(victory=True)
        return Status.RUNNING

    def _start_shell_event(self, stage, dt):
        stage.start_shell_event()
        return Status.RUNNING

    def _continue_shell_event(self, stage, dt):
        result = stage.advance_shell_event(dt)
        if result is Status.SUCCESS:
            return self._second_phase_attack(stage, dt)
        return result

    def _continue_attack(self, stage, dt):
        result = stage.advance_attack(dt)
        if result is Status.SUCCESS:
            self.completed += 1
            if self.attack is Attack.ROAR:
                self.next_roar_at = self.completed + self.rng.randint(3, 5)
                self.streak = 0
                self.last_attack = None
            else:
                self.streak = self.streak + 1 if self.last_attack is self.attack else 1
                self.last_attack = self.attack
            self.attack = None
        return result

    def _opening_attack(self, stage, dt):
        return self._start(stage, OPENING[self.completed])

    def _second_phase_attack(self, stage, dt):
        attack = SECOND_PHASE[self.second_attack_index]
        self.second_attack_index = (self.second_attack_index + 1) % len(SECOND_PHASE)
        return self._start(stage, attack)

    def _switch_attack(self, stage, dt):
        return self._start(stage, Attack.JUMP if self.last_attack is Attack.CLAW else Attack.CLAW)

    def _start_claw(self, stage, dt):
        return self._start(stage, Attack.CLAW)

    def _start_jump(self, stage, dt):
        return self._start(stage, Attack.JUMP)

    def _start_roar(self, stage, dt):
        return self._start(stage, Attack.ROAR)

    def _start(self, stage, attack):
        self.attack = attack
        stage.start_attack(attack)
        return Status.RUNNING
