"""Tests of the three comparable guard policies."""
import unittest

from src.contracts import Action, DELTAS, GridMap, GuardObservation, SoundEvidence
from src.environment import Environment, Scenario
from src.guard_policies import GuardState, RuleBasedGuard
from src.realtime import RealtimeGame
from src.strategies import STRATEGIES, ReactiveGuard, ProbabilisticGuard, make_guard


GRID = GridMap((".......", ".......", ".......", ".......", "......."))


def obs(pos=(1, 1), visible=None, sound=None, time=0.0, cells=(), grid=GRID):
    legal = tuple(a for a, (dx, dy) in DELTAS.items()
                  if grid.walkable((pos[0] + dx, pos[1] + dy)))
    return GuardObservation(0, grid, pos, Action.RIGHT,
                            frozenset(cells) | {pos}, visible, sound, legal, time)


class StrategyTests(unittest.TestCase):
    def test_factory_creates_fresh_policies(self):
        for name, cls in zip(STRATEGIES, (ReactiveGuard, RuleBasedGuard, ProbabilisticGuard)):
            self.assertIsInstance(make_guard(name), cls)
            self.assertIsNot(make_guard(name), make_guard(name))
        with self.assertRaises(ValueError):
            make_guard("unknown")

    def test_reactive_forgets_immediately(self):
        guard = ReactiveGuard()
        self.assertEqual(guard.choose_action(obs(visible=(4, 1))), Action.RIGHT)
        guard.notice(obs(time=0.1))
        self.assertFalse(guard.pursuing)
        self.assertIsNone(guard.debug_data.target)

    def test_reactive_ignores_sound(self):
        a, b = ReactiveGuard(7), ReactiveGuard(7)
        self.assertEqual(a.choose_action(obs(sound=SoundEvidence("east", "near"))),
                         b.choose_action(obs()))
        self.assertFalse(a.pursuing)

    def test_all_patrols_start_seeded_and_legal(self):
        for name in STRATEGIES:
            a, b = make_guard(name, 7), make_guard(name, 7)
            for i in range(10):
                observation = obs(time=i * 0.32)
                action = a.choose_action(observation)
                self.assertEqual(action, b.choose_action(observation))
                self.assertIn(action, observation.legal_actions)
                self.assertFalse(a.pursuing)

    def test_belief_chase_is_same_as_rule_chase(self):
        observation = obs(visible=(4, 1), sound=SoundEvidence("south", "near"))
        a, b = ProbabilisticGuard(), RuleBasedGuard()
        self.assertEqual(a.choose_action(observation), b.choose_action(observation))
        self.assertEqual(a.debug_data.path, b.debug_data.path)
        self.assertEqual(a.debug_data.belief, (((4, 1), 1.0),))

    def test_belief_retargets_when_last_seen_cell_is_empty(self):
        guard = ProbabilisticGuard()
        guard.choose_action(obs(visible=(3, 1)))
        action = guard.choose_action(obs(time=0.32, cells=((3, 1),)))
        self.assertEqual(guard.state, GuardState.INVESTIGATE)
        self.assertNotEqual(guard.target, (3, 1))
        self.assertNotIn((3, 1), dict(guard.debug_data.belief))
        self.assertIn(action, obs().legal_actions)
        self.assertEqual(guard.path[-1], guard.target)

    def test_belief_sounds_trigger_search_not_exact_player_location(self):
        guard = ProbabilisticGuard()
        observation = obs(sound=SoundEvidence("east", "near"))
        guard.choose_action(observation)
        self.assertEqual(guard.state, GuardState.INVESTIGATE)
        self.assertTrue(guard.pursuing)
        self.assertAlmostEqual(sum(p for _, p in guard.debug_data.belief), 1.0)
        self.assertGreater(len(guard.debug_data.belief), 1)
        deadline = guard.deadline
        guard.choose_action(obs(sound=observation.sound, time=0.32))
        self.assertEqual(guard.deadline, deadline)

    def test_belief_search_prioritizes_probability_and_floor_distance(self):
        grid = GridMap((".....", "..#..", "....."))
        guard = ProbabilisticGuard()
        observation = obs(grid=grid)
        guard.notice(observation)
        # Same probability, but the wall makes (3, 1) farther by floor distance.
        guard.tracker.probabilities = {(3, 1): 0.5, (1, 2): 0.5}
        self.assertEqual(guard._belief_target(observation), (1, 2))
        guard.tracker.probabilities = {(3, 1): 0.9, (1, 2): 0.1}
        self.assertEqual(guard._belief_target(observation), (3, 1))

    def test_belief_alert_times_out(self):
        guard = ProbabilisticGuard()
        guard.choose_action(obs(visible=(4, 1)))
        guard.choose_action(obs(time=0.1))
        guard.choose_action(obs(time=4.2))
        self.assertEqual(guard.state, GuardState.SEARCH)
        guard.choose_action(obs(time=7.3))
        self.assertEqual(guard.state, GuardState.PATROL)
        self.assertFalse(guard.pursuing)

    def test_belief_reacquires_player(self):
        guard = ProbabilisticGuard()
        guard.choose_action(obs(visible=(4, 1)))
        guard.choose_action(obs(time=0.32))
        guard.choose_action(obs(time=0.64, visible=(1, 2)))
        self.assertEqual(guard.state, GuardState.CHASE)
        self.assertEqual(guard.debug_data.belief, (((1, 2), 1.0),))

    def test_realtime_all_strategies(self):
        scenario = Scenario.from_text("#########\n#P..G.AE#\n#.......#\n#########")
        for name in STRATEGIES:
            env = Environment(scenario)
            game = RealtimeGame(env, make_guard(name))
            for _ in range(120):
                game.update(1 / 60)
            self.assertEqual(env.state.outcome, "captured", name)


if __name__ == "__main__":
    unittest.main()
