"""A* navigation on the guard's public, four-directional grid."""
from heapq import heappop, heappush

from .contracts import Action, DELTAS, GridMap, Position


def manhattan(a: Position, b: Position) -> int:
    """Estimate the remaining number of cardinal moves."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar_path(grid: GridMap, start: Position, goal: Position) -> tuple[Position, ...]:
    """Return a shortest path including start and goal, or () if unreachable."""
    if not grid.walkable(start) or not grid.walkable(goal):
        return ()

    # Queue entries are (estimated total cost, cost so far, cell).
    frontier = [(manhattan(start, goal), 0, start)]
    cost = {start: 0}
    parent = {start: None}

    while frontier:
        _, g, current = heappop(frontier)

        # Skip older queue entries superseded by a cheaper route.
        if g != cost[current]:
            continue

        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return tuple(reversed(path))

        for neighbor in grid.neighbors(current):
            new_cost = g + 1
            if neighbor not in cost or new_cost < cost[neighbor]:
                cost[neighbor] = new_cost
                parent[neighbor] = current
                priority = new_cost + manhattan(neighbor, goal)
                heappush(frontier, (priority, new_cost, neighbor))

    return ()


def next_action(path: tuple[Position, ...]) -> Action:
    """Translate the first edge of a path to a legal cardinal action."""
    if len(path) < 2:
        return Action.WAIT

    dx = path[1][0] - path[0][0]
    dy = path[1][1] - path[0][1]
    for action, delta in DELTAS.items():
        if delta == (dx, dy) and action != Action.WAIT:
            return action

    raise ValueError("Path must contain adjacent cardinal cells")
