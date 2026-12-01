"""Prepare local licensed downloads for the game's mixer, without fetching assets."""

import argparse
from array import array
from ctypes import string_at
import json
import os
from pathlib import Path
from shutil import copyfile
import wave

import pico2d


ROOT = Path(__file__).resolve().parents[1]
RATE = 44_100
EXTENSIONS = ('.wav', '.ogg', '.mp3')
MUSIC = ('menu_music', 'wave_music', 'boss_music', 'victory_music')
BEAM_PULSE_DURATION = .98 * json.loads((ROOT / 'data/combat.json').read_text())['systems'][0]['beam_tick_s']
GATE_DURATION = json.loads((ROOT / 'data/waves.json').read_text())['settings'][0]['gate_lift_s']
TRIMS = {'enemy_hit': (1.7, 2.6), 'beam': (0, BEAM_PULSE_DURATION), 'boss_recoil': (0, .32),
         'boss_recoil_armour': (0, .32), 'gate': (0, GATE_DURATION), 'footstep': (0, .24),
         'boss_fall': (.49, 1.015), 'hero_roar': (.74, 3.74)}
PASSTHROUGH = ('sword', 'guard', 'parry', 'player_hit', 'boss_hit', 'ranged_cast',
               'boss_spawn', 'boss_swing', 'boss_slam', 'boss_rocks', 'button', 'defeat')


def locate(directory, name):
    return next((directory / (name + ext) for ext in EXTENSIONS
                 if (directory / (name + ext)).is_file()), None)


def decode(path):
    chunk = pico2d.Mix_LoadWAV(os.fsencode(path))
    if not chunk:
        raise ValueError(f'음원 파일을 열 수 없습니다: {path}')
    try:
        samples = array('h', [])
        samples.frombytes(string_at(chunk.contents.abuf, chunk.contents.alen))
        return samples
    finally:
        pico2d.Mix_FreeChunk(chunk)


def fade(samples, seconds=.035):
    count = min(len(samples), round(seconds * RATE))
    for index in range(count):
        samples[-1 - index] = round(samples[-1 - index] * index / count)
    return samples


def write_wave(path, samples):
    if not samples:
        raise ValueError(f'선택한 구간에 음원이 없습니다: {path}')
    with wave.open(str(path), 'wb') as output:
        output.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(samples.tobytes())


def charge_mix(run, stomp):
    data = json.loads((ROOT / 'data/boss.json').read_text())['charges'][0]
    count = round(data['length_m'] / data['speed_mps'] * RATE)
    running = decode(run)[:count]
    step = fade(decode(stomp)[:round(.22 * RATE)])
    # Keep the running texture under four evenly spaced heavy footfalls.
    mix = [round(sample * .55) for sample in running] + [0] * (count - len(running))
    for index in range(4):
        begin = round(count * index / 4)
        for i, sample in enumerate(step[:count - begin]):
            mix[begin + i] += round(sample * .7)
    return fade(array('h', (max(-32768, min(32767, sample)) for sample in mix)))


def prepare(source, output):
    output.mkdir(parents=True, exist_ok=True)
    for cue in MUSIC:
        track = locate(source, cue)
        if track:
            copyfile(track, output / track.name)
    for cue in (*PASSTHROUGH, *TRIMS):
        track = locate(source, cue)
        if not track:
            continue
        pcm = decode(track)
        if cue in TRIMS:
            begin, end = (round(t * RATE) for t in TRIMS[cue])
            if cue == 'enemy_hit' and len(pcm) < end:
                raise ValueError(f'해골 피격 원본의 1.70~2.60초가 필요합니다: {track}')
            pcm = pcm[begin:end]
            if cue == 'hero_roar':
                rise = round(.19 * RATE)
                pcm = array('h', (max(-32768, min(32767, round(sample * 3 * min(1, i / rise))))
                                  for i, sample in enumerate(pcm)))
            fade(pcm, {'beam': min(.10, BEAM_PULSE_DURATION / 3), 'hero_roar': .30}.get(cue, .035))
        write_wave(output / (cue + '.wav'), pcm)
    run, stomp = (locate(source, cue) for cue in ('charge_run', 'charge_stomp'))
    if run and stomp:
        write_wave(output / 'boss_charge.wav', charge_mix(run, stomp))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'assets/audio')
    args = parser.parse_args()
    os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
    pico2d.SDL_Init(pico2d.SDL_INIT_AUDIO)
    pico2d.Mix_Init(pico2d.MIX_INIT_MP3 | pico2d.MIX_INIT_OGG)
    try:
        if pico2d.Mix_OpenAudio(RATE, pico2d.MIX_DEFAULT_FORMAT, 1, 1024) != 0:
            raise RuntimeError('음원 변환용 믹서를 초기화할 수 없습니다.')
        try:
            prepare(args.source, args.output)
        finally:
            pico2d.Mix_CloseAudio()
    finally:
        pico2d.Mix_Quit()
        pico2d.SDL_Quit()
