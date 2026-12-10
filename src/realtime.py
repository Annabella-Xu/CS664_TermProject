"""Fixed-step realtime scheduling, independent of rendering frame rate.

The environment still resolves atomic one-cell moves and contact. This scheduler
is the GUI timing contract; legacy turn methods are retained for fixture checks.
"""
from __future__ import annotations

import math

from .contracts import Action, GuardPolicy, MoveMode, PlayerAction
from .environment import Environment

FIXED_STEP = 1 / 60
PLAYER_INTERVALS = {MoveMode.SNEAK: 0.42, MoveMode.WALK: 0.25, MoveMode.RUN: 0.16}
GUARD_PATROL_INTERVAL = 0.32
GUARD_ALERT_INTERVAL = 0.21


class RealtimeGame:
    def __init__(self, environment: Environment, guard: GuardPolicy):
        self.env = environment
        self.env._realtime = True
        self.guard = guard
        self.elapsed = 0.0
        self.accumulator = 0.0
        self.last_player_move = -1.0
        self.last_guard_move = 0.0
        self.spotted = False
        self.last_spotted = -10.0
        self.events: tuple[str, ...] = ()

    @property
    def alert_level(self) -> float:
        return 1.0 if self.spotted else max(0.0, 1.0 - (self.elapsed - self.last_spotted) / 0.9)

    def update(self, seconds: float, direction: Action | None = None,
               mode: MoveMode = MoveMode.WALK, *, paused: bool = False) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Expected a finite, nonnegative time delta")
        if direction is not None:
            direction = Action(direction)
        mode = MoveMode(mode)
        if paused or self.env.state.outcome != "playing":
            return
        # Drop long background stalls; never fast-forward a player into capture.
        self.accumulator += min(seconds, 0.25)
        while self.accumulator + 1e-9 >= FIXED_STEP and self.env.state.outcome == "playing":
            self.accumulator -= FIXED_STEP
            self.elapsed += FIXED_STEP
            self.env.advance_time(FIXED_STEP)
            advance = getattr(self.guard, "advance_time", None)
            if advance:
                advance(FIXED_STEP)
            if direction not in (None, Action.WAIT) and (
                    self.elapsed - self.last_player_move + 1e-9 >= PLAYER_INTERVALS[mode]):
                result = self.env.move_player(PlayerAction(direction, mode))
                self.events = result.events
                self.last_player_move = self.elapsed
            if self.env.state.outcome != "playing":
                self.spotted = False
                break
            observation = self.env.observe_guard()
            self.spotted = observation.visible_player is not None
            if self.spotted:
                self.last_spotted = self.elapsed
            notice = getattr(self.guard, "notice", None)
            if notice:
                notice(observation)
            fast = self.spotted or getattr(self.guard, "pursuing", False)
            interval = GUARD_ALERT_INTERVAL if fast else GUARD_PATROL_INTERVAL
            if self.elapsed - self.last_guard_move + 1e-9 >= interval:
                result = self.env.move_guard(self.guard.choose_action(observation))
                if result.events:
                    self.events = result.events
                self.last_guard_move = self.elapsed
                # Detection and red warning reflect the new guard location too.
                self.spotted = self.env.observe_guard().visible_player is not None
                if self.spotted:
                    self.last_spotted = self.elapsed
