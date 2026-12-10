from dataclasses import asdict, replace
from pathlib import Path
import unittest

from src.contracts import Action, GridMap, GuardObservation, MoveMode, PlayerAction
from src.environment import Environment, Scenario
from src.sensors import hear_sound, line_of_sight, player_visible_cells, visible_cells
from src.stub_guard import WaitingGuard

ROOT = Path(__file__).resolve().parent.parent
OPEN = "#######\n#P.A.E#\n#.....#\n#..G..#\n#######"


class MapTests(unittest.TestCase):
    def test_shipped_maps_load_and_hide_spawn_markers(self):
        for path in (ROOT / "maps").glob("*.txt"):
            with self.subTest(path=path):
                scenario = Scenario.load(path)
                self.assertNotIn("P", "".join(scenario.grid.rows))
                self.assertNotIn("G", "".join(scenario.grid.rows))

    def test_invalid_maps(self):
        invalid = ["", OPEN.replace("#######", "######", 1), OPEN.replace("A", "."),
                   OPEN.replace(".", "P", 1), OPEN.replace("A", "?"),
                   "#######\n#P#A.E#\n#######\n#G....#\n#######"]
        for text in invalid:
            with self.subTest(text=text), self.assertRaises(ValueError):
                Scenario.from_text(text)

    def test_grid_edges_are_not_walkable(self):
        grid = Scenario.from_text(OPEN).grid
        for pos in [(-1, 1), (1, -1), (7, 1), (1, 5), (0, 0)]:
            self.assertFalse(grid.walkable(pos))


