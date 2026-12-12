"""Verify the CLI policy selector and optional GUI reset integration."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest

from src.__main__ import select_guard
from src.demo_guard import DemoPatrolGuard
from src.guard_policies import RuleBasedGuard
from src.strategies import ProbabilisticGuard, ReactiveGuard
from src.stub_guard import WaitingGuard

ROOT = Path(__file__).resolve().parent.parent


class GuardIntegrationTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "src", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_policy_selection(self):
        for name, policy in (("demo", DemoPatrolGuard),
                             ("waiting", WaitingGuard),
                             ("reactive", ReactiveGuard),
                             ("rule", RuleBasedGuard),
                             ("belief", ProbabilisticGuard)):
            self.assertIs(type(select_guard(name, 664)), policy)
            self.assertIsNot(select_guard(name, 664), select_guard(name, 664))

    def test_cli_help(self):
        result = self.cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("--guard {demo,reactive,rule,belief}", result.stdout)
        self.assertIn("default: rule", result.stdout)

    def test_invalid_strategy(self):
        result = self.cli("--guard", "invalid")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def test_conflicting_options(self):
        result = self.cli("--guard", "belief", "--waiting-guard")
        self.assertEqual(result.returncode, 2)

    def test_legacy_headless_unchanged(self):
        result = self.cli("--headless")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Outcome: escaped; player actions: 22", result.stdout)
        self.assertEqual(self.cli("--headless", "--guard", "belief").returncode, 2)

    @unittest.skipUnless(importlib.util.find_spec("pygame"), "Pygame not installed")
    def test_gui_strategy_survives_retry_and_new_maze(self):
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import pygame
        from unittest.mock import patch, Mock
        from src.__main__ import main

        for name in (None, "demo", "reactive", "rule", "belief"):
            with self.subTest(strategy=name):
                clock = Mock()
                clock.tick.return_value = 100
                policies = []

                def record(strategy, seed):
                    policy = select_guard(strategy, seed)
                    policies.append((strategy, seed, policy))
                    return policy

                batches = [[], [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r)],
                           [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m)]]
                args = ["museum", "--seed", "664", "--frames", "3"]
                if name is not None:
                    args.extend(["--guard", name])
                with patch.object(sys, "argv", args), \
                        patch("pygame.time.Clock", return_value=clock), \
                        patch("pygame.event.get", side_effect=batches), \
                        patch("src.__main__.select_guard", side_effect=record):
                    self.assertEqual(main(), 0)
                self.assertEqual([p[0] for p in policies], [name or "rule"] * 3)
                self.assertEqual(policies[0][1], policies[1][1])
                self.assertNotEqual(policies[1][1], policies[2][1])
                self.assertEqual(len({id(p[2]) for p in policies}), 3)


if __name__ == "__main__":
    unittest.main()
