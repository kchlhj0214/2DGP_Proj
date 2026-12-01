"""Synthesize the original Shield Attack effects as mono PCM WAV files."""

import argparse
from array import array
import json
from math import cos, exp, pi, sin, tau
from pathlib import Path
from random import Random
import sys
import wave


ROOT = Path(__file__).resolve().parents[1]
RATE = 44_100


def samples(seconds):
    return round(seconds * RATE)


def mix(target, source, gain=1.0, at=0.0):
    start = samples(at)
    for index, sample in enumerate(source):
        if start + index >= len(target):
            break
        target[start + index] += gain * sample


def silence(seconds):
    return [0.0] * samples(seconds)


def envelope(time, attack, decay):
    return min(1.0, time / attack) * exp(-time / decay)


def swept_tone(seconds, start, end, decay, attack=.003, glide=.05):
    result = []
    phase = 0.0
    for index in range(samples(seconds)):
        time = index / RATE
        phase += tau / RATE * (end + (start - end) * exp(-time / glide))
        result.append(sin(phase) * envelope(time, attack, decay))
    return result


def noise(seconds, rng, low, high, decay, attack=.002, sweep=1.0):
    """Band-limited air, grit or transient with optional opening/closing filter."""
    result = []
    floor = ceiling = 0.0
    for index in range(samples(seconds)):
        time = index / RATE
        factor = 1.0 + (sweep - 1.0) * time / seconds
        white = rng.uniform(-1, 1)
        floor += (1.0 - exp(-tau * low * factor / RATE)) * (white - floor)
        ceiling += (1.0 - exp(-tau * high * factor / RATE)) * (white - ceiling)
        result.append((ceiling - floor) * envelope(time, attack, decay))
    return result


def resonance(seconds, modes):
    result = silence(seconds)
    for frequency, level, decay in modes:
        mix(result, swept_tone(seconds, frequency, frequency, decay, attack=.001), level)
    return result


def metal_strike(seconds, rng, scale, ring):
    result = resonance(seconds, (
        (486 * scale, .20, .060 * ring), (757 * scale, .22, .077 * ring),
        (1199 * scale, .31, .090 * ring), (1712 * scale, .18, .100 * ring),
        (2473 * scale, .16, .070 * ring), (3591 * scale, .09, .034 * ring),
    ))
    mix(result, noise(.07, rng, 620, 9800, .020), 1.35)
    return result


def stone_impact(seconds, rng, pitch, weight):
    result = swept_tone(seconds, pitch * 1.7, pitch, .075 * weight, glide=.027)
    mix(result, swept_tone(seconds, pitch * 3.2, pitch * 1.8, .043, glide=.019), .29)
    mix(result, noise(seconds, rng, 55, 920, .044 * weight), 2.15)
    mix(result, noise(.075, rng, 950, 5900, .013), 1.15)
    return result


def grit(seconds, rng, count, decay):
    result = silence(seconds)
    for _ in range(count):
        position = rng.uniform(0.002, seconds * .89)
        high = rng.uniform(1600, 8800)
        gain = rng.uniform(.22, .88) * exp(-position / decay)
        mix(result, noise(.035, rng, high * .20, high, .006), gain, position)
    return result


def swipe(seconds, rng, heavy):
    result = silence(seconds)
    # The moving air peaks close to the strike, then the brightness falls away.
    shape = [sin(pi * index / len(result)) ** 2.4 for index in range(len(result))]
    air = noise(seconds, rng, 150 if heavy else 550, 2000 if heavy else 7800,
                .45, .020, sweep=.28)
    for index, sample in enumerate(air):
        result[index] = 2.35 * sample * shape[index]
    if heavy:
        mix(result, noise(.31, rng, 36, 510, .13, .095, sweep=.55), 1.65, .027)
        mix(result, swept_tone(.29, 192, 64, .10, .081, .096), .23, .012)
    else:
        mix(result, noise(.14, rng, 1700, 10200, .042, .028, sweep=.56), .75, .035)
    return result