class SensorTests(unittest.TestCase):
    def setUp(self):
        self.grid = GridMap((".......",) * 7)

    def test_player_sees_exactly_one_ring_and_map_edges(self):
        self.assertEqual(player_visible_cells(self.grid, (3, 3)),
                         {(x, y) for x in (2, 3, 4) for y in (2, 3, 4)})
        self.assertEqual(player_visible_cells(self.grid, (0, 0)),
                         {(0, 0), (1, 0), (0, 1), (1, 1)})

    def test_player_diagonal_ring_includes_cells_next_to_walls(self):
        grid = GridMap(("...", ".#.", "..."))
        cells = player_visible_cells(grid, (0, 1))
        self.assertIn((1, 1), cells)
        self.assertIn((1, 0), cells)
        self.assertIn((1, 2), cells)

    def test_cone_radius_and_facing(self):
        cells = visible_cells(self.grid, (3, 3), Action.RIGHT, 2)
        self.assertIn((5, 3), cells)
        self.assertIn((4, 2), cells)
        self.assertNotIn((2, 3), cells)
        self.assertNotIn((3, 2), cells)
        self.assertNotIn((5, 5), cells)
        self.assertEqual(visible_cells(self.grid, (3, 3), Action.UP, 0), {(3, 3)})

    def test_wall_blocks_cells_behind_it(self):
        grid = GridMap((".......", "...#...", "......."))
        self.assertFalse(line_of_sight(grid, (1, 1), (5, 1)))
        self.assertNotIn((5, 1), visible_cells(grid, (1, 1), Action.RIGHT))

    def test_diagonal_cannot_peek_through_corner(self):
        grid = GridMap((".#.", "#..", "..."))
        self.assertFalse(line_of_sight(grid, (0, 0), (1, 1)))

    def test_sight_is_symmetric_and_stays_in_bounds(self):
        grid = GridMap(("....", ".#..", "...."))
        for start in [(0, 0), (2, 0), (0, 2)]:
            for end in [(3, 2), (2, 2), (3, 0)]:
                self.assertEqual(line_of_sight(grid, start, end), line_of_sight(grid, end, start))
        self.assertFalse(line_of_sight(grid, (0, 0), (-1, 0)))

    def test_sound_radius_bands_and_silence(self):
        sound = hear_sound(self.grid, (1, 1), (3, 1), 2)
        self.assertEqual(asdict(sound), {"direction": "east", "distance_band": "near"})
        self.assertEqual(hear_sound(self.grid, (1, 1), (4, 1), 3).distance_band, "far")
        self.assertIsNone(hear_sound(self.grid, (1, 1), (4, 1), 2))
        self.assertIsNone(hear_sound(self.grid, (1, 1), (1, 1), 0))

    def test_sound_wall_detour_and_disconnection(self):
        grid = GridMap((".....", "..#..", "....."))
        self.assertIsNone(hear_sound(grid, (1, 1), (3, 1), 3))
        self.assertIsNotNone(hear_sound(grid, (1, 1), (3, 1), 4))
        sealed = GridMap(("..#..", "..#..", "..#.."))
        self.assertIsNone(hear_sound(sealed, (1, 1), (3, 1), 100))


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = Environment(Scenario.from_text(OPEN))
        self.stub = WaitingGuard()

    def move(self, direction, mode=MoveMode.WALK):
        return self.env.step(PlayerAction(direction, mode), self.stub)

    def test_walk_and_blocked_move_consume_one_turn(self):
        self.move(Action.UP)
        self.assertEqual(self.env.state.player, (1, 1))
        self.assertEqual(self.env.state.turn, 1)
        self.move(Action.RIGHT)
        self.assertEqual(self.env.state.player, (2, 1))
        self.assertEqual(self.env.state.turn, 2)

    def test_run_collects_artifact_on_intermediate_cell(self):
        self.env.state = replace(self.env.state, player=(2, 1))
        self.move(Action.RIGHT, MoveMode.RUN)
        self.assertEqual(self.env.state.player, (4, 1))
        self.assertTrue(self.env.state.has_artifact)

    def test_run_stops_at_wall(self):
        self.env.state = replace(self.env.state, player=(4, 2))
        self.move(Action.RIGHT, MoveMode.RUN)
        self.assertEqual(self.env.state.player, (5, 2))

    def test_escape_requires_artifact(self):
        self.env.state = replace(self.env.state, player=(5, 2))
        self.move(Action.UP)
        self.assertEqual(self.env.state.outcome, "playing")
        self.env.state = replace(self.env.state, has_artifact=True)
        self.move(Action.WAIT)
        self.assertEqual(self.env.state.outcome, "escaped")

    def test_escape_preempts_guard_action(self):
        class MustNotRun:
            def choose_action(self, observation):
                raise AssertionError("Guard must not act after escape")
        self.env.state = replace(self.env.state, player=(4, 1), has_artifact=True)
        result = self.env.step(PlayerAction(Action.RIGHT), MustNotRun())
        self.assertEqual(result.state.outcome, "escaped")

    def test_run_cannot_skip_over_guard(self):
        self.env.state = replace(self.env.state, player=(2, 3))
        self.move(Action.RIGHT, MoveMode.RUN)
        self.assertEqual(self.env.state.player, (3, 3))
        self.assertEqual(self.env.state.outcome, "captured")

    def test_guard_move_captures_player(self):
        self.env.state = replace(self.env.state, player=(2, 3))
        self.env.step_player(PlayerAction(Action.WAIT))
        result = self.env.step_guard(Action.LEFT)
        self.assertEqual(result.state.outcome, "captured")

    def test_guard_facing_changes_on_blocked_action_and_wait_retains_it(self):
        self.env.step_player(PlayerAction(Action.WAIT))
        self.env.step_guard(Action.DOWN)
        self.assertEqual(self.env.state.guard, (3, 3))
        self.assertEqual(self.env.state.facing, Action.DOWN)
        self.move(Action.WAIT)
        self.assertEqual(self.env.state.facing, Action.DOWN)

    def test_turn_order_and_terminal_lock(self):
        with self.assertRaises(RuntimeError):
            self.env.step_guard(Action.WAIT)
        self.env.step_player(PlayerAction(Action.WAIT))
        with self.assertRaises(RuntimeError):
            self.env.step_player(PlayerAction(Action.WAIT))
        self.env.step_guard(Action.WAIT)
        with self.assertRaises(RuntimeError):
            self.env.step_guard(Action.WAIT)
        self.env.state = replace(self.env.state, player=(2, 3))
        self.move(Action.RIGHT)
        with self.assertRaises(RuntimeError):
            self.move(Action.WAIT)

    def test_reset_restores_everything(self):
        initial = self.env.state
        self.move(Action.RIGHT, MoveMode.RUN)
        self.assertEqual(self.env.reset(), initial)
        self.assertEqual(self.env.phase, "player")
        self.assertIsNone(self.env.observe_guard().sound)

    def test_invalid_action_leaves_state_unchanged(self):
        initial = self.env.state
        with self.assertRaises(ValueError):
            self.env.step_player(PlayerAction("teleport"))
        self.assertEqual(self.env.state, initial)

    def test_observation_hides_unseen_player_and_has_no_true_state(self):
        self.env.state = replace(self.env.state, facing=Action.RIGHT)
        observation = self.env.observe_guard()
        self.assertIsNone(observation.visible_player)
        self.assertEqual(set(asdict(observation)), {
            "turn", "grid", "guard_position", "guard_facing", "visible_cells",
            "visible_player", "sound", "legal_actions", "simulation_time"})
        self.env.state = replace(self.env.state, player=(2, 1))
        self.assertEqual(self.env.observe_guard(), observation)

    def test_visible_player_is_reported(self):
        self.env.state = replace(self.env.state, player=(2, 3))
        self.assertEqual(self.env.observe_guard().visible_player, (2, 3))

    def test_noise_modes_and_no_stale_sound(self):
        for mode, noisy in [(MoveMode.SNEAK, False), (MoveMode.WALK, True), (MoveMode.RUN, True)]:
            self.env.reset()
            self.env.step_player(PlayerAction(Action.RIGHT, mode))
            self.assertEqual(self.env.observe_guard().sound is not None, noisy)
            self.env.step_guard(Action.WAIT)
            self.assertIsNone(self.env.observe_guard().sound)
            self.env.step_player(PlayerAction(Action.WAIT))
            self.assertIsNone(self.env.observe_guard().sound)
            self.env.step_guard(Action.WAIT)

    def test_policy_only_receives_contract_and_legal_actions(self):
        class RecordingGuard:
            def choose_action(inner_self, observation):
                self.assertIsInstance(observation, GuardObservation)
                self.assertNotIn(Action.DOWN, observation.legal_actions)
                self.assertIn(Action.WAIT, observation.legal_actions)
                return Action.UP
        self.env.step(PlayerAction(Action.WAIT), RecordingGuard())
        self.assertEqual(self.env.state.guard, (3, 2))


if __name__ == "__main__":
    unittest.main()
