"""Unit tests for motion prediction, observations, and belief invariants."""
import math
import unittest

from src.belief import BeliefTracker
from src.contracts import Action, GridMap, GuardObservation, SoundEvidence
from src.environment import Environment
from src.maze import generate_maze
from src.realtime import RealtimeGame
from src.guard_policies import RuleBasedGuard


GRID = GridMap((".......", ".......", ".......", ".......", "......."))


def obs(grid=GRID, guard=(0, 0), player=None, visible=(), sound=None, time=0):
    return GuardObservation(0, grid, guard, Action.RIGHT,
                            frozenset(visible) | {guard}, player, sound,
                            (Action.WAIT,), time)


class BeliefTests(unittest.TestCase):
    def assert_distribution(self, tracker):
        self.assertAlmostEqual(math.fsum(tracker.probabilities.values()), 1.0)
        for cell, probability in tracker.distribution:
            self.assertTrue(tracker.grid.walkable(cell))
            self.assertGreater(probability, 0.0)
            self.assertLessEqual(probability, 1.0)

    def test_uniform_prior_excludes_walls(self):
        tracker = BeliefTracker(GridMap((".#.", "...")))
        self.assertEqual(len(tracker.probabilities), 5)
        self.assertTrue(all(p == 0.2 for p in tracker.probabilities.values()))
        self.assert_distribution(tracker)

    def test_sighting_collapses_distribution(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(3, 2), visible={(3, 2)}))
        self.assertEqual(tracker.probabilities, {(3, 2): 1.0})

    def test_motion_stay_and_neighbor_probabilities(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(3, 2), visible={(3, 2)}))
        tracker.predict()
        self.assertAlmostEqual(tracker.probabilities[(3, 2)], 0.35)
        for neighbor in GRID.neighbors((3, 2)):
            self.assertAlmostEqual(tracker.probabilities[neighbor], 0.65 / 4)
        self.assert_distribution(tracker)

    def test_motion_cannot_cross_wall(self):
        grid = GridMap(("..#..", "..#.."))
        tracker = BeliefTracker(grid)
        tracker.update(obs(grid=grid, player=(1, 0), visible={(1, 0)}))
        for _ in range(20):
            tracker.predict()
        self.assertTrue(all(x < 2 for x, y in tracker.probabilities))
        self.assert_distribution(tracker)

    def test_negative_vision_removes_visible_cells(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(visible={(1, 0), (2, 0), (3, 0)}))
        self.assertTrue(not set(tracker.probabilities) & {(0, 0), (1, 0), (2, 0), (3, 0)})
        self.assert_distribution(tracker)

    def test_sound_softly_favors_matching_cell(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(guard=(3, 2), sound=SoundEvidence("east", "near")))
        self.assertGreater(tracker.probabilities[(4, 2)], tracker.probabilities[(2, 2)])
        self.assertGreater(tracker.probabilities[(2, 2)], 0)
        self.assert_distribution(tracker)

    def test_duplicate_sound_same_tick_is_idempotent(self):
        tracker = BeliefTracker(GRID)
        observation = obs(sound=SoundEvidence("east", "near"))
        tracker.update(observation)
        before = dict(tracker.probabilities)
        tracker.update(observation)
        for cell in before:
            self.assertAlmostEqual(tracker.probabilities[cell], before[cell])

    def test_sound_does_not_override_visual_information(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(1, 0), visible={(1, 0)},
                           sound=SoundEvidence("south", "far")))
        self.assertEqual(tracker.probabilities, {(1, 0): 1.0})

    def test_first_hidden_tick_spreads_last_seen_belief(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(3, 2), visible={(3, 2)}))
        tracker.update(obs(visible={(3, 2)}, time=1 / 60))
        self.assertNotIn((3, 2), tracker.probabilities)
        self.assertEqual(set(tracker.probabilities), set(GRID.neighbors((3, 2))))
        self.assert_distribution(tracker)

    def test_elapsed_time_not_turn_drives_prediction(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(3, 2), visible={(3, 2)}))
        tracker.update(obs(time=0.17))
        before = set(tracker.probabilities)
        tracker.update(obs(time=0.34))
        self.assertGreater(len(tracker.probabilities), len(before))
        self.assert_distribution(tracker)

    def test_conflicting_prior_recovers_only_to_unseen_cells(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(player=(1, 0), visible={(1, 0)}))
        tracker.update(obs(visible={(1, 0), (2, 0), (1, 1)}, time=0.01))
        self.assertEqual(tracker.recoveries, 1)
        self.assertTrue(not set(tracker.probabilities) & {(0, 0), (1, 0), (2, 0), (1, 1)})
        self.assert_distribution(tracker)

    def test_invalid_time_and_changed_map(self):
        tracker = BeliefTracker(GRID)
        tracker.update(obs(time=1))
        with self.assertRaises(ValueError):
            tracker.update(obs(time=0))
        with self.assertRaises(ValueError):
            tracker.update(obs(grid=GridMap(("...",)), time=2))

    def test_realtime_observations_keep_valid_beliefs(self):
        class TrackingGuard(RuleBasedGuard):
            def __init__(self, grid):
                super().__init__(seed=1)
                self.tracker = BeliefTracker(grid)

            def notice(self, observation):
                self.tracker.update(observation)
                super().notice(observation)

        for seed in range(3):
            scenario = generate_maze(seed)
            env = Environment(scenario)
            guard = TrackingGuard(scenario.grid)
            game = RealtimeGame(env, guard)
            for _ in range(120):
                game.update(1 / 60)
                self.assert_distribution(guard.tracker)
                if env.state.outcome != "playing":
                    break


if __name__ == "__main__":
    unittest.main()
