"""Session audio shared by menus, battle and the victory sequence."""

from pathlib import Path

import pico2d


volume = 100
ASSETS = Path(__file__).resolve().parent / 'assets/audio'
FORMATS = ('.wav', '.ogg', '.mp3')
MOTION_CHANNELS = {'boss_charge': 0, 'beam': 1}
_ready = False
_effects = {}
_music = None
_music_cue = None


def start():
    global _ready
    _ready = True
    pico2d.Mix_ReserveChannels(len(MOTION_CHANNELS))
    set_volume(volume)


def set_volume(percent):
    global volume
    volume = max(0, min(100, round(percent)))
    level = round(128 * volume / 100)
    pico2d.Mix_Volume(-1, level)
    pico2d.Mix_VolumeMusic(level)


def find_audio(cue):
    return next((ASSETS / (cue + suffix) for suffix in FORMATS
                 if (ASSETS / (cue + suffix)).is_file()), None)


def play_effect(cue):
    if not _ready:
        return False
    if cue not in _effects:
        path = find_audio(cue)
        try:
            _effects[cue] = pico2d.load_wav(str(path)) if path else None
        except IOError:
            _effects[cue] = None
    effect = _effects[cue]
    return bool(effect and pico2d.Mix_PlayChannel(MOTION_CHANNELS.get(cue, -1), effect.wav, 0) >= 0)


def stop_effect(cue):
    if _ready:
        pico2d.Mix_HaltChannel(MOTION_CHANNELS[cue])


def play_music(cue, *, loop=True):
    global _music, _music_cue
    if not _ready or cue == _music_cue:
        return
    stop_music()
    _music_cue = cue
    path = find_audio(cue)
    if path:
        try:
            _music = pico2d.load_music(str(path))
        except IOError:
            return
        if loop:
            _music.repeat_play()
        else:
            _music.play(0)


def stop_music():
    global _music, _music_cue
    if _music:
        _music.stop()
    _music = _music_cue = None


def pause():
    if _ready:
        pico2d.Mix_Pause(-1)
        if _music:
            _music.pause()


def resume():
    if _ready:
        pico2d.Mix_Resume(-1)
        if _music:
            _music.resume()


def stop_scene():
    stop_music()
    if _ready:
        pico2d.Mix_HaltChannel(-1)


def finish():
    global _ready
    stop_scene()
    _effects.clear()
    _ready = False
