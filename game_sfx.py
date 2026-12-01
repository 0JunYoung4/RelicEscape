"""Presentation mix: quiet exploration music and gameplay cues."""

from pathlib import Path

from pico2d import pico2d as pico

from game_config import ConfigError, read_config, validate_version

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "data/sfx-mix.json"
AUDIO = ROOT / "assets/audio"
MAX_VOLUME = 128
CLIPS = {
    "sword_swing": "player-sword-swing-soft.wav",
    "monster_hit": "monster-hit-stone.wav",
    "player_hurt": "relicescape-player-hurt.wav",
    "boss_rock_impact": "03-boss-rock-impact-v3.wav",
    "barrier_hum": "barrier-energy-hum-loop.wav",
}
MAP1_THEME = "relicescape-map1-mossbound-ruins.ogg"


def read_mix(path=CONFIG):
    config = read_config(path)
    volumes = (*CLIPS, "map1_music")
    limits = {name: (0, MAX_VOLUME) for name in volumes}
    limits.update(music_fade_ms=(0, 2000), barrier_audible_distance=(1, 10000))
    validate_version(config, limits, path)
    for key, (low, high) in limits.items():
        if type(config[key]) is not int or not low <= config[key] <= high:
            raise ConfigError(f"{path}.{key}: expected an integer in {low}..{high}")
    return config


class GameAudio:
    def __init__(self):
        self.sounds = {}
        self.mix = None
        self.music = None
        self.music_playing = False
        self.hum_channel = -1

    def preload(self):
        self.close()
        if not pico.audio_on:
            return
        self.mix = read_mix()
        for event, file in CLIPS.items():
            if self.mix[event]:
                try:
                    self.sounds[event] = pico.load_wav(str(AUDIO / file))
                    self.sounds[event].set_volume(self.mix[event])
                except OSError:
                    pass
        if self.mix["map1_music"]:
            try:
                self.music = pico.load_music(str(AUDIO / MAP1_THEME))
            except OSError:
                pass

    def play(self, event):
        sound = self.sounds.get(event)
        if sound is not None:
            sound.play()

    def set_exploring(self, enabled):
        if self.music is None or enabled == self.music_playing:
            return
        if enabled:
            self.music.set_volume(self.mix["map1_music"])
            self.music_playing = pico.Mix_FadeInMusic(
                self.music.music, -1, self.mix["music_fade_ms"]
            ) == 0
        else:
            self.music.stop()
            self.music_playing = False

    def update_barrier(self, distance=None, *, release=0.0):
        sound = self.sounds.get("barrier_hum")
        if sound is None:
            return
        strength = 0.0
        if distance is not None:
            strength = max(0.0, 1.0 - distance / self.mix["barrier_audible_distance"])
            strength *= 1.0 - min(1.0, max(0.0, release))
        level = round(self.mix["barrier_hum"] * strength)
        if level:
            if sound.get_volume() != level:
                sound.set_volume(level)
            if self.hum_channel < 0:
                self.hum_channel = pico.Mix_PlayChannel(-1, sound.wav, -1)
        elif self.hum_channel >= 0:
            pico.Mix_HaltChannel(self.hum_channel)
            self.hum_channel = -1

    def leave_gameplay(self):
        self.set_exploring(False)
        self.update_barrier()

    def close(self):
        self.leave_gameplay()
        self.music = self.mix = None
        self.sounds.clear()


SFX = GameAudio()
