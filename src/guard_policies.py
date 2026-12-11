"""Rule-based, model-based guard with A* navigation."""
from collections import deque
from enum import Enum
import random

from .contracts import Action, DELTAS, GuardDebugData, GuardObservation
from .pathfinding import astar_path, next_action
from .sensors import hear_sound


class GuardState(str, Enum):
    PATROL = "PATROL"
    CHASE = "CHASE"
    INVESTIGATE = "INVESTIGATE"
    SEARCH = "SEARCH"


def nearby_cells(grid, origin, radius):
    """Return walkable cells and their shortest floor distances (BFS)."""
    distances = {origin: 0}
    queue = deque([origin])
    while queue:
        cell = queue.popleft()
        if distances[cell] >= radius:
            continue
        for neighbor in grid.neighbors(cell):
            if neighbor not in distances:
                distances[neighbor] = distances[cell] + 1
                queue.append(neighbor)
    return distances


def sound_candidates(observation):
    """Possible emission cells, not the hidden player's current position."""
    if observation.sound is None:
        return ()
    grid = observation.grid
    origin = observation.guard_position
    distances = nearby_cells(grid, origin, 7)
    return tuple(cell for cell in sorted(distances, key=lambda c: (distances[c], c))
                 if cell != origin and
                 hear_sound(grid, origin, cell, 7) == observation.sound)


class RuleBasedGuard:
    INVESTIGATE_SECONDS = 4.0
    SEARCH_SECONDS = 3.0
    SEARCH_RADIUS = 4

    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.state = GuardState.PATROL
        self.last_seen = None
        self.target = None
        self.path = ()
        self.deadline = 0.0
        self.search_origin = None
        self.checked = set()
        self.previous = Action.WAIT
        self.last_sound = None
        self.pending_sound = None

    @property
    def pursuing(self):
        return self.state != GuardState.PATROL

    @property
    def debug_data(self):
        return GuardDebugData(state=self.state.value, target=self.target,
                              path=self.path)

    def _set_target(self, target):
        if target != self.target:
            self.target = target
            self.path = ()

    def _patrol(self):
        self.state = GuardState.PATROL
        self._set_target(None)
        self.last_seen = None
        self.search_origin = None
        self.checked.clear()

    def _investigate(self, target, now):
        self.state = GuardState.INVESTIGATE
        self._set_target(target)
        self.deadline = now + self.INVESTIGATE_SECONDS

    def _search(self, origin, observation):
        self.state = GuardState.SEARCH
        self._set_target(None)
        self.search_origin = origin
        self.deadline = observation.simulation_time + self.SEARCH_SECONDS
        self.checked = set(observation.visible_cells) | {observation.guard_position}

    def notice(self, observation: GuardObservation):
        """Remember evidence, even between scheduled guard moves."""
        sound = observation.sound
        if sound is not None and sound != self.last_sound:
            self.pending_sound = observation
        self.last_sound = sound

        if observation.visible_player is not None:
            self.state = GuardState.CHASE
            self.last_seen = observation.visible_player
            self._set_target(self.last_seen)
            self.pending_sound = None
        elif self.state == GuardState.CHASE:
            self._investigate(self.last_seen, observation.simulation_time)
        elif self.state == GuardState.SEARCH:
            self.checked.update(observation.visible_cells)
            self.checked.add(observation.guard_position)

    def _follow(self, observation):
        self.path = astar_path(observation.grid, observation.guard_position, self.target)
        action = next_action(self.path)
        if action not in observation.legal_actions:
            self.path = ()
            return Action.WAIT
        return action

    def _patrol_action(self, observation):
        dx, dy = DELTAS[self.previous]
        moves = [a for a in observation.legal_actions if a != Action.WAIT]
        onward = [a for a in moves if DELTAS[a] != (-dx, -dy)]
        return self.rng.choice(onward or moves or [Action.WAIT])

    def _sound_target(self, observation):
        evidence = self.pending_sound
        self.pending_sound = None
        if evidence is None:
            return None
        if observation.simulation_time - evidence.simulation_time > 0.65:
            return None

        # Rank possible sound origins by distance, preferring unseen cells.
        candidates = sound_candidates(evidence)
        ranked = []
        for cell in candidates:
            if cell == observation.guard_position:
                continue
            path = astar_path(observation.grid, observation.guard_position, cell)
            if path:
                ranked.append((cell in observation.visible_cells, len(path), cell))
        return min(ranked)[2] if ranked else None

    def _search_target(self, observation):
        if self.target is not None and self.target not in self.checked:
            return self.target
        ranked = []
        for cell in nearby_cells(observation.grid, self.search_origin, self.SEARCH_RADIUS):
            if cell in self.checked:
                continue
            path = astar_path(observation.grid, observation.guard_position, cell)
            if path:
                ranked.append((len(path), cell))
        return min(ranked)[1] if ranked else None

    def choose_action(self, observation: GuardObservation) -> Action:
        self.notice(observation)
        now = observation.simulation_time
        position = observation.guard_position

        if self.state == GuardState.CHASE:
            action = self._follow(observation)
        else:
            if self.state == GuardState.INVESTIGATE:
                if position == self.target or now >= self.deadline:
                    self._search(self.target, observation)

            if self.state == GuardState.SEARCH and now >= self.deadline:
                self._patrol()

            # Visual memory takes priority over sound during investigation.
            if self.state in (GuardState.PATROL, GuardState.SEARCH):
                sound_target = self._sound_target(observation)
                if sound_target is not None:
                    self._investigate(sound_target, now)

            if self.state == GuardState.INVESTIGATE:
                action = self._follow(observation)
                if not self.path:
                    self._search(self.target, observation)
            if self.state == GuardState.SEARCH:
                self._set_target(self._search_target(observation))
                if self.target is None:
                    self._patrol()
                else:
                    action = self._follow(observation)
            if self.state == GuardState.PATROL:
                action = self._patrol_action(observation)

        self.previous = action
        return action
