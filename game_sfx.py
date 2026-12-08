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
    "map2_wind": "relicescape-map2-wind.wav",
    "opening_tremor": "relicescape-opening-tremor-emphasis.wav",
    "opening_quake": "relicescape-ground-tremor-quake.wav",
    "boss_tremor": "relicescape-ground-tremor-boss.wav",
    "boss_shake_burst": "relicescape-ground-tremor-pulse.wav",
    "map2_laser_charge": "relicescape-map2-laser-charge-dpren.wav",
    "map2_laser_fire": "relicescape-map2-laser-fire-dpren.wav",
}
MAP2_LASER_PHASE_CUES = {
    ("off", "warning"): "map2_laser_charge",
    ("warning", "active"): "map2_laser_fire",
}
MAP1_THEME = "relicescape-map1-mossbound-ruins.ogg"


def read_mix(path=CONFIG):
    config = read_config(path)
    volumes = (*CLIPS, "map1_music", "opening_music")
    limits = {name: (0, MAX_VOLUME) for name in volumes}
    limits.update(music_fade_ms=(0, 2000), opening_music_blend_ms=(0, 2000),
                  barrier_audible_distance=(1, 10000),
                  map2_laser_audible_distance=(1, 10000))
    validate_version(config, limits, path)
    for key, (low, high) in limits.items():
        if type(config[key]) is not int or not low <= config[key] <= high:
            raise ConfigError(f"{path}.{key}: expected an integer in {low}..{high}")
    if config["opening_music"] > config["map1_music"]:
        raise ConfigError(f"{path}.opening_music must not exceed map1_music")
    return config


class GameAudio:
    def __init__(self):
        self.sounds = {}
        self.mix = None
        self.music = None
        self.music_playing = False
        self.music_level = None
        self.hum_channel = -1
        self.wind_channel = -1
        self.last_laser_phase = None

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

    def set_exploring(self, enabled, *, opening_cutscene=False, dt=0.0):
        if self.music is None:
            return
        if not enabled:
            if self.music_playing:
                self.music.stop()
                self.music_playing = False
            self.music_level = None
            return

        normal = self.mix["map1_music"]
        quiet = self.mix["opening_music"]
        target = quiet if opening_cutscene else normal
        if not self.music_playing:
            self.music_level = target
            self.music.set_volume(target)
            self.music_playing = pico.Mix_FadeInMusic(
                self.music.music, -1, self.mix["music_fade_ms"]
            ) == 0
            return

        previous = self.music_level
        duration = self.mix["opening_music_blend_ms"] / 1000
        step = (normal - quiet) * max(0.0, dt) / duration if duration else normal - quiet
        self.music_level = (min(target, previous + step) if previous < target
                            else max(target, previous - step))
        if round(previous) != round(self.music_level):
            self.music.set_volume(round(self.music_level))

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

    def update_map2(self, ascent=None, player=None, now=None):
        wind = self.sounds.get("map2_wind")
        if ascent is None:
            if self.wind_channel >= 0:
                pico.Mix_HaltChannel(self.wind_channel)
                self.wind_channel = -1
            self.last_laser_phase = None
            return
        if wind is not None and self.wind_channel < 0:
            self.wind_channel = pico.Mix_PlayChannel(-1, wind.wav, -1)
        if now is None or self.mix is None:
            return
        phase, beam = ascent.laser_frame(now)
        cue = MAP2_LASER_PHASE_CUES.get((self.last_laser_phase, phase))
        self.last_laser_phase = phase
        clip = self.sounds.get(cue)
        if clip is not None and beam:
            _, bottom, _, top = ascent.laser["bounds"]
            height_gap = max(bottom - player.y, player.y - top, 0)
            strength = max(0, 1 - height_gap / self.mix["map2_laser_audible_distance"])
            volume = round(self.mix[cue] * strength)
            if volume:
                clip.set_volume(volume)
                clip.play()

    def leave_gameplay(self):
        self.set_exploring(False)
        self.update_barrier()
        self.update_map2()

    def close(self):
        self.leave_gameplay()
        self.music = self.mix = None
        self.sounds.clear()


SFX = GameAudio()
