"""Provisional v1 integration contract. Review with member B before AI integration.

Coordinates are (x, y), origin at the upper left. Only GuardObservation is
passed to a policy; GameState is reserved for the environment and renderer.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

Position = tuple[int, int]


class Action(str, Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    WAIT = "wait"


DELTAS = {Action.UP: (0, -1), Action.DOWN: (0, 1),
          Action.LEFT: (-1, 0), Action.RIGHT: (1, 0), Action.WAIT: (0, 0)}


class MoveMode(str, Enum):
    SNEAK = "sneak"
    WALK = "walk"
    RUN = "run"


@dataclass(frozen=True)
class PlayerAction:
    direction: Action
    mode: MoveMode = MoveMode.WALK


@dataclass(frozen=True)
class GridMap:
    """Public static terrain. Contains no actor spawns or mutable game state."""
    rows: tuple[str, ...]

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)

    def walkable(self, cell: Position) -> bool:
        x, y = cell
        return 0 <= x < self.width and 0 <= y < self.height and self.rows[y][x] != "#"

    def neighbors(self, cell: Position) -> tuple[Position, ...]:
        x, y = cell
        return tuple((x + dx, y + dy) for action, (dx, dy) in DELTAS.items()
                     if action != Action.WAIT and self.walkable((x + dx, y + dy)))


@dataclass(frozen=True)
class SoundEvidence:
    """Coarse evidence, never the source coordinates or an exact distance.

    Direction is the dominant world axis from listener to source. Distance is
    a band of shortest traversable acoustic path length: near <= 2, far > 2.
    """
    direction: str
    distance_band: str


@dataclass(frozen=True)
class GuardObservation:
    turn: int
    grid: GridMap
    guard_position: Position
    guard_facing: Action
    visible_cells: frozenset[Position]
    visible_player: Position | None
    sound: SoundEvidence | None
    legal_actions: tuple[Action, ...]
    simulation_time: float = 0.0


@dataclass(frozen=True)
class FootstepCue:
    """turn is a unique guard-footstep event ID (independent of player actions)."""
    direction: str
    volume: float
    turn: int


@dataclass(frozen=True)
class LightCue:
    direction: str
    strength: float


@dataclass(frozen=True)
class PlayerObservation:
    visible_cells: frozenset[Position]
    footsteps: FootstepCue | None
    treasure_light: LightCue | None


@dataclass(frozen=True)
class GuardDebugData:
    """Optional policy output for the renderer, never input to choose_action."""
    state: str = "WAITING STUB"
    target: Position | None = None
    path: tuple[Position, ...] = ()
    belief: tuple[tuple[Position, float], ...] = ()


class GuardPolicy(Protocol):
    def choose_action(self, observation: GuardObservation) -> Action: ...


@dataclass(frozen=True)
class GameState:
    """Privileged true state: do not pass to a guard policy."""
    player: Position
    guard: Position
    facing: Action = Action.LEFT
    has_artifact: bool = False
    turn: int = 0
    outcome: str = "playing"


@dataclass(frozen=True)
class TurnResult:
    state: GameState
    events: tuple[str, ...]