def throat(seconds, rng, start_pitch, end_pitch, attack, cutoff, creature=False):
    """Glottal pulses through parallel formants, with independent breath and roughness."""
    phase = 0.0
    result = silence(seconds)
    excitation = []
    previous = 0.0
    last_air = 0.0
    for index in range(len(result)):
        t = index / RATE
        u = t / seconds
        contour = (start_pitch + (end_pitch - start_pitch) * u
                   + 15 * sin(pi * u) + (5 if creature else 3) * sin(tau * 23 * t))
        phase += contour / RATE
        cycle = phase % 1.0
        # The abrupt glottal closure gives the formants energy above the fundamental.
        pulse = sin(pi * cycle / .68) ** 1.6 if cycle < .68 else 0.0
        level = (.79 + .21 * cos(pi * int(phase))) if creature else 1.0
        white = rng.uniform(-1, 1)
        last_air = .47 * last_air + .53 * white
        excitation.append((pulse - previous) * level + last_air * (.030 if creature else .027))
        previous = pulse
    formants = ((370, 102, 1.0), (720, 137, .71), (1170, 195, .28), (2340, 270, .10))
    if not creature:
        formants = ((625, 130, 1.0), (1135, 180, .64), (2400, 300, .22))
    for frequency, width, gain in formants:
        radius = exp(-pi * width / RATE)
        pole = 2 * radius * cos(tau * frequency / RATE)
        y1 = y2 = 0.0
        for index, sample in enumerate(excitation):
            value = sample * (1 - radius) + pole * y1 - radius * radius * y2
            y2, y1 = y1, value
            result[index] += value * gain
    bed = noise(seconds, rng, 65, 580 if creature else 1700, seconds, attack)
    mix(result, bed, .43 if creature else .17)
    for index, signal in enumerate(result):
        time = index / RATE
        shape = min(1.0, time / attack) * min(1.0, (seconds - time) / cutoff)
        flutter = .83 + .10 * sin(tau * 7.7 * time) + .07 * sin(tau * 13.1 * time)
        result[index] = shape * flutter * signal
    return result


def guard(rng):
    seconds = .27
    result = silence(seconds)
    mix(result, metal_strike(seconds, rng, .72, .42))
    mix(result, stone_impact(.14, rng, 98, .7), .42)
    mix(result, noise(.16, rng, 480, 4200, .034, .022, .49), .68, .031)
    return result


def parry(rng):
    result = silence(.24)
    # The hard contact leads with a dry metal crack and the weight of the shield behind it.
    mix(result, noise(.056, rng, 270, 6400, .008, .00045), 1.5)
    mix(result, noise(.088, rng, 75, 720, .016, .0009), 1.6)
    mix(result, resonance(.13, ((193, .31, .014), (347, .32, .019), (693, .28, .024),
                                (1117, .28, .017), (1733, .18, .011))))

    # The glancing rebound starts a few milliseconds later and breaks into a short scrape.
    rebound_at = .024
    mix(result, noise(.073, rng, 550, 5300, .014, .0011, sweep=.62), 1.12, rebound_at)
    mix(result, resonance(.14, ((832, .20, .023), (1261, .24, .027),
                                (1927, .16, .017), (2999, .088, .010))), at=rebound_at)
    mix(result, noise(.038, rng, 820, 4100, .008, .0016), .36, .056)
    return result


def player_hit(rng):
    result = silence(.47)
    mix(result, stone_impact(.20, rng, 87, .58), .75)
    mix(result, throat(.32, rng, 140, 86, .030, .11), 1.30, .022)
    mix(result, noise(.12, rng, 360, 6700, .034, .005), .45, .008)
    return result


