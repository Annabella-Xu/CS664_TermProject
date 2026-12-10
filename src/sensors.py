"""Deterministic limited vision and wall-aware, coarse sound observations."""
from collections import deque

from .contracts import (Action, DELTAS, FootstepCue, GridMap, LightCue,
                        Position, SoundEvidence)


def player_visible_cells(grid: GridMap, origin: Position) -> frozenset[Position]:
    """Full 3x3 proximity ring, including all diagonals and blocking surfaces.

    This immediate player awareness differs from the guard's occluded cone.
    Walls still block longer-range light; no exploration memory is retained.
    """
    x, y = origin
    result = set()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cell = (x + dx, y + dy)
            if not (0 <= cell[0] < grid.width and 0 <= cell[1] < grid.height):
                continue
            result.add(cell)
    return frozenset(result)


def line_of_sight(grid: GridMap, start: Position, end: Position) -> bool:
    """Supercover ray: touching either wall at a diagonal corner blocks sight."""
    if not grid.walkable(start) or not grid.walkable(end):
        return False
    x, y = start
    nx, ny = abs(end[0] - x), abs(end[1] - y)
    sx = 1 if end[0] > x else -1
    sy = 1 if end[1] > y else -1
    ix = iy = 0
    while ix < nx or iy < ny:
        decision = (1 + 2 * ix) * ny - (1 + 2 * iy) * nx
        if decision == 0:
            if not grid.walkable((x + sx, y)) or not grid.walkable((x, y + sy)):
                return False
            x, y, ix, iy = x + sx, y + sy, ix + 1, iy + 1
        elif decision < 0:
            x, ix = x + sx, ix + 1
        else:
            y, iy = y + sy, iy + 1
        if not grid.walkable((x, y)):
            return False
    return True


def visible_cells(grid: GridMap, origin: Position, facing: Action,
                  radius: int = 5) -> frozenset[Position]:
    if facing == Action.WAIT or radius < 0:
        raise ValueError("Vision requires a cardinal facing and nonnegative radius")
    fx, fy = DELTAS[facing]
    result = {origin}
    for y in range(max(0, origin[1] - radius), min(grid.height, origin[1] + radius + 1)):
        for x in range(max(0, origin[0] - radius), min(grid.width, origin[0] + radius + 1)):
            dx, dy = x - origin[0], y - origin[1]
            forward, side = dx * fx + dy * fy, dx * fy - dy * fx
            if (forward >= abs(side) and dx * dx + dy * dy <= radius * radius
                    and line_of_sight(grid, origin, (x, y))):
                result.add((x, y))
    return frozenset(result)


def acoustic_distance(grid: GridMap, listener: Position, source: Position,
                      radius: int) -> int | None:
    """Bounded shortest acoustic path; obstacles block and corners add distance."""
    if radius < 0 or not grid.walkable(listener) or not grid.walkable(source):
        return None
    queue = deque([(listener, 0)])
    seen = {listener}
    while queue:
        cell, steps = queue.popleft()
        if cell == source:
            return steps
        if steps >= radius:
            continue
        for neighbor in grid.neighbors(cell):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append((neighbor, steps + 1))
    return None


def bearing(listener: Position, source: Position) -> str:
    dx, dy = source[0] - listener[0], source[1] - listener[1]
    vertical = "north" if dy < 0 else "south" if dy > 0 else ""
    horizontal = "west" if dx < 0 else "east" if dx > 0 else ""
    return vertical + horizontal or "here"


def hear_footsteps(grid: GridMap, listener: Position, source: Position,
                   turn: int, radius: int = 6) -> FootstepCue | None:
    distance = acoustic_distance(grid, listener, source, radius)
    if distance is None:
        return None
    return FootstepCue(bearing(listener, source), (radius + 1 - distance) / (radius + 1), turn)


def treasure_light(grid: GridMap, listener: Position, source: Position,
                   radius: int = 4) -> LightCue | None:
    """Faint light spreads through nearby open passages, including corners.

    Four cardinal floor steps maximum: a wall cannot transmit light, but an
    open route around a corner can. Extra attenuation applies off direct sight.
    """
    distance = acoustic_distance(grid, listener, source, radius)
    if distance is None:
        return None
    attenuation = 1.0 if line_of_sight(grid, listener, source) else 0.4
    return LightCue(bearing(listener, source), attenuation * 0.35 * (radius + 1 - distance) / (radius + 1))


def hear_sound(grid: GridMap, listener: Position, source: Position,
               noise_radius: int) -> SoundEvidence | None:
    """Guard's existing coarse player-noise model (unchanged contract)."""
    if noise_radius <= 0:
        return None
    distance = acoustic_distance(grid, listener, source, noise_radius)
    if distance is None:
        return None
    dx, dy = source[0] - listener[0], source[1] - listener[1]
    if dx == dy == 0:
        direction = "here"
    elif abs(dx) >= abs(dy):
        direction = "east" if dx > 0 else "west"
    else:
        direction = "south" if dy > 0 else "north"
    return SoundEvidence(direction, "near" if distance <= 2 else "far")
