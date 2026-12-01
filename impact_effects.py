"""Hit feedback advances on presentation time, even while gameplay is stopped."""

from ctypes import byref, c_int
from dataclasses import dataclass
from math import cos, sin, tau
from pathlib import Path

import pico2d

import game_audio
from presentation_data import VISUALS


@dataclass
class DamageNumber:
    x: float
    y: float
    amount: float
    born: float
    player_hit: bool


@dataclass(frozen=True)
class ParryNotice:
    owner: object
    born: float
    success: bool


class ImpactEffects:
    def __init__(self, camera, load_media=False):
        self.camera = camera
        self.config = VISUALS['impact']
        self.time = self.stop_until = self.shake_start = self.shake_m = 0.0
        self.flashes = {}
        self.player_flash_at = None
        self.numbers = []
        self.parry_notice = None
        self.parry_notice_s = VISUALS['parry']['notice_s']
        self.font_size = max(15, round(camera.height_px * .027))
        self.font = self.sound = None
        if load_media:
            font = Path(pico2d.__file__).parent / 'data' / 'ConsolaMalgun.ttf'
            self.font = pico2d.load_font(str(font), self.font_size)
            try:
                self.sound = pico2d.load_wav(str(Path(__file__).resolve().parent / self.config['sound']))
            except IOError:
                pass  # The visual cues also work with no audio device.
            if self.sound:
                self.sound.set_volume(self.config['volume'])

    @property
    def stopped_for(self):
        return max(0.0, self.stop_until - self.time)

    def damage(self, owner, amount, player_hit=False):
        if amount <= 0:
            return
        self.stop_until = max(self.stop_until, self.time + self.config['hitstop_s'])
        if player_hit:
            self.player_flash_at = self.time
            game_audio.play_effect('player_hit')
        else:
            self.flashes[owner] = self.time + self.config['flash_s']
            cue = 'boss_hit' if getattr(owner, 'sprite_actor', '') == 'boss' else 'enemy_hit'
            game_audio.play_effect(cue)
        self.numbers.append(DamageNumber(owner.x, owner.y + owner.height * .65,
                                         amount, self.time, player_hit))

    def flashing(self, owner):
        return self.time < self.flashes.get(owner, 0.0)

    def player_flash_color(self):
        if self.player_flash_at is None:
            return None
        age = self.time - self.player_flash_at
        phase = int(age / self.config['player_flash_phase_s'])
        colors = ('red', 'white', 'red')
        return colors[phase] if phase < len(colors) else None

    def beam(self, strongest):
        self.shake_start = self.time
        self.shake_m = self.config['max_shake_m' if strongest else 'shake_m']

    def beam_pulse(self):
        if not game_audio.play_effect('beam') and self.sound:
            self.sound.play()

    def show_parry(self, owner, *, success):
        self.parry_notice = ParryNotice(owner, self.time, success)

    def update(self, seconds):
        self.time += seconds
        self.flashes = {owner: until for owner, until in self.flashes.items() if until > self.time}
        self.numbers = [number for number in self.numbers
                        if self.time - number.born < self.config['number_s']]
        if self.parry_notice and self.time - self.parry_notice.born >= self.parry_notice_s:
            self.parry_notice = None
        age = self.time - self.shake_start
        fade = max(0.0, 1 - age / self.config['shake_s'])
        strength = self.shake_m * self.camera.pixels_per_meter * fade * fade
        self.camera.shake_x = strength * sin(tau * 20 * age)
        self.camera.shake_y = strength * .65 * cos(tau * 25 * age)

    def draw(self):
        if not self.font:
            return
        for number in self.numbers:
            progress = (self.time - number.born) / self.config['number_s']
            rise = (1 - (1 - progress)**2) * self.config['rise_m']
            x, y = self.camera.to_screen(number.x, number.y + rise)
            text = format(number.amount, 'g')
            x -= 5 * len(text)
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                self.font.draw(x + dx, y + dy, text, (40, 22, 22))
            color = (255, 155, 120) if number.player_hit else (255, 237, 171)
            self.font.draw(x, y, text, color)
        if self.parry_notice:
            self.draw_parry_notice()

    def draw_parry_notice(self):
        notice = self.parry_notice
        owner = notice.owner
        progress = (self.time - notice.born) / self.parry_notice_s
        x, y = self.camera.to_screen(owner.x, owner.y + owner.height)
        size = self.font_size
        y = max(y + size * 1.4, self.camera.height_px / 2 + 4.5 * size)
        if notice.success:
            text, ink, trim = '받아쳤다!', (255, 229, 164), (197, 139, 68)
            y += size * .8 * (1 - (1 - progress) ** 3)
        else:
            text, ink, trim = '타이밍을 놓쳤다', (241, 179, 153), (150, 80, 76)
            y -= size * .35 * progress

        width = c_int()
        pico2d.TTF_SizeUTF8(self.font.font, text.encode('utf-8'), byref(width), None)
        left, right = round(x - width.value / 2 - size), round(x + width.value / 2 + size)
        half_height = round(size * .74)
        bottom, top = round(y) - half_height, round(y) + half_height
        pico2d.draw_rectangle(left + 2, bottom - 3, right + 2, top - 3, 11, 9, 13, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, 29, 24, 28, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, *trim)
        for edge, inward in ((left, 1), (right, -1)):
            for offset in (-1, 0, 1):
                pico2d.draw_line(edge + inward, y + offset * 4, edge + inward * 6, y, *trim)
        self.font.draw(x - width.value / 2, y, text, ink)
