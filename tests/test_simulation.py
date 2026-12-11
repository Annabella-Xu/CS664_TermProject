"""Automated evaluation tests, without dependency on graphics or hardware."""
from dataclasses import asdict
from pathlib import Path
import csv
import tempfile
import unittest

from src.contracts import Action, MoveMode
from src.environment import Scenario
from src.maze import generate_maze
from src.simulation import RoutePlayer, run_experiment, run_trial, write_results
from src.strategies import STRATEGIES

SCENARIO = Scenario.from_text("#########\n#P..G.AE#\n#.......#\n#########")


class SimulationTests(unittest.TestCase):
    def test_player_route_reaches_both_objectives(self):
        player = RoutePlayer(SCENARIO)
        self.assertEqual(len(player.actions), 6)
        self.assertTrue(all(a == Action.RIGHT for a in player.actions))
        self.assertEqual(player.direction(6), Action.WAIT)

    def test_player_route_does_not_depend_on_guard_spawn(self):
        other = Scenario(SCENARIO.grid, SCENARIO.player_start, (1, 2),
                         SCENARIO.artifact, SCENARIO.exit)
        self.assertEqual(RoutePlayer(SCENARIO).actions, RoutePlayer(other).actions)

    def test_results_have_valid_outcomes_and_timing(self):
        for strategy in STRATEGIES:
            result = run_trial(SCENARIO, strategy, 664, MoveMode.WALK, 10)
            self.assertIn(result.outcome, ("captured", "escaped", "timeout"))
            self.assertLessEqual(result.elapsed_seconds, 10)
            self.assertGreater(result.guard_decisions, 0)
            self.assertGreaterEqual(result.observation_updates, result.guard_decisions)
            self.assertGreaterEqual(result.decision_ms_total, 0)
            self.assertGreaterEqual(result.notice_ms_total, 0)

    def test_timeout_is_recorded(self):
        scenario = Scenario.from_text("#############\n#P.......AEG#\n#...........#\n#############")
        result = run_trial(scenario, "reactive", 0, MoveMode.SNEAK, 1)
        self.assertEqual(result.outcome, "timeout")
        self.assertEqual(result.elapsed_seconds, 1.0)

    def test_reproducible_except_wall_clock_cost(self):
        scenario = generate_maze(664)
        for strategy in STRATEGIES:
            a = asdict(run_trial(scenario, strategy, 664, MoveMode.WALK))
            b = asdict(run_trial(scenario, strategy, 664, MoveMode.WALK))
            for key in ("decision_ms_total", "notice_ms_total"):
                del a[key], b[key]
            self.assertEqual(a, b)

    def test_experiment_pairs_all_modes_and_strategies(self):
        results = list(run_experiment(664, 2, 1))
        keys = {(r.map_seed, r.player_mode, r.strategy) for r in results}
        self.assertEqual(len(results), 18)
        self.assertEqual(keys, {(seed, mode.value, strategy)
                                for seed in (664, 665) for mode in MoveMode
                                for strategy in STRATEGIES})
        for seed in (664, 665):
            self.assertEqual(len({r.planned_player_moves for r in results
                                  if r.map_seed == seed}), 1)

    def test_csv_saves_every_trial(self):
        results = list(run_experiment(664, 1, 1))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trials.csv"
            self.assertEqual(write_results(path, results), 9)
            with path.open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 9)
            self.assertEqual(rows[0]["map_seed"], "664")
            self.assertIn("decision_ms_total", rows[0])
            self.assertIn("notice_ms_total", rows[0])


if __name__ == "__main__":
    unittest.main()
