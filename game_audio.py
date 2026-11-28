"""Session audio shared by menus, battle and the victory sequence."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pico2d


DEFAULT_VOLUMES = {'music': 35, 'effects': 100, 'ui': 100}
volumes = DEFAULT_VOLUMES.copy()
ASSETS = Path(__file__).resolve().parent / 'assets/audio'
FORMATS = ('.wav', '.ogg', '.mp3')
MOTION_CHANNELS = {'boss_charge': 0, 'beam': 1}
UI_CHANNEL = 2
_ready = False
_effect_channels = ()
_effects = {}
_music = None
_music_cue = None


def start():
    global _ready, _effect_channels
    _ready = True
    channel_count = pico2d.Mix_AllocateChannels(-1)
    _effect_channels = tuple(channel for channel in range(channel_count) if channel != UI_CHANNEL)
    pico2d.Mix_ReserveChannels(UI_CHANNEL + 1)
    for group, percent in volumes.items():
        set_volume(group, percent)


def set_volume(group, percent):
    volumes[group] = max(0, min(100, round(percent)))
    if not _ready:
        return
    level = round(128 * volumes[group] / 100)
    if group == 'music':
        pico2d.Mix_VolumeMusic(level)
    elif group == 'ui':
        pico2d.Mix_Volume(UI_CHANNEL, level)
    else:
        for channel in _effect_channels:
            pico2d.Mix_Volume(channel, level)


def settings_path():
    directory = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.config')
    return directory / 'Shield Attack' / 'audio.json'


def load_settings(path):
    try:
        settings = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return
    if isinstance(settings, dict):
        for group, percent in DEFAULT_VOLUMES.items():
            value = settings.get(group)
            set_volume(group, value if type(value) is int else percent)


def save_settings(path):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(volumes, output)
        temporary.replace(path)
    except OSError:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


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
    channel = UI_CHANNEL if cue == 'button' else MOTION_CHANNELS.get(cue, -1)
    return bool(effect and pico2d.Mix_PlayChannel(channel, effect.wav, 0) >= 0)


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
        for channel in _effect_channels:
            pico2d.Mix_Pause(channel)
        if _music:
            _music.pause()


def resume():
    if _ready:
        for channel in _effect_channels:
            pico2d.Mix_Resume(channel)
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
