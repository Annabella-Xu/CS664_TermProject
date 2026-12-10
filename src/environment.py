"""Authoritative map loading, game rules, turn phases, and observation boundary."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .contracts import (Action, DELTAS, GameState, GridMap, GuardObservation,
                        GuardPolicy, MoveMode, PlayerAction, PlayerObservation,
                        Position, TurnResult)
from .sensors import (hear_footsteps, hear_sound, player_visible_cells,
                      treasure_light, visible_cells)


@dataclass(frozen=True)
class Scenario:
    grid: GridMap
    player_start: Position
    guard_start: Position
    artifact: Position
    exit: Position

    @classmethod
    def from_text(cls, text: str) -> Scenario:
        rows = tuple(text.strip("\n\r").splitlines())
        if not rows or len(rows[0]) < 3 or len(rows) < 3:
            raise ValueError("Map must be at least 3 by 3")
        if any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Map must be rectangular")
        if any(c not in "#. PGAE" for row in rows for c in row):
            raise ValueError("Use only # . space P G A E in maps")
        spawns = {}
        for marker in "PGAE":
            cells = [(x, y) for y, row in enumerate(rows)
                     for x, c in enumerate(row) if c == marker]
            if len(cells) != 1:
                raise ValueError(f"Map needs exactly one {marker}")
            spawns[marker] = cells[0]
        terrain = GridMap(tuple(row.replace("P", ".").replace("G", ".").replace(" ", ".")
                                for row in rows))
        seen, pending = {spawns["P"]}, [spawns["P"]]
        while pending:
            for cell in terrain.neighbors(pending.pop()):
                if cell not in seen:
                    seen.add(cell)
                    pending.append(cell)
        if any(cell not in seen for cell in spawns.values()):
            raise ValueError("Player, guard, artifact, and exit must be connected")
        return cls(terrain, spawns["P"], spawns["G"], spawns["A"], spawns["E"])

    @classmethod
    def load(cls, path: str | Path) -> Scenario:
        return cls.from_text(Path(path).read_text(encoding="utf-8"))


class Environment:
    """Atomic rules and sensing, driven independently by RealtimeGame.

    move_player/move_guard each resolve one cell and immediate contact checks.
    Legacy step/step_player/step_guard remain for deterministic old fixtures.
    """
    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.reset()

    def reset(self) -> GameState:
        self.state = GameState(self.scenario.player_start, self.scenario.guard_start)
        self.phase = "player"
        self._noise_radius = 0
        self._events: list[str] = []
        self._footsteps = None
        self.time = 0.0
        self._footstep_sequence = 0
        self._footstep_expires = 0.0
        self._noises: list[tuple[Position, int, float]] = []
        self._realtime = False
        return self.state

    def _terminal_check(self) -> None:
        if self.state.player == self.state.guard:
            self.state = replace(self.state, outcome="captured")
            self._events.append("Caught by the guard.")
        else:
            if self.state.player == self.scenario.artifact and not self.state.has_artifact:
                self.state = replace(self.state, has_artifact=True)
                self._events.append("Artifact collected. Reach the exit!")
            if self.state.player == self.scenario.exit and self.state.has_artifact:
                self.state = replace(self.state, outcome="escaped")
                self._events.append("Artifact secured. You escaped!")
        if self.state.outcome != "playing":
            self.phase = "ended"

    def step_player(self, action: PlayerAction, *, single_step: bool = False) -> TurnResult:
        if self.phase != "player":
            raise RuntimeError("Player action requires the player phase; reset after game over")
        # Validate before mutating state, including when called outside the GUI.
        direction, mode = Action(action.direction), MoveMode(action.mode)
        self._events = []
        self._noise_radius = 0
        self.state = replace(self.state, turn=self.state.turn + 1)
        self.phase = "guard"
        dx, dy = DELTAS[direction]
        if direction != Action.WAIT:
            for _ in range(2 if mode == MoveMode.RUN and not single_step else 1):
                target = self.state.player[0] + dx, self.state.player[1] + dy
                if not self.scenario.grid.walkable(target):
                    self._events.append("Movement blocked.")
                    break
                self.state = replace(self.state, player=target)
                self._noise_radius = {MoveMode.SNEAK: 0, MoveMode.WALK: 4, MoveMode.RUN: 7}[mode]
                self._terminal_check()
                if self.phase == "ended":
                    break
        else:
            self._events.append("You wait quietly.")
        return TurnResult(self.state, tuple(self._events))

    def observe_guard(self) -> GuardObservation:
        grid, state = self.scenario.grid, self.state
        cells = visible_cells(grid, state.guard, state.facing)
        legal = tuple(action for action, (dx, dy) in DELTAS.items()
                      if grid.walkable((state.guard[0] + dx, state.guard[1] + dy)))
        sound = hear_sound(grid, state.guard, state.player, self._noise_radius)
        if self._realtime:
            # Each sound remains at its actual emission cell even if the player
            # subsequently moves or sneaks. No true position is given to policy.
            sound = next((cue for source, radius, expires in reversed(self._noises)
                          if expires > self.time and
                          (cue := hear_sound(grid, state.guard, source, radius)) is not None), None)
        return GuardObservation(state.turn, grid, state.guard, state.facing, cells,
                                state.player if state.player in cells else None,
                                sound, legal, self.time)

    def step_guard(self, action: Action, *, clear_noise: bool = True) -> TurnResult:
        if self.phase != "guard":
            raise RuntimeError("Guard action requires a preceding nonterminal player action")
        action = Action(action)
        self._footsteps = None
        previous = self.state.guard
        dx, dy = DELTAS[action]
        target = self.state.guard[0] + dx, self.state.guard[1] + dy
        if action != Action.WAIT:
            self.state = replace(self.state, facing=action)
        if self.scenario.grid.walkable(target):
            self.state = replace(self.state, guard=target)
        if self.state.guard != previous:
            self._footstep_sequence += 1
            self._footsteps = hear_footsteps(self.scenario.grid, self.state.player,
                                            self.state.guard, self._footstep_sequence)
            self._footstep_expires = self.time + 0.30
        self._terminal_check()
        if clear_noise:
            self._noise_radius = 0
        if self.phase != "ended":
            self.phase = "player"
        return TurnResult(self.state, tuple(self._events))

    def observe_player(self) -> PlayerObservation:
        return PlayerObservation(
            player_visible_cells(self.scenario.grid, self.state.player), self._footsteps,
            None if self.state.has_artifact else treasure_light(
                self.scenario.grid, self.state.player, self.scenario.artifact))

    def advance_time(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Time cannot move backwards")
        self.time += seconds
        self._noises = [event for event in self._noises if event[2] > self.time]
        if self.time >= self._footstep_expires:
            self._footsteps = None

    def move_player(self, action: PlayerAction) -> TurnResult:
        """One realtime grid step; speed is scheduled by RealtimeGame."""
        self._realtime = True
        result = self.step_player(action, single_step=True)
        if self._noise_radius:
            self._noises.append((self.state.player, self._noise_radius, self.time + 0.65))
        if self.phase != "ended":
            self.phase = "player"
        return result

    def move_guard(self, action: Action) -> TurnResult:
        """Independent realtime guard step, even when the player is idle."""
        if self.phase == "ended":
            raise RuntimeError("Reset after game over")
        self._realtime = True
        self.phase = "guard"
        return self.step_guard(action, clear_noise=False)

    def step(self, action: PlayerAction, guard: GuardPolicy) -> TurnResult:
        result = self.step_player(action)
        if self.phase == "guard":
            result = self.step_guard(guard.choose_action(self.observe_guard()))
        return result
