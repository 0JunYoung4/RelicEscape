"""Quiet stone footfalls from the walk animation's authored contact markers."""

from math import floor
from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config, validate_version

ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "data/footsteps.json"
MAX_VOLUME = 128


def read_settings(path=SETTINGS):
    settings = read_config(path)
    validate_version(settings, ("volume", "samples"), path)
    volume, names = settings["volume"], settings["samples"]
    if type(volume) is not int or not 0 <= volume <= MAX_VOLUME:
        raise ConfigError(f"{path}.volume must be an integer in 0..{MAX_VOLUME}")
    if not isinstance(names, list) or not names or any(
        not isinstance(n, str) or "/" in n or "\\" in n or not n.endswith(".wav") for n in names
    ):
        raise ConfigError(f"{path}.samples must contain WAV filenames")
    return volume, names


def crossed_contact(previous, elapsed, duration, contacts):
    """Detect contact starts over wraps without replaying a frame held by hit stop."""
    if previous is None:
        return 0.0 in contacts
    if elapsed <= previous:
        return False
    return any(floor((elapsed - mark) / duration) > floor((previous - mark) / duration)
               for mark in contacts)


class StoneFootsteps:
    def __init__(self):
        self.sounds = []
        self.index = 0
        if not pico.audio_on:
            return
        volume, names = read_settings()
        if volume == 0:
            return
        for filename in names:
            try:
                sound = pico.load_wav(str(ROOT / "assets/audio" / filename))
            except OSError:
                continue
            sound.set_volume(volume)
            self.sounds.append(sound)

    def play(self):
        if self.sounds:
            self.sounds[self.index].play()
            self.index = (self.index + 1) % len(self.sounds)
