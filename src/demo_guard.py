"""Wandering/last-seen chase fixture; B's full AI remains separate."""
import random

from .contracts import Action, DELTAS, GuardDebugData, GuardObservation


class DemoPatrolGuard:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.previous = Action.WAIT
        self.target = None
        self.sees_player = False
        self.memory_remaining = 0.0

    def advance_time(self, seconds: float):
        self.memory_remaining = max(0.0, self.memory_remaining - seconds)
        if self.memory_remaining == 0:
            self.target = None

    @property
    def pursuing(self):
        return self.target is not None

    @property
    def debug_data(self):
        state = "DEMO CHASE" if self.sees_player else "DEMO INVESTIGATE" if self.target else "DEMO PATROL"
        return GuardDebugData(state=state, target=self.target)

    def notice(self, observation: GuardObservation):
        self.sees_player = observation.visible_player is not None
        if self.sees_player:
            self.target = observation.visible_player
            self.memory_remaining = 4.0
        elif self.target == observation.guard_position:
            self.target = None

    def choose_action(self, observation: GuardObservation) -> Action:
        self.notice(observation)
        reverse = {Action.UP: Action.DOWN, Action.DOWN: Action.UP,
                   Action.LEFT: Action.RIGHT, Action.RIGHT: Action.LEFT}
        moves = [a for a in observation.legal_actions if a != Action.WAIT]
        if self.target is not None and moves:
            # A minimal visible/last-seen chase fixture, not B's A* or full FSM.
            x, y = observation.guard_position
            def distance(action):
                dx, dy = DELTAS[action]
                return abs(x + dx - self.target[0]) + abs(y + dy - self.target[1])
            best = min(distance(a) for a in moves)
            self.previous = self.rng.choice([a for a in moves if distance(a) == best])
            return self.previous
        onward = [a for a in moves if a != reverse.get(self.previous)]
        self.previous = self.rng.choice(onward or moves or [Action.WAIT])
        return self.previous
