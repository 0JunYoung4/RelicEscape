"""One-shot sound cues for the Forgotten Guardian encounter."""

from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config, validate_version

ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "data/guardian-audio.json"
ROAR, BODY_SLAM, CLAW_SLAM = "roar", "body_slam", "claw_slam"
CUES = (ROAR, BODY_SLAM, CLAW_SLAM)


def read_settings(path=SETTINGS):
    settings = read_config(path)
    validate_version(settings, CUES, path)
    sounds = {}
    for cue in CUES:
        entry = settings[cue]
        if not isinstance(entry, dict):
            raise ConfigError(f"{path}.{cue} must be an object")
        filename, volume = entry.get("sample"), entry.get("volume")
        if (not isinstance(filename, str) or "/" in filename
                or chr(92) in filename or not filename.endswith(".wav")):
            raise ConfigError(f"{path}.{cue}.sample must be a WAV filename")
        if type(volume) is not int or not 0 <= volume <= 128:
            raise ConfigError(f"{path}.{cue}.volume must be an integer in 0..128")
        sounds[cue] = (filename, volume)
    return sounds


class GuardianAudio:
    def __init__(self):
        self.sounds = {}
        if not pico.audio_on:
            return
        for cue, (filename, volume) in read_settings().items():
            if not volume:
                continue
            try:
                sound = pico.load_wav(str(ROOT / "assets/audio" / filename))
            except OSError:
                continue
            sound.set_volume(volume)
            self.sounds[cue] = sound

    def play(self, cue):
        sound = self.sounds.get(cue)
        if sound is not None:
            sound.play()
