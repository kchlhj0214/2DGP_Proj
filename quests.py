"""Per-run quest progress and versioned local completion records."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from combat_data import QUESTS


def requirement(quest):
    return quest['requirement'].format(target=quest['target'])


class QuestRecords:
    def __init__(self):
        self.path = None
        self.versions = {}
        self.dirty = False

    def load(self, path):
        self.path = path
        self.versions.clear()
        self.dirty = False
        try:
            versions = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return
        if isinstance(versions, dict):
            self.versions.update((key, version) for key, version in versions.items()
                                 if type(version) is int and version > 0)

    def has(self, quest_id):
        return self.versions.get(quest_id) == QUESTS[quest_id]['version']

    def unlock(self, quest_id):
        if self.has(quest_id):
            return False
        self.versions[quest_id] = QUESTS[quest_id]['version']
        self.dirty = True
        self.save()
        return True

    def reset(self):
        if self.path is not None:
            try:
                self.path.unlink(missing_ok=True)
            except OSError:
                return False
        self.versions.clear()
        self.dirty = False
        return True

    def save(self):
        if not self.dirty or self.path is None:
            return
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent, delete=False) as output:
                temporary = Path(output.name)
                json.dump(self.versions, output)
            temporary.replace(self.path)
        except OSError:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
        else:
            self.dirty = False


RECORDS = QuestRecords()


class QuestRun:
    def __init__(self, records=RECORDS, *, save_enabled=True):
        self.records = records
        self.save_enabled = save_enabled
        self.completed = {}
        self.streak = self.best_streak = 0
        self.parry_contacts = self.best_multi = 0
        self.full_charge_shots = 0
        self.damage_taken = 0

    def start_parry(self):
        self.parry_contacts = 0

    def parry_contact(self):
        self.parry_contacts += 1
        self.best_multi = max(self.best_multi, self.parry_contacts)
        self.complete_at('multi_parry', self.parry_contacts)

    def close_parry(self, success):
        self.streak = self.streak + 1 if success else 0
        self.best_streak = max(self.best_streak, self.streak)
        self.complete_at('parry_streak', self.streak)

    def fire(self, stage_id):
        if stage_id == 'stage4':
            self.full_charge_shots += 1

    def take_damage(self, amount):
        self.damage_taken += amount
        self.streak = 0

    def complete_at(self, quest_id, count):
        if count >= QUESTS[quest_id]['target'] and quest_id not in self.completed:
            self.completed[quest_id] = self.save_enabled and self.records.unlock(quest_id)

    def finish(self, cleared):
        if cleared:
            self.complete_at('restrained_beam', int(self.full_charge_shots == 0))
            self.complete_at('no_damage', int(self.damage_taken == 0))
        self.records.save()

    def progress(self, quest_id):
        if quest_id in self.completed:
            return '신규 클리어' if self.completed[quest_id] else '클리어'
        goal = QUESTS[quest_id]['target']
        if quest_id == 'parry_streak':
            return f'최고 {self.best_streak}/{goal}회'
        if quest_id == 'multi_parry':
            return f'최고 {self.best_multi}/{goal}개'
        if quest_id == 'restrained_beam' and self.full_charge_shots:
            return f'4단계 발사 {self.full_charge_shots}회'
        if quest_id == 'no_damage' and self.damage_taken:
            return f'체력 감소 {self.damage_taken:g}'
        return '보스 처치 필요'
