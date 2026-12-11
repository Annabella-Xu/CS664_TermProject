"""Verify the four-state guard without graphical dependencies."""
import unittest

from src.contracts import Action, GridMap, GuardObservation, SoundEvidence
from src.environment import Environment, Scenario
from src.guard_policies import GuardState, RuleBasedGuard, sound_candidates
from src.realtime import RealtimeGame
from src.sensors import hear_sound


GRID = GridMap((".......", ".......", ".......", ".......", "......."))


def observation(pos=(1, 1), visible=None, sound=None, time=0.0, cells=(), grid=GRID):
    from src.contracts import DELTAS
    legal = tuple(a for a, (dx, dy) in DELTAS.items()
                  if grid.walkable((pos[0] + dx, pos[1] + dy)))
    return GuardObservation(0, grid, pos, Action.RIGHT, frozenset(cells) | {pos},
                            visible, sound, legal, time)


class RuleBasedGuardTests(unittest.TestCase):
    def test_patrol_is_legal_and_seeded(self):
        a, b = RuleBasedGuard(7), RuleBasedGuard(7)
        obs = observation()
        for _ in range(10):
            action = a.choose_action(obs)
            self.assertEqual(action, b.choose_action(obs))
            self.assertIn(action, obs.legal_actions)
            self.assertNotEqual(action, Action.WAIT)
        self.assertEqual(a.state, GuardState.PATROL)

    def test_visible_player_takes_priority(self):
        guard = RuleBasedGuard()
        obs = observation(visible=(3, 1), sound=SoundEvidence("south", "near"))
        self.assertEqual(guard.choose_action(obs), Action.RIGHT)
        self.assertEqual(guard.state, GuardState.CHASE)
        self.assertEqual(guard.debug_data.target, (3, 1))
        self.assertTrue(guard.pursuing)

    def test_chase_to_investigate_uses_last_seen(self):
        guard = RuleBasedGuard()
        guard.choose_action(observation(visible=(4, 1)))
        self.assertEqual(guard.choose_action(observation(pos=(2, 1), time=0.5)),
                         Action.RIGHT)
        self.assertEqual(guard.state, GuardState.INVESTIGATE)
        self.assertEqual(guard.target, (4, 1))

    def test_investigation_uses_astar_to_detour(self):
        grid = GridMap((".....", "..#..", "....."))
        guard = RuleBasedGuard()
        guard.choose_action(observation(pos=(1, 0), visible=(3, 0), grid=grid))
        action = guard.choose_action(observation(pos=(1, 1), time=0.5, grid=grid))
        self.assertEqual(guard.state, GuardState.INVESTIGATE)
        self.assertIn(action, (Action.UP, Action.DOWN))
        self.assertEqual(len(guard.path) - 1, 3)

    def test_sound_candidates_match_direction_and_band(self):
        cue = SoundEvidence("east", "far")
        obs = observation(sound=cue)
        candidates = sound_candidates(obs)
        self.assertTrue(candidates)
        for cell in candidates:
            self.assertEqual(hear_sound(GRID, obs.guard_position, cell, 7), cue)

    def test_sound_starts_investigation(self):
        guard = RuleBasedGuard()
        cue = SoundEvidence("east", "near")
        guard.choose_action(observation(sound=cue))
        self.assertEqual(guard.state, GuardState.INVESTIGATE)
        self.assertIn(guard.target, sound_candidates(observation(sound=cue)))

    def test_repeated_sound_does_not_refresh_deadline(self):
        guard = RuleBasedGuard()
        cue = SoundEvidence("east", "near")
        guard.choose_action(observation(sound=cue))
        deadline = guard.deadline
        guard.choose_action(observation(sound=cue, time=1))
        self.assertEqual(guard.deadline, deadline)

    def test_arrival_then_search_then_patrol(self):
        guard = RuleBasedGuard()
        guard.choose_action(observation(visible=(2, 1)))
        guard.choose_action(observation(pos=(2, 1), time=1))
        self.assertEqual(guard.state, GuardState.SEARCH)
        self.assertNotEqual(guard.target, (2, 1))
        guard.choose_action(observation(pos=(2, 1), time=5))
        self.assertEqual(guard.state, GuardState.PATROL)
        self.assertFalse(guard.pursuing)

    def test_search_skips_checked_cells_and_reacquires(self):
        guard = RuleBasedGuard()
        guard.choose_action(observation(visible=(2, 1)))
        guard.choose_action(observation(pos=(2, 1), time=1, cells=((1, 1), (3, 1))))
        self.assertEqual(guard.state, GuardState.SEARCH)
        self.assertNotIn(guard.target, guard.checked)
        guard.choose_action(observation(pos=(2, 1), visible=(3, 1), time=2))
        self.assertEqual(guard.state, GuardState.CHASE)

    def test_investigation_timeout(self):
        guard = RuleBasedGuard()
        guard.choose_action(observation(visible=(5, 1)))
        guard.choose_action(observation(time=0.1))
        guard.choose_action(observation(time=4.2))
        self.assertEqual(guard.state, GuardState.SEARCH)

    def test_realtime_integration(self):
        env = Environment(Scenario.from_text("#########\n#P..G.AE#\n#.......#\n#########"))
        game = RealtimeGame(env, RuleBasedGuard())
        for _ in range(120):
            game.update(1 / 60)
        self.assertEqual(env.state.outcome, "captured")


if __name__ == "__main__":
    unittest.main()