def shield_beam(seconds, tick_interval, rng):
    result = silence(seconds)
    energy = noise(seconds, rng, 200, 6500, seconds * 2, .030, sweep=.65)
    phase = 0.0
    for index, plasma in enumerate(energy):
        time = index / RATE
        pitch = 103 + 280 * exp(-time / .06) + 11 * sin(tau * 9 * time)
        phase += tau * pitch / RATE
        hum = sin(phase) + .31 * sin(2.02 * phase) + .26 * sin(3.18 * phase)
        fizz = .51 + .24 * sin(tau * 28 * time) + .12 * sin(tau * 39 * time)
        # All three gameplay damage ticks are audible within the continuous beam.
        tick = 1.0 + .18 * exp(-(time % tick_interval) / .075)
        result[index] = min(1, time / .035) * (.31 * hum * tick + .95 * plasma * fizz)
    mix(result, swept_tone(.28, 1880, 285, .071, .009, .060), .37)
    return result


def magic_cast(rng):
    result = swept_tone(.46, 1250, 183, .060, .013, .041)
    mix(result, noise(.22, rng, 650, 8400, .052, .018, .40), .70)
    for at, pitch, gain in ((.018, 1780, .27), (.050, 2290, .17), (.096, 2710, .11), (.134, 3380, .07)):
        mix(result, swept_tone(.25, pitch, pitch * .74, .065, .003, .075), gain, at)
    return result


def boss_roar(rng):
    result = silence(2.05)
    voice = throat(1.75, rng, 76, 43, .19, .45, creature=True)
    mix(result, voice, 1.0, .050)
    mix(result, throat(1.44, rng, 56, 35, .16, .48, creature=True), .58, .085)
    mix(result, noise(.53, rng, 48, 1400, .13, .055), .58, .003)
    return result


def footstep(rng, low=109, heavy=False):
    result = silence(.24)
    mix(result, stone_impact(.20, rng, low, 1.07 if heavy else .60), .85 if heavy else .52)
    mix(result, noise(.13, rng, 190, 5200, .026, .009, .45), .68, .016)
    mix(result, grit(.16, rng, 9, .055), .78, .020)
    return result


def charge(seconds, rng):
    result = silence(seconds)
    mix(result, noise(seconds, rng, 45, 790, 1.5, .057, .69), .60)
    steps = ((.02, 49, 1.0), (.26, 56, .81), (.49, 47, 1.0), (.73, 53, .81))
    for fraction, frequency, weight in steps:
        time = seconds * fraction
        mix(result, footstep(rng, frequency, heavy=True), weight, time)
        mix(result, grit(.16, rng, 10, .060), 1.04, time + .035)
    return result


def recoil(rng):
    result = silence(.32)
    # Leave space for the contact clang before the heavy recoil.
    mix(result, stone_impact(.29, rng, 48, 1.23), 1, .034)
    mix(result, noise(.27, rng, 42, 460, .109, .009), 1.30, .043)
    mix(result, noise(.12, rng, 570, 4100, .023), .60, .058)
    return result


def armour(rng):
    result = silence(.32)
    for at, pitch, gain in ((.058, 1.19, .57), (.108, 1.43, .81), (.151, .93, .50), (.197, 1.54, .38)):
        mix(result, metal_strike(.14, rng, pitch, .30), gain, at)
    mix(result, noise(.20, rng, 360, 5000, .066, .047), .53, .018)
    return result


def slam(rng):
    result = silence(.85)
    mix(result, stone_impact(.72, rng, 43, 2.1))
    mix(result, stone_impact(.40, rng, 67, 1.30), .43, .024)
    mix(result, noise(.71, rng, 25, 420, .22, .035), 1.37, .016)
    mix(result, grit(.58, rng, 29, .18), 1.25, .022)
    return result


def rubble(rng, count, interval):
    seconds = max(1.30, (count - 1) * interval + .33)
    result = silence(seconds)
    mix(result, noise(seconds - .06, rng, 30, 490, .46, .14, .60), 2.2)
    for index in range(count):
        shift = rng.uniform(0, .024) if index else 0
        mix(result, stone_impact(.19, rng, rng.uniform(72, 140), .68),
            rng.uniform(.30, .58) * exp(-index * .12), index * interval + shift)
    mix(result, grit(1.10, rng, 53, .31), .96, .045)
    return result


