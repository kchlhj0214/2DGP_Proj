from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_combat import actor

from combat_data import QUESTS, STAGES
from quests import QuestRecords, QuestRun


class QuestTests(TestCase):
    def test_reset_clears_only_achievement_records_and_pending_saves(self):
        with TemporaryDirectory() as directory:
            audio_settings = Path(directory) / 'audio.json'
            audio_settings.write_text('{"music": 35}', encoding='utf-8')
            achievements = audio_settings.with_name('achievements.json')
            records = QuestRecords()
            records.load(achievements)
            records.unlock('multi_parry')
            self.assertTrue(achievements.is_file())

            with patch('quests.NamedTemporaryFile', side_effect=OSError):
                records.unlock('parry_streak')
            self.assertTrue(records.dirty)
            self.assertTrue(records.reset())
            self.assertTrue(records.reset())
            records.save()
            self.assertFalse(records.has('multi_parry'))
            self.assertFalse(records.has('parry_streak'))
            self.assertFalse(records.dirty)
            self.assertFalse(achievements.exists())
            self.assertEqual(audio_settings.read_text(encoding='utf-8'), '{"music": 35}')

    def test_combo_counts_the_action_at_window_close_but_multi_parry_counts_immediately(self):
        player, enemy = actor()
        combat = player.combat
        combat.quests = quests = QuestRun(QuestRecords())
        combat.right_down()
        self.assertEqual(combat.receive(1, enemy, 10, 10), 'parry')
        self.assertEqual(combat.receive(1, enemy, 10, 10), 'ignored')
        self.assertEqual(combat.receive(2, enemy, 10, 10), 'parry')
        self.assertEqual(quests.completed, {})
        self.assertEqual(combat.receive(3, enemy, 10, 10), 'parry')
        self.assertIn('multi_parry', quests.completed)
        self.assertEqual(quests.streak, 0)
        combat.advance(combat.window)
        self.assertEqual(quests.streak, 1)

        for index in range(1, QUESTS['parry_streak']['target']):
            combat.right_up()
            combat.advance(1.1)
            combat.right_down()
            self.assertEqual(combat.receive(f'action-{index}', enemy, 10, 10), 'parry')
            self.assertNotIn('parry_streak', quests.completed)
            combat.advance(combat.window + .01)
        self.assertIn('parry_streak', quests.completed)
        self.assertEqual(quests.best_streak, QUESTS['parry_streak']['target'])

    def test_missed_input_and_real_damage_reset_streak_and_healing_keeps_damage_history(self):
        player, enemy = actor()
        combat = player.combat
        combat.quests = quests = QuestRun(QuestRecords())

        def parry(attack):
            combat.right_down()
            self.assertEqual(combat.receive(attack, enemy, 10, 10), 'parry')
            combat.right_up()
            combat.advance(1.1)

        parry(1)
        combat.right_down()
        combat.right_up()
        combat.advance(1.1)
        self.assertEqual(quests.streak, 0)
        parry(2)
        combat.state = 'guard'
        self.assertEqual(combat.receive(3, enemy, 10, 10), 'block')
        self.assertEqual(quests.streak, 1)
        self.assertEqual(combat.receive(4, enemy, 10, 10, guard_damage_ratio=.5), 'block')
        combat.heal_on_kill()
        self.assertEqual(combat.hp, combat.settings['player_hp'])
        self.assertEqual((quests.streak, quests.best_streak, quests.damage_taken), (0, 1, 5))
        quests.finish(cleared=True)
        self.assertNotIn('no_damage', quests.completed)

    def test_reaching_full_charge_is_allowed_and_only_actual_stage_four_shots_count(self):
        for fire in (False, True):
            with self.subTest(fire=fire):
                player, _ = actor()
                combat = player.combat
                combat.quests = quests = QuestRun(QuestRecords())
                combat.energy = STAGES['stage4']['energy_min']
                if fire:
                    self.assertTrue(combat.fire())
                    self.assertFalse(combat.fire())
                quests.finish(cleared=True)
                self.assertEqual(quests.full_charge_shots, int(fire))
                self.assertEqual('restrained_beam' in quests.completed, not fire)

    def test_records_survive_restart_and_failed_save_retries_at_settlement(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'Shield Attack' / 'achievements.json'
            records = QuestRecords()
            records.load(path)
            quests = QuestRun(records)
            with patch('quests.NamedTemporaryFile', side_effect=OSError):
                for _ in range(QUESTS['multi_parry']['target']):
                    quests.parry_contact()
            self.assertTrue(records.has('multi_parry'))
            self.assertFalse(path.exists())
            quests.finish(cleared=False)

            reloaded = QuestRecords()
            reloaded.load(path)
            self.assertTrue(reloaded.has('multi_parry'))
            self.assertFalse(reloaded.has('no_damage'))
            self.assertFalse(reloaded.has('restrained_beam'))
            next_run = QuestRun(reloaded)
            self.assertEqual(next_run.completed, {})
            for _ in range(QUESTS['multi_parry']['target']):
                next_run.parry_contact()
            self.assertEqual(next_run.progress('multi_parry'), '클리어')
