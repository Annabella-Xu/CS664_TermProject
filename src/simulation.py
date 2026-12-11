"""Reproducible, non-graphical trials of the realtime museum game."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from time import perf_counter_ns

from .contracts import Action, GuardObservation, MoveMode
from .environment import Environment, Scenario
from .maze import generate_maze
from .pathfinding import astar_path, next_action
from .realtime import FIXED_STEP, RealtimeGame
from .strategies import STRATEGIES, make_guard


class RoutePlayer:
    """Controlled player: shortest static route to chest, then exit.

    This experimental agent knows the floor plan and objectives, unlike a
    human player under fog. It never reads the guard's position or adapts the
    route to the tested guard, so paired trials have identical planned inputs.
    """

    def __init__(self, scenario):
        first = astar_path(scenario.grid, scenario.player_start, scenario.artifact)
        second = astar_path(scenario.grid, scenario.artifact, scenario.exit)
        if not first or not second:
            raise ValueError("Objectives must be reachable")
        path = first + second[1:]
        self.actions = tuple(next_action(path[i:i + 2])
                             for i in range(len(path) - 1))

    def direction(self, completed_moves):
        if completed_moves >= len(self.actions):
            return Action.WAIT
        return self.actions[completed_moves]


class TimedGuard:
    """Instrument the existing policy without changing observations or timing."""

    def __init__(self, policy):
        self.policy = policy
        self.notice_ns = self.decision_ns = 0
        self.notices = self.decisions = 0

    @property
    def pursuing(self):
        return self.policy.pursuing

    def notice(self, observation: GuardObservation):
        start = perf_counter_ns()
        self.policy.notice(observation)
        self.notice_ns += perf_counter_ns() - start
        self.notices += 1

    def choose_action(self, observation: GuardObservation):
        start = perf_counter_ns()
        action = self.policy.choose_action(observation)
        self.decision_ns += perf_counter_ns() - start
        self.decisions += 1
        if action not in observation.legal_actions:
            raise ValueError(f"Policy returned illegal action: {action}")
        return action


@dataclass(frozen=True)
class TrialResult:
    map_seed: int
    guard_seed: int
    strategy: str
    player_mode: str
    outcome: str
    elapsed_seconds: float
    artifact_collected: bool
    planned_player_moves: int
    player_moves: int
    guard_decisions: int
    observation_updates: int
    decision_ms_total: float
    notice_ms_total: float


def run_trial(scenario: Scenario, strategy: str, map_seed: int,
              mode: MoveMode, max_seconds: int = 60) -> TrialResult:
    """Run the same 60 Hz scheduler used in the actual Pygame game."""
    if max_seconds <= 0:
        raise ValueError("max_seconds must be positive")
    mode = MoveMode(mode)
    env = Environment(scenario)
    player = RoutePlayer(scenario)
    guard = TimedGuard(make_guard(strategy, map_seed))
    game = RealtimeGame(env, guard)

    for _ in range(max_seconds * 60):
        if env.state.outcome != "playing":
            break
        direction = player.direction(env.state.turn)
        game.update(FIXED_STEP, direction, mode)

    outcome = env.state.outcome
    if outcome == "playing":
        outcome = "timeout"
    return TrialResult(
        map_seed=map_seed, guard_seed=map_seed, strategy=strategy,
        player_mode=mode.value, outcome=outcome,
        elapsed_seconds=round(game.elapsed, 6),
        artifact_collected=env.state.has_artifact,
        planned_player_moves=len(player.actions), player_moves=env.state.turn,
        guard_decisions=guard.decisions, observation_updates=guard.notices,
        decision_ms_total=guard.decision_ns / 1e6,
        notice_ms_total=guard.notice_ns / 1e6,
    )


def run_experiment(start_seed=664, trials=30, max_seconds=60):
    """Each map seed is tested against every guard and every movement mode."""
    if trials <= 0 or max_seconds <= 0:
        raise ValueError("trials and max_seconds must be positive")
    for seed in range(start_seed, start_seed + trials):
        scenario = generate_maze(seed)
        for mode in MoveMode:
            for strategy in STRATEGIES:
                yield run_trial(scenario, strategy, seed, mode, max_seconds)


def write_results(path, results):
    """Save one row for each run; no outcome is discarded."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=[f.name for f in fields(TrialResult)])
        writer.writeheader()
        count = 0
        for result in results:
            writer.writerow(asdict(result))
            count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-seed", type=int, default=664)
    parser.add_argument("--trials", type=int, default=30,
                        help="Number of distinct maze seeds")
    parser.add_argument("--max-seconds", type=int, default=60)
    parser.add_argument("--output", type=Path, default=Path("results/guard_trials.csv"))
    args = parser.parse_args()
    if args.trials <= 0 or args.max_seconds <= 0:
        parser.error("--trials and --max-seconds must be positive")
    count = write_results(args.output, run_experiment(args.start_seed, args.trials,
                                                       args.max_seconds))
    print(f"Completed {count} trials. Saved results to {args.output}")


if __name__ == "__main__":
    main()
