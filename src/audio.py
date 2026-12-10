"""Short synthesized guard footfalls; no media assets or NumPy dependency."""
from array import array
import math
import random
import pygame

from .contracts import FootstepCue


class FootstepAudio:
    def __init__(self):
        self.enabled = True
        self.last_turn = None
        self.sound = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2)
            rate, size, channels = pygame.mixer.get_init()
            if size != -16:
                return
            rng = random.Random(664)
            samples = array("h")
            for i in range(int(rate * 0.12)):
                t = i / rate
                envelope = math.exp(-t * 36) * min(1, t / 0.006)
                value = int(15000 * envelope * (0.7 * math.sin(2 * math.pi * 105 * t)
                                                + 0.3 * rng.uniform(-1, 1)))
                samples.extend([value] * channels)
            self.sound = pygame.mixer.Sound(buffer=samples)
        except pygame.error:
            # Visual cues still work when no audio device is available.
            self.sound = None

    @property
    def available(self):
        return self.sound is not None

    def update(self, cue: FootstepCue | None):
        if cue is None or cue.turn == self.last_turn:
            return
        self.last_turn = cue.turn
        if not self.enabled or self.sound is None:
            return
        channel = self.sound.play()
        if channel:
            volume = 0.4 * cue.volume
            left = 0.35 if "east" in cue.direction else 1.0
            right = 0.35 if "west" in cue.direction else 1.0
            channel.set_volume(volume * left, volume * right)

    def silence(self):
        """Pause playback without replaying the same event on resume."""
        if self.sound is not None:
            self.sound.stop()

    def reset(self):
        self.last_turn = None
        self.silence()
