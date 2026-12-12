"""Stationary guard fixture for controlled environment checks."""
from .contracts import Action, GuardDebugData, GuardObservation


class WaitingGuard:
    debug_data = GuardDebugData()

    def choose_action(self, observation: GuardObservation) -> Action:
        return Action.WAIT
