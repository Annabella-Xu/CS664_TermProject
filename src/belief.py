"""Approximate Bayesian tracking using only public guard observations."""
from collections import deque
import math

from .contracts import GridMap, GuardObservation, Position
from .guard_policies import sound_candidates


class BeliefTracker:
    """A distribution over the player's possible walkable cells.

    Motion and sound likelihoods are modeling assumptions, not measured
    probabilities. Sound indicates a recent emission, not an exact position.
    """
    MOTION_INTERVAL = 0.16
    STAY_PROBABILITY = 0.35
    SOUND_COOLDOWN = 0.65
    SOUND_VICINITY = 4
    SOUND_MATCH_WEIGHT = 3.0
    SOUND_NEAR_WEIGHT = 1.5

    def __init__(self, grid: GridMap):
        self.grid = grid
        self.cells = tuple((x, y) for y in range(grid.height)
                           for x in range(grid.width) if grid.walkable((x, y)))
        if not self.cells:
            raise ValueError("Belief requires walkable cells")
        self.neighbors = {cell: grid.neighbors(cell) for cell in self.cells}
        self.probabilities = self._uniform(self.cells)
        self.last_time = None
        self.was_visible = False
        self.motion_elapsed = 0.0
        self.last_sound = None
        self.last_sound_time = -math.inf
        self.recoveries = 0

    @staticmethod
    def _uniform(candidates):
        return {cell: 1.0 / len(candidates) for cell in candidates}

    @property
    def distribution(self):
        """Stable, immutable representation for debugging and rendering."""
        return tuple(sorted(self.probabilities.items()))

    def predict(self):
        """One transition: stay or move uniformly to a legal neighbor."""
        predicted = {}
        for cell, mass in self.probabilities.items():
            neighbors = self.neighbors[cell]
            if not neighbors:
                predicted[cell] = predicted.get(cell, 0.0) + mass
                continue
            stay = mass * self.STAY_PROBABILITY
            predicted[cell] = predicted.get(cell, 0.0) + stay
            share = (mass - stay) / len(neighbors)
            for neighbor in neighbors:
                predicted[neighbor] = predicted.get(neighbor, 0.0) + share
        self.probabilities = predicted

    def _normalize(self, candidates):
        total = math.fsum(self.probabilities.values())
        if total > 0:
            self.probabilities = {cell: mass / total
                                  for cell, mass in self.probabilities.items()
                                  if mass > 0}
        else:
            # Approximate motion can conflict with perfect negative vision.
            # Recover to a uniform prior on the still-possible cells.
            self.probabilities = self._uniform(candidates)
            self.recoveries += 1

    def _sound_weights(self, observation):
        """Soft likelihood: recent sound may be offset from current position."""
        sources = set(sound_candidates(observation))
        # A 'here' cue may represent an old emission at the guard's cell.
        if observation.sound.direction == "here":
            sources.add(observation.guard_position)
        if not sources:
            return
        nearby = set(sources)
        queue = deque((cell, 0) for cell in sorted(sources))
        while queue:
            cell, distance = queue.popleft()
            if distance >= self.SOUND_VICINITY:
                continue
            for neighbor in self.neighbors[cell]:
                if neighbor not in nearby:
                    nearby.add(neighbor)
                    queue.append((neighbor, distance + 1))
        for cell in self.probabilities:
            weight = (self.SOUND_MATCH_WEIGHT if cell in sources else
                      self.SOUND_NEAR_WEIGHT if cell in nearby else 1.0)
            self.probabilities[cell] *= weight

    def update(self, observation: GuardObservation):
        """Advance belief by simulation time, then condition on observations."""
        if observation.grid != self.grid:
            raise ValueError("Create a new tracker when the map changes")
        now = observation.simulation_time
        if not math.isfinite(now) or (self.last_time is not None and now < self.last_time):
            raise ValueError("Observation time must be finite and nondecreasing")
        dt = 0.0 if self.last_time is None else now - self.last_time
        self.last_time = now

        if observation.visible_player is not None:
            if observation.visible_player not in self.neighbors:
                raise ValueError("Visible player must be on a walkable cell")
            self.probabilities = {observation.visible_player: 1.0}
            self.motion_elapsed = 0.0
            self.was_visible = True
            # A direct sighting already supersedes any concurrent sound.
            self.last_sound = observation.sound
            if observation.sound is not None:
                self.last_sound_time = now
            return self.distribution

        self.motion_elapsed += dt
        steps = int((self.motion_elapsed + 1e-9) / self.MOTION_INTERVAL)
        self.motion_elapsed = max(0.0, self.motion_elapsed - steps * self.MOTION_INTERVAL)
        # The first hidden tick may immediately follow a player move.
        if self.was_visible and dt > 0 and steps == 0:
            steps = 1
            self.motion_elapsed = 0.0
        self.was_visible = False
        for _ in range(steps):
            self.predict()

        # Empty visible cells are impossible locations at this instant.
        excluded = set(observation.visible_cells) | {observation.guard_position}
        candidates = tuple(cell for cell in self.cells if cell not in excluded)
        if not candidates:
            raise ValueError("Hidden player but no unseen walkable cell")
        self.probabilities = {cell: mass for cell, mass in self.probabilities.items()
                              if cell not in excluded}
        self._normalize(candidates)

        # Do not count the same persistent coarse cue on every 60 Hz tick.
        if observation.sound is None:
            self.last_sound = None
        elif (observation.sound != self.last_sound and
              now - self.last_sound_time >= self.SOUND_COOLDOWN - 1e-9):
            self._sound_weights(observation)
            self._normalize(candidates)
            self.last_sound = observation.sound
            self.last_sound_time = now
        return self.distribution
