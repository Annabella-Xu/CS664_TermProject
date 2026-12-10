"""Optional Pygame integration checks, without a physical display."""
import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


@unittest.skipUnless(importlib.util.find_spec("pygame"), "Pygame not installed; core tests still run")
class GuiTests(unittest.TestCase):
    def test_shift_toggle_alt_hold_and_key_release(self):
        import pygame
        from unittest.mock import Mock
        from src.__main__ import main
        from src.renderer import Renderer

        def down(key, repeat=False):
            return pygame.event.Event(pygame.KEYDOWN, key=key, repeat=repeat)

        def up(key):
            return pygame.event.Event(pygame.KEYUP, key=key)

        clock, frames = Mock(), []
        clock.tick.return_value = 100
        original = Renderer.draw

        def record(renderer, env, mode, events, debug):
            original(renderer, env, mode, events, debug)
            frames.append((mode.value, env.state.player))

        batches = [[down(pygame.K_LSHIFT), down(pygame.K_RIGHT)],
                   [down(pygame.K_LSHIFT, True)],
                   [up(pygame.K_LSHIFT), down(pygame.K_LALT)],
                   [up(pygame.K_LALT), up(pygame.K_RIGHT)],
                   [down(pygame.K_LSHIFT)]]
        args = ["museum", "--frames", "5", "--map",
                str(Path(__file__).resolve().parent.parent / "maps/training.txt"), "--waiting-guard"]
        with patch.object(sys, "argv", args), patch("pygame.time.Clock", return_value=clock), \
                patch("pygame.event.get", side_effect=batches), patch.object(Renderer, "draw", record):
            self.assertEqual(main(), 0)
        self.assertEqual([frame[0] for frame in frames], ["sneak", "sneak", "run", "sneak", "walk"])
        self.assertGreater(frames[2][1][0], frames[1][1][0])
        self.assertEqual(frames[2][1], frames[3][1])
        self.assertEqual(frames[3][1], frames[4][1])

    def test_focus_loss_pauses_clears_movement_and_p_resumes(self):
        import pygame
        from unittest.mock import Mock
        from src.__main__ import main
        from src.renderer import Renderer

        clock, frames = Mock(), []
        clock.tick.return_value = 100
        original = Renderer.draw

        def record(renderer, env, mode, events, debug):
            original(renderer, env, mode, events, debug)
            frames.append((renderer.elapsed, env.state.player, renderer.paused))

        batches = [[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT)],
                   [pygame.event.Event(pygame.WINDOWFOCUSLOST)],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)]]
        args = ["museum", "--frames", "3", "--map",
                str(Path(__file__).resolve().parent.parent / "maps/training.txt"), "--waiting-guard"]
        with patch.object(sys, "argv", args), patch("pygame.time.Clock", return_value=clock), \
                patch("pygame.event.get", side_effect=batches), patch.object(Renderer, "draw", record):
            self.assertEqual(main(), 0)
        self.assertEqual(frames[0][:2], frames[1][:2])
        self.assertTrue(frames[1][2])
        self.assertFalse(frames[2][2])
        self.assertGreater(frames[2][0], frames[1][0])
        self.assertEqual(frames[2][1], frames[1][1])

    def test_physical_flashlight_and_red_warning_without_debug_reveal(self):
        import pygame
        from dataclasses import replace
        from src.contracts import Action, MoveMode
        from src.environment import Environment, Scenario
        from src.renderer import Renderer, FLOOR, UNKNOWN

        env = Environment(Scenario.load(Path(__file__).resolve().parent.parent / "maps/training.txt"))
        env.state = replace(env.state, guard=(3, 1), facing=Action.LEFT)
        renderer = Renderer(env)
        renderer.alert_level = 1
        try:
            renderer.draw(env, MoveMode.WALK, ())
            self.assertFalse(renderer.show_vision)
            self.assertNotEqual(tuple(renderer.screen.get_at(renderer.center((2, 1))))[:3], FLOOR)
            self.assertEqual(tuple(renderer.screen.get_at(renderer.center((3, 1))))[:3], UNKNOWN)
            border = renderer.screen.get_at((3, 3))
            self.assertGreater(border.r, border.g)
        finally:
            pygame.quit()

    def test_next_level_randomizes_and_retry_keeps_layout(self):
        import pygame
        from dataclasses import replace
        from src.__main__ import main
        from src.renderer import Renderer

        def key(value):
            return [pygame.event.Event(pygame.KEYDOWN, key=value)]

        frames = []
        original = Renderer.draw

        def record(renderer, env, mode, events, debug):
            original(renderer, env, mode, events, debug)
            frames.append((renderer.level, renderer.seed, env.scenario, env.state))
            if len(frames) == 1:
                env.state = replace(env.state, outcome="escaped")

        with patch.object(sys, "argv", ["museum", "--seed", "664", "--frames", "5"]), \
                patch("pygame.event.get", side_effect=[[], key(pygame.K_n), key(pygame.K_r),
                                                       key(pygame.K_n), key(pygame.K_m)]), \
                patch.object(Renderer, "draw", record):
            self.assertEqual(main(), 0)
        self.assertEqual(frames[0][0], 1)
        self.assertEqual(frames[1][0], 2)
        self.assertNotEqual(frames[0][2], frames[1][2])
        self.assertEqual(frames[1], frames[2])
        self.assertEqual(frames[2], frames[3])  # N does nothing before escape.
        self.assertEqual(frames[4][0], 2)
        self.assertNotEqual(frames[3][2], frames[4][2])

    def test_audio_uses_distance_volume_deduplicates_turns_and_mutes(self):
        import pygame
        from unittest.mock import Mock
        from src.audio import FootstepAudio
        from src.contracts import FootstepCue

        pygame.init()
        try:
            audio = FootstepAudio()
            audio.sound = Mock()
            audio.update(FootstepCue("east", 0.25, 1))
            audio.sound.play.return_value.set_volume.assert_called_with(0.1 * 0.35, 0.1)
            audio.update(FootstepCue("east", 0.25, 1))
            self.assertEqual(audio.sound.play.call_count, 1)
            audio.silence()
            audio.update(FootstepCue("east", 0.25, 1))
            self.assertEqual(audio.sound.play.call_count, 1)
            audio.sound.stop.reset_mock()
            audio.update(FootstepCue("west", 0.75, 2))
            audio.sound.play.return_value.set_volume.assert_called_with(0.4 * 0.75, 0.4 * 0.75 * 0.35)
            audio.enabled = False
            audio.update(FootstepCue("north", 1.0, 3))
            self.assertEqual(audio.sound.play.call_count, 2)
            audio.reset()
            self.assertIsNone(audio.last_turn)
            audio.sound.stop.assert_called_once()
        finally:
            pygame.quit()

    def test_fog_hides_objectives_guard_debug_and_previously_visited_cells(self):
        import pygame
        from dataclasses import replace
        from src.contracts import GuardDebugData, MoveMode
        from src.environment import Environment, Scenario
        from src.renderer import Renderer, UNKNOWN, WALL, CYAN, GOLD

        env = Environment(Scenario.load(Path(__file__).resolve().parent.parent / "maps/training.txt"))
        renderer = Renderer(env)
        renderer.show_debug = True
        debug = GuardDebugData("SEARCH", env.scenario.artifact,
                               (env.state.player, env.scenario.artifact),
                               ((env.scenario.artifact, 1.0),))
        try:
            renderer.draw(env, MoveMode.WALK, (), debug)
            for cell in (env.scenario.artifact, env.scenario.exit, env.state.guard, (6, 5)):
                self.assertEqual(tuple(renderer.screen.get_at(renderer.center(cell)))[:3], UNKNOWN)
            self.assertEqual(tuple(renderer.screen.get_at(renderer.center((1, 0))))[:3], WALL)
            self.assertEqual(tuple(renderer.screen.get_at(renderer.center((1, 1))))[:3], CYAN)
            env.state = replace(env.state, player=(8, 6))
            renderer.draw(env, MoveMode.WALK, (), debug)
            self.assertNotEqual(tuple(renderer.screen.get_at(renderer.center(env.scenario.artifact)))[:3], UNKNOWN)
            self.assertEqual(tuple(renderer.screen.get_at(renderer.center((1, 1))))[:3], UNKNOWN)
        finally:
            pygame.quit()

    def test_keyboard_modes_help_restart_and_map_switch(self):
        import pygame
        from src.__main__ import main
        from src.renderer import Renderer

        def keys(*values):
            return [pygame.event.Event(pygame.KEYDOWN, key=value) for value in values]

        release_h = pygame.event.Event(pygame.KEYUP, key=pygame.K_h)
        batches = [keys(pygame.K_LALT, pygame.K_RIGHT),
                   keys(pygame.K_h),
                   [release_h] + keys(pygame.K_h, pygame.K_r, pygame.K_F1, pygame.K_F2),
                   keys(pygame.K_m)]
        frames = []
        original = Renderer.draw

        def record(renderer, env, mode, events, debug):
            original(renderer, env, mode, events, debug)
            frames.append((env.state, mode.value, renderer.show_help,
                           renderer.show_vision, renderer.show_debug, env.scenario.grid))

        from unittest.mock import Mock
        clock = Mock()
        clock.tick.return_value = 100
        with patch("pygame.time.Clock", return_value=clock), \
                patch.object(sys, "argv", ["museum", "--frames", "4", "--map",
                                      str(Path(__file__).resolve().parent.parent / "maps/training.txt"),
                                      "--waiting-guard"]), \
                patch("pygame.event.get", side_effect=batches), \
                patch.object(Renderer, "draw", record):
            self.assertEqual(main(), 0)
        self.assertEqual(frames[0][0].player, (2, 1))
        self.assertEqual(frames[0][1], "run")
        self.assertEqual(frames[1][0].turn, 1)  # Help blocks the queued move.
        self.assertTrue(frames[1][2])
        self.assertEqual(frames[2][0].turn, 0)
        self.assertTrue(frames[2][3])
        self.assertTrue(frames[2][4])
        self.assertNotEqual(frames[2][5], frames[3][5])

    def test_draw_all_maps_with_policy_debug_and_terminal_states(self):
        import pygame
        from dataclasses import replace
        from src.contracts import GuardDebugData, MoveMode
        from src.environment import Environment, Scenario
        from src.renderer import Renderer

        try:
            for path in (Path(__file__).resolve().parent.parent / "maps").glob("*.txt"):
                with self.subTest(path=path):
                    env = Environment(Scenario.load(path))
                    renderer = Renderer(env)
                    renderer.show_debug = True
                    debug = GuardDebugData("SEARCH", env.state.player,
                                           (env.state.player, (2, 1)), ((env.state.player, 0.5),))
                    renderer.draw(env, MoveMode.WALK, (), debug)
                    renderer.show_help = True
                    renderer.draw(env, MoveMode.SNEAK, (), debug)
                    for outcome in ["captured", "escaped"]:
                        env.state = replace(env.state, outcome=outcome)
                        renderer.draw(env, MoveMode.RUN, (), debug)
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
