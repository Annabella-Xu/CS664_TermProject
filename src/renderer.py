"""Pygame presentation. Receives privileged state separately from policy input."""
from __future__ import annotations

import math
import pygame

from .contracts import DELTAS, GuardDebugData, MoveMode
from .environment import Environment
from .sensors import bearing

BG = (13, 20, 31)
PANEL = (20, 30, 44)
FLOOR = (29, 42, 56)
WALL = (54, 66, 81)
INK = (227, 234, 241)
MUTED = (151, 169, 187)
GOLD = (240, 193, 93)
CYAN = (86, 218, 213)
RED = (245, 114, 123)
UNKNOWN = (8, 12, 19)


class Renderer:
    def __init__(self, env: Environment):
        pygame.init()
        self.cell = max(10, min(48, 880 // env.scenario.grid.width,
                                680 // env.scenario.grid.height))
        self.map_width = env.scenario.grid.width * self.cell
        self.map_height = env.scenario.grid.height * self.cell
        self.width = max(1000, self.map_width + 340)
        self.height = max(760, self.map_height + 152)
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Museum Heist | Member A environment")
        self.font = pygame.font.SysFont("Helvetica", 18)
        self.small = pygame.font.SysFont("Helvetica", 15)
        self.title = pygame.font.SysFont("Helvetica", 32, bold=True)
        self.clock = pygame.time.Clock()
        self.show_vision = False
        self.show_debug = False
        self.show_help = False
        self.level = 1
        self.seed = None
        self.audio_status = "ON"
        self.elapsed = 0.0
        self.alert_level = 0.0
        self.paused = False

    def text(self, value, position, color=INK, font=None):
        self.screen.blit((font or self.font).render(str(value), True, color), position)

    def center(self, cell):
        return (32 + cell[0] * self.cell + self.cell // 2,
                104 + cell[1] * self.cell + self.cell // 2)

    def tile(self, cell, inset=1):
        return pygame.Rect(32 + cell[0] * self.cell + inset,
                           104 + cell[1] * self.cell + inset,
                           self.cell - 2 * inset, self.cell - 2 * inset)

    def draw(self, env: Environment, mode: MoveMode, events: tuple[str, ...],
             debug: GuardDebugData = GuardDebugData()):
        self.screen.fill(BG)
        state, grid = env.state, env.scenario.grid
        observation = env.observe_guard()
        player_observation = env.observe_player()
        player_view = player_observation.visible_cells
        light = player_observation.treasure_light
        self.text("MUSEUM / HEIST", (32, 23), font=self.title)
        self.text("Explore nearby rooms. Collect the artifact and escape.", (33, 65), MUTED)
        for y, row in enumerate(grid.rows):
            for x, c in enumerate(row):
                rect = self.tile((x, y))
                pygame.draw.rect(self.screen, WALL if c == "#" else FLOOR, rect, border_radius=3)
                if grid.walkable((x, y)) and (x, y) in observation.visible_cells:
                    # The physical flashlight is always visible where it enters
                    # player sight, even when the guard itself is still hidden.
                    pygame.draw.rect(self.screen, (84, 74, 46), rect, border_radius=3)
                    if self.show_vision:
                        pygame.draw.rect(self.screen, GOLD, rect, 1, border_radius=3)
                if light and (x, y) in player_view and grid.walkable((x, y)):
                    # A warm hint on local floor, without revealing distant terrain.
                    matching = (x, y) == state.player or bearing(state.player, (x, y)) == light.direction
                    alpha = int(190 * light.strength * (1.0 if matching else 0.25))
                    glow = pygame.Surface(rect.size, pygame.SRCALPHA)
                    glow.fill((*GOLD, alpha))
                    self.screen.blit(glow, rect)
        if self.show_debug:
            for cell, probability in debug.belief:
                if grid.walkable(cell) and math.isfinite(probability) and probability > 0:
                    intensity = min(1.0, probability * 8)
                    color = (int(45 + 100 * intensity), 67, int(70 + 100 * intensity))
                    pygame.draw.rect(self.screen, color, self.tile(cell, 5), border_radius=3)
            path = [self.center(cell) for cell in debug.path if grid.walkable(cell)]
            if len(path) > 1:
                pygame.draw.lines(self.screen, GOLD, False, path, 3)
            if debug.target is not None and grid.walkable(debug.target):
                pygame.draw.rect(self.screen, GOLD, self.tile(debug.target, 4), 2, border_radius=4)
        pygame.draw.rect(self.screen, CYAN, self.tile(env.scenario.exit, 6), 2, border_radius=5)
        if not state.has_artifact:
            cx, cy = self.center(env.scenario.artifact)
            r = max(4, self.cell // 4)
            pygame.draw.rect(self.screen, GOLD, (cx-r, cy-r//2, 2*r, r+r//2), border_radius=3)
            pygame.draw.line(self.screen, (118, 78, 29), (cx-r, cy), (cx+r-1, cy), 2)
            pygame.draw.rect(self.screen, (255, 231, 158), (cx-2, cy-1, 4, 5))
        for cell, color in ((state.guard, RED), (state.player, CYAN)):
            pygame.draw.circle(self.screen, BG, self.center(cell), max(5, self.cell // 3 + 3))
            pygame.draw.circle(self.screen, color, self.center(cell), max(3, self.cell // 3))
        gx, gy = self.center(state.guard)
        dx, dy = DELTAS[state.facing]
        pygame.draw.line(self.screen, BG, (gx, gy),
                         (gx + dx * self.cell // 3, gy + dy * self.cell // 3), 3)
        # Apply fog after every world overlay so debug paths, beliefs, actors,
        # objectives and guard vision cannot reveal terrain outside player sight.
        for y in range(grid.height):
            for x in range(grid.width):
                if (x, y) not in player_view:
                    pygame.draw.rect(self.screen, UNKNOWN, self.tile((x, y), 0))
        sx = self.map_width + 60
        pygame.draw.rect(self.screen, PANEL, (sx - 16, 104, self.width - sx - 16, self.height - 136), border_radius=12)
        self.text(f"MISSION / LEVEL {self.level:02d}", (sx, 126), GOLD)
        self.text(f"Time  {self.elapsed:05.1f}s", (sx, 165))
        self.text(f"Artifact  {'COLLECTED' if state.has_artifact else 'IN GALLERY'}", (sx, 197))
        self.text(f"Movement  {mode.value.upper()}", (sx, 229), CYAN)
        self.text("GUARD / ACTIVE", (sx, 287), GOLD)
        self.text("Realtime / demonstration AI", (sx, 315), MUTED, self.small)
        self.text("Player sight  1 TILE RING", (sx, 347), CYAN)
        self.text("Flashlight  5 TILE CONE", (sx, 379), MUTED)
        if self.show_debug:
            label = debug.state if state.guard in player_view else "OUT OF SIGHT"
            self.text(f"Policy state  {label}", (sx, 411), MUTED, self.small)
            self.text("Debug overlays ON", (sx, 437), GOLD, self.small)
        # Keep sensory hints readable even on the smaller fixed test maps.
        cue = player_observation.footsteps
        loudness = "LOUD" if cue and cue.volume >= 0.7 else "CLEAR" if cue and cue.volume >= 0.4 else "FAINT"
        self.text("NEARBY SIGNALS", (sx, 465), GOLD, self.small)
        self.text(f"Steps: {cue.direction.upper()} / {loudness}" if cue else "Steps: quiet", (sx, 488), MUTED, self.small)
        self.text(f"Glow: {light.direction.upper()} / faint" if light else "Glow: none", (sx, 511), GOLD if light else MUTED, self.small)
        self.text(f"Sound {self.audio_status} (V)", (sx, 534), MUTED, self.small)
        controls_y = max(562, self.height - 160)
        for index, text in enumerate(("Shift: sneak / walk", "Hold Option (Alt) + move: run",
                                      "Arrows / WASD | P Pause | H Help", "R Retry | M New maze | N Next",
                                      "V Sound | F1/F2 Debug | Esc Quit")):
            self.text(text, (sx, controls_y + index * 24), MUTED, self.small)
        message = events[-1] if events else "Guards keep moving. Listen for footsteps and watch the light."
        self.text(message, (32, self.height - 34), GOLD, self.small)
        if self.alert_level > 0 and state.outcome == "playing":
            alert = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            color = (*RED, int(190 * self.alert_level))
            pygame.draw.rect(alert, color, alert.get_rect(), 12)
            self.screen.blit(alert, (0, 0))
            self.text("SPOTTED! BREAK LINE OF SIGHT", (32, 85), RED, self.small)
        if state.outcome != "playing":
            self._modal("ESCAPED" if state.outcome == "escaped" else "CAPTURED",
                        ["N: next level after escape. R: retry. M: new maze. Esc: quit."],
                        CYAN if state.outcome == "escaped" else RED)
        elif self.show_help:
            self._modal("FIELD GUIDE", [
                "Gold chest: treasure. Cyan outline: exit. Red circle: guard.",
                "Full 3x3 player view includes diagonals. Other rooms stay hidden.",
                "Hold arrows / WASD. Shift toggles silent sneak and walk.",
                "Hold Option (Alt) + a direction to run; release to stop running.",
                "Sneak: slow/silent. Walk: normal/noise 4. Run: fast/noise 7.",
                "Guard flashlight: forward 90-degree cone, radius 5; walls block it.",
                "Footsteps: within 6 corridor steps; nearer steps sound louder.",
                "Chest glow spreads 4 corridor steps, weaker around corners.",
                "Guard moves while you stand still; a sighting speeds its chase.",
                "M generates a new maze. N starts the next level after escape.",
                "Red border: spotted. Break sight around a wall. V mutes audio.",
                "H closes help. P pauses. Help and loss of focus pause the game.",
            ], GOLD)
        elif self.paused:
            self._modal("PAUSED", ["Press P to resume. The guard and game clock are paused."], GOLD)
        pygame.display.flip()

    def _modal(self, title, lines, color):
        overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 190))
        self.screen.blit(overlay, (0, 0))
        width, height = min(780, self.width - 60), 140 + 30 * len(lines)
        left, top = (self.width - width) // 2, (self.height - height) // 2
        pygame.draw.rect(self.screen, PANEL, (left, top, width, height), border_radius=16)
        self.text(title, (left + 28, top + 24), color, self.title)
        for i, line in enumerate(lines):
            self.text(line, (left + 28, top + 90 + i * 30), INK, self.font)
