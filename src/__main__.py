"""Run the realtime game with python -m src; --headless checks legacy fixtures."""
from __future__ import annotations

import argparse
from pathlib import Path
import random

from .contracts import Action, MoveMode, PlayerAction
from .environment import Environment, Scenario
from .stub_guard import WaitingGuard
from .demo_guard import DemoPatrolGuard
from .strategies import STRATEGIES, make_guard as make_ai_guard
from .maze import generate_maze

ROOT = Path(__file__).resolve().parent.parent


def headless_demo(env: Environment):
    """Scripted legacy environment check; realtime scheduling has separate tests."""
    guard = WaitingGuard()
    actions = [Action.DOWN] * 3 + [Action.RIGHT] * 8 + [Action.DOWN] * 2
    actions += [Action.UP] * 5 + [Action.RIGHT] * 4
    for action in actions:
        result = env.step(PlayerAction(action, MoveMode.SNEAK), guard)
        for event in result.events:
            print(f"Action {env.state.turn}: {event}")
        if env.state.outcome != "playing":
            break
    print(f"Outcome: {env.state.outcome}; player actions: {env.state.turn}; artifact: {env.state.has_artifact}")
    return env.state.outcome


def select_guard(strategy, seed):
    """Create a fresh policy for a new game, retry or generated maze."""
    if strategy == "waiting":
        return WaitingGuard()
    if strategy == "demo":
        return DemoPatrolGuard(seed)
    return make_ai_guard(strategy, seed)


def main():
    parser = argparse.ArgumentParser(description="Museum Heist / realtime environment")
    parser.add_argument("--map", type=Path, help="Use a fixed map instead of a random maze")
    parser.add_argument("--seed", type=int, help="Seed the maze and guard patrol")
    guard_options = parser.add_mutually_exclusive_group()
    guard_options.add_argument("--guard", choices=("demo",) + STRATEGIES,
                               help="Guard strategy (default: demo)")
    guard_options.add_argument("--waiting-guard", action="store_true", help="Stationary test fixture")
    parser.add_argument("--headless", action="store_true", help="Legacy scripted training-map check")
    parser.add_argument("--frames", type=int, default=0, help="Close after N frames for GUI verification")
    parser.add_argument("--snapshot", type=Path, help="Save first frame as a PNG")
    args = parser.parse_args()
    if args.frames < 0:
        parser.error("--frames must be nonnegative")
    if args.headless and args.guard is not None:
        parser.error("--headless uses the stationary legacy fixture; omit --guard")
    training = ROOT / "maps" / "training.txt"
    if args.headless and args.map and args.map.resolve() != training.resolve():
        parser.error("--headless scripted route requires the training map")
    rng = random.Random(args.seed)
    seed = args.seed if args.seed is not None else rng.getrandbits(32)
    level = 1
    try:
        env = Environment(Scenario.load(args.map or training) if args.headless or args.map
                          else generate_maze(seed))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.headless:
        return 0 if headless_demo(env) == "escaped" else 1

    import pygame
    from .audio import FootstepAudio
    from .realtime import RealtimeGame
    from .renderer import Renderer

    strategy = "waiting" if args.waiting_guard else (args.guard or "demo")

    def make_guard():
        return select_guard(strategy, seed)

    def make_renderer():
        result = Renderer(env)
        result.level, result.seed = level, seed
        pygame.display.set_caption(f"Museum Heist | Guard: {strategy}")
        return result

    guard = make_guard()
    game = RealtimeGame(env, guard)
    renderer = make_renderer()
    audio = FootstepAudio()
    base_mode = MoveMode.WALK
    movement = {pygame.K_UP: Action.UP, pygame.K_w: Action.UP,
                pygame.K_DOWN: Action.DOWN, pygame.K_s: Action.DOWN,
                pygame.K_LEFT: Action.LEFT, pygame.K_a: Action.LEFT,
                pygame.K_RIGHT: Action.RIGHT, pygame.K_d: Action.RIGHT}
    pressed: set[int] = set()
    directions: list[int] = []
    frames, running = 0, True
    try:
        while running:
            seconds = renderer.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.WINDOWFOCUSLOST:
                    pressed.clear()
                    directions.clear()
                    renderer.paused = True
                    audio.silence()
                elif event.type == pygame.KEYUP:
                    pressed.discard(event.key)
                    if event.key in directions:
                        directions.remove(event.key)
                elif event.type == pygame.KEYDOWN:
                    key = event.key
                    fresh = key not in pressed and not getattr(event, "repeat", False)
                    pressed.add(key)
                    if key in movement:
                        if key not in directions:
                            directions.append(key)
                        continue
                    if not fresh:
                        continue
                    if key == pygame.K_ESCAPE:
                        running = False
                    elif key == pygame.K_h:
                        renderer.show_help = not renderer.show_help
                        audio.silence()
                    elif key == pygame.K_p:
                        renderer.paused = not renderer.paused
                        audio.silence()
                    elif key == pygame.K_F1:
                        renderer.show_vision = not renderer.show_vision
                    elif key == pygame.K_F2:
                        renderer.show_debug = not renderer.show_debug
                    elif key == pygame.K_v:
                        audio.enabled = not audio.enabled
                        if not audio.enabled:
                            audio.reset()
                    elif key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                        base_mode = MoveMode.SNEAK if base_mode == MoveMode.WALK else MoveMode.WALK
                    elif key == pygame.K_r:
                        env.reset()
                        guard = make_guard()
                        game = RealtimeGame(env, guard)
                        pressed.clear()
                        directions.clear()
                        renderer.paused = renderer.show_help = False
                        audio.reset()
                        seconds = 0
                    elif key == pygame.K_m or (key == pygame.K_n and env.state.outcome == "escaped"):
                        if key == pygame.K_n:
                            level += 1
                        seed = rng.getrandbits(32)
                        env = Environment(generate_maze(seed))
                        guard = make_guard()
                        game = RealtimeGame(env, guard)
                        audio.reset()
                        pressed.clear()
                        directions.clear()
                        renderer = make_renderer()
                        game.events = (f"New maze / Level {level}",)
                        seconds = 0
            mode = MoveMode.RUN if pressed & {pygame.K_LALT, pygame.K_RALT} else base_mode
            paused = renderer.paused or renderer.show_help
            direction = movement[directions[-1]] if directions else None
            if running:
                game.update(seconds, direction, mode, paused=paused)
            if not paused:
                audio.update(env.observe_player().footsteps)
            renderer.elapsed = game.elapsed
            renderer.alert_level = game.alert_level
            renderer.audio_status = ("ON" if audio.enabled and audio.available else
                                     "MUTED" if not audio.enabled else "UNAVAILABLE")
            renderer.draw(env, mode, game.events, guard.debug_data)
            if frames == 0 and args.snapshot:
                args.snapshot.parent.mkdir(parents=True, exist_ok=True)
                pygame.image.save(renderer.screen, str(args.snapshot))
            frames += 1
            if args.frames and frames >= args.frames:
                running = False
    finally:
        audio.reset()
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
