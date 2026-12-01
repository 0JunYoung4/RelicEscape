"""Title-only cave ambience and accepted menu actions."""

from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config, validate_version


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets/audio"
CONFIG = ROOT / "data/menu-audio.json"
SDL_VOLUME_MAX = 128


def read_mix(path=CONFIG):
    mix = read_config(path)
    keys = ("title_volume", "confirm_volume", "title_fade_ms")
    validate_version(mix, keys, path)
    for key in keys[:2]:
        if type(mix[key]) is not int or not 0 <= mix[key] <= SDL_VOLUME_MAX:
            raise ConfigError(f"{path}.{key}: expected an integer in 0..{SDL_VOLUME_MAX}")
    if type(mix["title_fade_ms"]) is not int or not 0 <= mix["title_fade_ms"] <= 2000:
        raise ConfigError(f"{path}.title_fade_ms: expected an integer in 0..2000")
    return mix


class MenuAudio:
    def __init__(self):
        self.title = self.confirm = None
        self.mix = None
        self.title_playing = False
        if pico.audio_on:
            self.mix = read_mix()
            if self.mix["title_volume"]:
                try:
                    self.title = pico.load_music(str(ASSETS / "relicescape-title-cave.ogg"))
                except OSError:
                    pass
            if self.mix["confirm_volume"]:
                try:
                    self.confirm = pico.load_wav(str(ASSETS / "relicescape-menu-confirm.wav"))
                    self.confirm.set_volume(self.mix["confirm_volume"])
                except OSError:
                    self.confirm = None

    def enter_title(self):
        if self.title is not None and not self.title_playing:
            self.title.set_volume(self.mix["title_volume"])
            self.title_playing = pico.Mix_FadeInMusic(self.title.music, -1, self.mix["title_fade_ms"]) == 0

    def leave_title(self):
        if self.title_playing:
            fade = self.mix["title_fade_ms"]
            if fade:
                pico.Mix_FadeOutMusic(fade)
            else:
                self.title.stop()
            self.title_playing = False

    def accept(self):
        if self.confirm is not None:
            self.confirm.play()

    def close(self):
        if self.title is not None:
            self.title.stop()
        self.title = self.confirm = None
        self.title_playing = False
