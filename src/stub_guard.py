"""Member A's integration fixture, not an AI implementation or evaluation baseline."""
from .contracts import Action, GuardDebugData, GuardObservation


class WaitingGuard:
    debug_data = GuardDebugData()

    def choose_action(self, observation: GuardObservation) -> Action:
        return Action.WAIT
