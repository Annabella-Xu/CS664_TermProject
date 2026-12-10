"""Seeded connected maze layouts and reachable randomized objectives for A's maps."""
from collections import deque
import random

from .contracts import GridMap, Position
from .environment import Scenario


def distances(grid: GridMap, start: Position, blocked: Position | None = None):
    result, queue = {start: 0}, deque([start])
    while queue:
        current = queue.popleft()
        for cell in grid.neighbors(current):
            if cell not in result and cell != blocked:
                result[cell] = result[current] + 1
                queue.append(cell)
    return result


def generate_maze(seed: int, width: int = 21, height: int = 15) -> Scenario:
    """Random DFS corridors and extra loops, with no redundant block objects.

    The guard spawn is excluded from a verified player->chest->exit route, so
    even a waiting fixture cannot permanently block the level at spawn time.
    """
    if width < 9 or height < 9 or width % 2 == 0 or height % 2 == 0:
        raise ValueError("Maze dimensions must be odd and at least 9")
    rng = random.Random(seed)
    rows = [["#"] * width for _ in range(height)]
    start = (rng.randrange(1, width, 2), rng.randrange(1, height, 2))
    rows[start[1]][start[0]] = "."
    stack = [start]
    while stack:
        x, y = stack[-1]
        candidates = [(x + dx, y + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                      if 0 < x + dx < width - 1 and 0 < y + dy < height - 1
                      and rows[y + dy][x + dx] == "#"]
        if not candidates:
            stack.pop()
            continue
        nx, ny = rng.choice(candidates)
        rows[(y + ny) // 2][(x + nx) // 2] = rows[ny][nx] = "."
        stack.append((nx, ny))

    def grid():
        return GridMap(tuple("".join(row) for row in rows))

    # Add loops; they also provide bypasses around a moving guard.
    walls = [(x, y) for y in range(1, height - 1) for x in range(1, width - 1)
             if rows[y][x] == "#" and
             ((rows[y][x-1] == rows[y][x+1] == ".") or
              (rows[y-1][x] == rows[y+1][x] == "."))]
    rng.shuffle(walls)
    for x, y in walls[:max(4, width * height // 28)]:
        rows[y][x] = "."
    terrain = grid()
    from_start = distances(terrain, start)
    distant = [cell for cell, d in from_start.items() if d >= 6]
    artifact = rng.choice(distant)
    from_artifact = distances(terrain, artifact)
    exit_cell = rng.choice([c for c in from_start if c != start and
                            from_artifact[c] >= 5 and from_start[c] >= 4])
    # Find spawns that leave both objective routes reachable when occupied.
    guards = [c for c, d in from_start.items() if d >= 5 and c not in (artifact, exit_cell)]
    rng.shuffle(guards)
    guard = next((c for c in guards if artifact in distances(terrain, start, c)
                  and exit_cell in distances(terrain, artifact, c)), None)
    if guard is None:
        # A new deterministic attempt, avoiding a disconnected or blocked game.
        return generate_maze(seed + 1, width, height)
    for marker, (x, y) in (("P", start), ("G", guard), ("A", artifact), ("E", exit_cell)):
        rows[y][x] = marker
    return Scenario.from_text("\n".join("".join(row) for row in rows))
