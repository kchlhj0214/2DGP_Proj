"""전투 상태, 체력과 에너지를 표시하는 HUD."""

from ctypes import byref, c_int
from math import ceil
from pathlib import Path

import pico2d
from combat_data import STAGES


class CombatHUD:
    def __init__(self, mode):
        self.mode = mode
        font_path = Path(pico2d.__file__).parent / 'data' / 'ConsolaMalgun.ttf'
        self.font = pico2d.load_font(str(font_path), 17)

    def update(self):
        pass

    def draw(self):
        mode = self.mode
        if mode.waves.won or mode.result is not None:
            return
        combat, camera = mode.player.combat, mode.camera
        self.draw_status(combat, mode.waves, camera.height_px - 14)
        x, y = camera.width_px / 2, camera.height_px / 2
        boss = mode.waves.boss
        if boss and boss.hp > 0:
            bar_left, bar_right = x - 155, x + 155
            pico2d.draw_rectangle(bar_left, 76, bar_right, 107, 27, 23, 30, filled=True)
            self.font.draw(x - 58, 97, '언데드 오크', (255, 205, 163))
            pico2d.draw_rectangle(bar_left + 5, 80, bar_right - 5, 88, 81, 32, 37, filled=True)
            pico2d.draw_rectangle(bar_left + 5, 80, bar_left + 5 + 300 * boss.hp / boss.data['hp'],
                                  88, 204, 68, 67, filled=True)
        if combat.time < combat.message_until and combat.message not in ('PARRY', 'MISS'):
            self.font.draw(x - 35, y + 58, combat.message, (248, 228, 142))
        if not mode.paused and mode.waves.boss_pending:
            self.font.draw(x - 36, y + 156, '보스 등장', (255, 153, 144))

    def draw_status(self, combat, waves, top):
        left, right, bottom = 14, 287, top - 144
        inner = left + 12
        pico2d.draw_rectangle(left + 3, bottom - 3, right + 3, top - 3, 10, 9, 13, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, 23, 22, 29, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, 99, 77, 62)
        pico2d.draw_rectangle(left, top - 2, right, top, 156, 120, 82, filled=True)

        max_hp, max_energy = combat.settings['player_hp'], combat.settings['energy_max']
        self.font.draw(inner, top - 18, '체력', (248, 199, 179))
        self.draw_right(right - 12, top - 18, f'{combat.hp:g} / {max_hp:g}', (243, 230, 205))
        self.draw_meter(inner, top - 40, right - 12 - inner, combat.hp / max_hp,
                        (65, 36, 42), (183, 66, 68), (228, 114, 98))

        stage = list(STAGES).index(combat.stage()['id']) + 1
        self.font.draw(inner, top - 56, f'광선 충전  {combat.energy:g} / {max_energy:g}', (172, 221, 220))
        self.draw_right(right - 12, top - 56, f'{stage}단계', (172, 221, 220))
        segment = max_energy / len(STAGES)
        for index in range(len(STAGES)):
            ratio = (combat.energy - index * segment) / segment
            self.draw_meter(inner + index * 63, top - 78, 60, ratio,
                            (33, 52, 61), (54, 139, 152), (124, 205, 207))

        pico2d.draw_line(inner, top - 89, right - 12, top - 89, 87, 67, 58)
        selections = {'all': '혼합', 'melee': '근접만', 'ranged': '원거리만'}
        single = {'none': '적 없음', 'melee': '근접 1마리', 'ranged': '원거리 1마리'}
        wave = (f'훈련 · {single[waves.single_mode]}' if waves.single_mode is not None
                else f'WAVE {waves.number} · {selections[waves.selection]}')
        self.font.draw(inner, top - 105, wave, (239, 208, 163))
        if waves.remaining_s is not None:
            minutes, seconds = divmod(ceil(waves.remaining_s), 60)
            color = (255, 164, 143) if minutes == 0 else (243, 230, 205)
            self.draw_right(right - 12, top - 105, f'{minutes:02d}:{seconds:02d}', color)

        states = {'free': '이동', 'raising': '방패 들기', 'guard': '기본 방어', 'beam': '광선', 'dead': '사망'}
        remaining = sum(enemy.hp > 0 for enemy in self.mode.enemies)
        for x in (104, 198):
            pico2d.draw_line(x, top - 132, x, top - 121, 87, 67, 58)
        color = (209, 201, 196)
        self.font.draw(inner, top - 127, states[combat.state], color)
        self.font.draw(114, top - 127, f'남은 적 {remaining}', color)
        self.font.draw(208, top - 127, f'대기 {waves.pending}', color)

    def draw_right(self, right, y, text, color):
        width = c_int()
        pico2d.TTF_SizeUTF8(self.font.font, text.encode('utf-8'), byref(width), None)
        self.font.draw(right - width.value, y, text, color)

    def draw_meter(self, left, bottom, width, ratio, track, fill, highlight):
        top = bottom + 9
        pico2d.draw_rectangle(left, bottom, left + width - 1, top, *track, filled=True)
        filled = round(width * max(0, min(1, ratio)))
        if filled:
            right = left + filled - 1
            pico2d.draw_rectangle(left, bottom, right, top, *fill, filled=True)
            pico2d.draw_line(left, top, right, top, *highlight)
