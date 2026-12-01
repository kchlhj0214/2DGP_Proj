"""Quest notices and the shared victory and defeat result panel."""

from time import monotonic

import pico2d

from combat_data import QUESTS
from menu_ui import Choice, GOLD, LINE, MUTED, MenuInput, MenuUI
from quests import requirement


class AchievementReset:
    def __init__(self):
        self.message = ''
        self.until = 0.0

    def handle(self, event, records):
        if event.type != pico2d.SDL_KEYDOWN or event.key != pico2d.SDLK_F8:
            return False
        self.message = '업적 기록을 초기화했습니다.' if records.reset() else '업적 기록을 초기화하지 못했습니다.'
        self.until = monotonic() + 2.5
        return True

    def draw(self, ui):
        if monotonic() >= self.until:
            return False
        ui.panel((386, 656, 894, 704))
        ui.text(640, 679, self.message, 20, align='center')
        return True


class QuestNotices:
    def __init__(self, quests):
        self.ui = MenuUI()
        self.achievement_reset = AchievementReset()
        self.reset(quests)

    def reset(self, quests):
        self.quests = quests
        self.visible = {}
        self.seen = set()

    def update(self, elapsed):
        self.visible = {quest_id: remaining - elapsed for quest_id, remaining in self.visible.items()
                        if remaining > elapsed}
        for quest_id in self.quests.completed:
            if quest_id not in self.seen:
                self.seen.add(quest_id)
                self.visible[quest_id] = 3.5

    def draw(self):
        top = 648 if self.achievement_reset.draw(self.ui) else 704
        for index, quest_id in enumerate(reversed(self.visible)):
            top_edge = top - index * 76
            quest = QUESTS[quest_id]
            self.ui.panel((386, top_edge - 66, 894, top_edge))
            self.ui.text(408, top_edge - 24, quest['title'], 22)
            self.ui.text(870, top_edge - 24, '퀘스트 클리어', 19, GOLD, 'right')
            self.ui.text(408, top_edge - 49, requirement(quest), 17, MUTED)

    def close(self):
        self.ui.close()


class BattleResult:
    def __init__(self, cleared, duration, wave_number, quests):
        self.ui = MenuUI()
        self.input = MenuInput()
        self.cleared = cleared
        self.wave_number = wave_number
        self.center = 1036 if cleared else 640
        left, right = self.center - 188, self.center + 188
        self.items = (
            Choice('menu', '메인 화면으로 돌아가기', (left, 72, right, 124)),
            Choice('restart', '다시 시작', (left, 132, right, 184)),
        )
        self.input.reset(0 if cleared else 1)
        minutes, seconds = divmod(round(duration * 100), 6000)
        self.time_label = f'{minutes:02d}:{seconds // 100:02d}.{seconds % 100:02d}'
        self.rows = tuple((quest, quests.progress(quest_id), quest_id in quests.completed)
                          for quest_id, quest in QUESTS.items())
        self.completed_count = len(quests.completed)

    def handle(self, event):
        return self.input.handle(event, self.ui, self.items)

    def draw(self):
        ui, x = self.ui, self.center
        left, right = x - 188, x + 188
        if not self.cleared:
            ui.dim(148)
        ui.panel((x - 212, 48, x + 212, 636))
        title = '게임 클리어' if self.cleared else '게임 오버'
        subtitle = '클리어 시간' if self.cleared else f'{self.wave_number}웨이브 · 생존 시간'
        ui.text(x, 593, title, 36, GOLD, 'center')
        ui.text(x, 552, subtitle, 18, MUTED, 'center')
        ui.text(x, 516, self.time_label, 30, align='center')
        ui.text(left, 474, '이번 판 퀘스트', 21)
        ui.text(right, 474, f'{self.completed_count}/{len(self.rows)}', 18, GOLD, 'right')
        for index, (quest, progress, completed) in enumerate(self.rows):
            y = 435 - 64 * index
            ui.rectangle((left, y + 20, right, y + 20), LINE)
            ui.text(left, y, quest['title'], 19)
            ui.text(right, y, progress, 16, GOLD if completed else MUTED, 'right')
            ui.text(left, y - 23, requirement(quest), 14, MUTED)
        ui.choices(self.items, self.input.selected)

    def close(self):
        self.ui.close()