def gate(seconds, rng):
    result = silence(seconds)
    mix(result, noise(seconds, rng, 160, 3200, .40, .095, .63), .86)
    for at, scale, gain in ((.016, .82, .48), (.065, 1.22, .66), (.124, .97, .46),
                            (.186, 1.32, .52), (.196, 1.72, .27), (.258, 1.12, .64),
                            (.332, .92, .47), (.388, 1.43, .52), (.449, .73, .88)):
        mix(result, metal_strike(.126, rng, scale, .24), gain, at)
    return result


def click(rng):
    result = swept_tone(.09, 1100, 545, .018, .003, .024)
    mix(result, noise(.036, rng, 420, 3900, .008), .33)
    return result


def defeat(rng):
    result = silence(1.48)
    mix(result, stone_impact(.73, rng, 47, 2.0), .57)
    for at, start, end, gain in ((.014, 126, 87, .35), (.070, 153, 127, .18), (.13, 187, 132, .21)):
        mix(result, swept_tone(1.4, start, end, .42, .055, .27), gain, at)
        mix(result, swept_tone(1.3, start * 2, end * 2, .34, .042, .26), gain * .22, at)
    mix(result, metal_strike(.8, rng, .49, 1.35), .17, .07)
    return result


def pcm(signal, peak, fade):
    tail = min(samples(fade), len(signal))
    for index in range(tail):
        signal[-1 - index] *= index / tail
    scale = peak * 32767 / max(map(abs, signal))
    return array('h', (round(value * scale) for value in signal))


def write_wav(path, audio):
    if sys.byteorder != 'little':
        audio = audio[:]
        audio.byteswap()
    with wave.open(str(path), 'wb') as output:
        output.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(audio.tobytes())


def build(output, preview=None):
    rng = Random(92412)
    combat = json.loads((ROOT / 'data/combat.json').read_text())['systems'][0]
    waves = json.loads((ROOT / 'data/waves.json').read_text())['settings'][0]
    boss = json.loads((ROOT / 'data/boss.json').read_text())
    rush, rocks = boss['charges'][0], boss['rocks'][0]
    clips = (
        ('sword', swipe(.28, rng, False), .52, .024),
        ('guard', guard(rng), .58, .032),
        ('parry', parry(Random(29783)), .81, .035),
        ('player_hit', player_hit(rng), .73, .055),
        ('boss_hit', stone_impact(.39, rng, 56, 1.34), .74, .052),
        ('beam', shield_beam(combat['beam_duration_s'], combat['beam_tick_s'], rng), .50, .18),
        ('ranged_cast', magic_cast(rng), .53, .064),
        ('boss_spawn', boss_roar(rng), .79, .17),
        ('boss_charge', charge(rush['length_m'] / rush['speed_mps'], rng), .77, .079),
        ('boss_recoil', recoil(rng), .59, .071),
        ('boss_recoil_armour', armour(rng), .38, .043),
        ('boss_swing', swipe(.38, rng, True), .70, .050),
        ('boss_slam', slam(rng), .88, .134),
        ('boss_rocks', rubble(rng, rocks['count'], rocks['interval_s']), .59, .14),
        ('button', click(rng), .23, .021),
        ('gate', gate(waves['gate_lift_s'], rng), .50, .032),
        ('footstep', footstep(rng), .28, .028),
        ('defeat', defeat(rng), .70, .19),
    )
    output.mkdir(parents=True, exist_ok=True)
    reel = array('h')
    for name, signal, level, fade in clips:
        audio = pcm(signal, level, fade)
        write_wav(output / (name + '.wav'), audio)
        if preview:
            reel.extend(audio)
            reel.extend([0] * samples(.46))
    if preview:
        preview.parent.mkdir(parents=True, exist_ok=True)
        write_wav(preview, reel)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'assets/audio')
    parser.add_argument('--preview', type=Path)
    arguments = parser.parse_args()
    build(arguments.output, arguments.preview)
