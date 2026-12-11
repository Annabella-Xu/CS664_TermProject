"""Verify A* independently of the guard policy and Pygame."""
import unittest
from collections import deque
from pathlib import Path

from src.contracts import Action, GridMap
from src.environment import Scenario
from src.maze import generate_maze
from src.pathfinding import astar_path, manhattan, next_action


def bfs_distance(grid, start, goal):
    """Independent shortest-distance reference for unit-cost edges."""
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        cell, distance = queue.popleft()
        if cell == goal:
            return distance
        for neighbor in grid.neighbors(cell):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append((neighbor, distance + 1))
    return None


class PathfindingTests(unittest.TestCase):
    def assert_shortest_path(self, grid, start, goal):
        path = astar_path(grid, start, goal)
        self.assertTrue(path)
        self.assertEqual(path[0], start)
        self.assertEqual(path[-1], goal)
        self.assertTrue(all(grid.walkable(cell) for cell in path))
        for a, b in zip(path, path[1:]):
            self.assertEqual(manhattan(a, b), 1)
        self.assertEqual(len(path) - 1, bfs_distance(grid, start, goal))

    def test_manhattan(self):
        self.assertEqual(manhattan((1, 2), (4, 6)), 7)

    def test_straight_path(self):
        grid = GridMap((".....",))
        self.assertEqual(astar_path(grid, (0, 0), (4, 0)),
                         ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0)))

    def test_detour_around_wall(self):
        grid = GridMap(("..#..", "..#..", "....."))
        start, goal = (1, 0), (3, 0)
        self.assert_shortest_path(grid, start, goal)
        self.assertEqual(len(astar_path(grid, start, goal)) - 1, 6)
        self.assertEqual(next_action(astar_path(grid, start, goal)), Action.DOWN)

    def test_unreachable(self):
        grid = GridMap(("..#..", "..#.."))
        self.assertEqual(astar_path(grid, (0, 0), (4, 0)), ())

    def test_invalid_endpoints(self):
        grid = GridMap((".#.",))
        self.assertEqual(astar_path(grid, (-1, 0), (2, 0)), ())
        self.assertEqual(astar_path(grid, (0, 0), (1, 0)), ())

    def test_already_at_goal(self):
        grid = GridMap(("...",))
        path = astar_path(grid, (1, 0), (1, 0))
        self.assertEqual(path, ((1, 0),))
        self.assertEqual(next_action(path), Action.WAIT)

    def test_action_conversion(self):
        self.assertEqual(next_action(((1, 1), (1, 0))), Action.UP)
        self.assertEqual(next_action(((1, 1), (1, 2))), Action.DOWN)
        self.assertEqual(next_action(((1, 1), (0, 1))), Action.LEFT)
        self.assertEqual(next_action(((1, 1), (2, 1))), Action.RIGHT)
        self.assertEqual(next_action(()), Action.WAIT)
        with self.assertRaises(ValueError):
            next_action(((0, 0), (1, 1)))

    def test_existing_maps_match_bfs(self):
        maps = Path(__file__).resolve().parents[1] / "maps"
        for path in sorted(maps.glob("*.txt")):
            with self.subTest(map=path.name):
                scenario = Scenario.load(path)
                self.assert_shortest_path(scenario.grid, scenario.guard_start,
                                          scenario.artifact)

    def test_generated_mazes_match_bfs(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                scenario = generate_maze(seed)
                self.assert_shortest_path(scenario.grid, scenario.guard_start,
                                          scenario.exit)


if __name__ == "__main__":
    unittest.main()
