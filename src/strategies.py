"""Three guard strategies with the same restricted observation interface."""
import random

from .belief import BeliefTracker
from .contracts import Action, DELTAS, GuardDebugData, GuardObservation
from .guard_policies import GuardState, RuleBasedGuard, nearby_cells
from .pathfinding import manhattan


class ReactiveGuard:
    """Baseline: seeded patrol and greedy pursuit only while seeing the player."""

    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.previous = Action.WAIT
        self.target = None

    def notice(self, observation):
        # No memory of a hidden player; sound is ignored.
        self.target = observation.visible_player

    @property
    def pursuing(self):
        return self.target is not None

    @property
    def debug_data(self):
        return GuardDebugData(state="CHASE" if self.pursuing else "PATROL",
                              target=self.target)

    def choose_action(self, observation: GuardObservation) -> Action:
        self.notice(observation)
        moves = [a for a in observation.legal_actions if a != Action.WAIT]
        if self.target is not None and moves:
            x, y = observation.guard_position

            def distance(action):
                dx, dy = DELTAS[action]
                return manhattan((x + dx, y + dy), self.target)

            best = min(distance(a) for a in moves)
            choices = [a for a in moves if distance(a) == best]
        else:
            dx, dy = DELTAS[self.previous]
            onward = [a for a in moves if DELTAS[a] != (-dx, -dy)]
            choices = onward or moves or [Action.WAIT]
        self.previous = self.rng.choice(choices)
        return self.previous


class ProbabilisticGuard(RuleBasedGuard):
    """Reuse the FSM and A* while ranking hidden targets by belief and distance."""

    def __init__(self, seed=0):
        super().__init__(seed)
        self.tracker = None

    @property
    def debug_data(self):
        return GuardDebugData(state=self.state.value, target=self.target,
                              path=self.path,
                              belief=self.tracker.distribution if self.tracker else ())

    def notice(self, observation: GuardObservation):
        if self.tracker is None:
            self.tracker = BeliefTracker(observation.grid)
        self.tracker.update(observation)
        # Reuse vision memory and fresh sound detection from the FSM.
        super().notice(observation)

    def _belief_target(self, observation):
        # BFS gives exact floor distances to all reachable cells in one pass.
        grid = observation.grid
        distances = nearby_cells(grid, observation.guard_position,
                                 grid.width * grid.height)
        ranked = []
        for cell, probability in self.tracker.distribution:
            if cell not in distances or distances[cell] == 0:
                continue
            # Prefer likely positions that are also reasonably quick to reach.
            score = probability / (1 + distances[cell])
            ranked.append((-score, cell != self.target, distances[cell], cell))
        return min(ranked)[3] if ranked else None

    def choose_action(self, observation: GuardObservation) -> Action:
        self.notice(observation)
        now = observation.simulation_time
        if self.state == GuardState.CHASE:
            # Both advanced guards use the exact same A* for direct pursuit.
            action = self._follow(observation)
        else:
            if self.state == GuardState.INVESTIGATE:
                if observation.guard_position == self.target or now >= self.deadline:
                    self._search(self.target, observation)
            if self.state == GuardState.SEARCH and now >= self.deadline:
                self._patrol()

            # A fresh sound can start an investigation, but persistent sound
            # does not renew the alert indefinitely.
            if self.state in (GuardState.PATROL, GuardState.SEARCH):
                evidence = self.pending_sound
                self.pending_sound = None
                if (evidence is not None and
                        now - evidence.simulation_time <= 0.65):
                    target = self._belief_target(observation)
                    if target is not None:
                        self._investigate(target, now)

            if self.state in (GuardState.INVESTIGATE, GuardState.SEARCH):
                # Replan as the belief changes; do not reset the state timer.
                self._set_target(self._belief_target(observation))
                if self.target is None:
                    self._patrol()
                else:
                    action = self._follow(observation)
                    if not self.path:
                        self._patrol()

            if self.state == GuardState.PATROL:
                action = self._patrol_action(observation)

        self.previous = action
        return action


STRATEGIES = ("reactive", "rule", "belief")


def make_guard(strategy, seed=0):
    """Construct a fresh policy so every round starts without old memory."""
    classes = {"reactive": ReactiveGuard, "rule": RuleBasedGuard,
               "belief": ProbabilisticGuard}
    if strategy not in classes:
        raise ValueError(f"Unknown strategy: {strategy}")
    return classes[strategy](seed)
