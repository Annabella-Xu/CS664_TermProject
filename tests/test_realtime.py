from dataclasses import replace
import unittest

from src.contracts import Action, MoveMode, PlayerAction
from src.demo_guard import DemoPatrolGuard
from src.environment import Environment, Scenario
from src.realtime import RealtimeGame
from src.stub_guard import WaitingGuard


def room():
    return Environment(Scenario.from_text(
        "########################################\n"
        "#P...................................AE#\n"
        "#......................................#\n"
        "#....................................G.#\n"
        "########################################"))


def advance(game, seconds, direction=None, mode=MoveMode.WALK, dt=1 / 60):
    for _ in range(round(seconds / dt)):
        game.update(dt, direction, mode)


class CountingGuard:
    def __init__(self):
        self.actions = 0

    def choose_action(self, observation):
        self.actions += 1
        return Action.LEFT


class RealtimeTests(unittest.TestCase):
    def test_guard_keeps_moving_when_player_is_idle(self):
        env, guard = room(), CountingGuard()
        game = RealtimeGame(env, guard)
        player, start_guard = env.state.player, env.state.guard
        advance(game, 1.0)
        self.assertEqual(env.state.player, player)
        self.assertEqual(env.state.guard, (start_guard[0] - 3, start_guard[1]))
        self.assertEqual(guard.actions, 3)
        self.assertEqual(env.state.turn, 0)
        self.assertAlmostEqual(env.observe_guard().simulation_time, 1.0)

    def test_sneak_walk_run_have_distinct_rates_and_run_is_one_cell_per_step(self):
        progress = []
        for mode in (MoveMode.SNEAK, MoveMode.WALK, MoveMode.RUN):
            env = room()
            game = RealtimeGame(env, WaitingGuard())
            advance(game, 1.0, Action.RIGHT, mode)
            progress.append(env.state.player[0] - 1)
            self.assertEqual(progress[-1], env.state.turn)
        self.assertEqual(progress, [3, 4, 6])

    def test_speed_is_independent_of_render_frame_rate(self):
        snapshots = []
        for dt in (1 / 120, 1 / 60, 1 / 20):
            env, guard = room(), CountingGuard()
            game = RealtimeGame(env, guard)
            advance(game, 1.0, Action.RIGHT, MoveMode.RUN, dt)
            snapshots.append((env.state, guard.actions))
        self.assertEqual(snapshots[0], snapshots[1])
        self.assertEqual(snapshots[1], snapshots[2])

    def test_pause_freezes_time_actors_and_cues_without_catchup(self):
        env = room()
        game = RealtimeGame(env, CountingGuard())
        game.update(0.2, Action.RIGHT)
        before = env.state, game.elapsed, game.accumulator
        game.update(30, Action.RIGHT, paused=True)
        self.assertEqual((env.state, game.elapsed, game.accumulator), before)
        game.update(1 / 60)
        self.assertLess(game.elapsed - before[1], 0.02)

    def test_long_stall_is_capped_and_invalid_time_rejected(self):
        game = RealtimeGame(room(), CountingGuard())
        game.update(20, Action.RIGHT)
        self.assertLessEqual(game.elapsed, 0.25 + 1e-9)
        for seconds in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                game.update(seconds)

    def test_run_cannot_cross_guard_or_wall_and_ended_game_freezes(self):
        env = room()
        env.state = replace(env.state, guard=(2, 1))
        game = RealtimeGame(env, WaitingGuard())
        game.update(0.25, Action.RIGHT, MoveMode.RUN)
        self.assertEqual(env.state.outcome, "captured")
        self.assertEqual(env.state.player, (2, 1))
        before = game.elapsed, env.state
        game.update(0.25, Action.RIGHT)
        self.assertEqual((game.elapsed, env.state), before)
        env = room()
        game = RealtimeGame(env, WaitingGuard())
        game.update(0.25, Action.UP, MoveMode.RUN)
        self.assertEqual(env.state.player, (1, 1))

    def test_pickup_and_escape_are_immediate_without_waiting_for_guard(self):
        env, guard = room(), CountingGuard()
        env.state = replace(env.state, player=(36, 1))
        game = RealtimeGame(env, guard)
        game.update(1 / 60, Action.RIGHT)
        self.assertTrue(env.state.has_artifact)
        advance(game, 0.25, Action.RIGHT)
        self.assertEqual(env.state.outcome, "escaped")
        self.assertEqual(guard.actions, 0)

    def test_guard_noise_has_independent_event_ids_and_expires(self):
        env = room()
        env.state = replace(env.state, player=(32, 3))
        env.move_guard(Action.LEFT)
        first = env.observe_player().footsteps
        self.assertIsNotNone(first)
        env.move_guard(Action.LEFT)
        second = env.observe_player().footsteps
        self.assertGreater(second.turn, first.turn)
        self.assertGreater(second.volume, first.volume)
        self.assertEqual(env.state.turn, 0)
        env.advance_time(0.31)
        self.assertIsNone(env.observe_player().footsteps)

    def test_player_noise_stays_at_emission_cell_then_expires(self):
        env = room()
        env.state = replace(env.state, guard=(5, 1))
        env.move_player(PlayerAction(Action.RIGHT, MoveMode.WALK))
        self.assertIsNotNone(env.observe_guard().sound)
        env.move_player(PlayerAction(Action.DOWN, MoveMode.SNEAK))
        self.assertEqual(env._noises[0][0], (2, 1))
        self.assertIsNotNone(env.observe_guard().sound)
        env.advance_time(0.66)
        self.assertIsNone(env.observe_guard().sound)

    def test_detection_warning_and_demo_chase_use_only_last_seen_position(self):
        env = room()
        env.state = replace(env.state, guard=(5, 1), facing=Action.LEFT)
        policy = DemoPatrolGuard(1)
        game = RealtimeGame(env, policy)
        game.update(1 / 60)
        self.assertTrue(game.spotted)
        self.assertEqual(game.alert_level, 1)
        self.assertEqual(policy.target, (1, 1))
        env.state = replace(env.state, facing=Action.RIGHT, player=(1, 3))
        game.update(1 / 60)
        self.assertFalse(game.spotted)
        self.assertEqual(policy.target, (1, 1))
        self.assertGreater(game.alert_level, 0)
        policy.advance_time(4.1)
        policy.notice(env.observe_guard())
        self.assertIsNone(policy.target)

    def test_seen_guard_acts_faster_than_patrol(self):
        counts = []
        for seen in (False, True):
            env, guard = room(), CountingGuard()
            if seen:
                env.state = replace(env.state, guard=(6, 1), facing=Action.LEFT)
            game = RealtimeGame(env, guard)
            advance(game, 0.8)
            counts.append(guard.actions)
        self.assertEqual(counts, [2, 3])


if __name__ == "__main__":
    unittest.main()
