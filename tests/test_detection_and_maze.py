from dataclasses import replace
import unittest

from src.contracts import Action, GridMap, PlayerAction
from src.demo_guard import DemoPatrolGuard
from src.environment import Environment, Scenario
from src.maze import distances, generate_maze
from src.sensors import acoustic_distance, hear_footsteps, treasure_light


class DetectionTests(unittest.TestCase):
    def test_footstep_cutoff_loudness_and_direction(self):
        grid = GridMap(("..........",) * 3)
        volumes = [hear_footsteps(grid, (1, 1), (x, 1), 1).volume for x in range(2, 8)]
        self.assertEqual(volumes, sorted(volumes, reverse=True))
        self.assertGreater(volumes[0], volumes[-1])
        self.assertGreater(volumes[-1], 0)
        self.assertIsNone(hear_footsteps(grid, (1, 1), (8, 1), 1))
        self.assertEqual(hear_footsteps(grid, (1, 1), (2, 1), 1).direction, "east")

    def test_walls_weaken_light_around_corners_and_attenuate_sound(self):
        grid = GridMap((".......", "...#...", "......."))
        self.assertIsNotNone(treasure_light(grid, (2, 1), (4, 1)))
        self.assertEqual(acoustic_distance(grid, (2, 1), (4, 1), 6), 4)
        open_grid = GridMap((".......",) * 3)
        self.assertLess(treasure_light(grid, (2, 1), (4, 1)).strength,
                        treasure_light(open_grid, (2, 1), (4, 1)).strength)
        self.assertLess(hear_footsteps(grid, (2, 1), (4, 1), 1).volume,
                        hear_footsteps(open_grid, (2, 1), (4, 1), 1).volume)
        sealed = GridMap(("...#...", "...#...", "...#..."))
        self.assertIsNone(hear_footsteps(sealed, (2, 1), (4, 1), 1))
        self.assertIsNone(treasure_light(sealed, (2, 1), (4, 1)))

    def test_chest_light_is_faint_distance_limited_and_brighter_up_close(self):
        grid = GridMap(("..........",) * 3)
        far = treasure_light(grid, (1, 1), (5, 1))
        near = treasure_light(grid, (4, 1), (5, 1))
        self.assertGreater(near.strength, far.strength)
        self.assertLessEqual(near.strength, 0.35)
        self.assertIsNone(treasure_light(grid, (0, 1), (5, 1)))

    def test_only_successful_guard_moves_make_sound_and_collection_extinguishes_light(self):
        env = Environment(Scenario.from_text("#######\n#P.A.E#\n#.....#\n#..G..#\n#######"))
        self.assertIsNone(env.observe_player().footsteps)
        self.assertIsNotNone(env.observe_player().treasure_light)
        env.step_player(PlayerAction(Action.WAIT))
        env.step_guard(Action.UP)
        self.assertIsNotNone(env.observe_player().footsteps)
        self.assertEqual(env.observe_player().footsteps.turn, 1)
        env.step_player(PlayerAction(Action.WAIT))
        env.step_guard(Action.WAIT)
        self.assertIsNone(env.observe_player().footsteps)
        env.state = replace(env.state, has_artifact=True)
        self.assertIsNone(env.observe_player().treasure_light)
        env.reset()
        env.step_player(PlayerAction(Action.WAIT))
        env.step_guard(Action.DOWN)  # blocked by outer wall
        self.assertIsNone(env.observe_player().footsteps)


class MazeTests(unittest.TestCase):
    def test_generated_levels_have_connected_walls_no_blocks_and_guard_safe_routes(self):
        for seed in range(100):
            with self.subTest(seed=seed):
                scenario = generate_maze(seed)
                all_floors = {(x, y) for y in range(scenario.grid.height)
                              for x in range(scenario.grid.width) if scenario.grid.walkable((x, y))}
                self.assertEqual(set(distances(scenario.grid, scenario.player_start)), all_floors)
                self.assertNotIn("O", "".join(scenario.grid.rows))
                self.assertEqual(len({scenario.player_start, scenario.guard_start,
                                      scenario.artifact, scenario.exit}), 4)
                self.assertIn(scenario.artifact, distances(scenario.grid, scenario.player_start,
                                                         scenario.guard_start))
                self.assertIn(scenario.exit, distances(scenario.grid, scenario.artifact,
                                                     scenario.guard_start))
                self.assertTrue(all(c == "#" for c in scenario.grid.rows[0] + scenario.grid.rows[-1]))

    def test_seed_reproducibility_and_varied_layouts_and_spawns(self):
        self.assertEqual(generate_maze(664), generate_maze(664))
        samples = [generate_maze(seed) for seed in range(8)]
        self.assertEqual(len({s.grid.rows for s in samples}), 8)
        for attr in ("player_start", "guard_start", "artifact", "exit"):
            self.assertGreater(len({getattr(s, attr) for s in samples}), 1)

    def test_small_supported_maze_and_rejected_dimensions(self):
        for seed in range(20):
            self.assertEqual(generate_maze(seed, 9, 9).grid.width, 9)
        for width, height in [(8, 9), (9, 8), (7, 9), (10, 15)]:
            with self.assertRaises(ValueError):
                generate_maze(1, width, height)

    def test_demonstration_patrol_moves_legally_and_resets_with_seed(self):
        env = Environment(generate_maze(664))
        guard = DemoPatrolGuard(664)
        first = guard.choose_action(env.observe_guard())
        self.assertEqual(DemoPatrolGuard(664).choose_action(env.observe_guard()), first)
        observation = env.observe_guard()
        self.assertIn(first, observation.legal_actions)
        self.assertNotEqual(first, Action.WAIT)


if __name__ == "__main__":
    unittest.main()
