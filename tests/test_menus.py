import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_scale import read_canvas

import pico2d

import game_audio
import game_framework
import play_mode
from main_menu import MAIN_MENU
from orc_boss import BOSS
from quests import QuestRecords


class MenuTests(unittest.TestCase):
    def setUp(self):
        pico2d.open_canvas(640, 360)
        game_audio.volumes.update(game_audio.DEFAULT_VOLUMES)
        game_audio.start()
        game_framework.change_mode(MAIN_MENU)

    def tearDown(self):
        while game_framework.stack:
            game_framework.stack.pop().finish()
        game_audio.finish()
        game_audio.volumes.update(game_audio.DEFAULT_VOLUMES)
        pico2d.close_canvas()

    def event(self, event):
        with patch.object(pico2d, 'get_events', return_value=[event]), \
             patch.object(pico2d, 'SDL_GetKeyboardFocus', return_value=True):
            game_framework.stack[-1].handle_events()

    def press(self, key):
        event = pico2d.Event(pico2d.SDL_KEYDOWN)
        event.key = key
        self.event(event)

    def mouse(self, x, y, kind=pico2d.SDL_MOUSEBUTTONDOWN):
        event = pico2d.Event(kind)
        event.x, event.y = x, 359 - y
        event.button = pico2d.SDL_BUTTON_LEFT
        self.event(event)

    def test_f8_clears_saved_achievements_from_the_lobby_and_during_battle(self):
        with TemporaryDirectory() as directory:
            records = QuestRecords()
            records.load(Path(directory) / 'achievements.json')
            records.unlock('multi_parry')
            with patch('main_menu.RECORDS', records):
                self.mouse(85, 138)
                self.press(pico2d.SDLK_F8)
                self.assertEqual(MAIN_MENU.active_page, 'achievements')
                self.assertFalse(records.has('multi_parry'))
                self.assertIn('초기화했습니다', MAIN_MENU.achievement_reset.message)
                MAIN_MENU.render()
                self.press(pico2d.SDLK_ESCAPE)
                self.mouse(85, 194)

            self.assertIs(game_framework.stack[-1], play_mode)
            player = play_mode.player
            play_mode.quest_run.records = records
            records.unlock('parry_streak')
            self.press(pico2d.SDLK_F8)
            self.assertFalse(records.has('parry_streak'))
            self.assertFalse(records.path.exists())
            self.assertIs(play_mode.player, player)
            self.assertIn('초기화했습니다', play_mode.quest_notices.achievement_reset.message)
            play_mode.render()

    def test_lobby_achievement_and_sound_pages_have_mouse_and_keyboard_navigation(self):
        MAIN_MENU.render()
        home = read_canvas(640, 360)
        self.mouse(85, 138)
        self.assertEqual(MAIN_MENU.active_page, 'achievements')
        MAIN_MENU.render()
        self.assertNotEqual(read_canvas(640, 360), home)
        self.press(pico2d.SDLK_ESCAPE)
        self.assertEqual(MAIN_MENU.active_page, 'home')
        self.press(pico2d.SDLK_DOWN)
        self.press(pico2d.SDLK_RETURN)
        self.assertEqual(MAIN_MENU.active_page, 'sound')
        self.assertEqual(game_audio.volumes, {'music': 35, 'effects': 100, 'ui': 100})
        self.mouse(339, 245)
        self.assertEqual(game_audio.volumes['music'], 50)
        self.mouse(80, 245, pico2d.SDL_MOUSEMOTION)
        self.assertEqual(game_audio.volumes['music'], 0)
        self.mouse(80, 245, pico2d.SDL_MOUSEBUTTONUP)
        self.press(pico2d.SDLK_RIGHT)
        self.assertEqual(game_audio.volumes, {'music': 5, 'effects': 100, 'ui': 100})
        self.assertEqual(pico2d.Mix_VolumeMusic(-1), 6)
        self.press(pico2d.SDLK_DOWN)
        self.press(pico2d.SDLK_LEFT)
        self.assertEqual(game_audio.volumes['effects'], 95)
        self.assertEqual(pico2d.Mix_Volume(0, -1), 122)
        self.assertEqual(pico2d.Mix_Volume(game_audio.UI_CHANNEL, -1), 128)
        MAIN_MENU.render()

    def test_pause_freezes_battle_and_menu_exit_requires_confirmation(self):
        self.press(pico2d.SDLK_RETURN)
        self.assertIs(game_framework.stack[-1], play_mode)
        player = play_mode.player
        waves = play_mode.waves
        self.press(pico2d.SDLK_d)
        game_framework.frame_time = .25
        play_mode.update()
        self.press(pico2d.SDLK_ESCAPE)
        self.assertTrue(play_mode.paused)
        self.assertEqual(player.pressed_keys, set())
        timers = (player.combat.time, waves.elapsed, player.effects.time)
        game_framework.frame_time = 2.5
        play_mode.update()
        self.assertEqual((player.combat.time, waves.elapsed, player.effects.time), timers)
        play_mode.render()

        self.mouse(315, 210)
        self.assertLess(game_audio.volumes['music'], 50)
        self.mouse(130, 210, pico2d.SDL_MOUSEBUTTONUP)
        self.mouse(270, 277)
        self.assertFalse(play_mode.paused)
        self.assertIs(play_mode.player, player)
        self.press(pico2d.SDLK_ESCAPE)

        self.mouse(270, 110)
        self.assertEqual(play_mode.pause_menu.confirm, 'menu')
        self.press(pico2d.SDLK_RETURN)  # The confirmation defaults to Cancel.
        self.assertTrue(play_mode.paused)
        self.assertIs(play_mode.player, player)

        self.mouse(270, 110)
        self.press(pico2d.SDLK_LEFT)
        self.press(pico2d.SDLK_RETURN)
        self.assertIs(game_framework.stack[-1], MAIN_MENU)
        self.assertIsNone(play_mode.player)
        self.assertLess(game_audio.volumes['music'], 50)

    def test_confirmed_restart_starts_a_fresh_battle_at_the_selected_volume(self):
        self.press(pico2d.SDLK_RETURN)
        player = play_mode.player
        player.combat.hp = 40
        game_audio.set_volume('music', 20)
        game_audio.set_volume('effects', 75)
        game_audio.set_volume('ui', 45)
        self.press(pico2d.SDLK_ESCAPE)
        self.press(pico2d.SDLK_DOWN)
        self.press(pico2d.SDLK_RETURN)
        self.assertEqual(play_mode.pause_menu.confirm, 'restart')
        self.press(pico2d.SDLK_LEFT)
        self.press(pico2d.SDLK_RETURN)
        self.assertIsNot(play_mode.player, player)
        self.assertEqual(play_mode.player.combat.hp, 100)
        self.assertEqual(play_mode.waves.elapsed, 0)
        self.assertFalse(play_mode.paused)
        self.assertEqual(game_audio.volumes, {'music': 20, 'effects': 75, 'ui': 45})

    def test_clear_result_shows_active_time_and_returns_to_the_lobby(self):
        for activate in (lambda: self.mouse(528, 49), lambda: self.press(pico2d.SDLK_RETURN)):
            self.press(pico2d.SDLK_RETURN)
            play_mode.waves.load(4)
            game_framework.frame_time = BOSS['arrival_s'] + .2
            play_mode.update()
            active_time = play_mode.run_time
            self.press(pico2d.SDLK_ESCAPE)
            game_framework.frame_time = 5
            play_mode.update()
            self.assertEqual(play_mode.run_time, active_time)
            self.press(pico2d.SDLK_ESCAPE)

            play_mode.waves.boss.hp = 0
            game_framework.frame_time = 0
            play_mode.update()
            victory = play_mode.victory
            self.assertEqual(set(play_mode.quest_notices.visible), {'restrained_beam', 'no_damage'})
            game_framework.frame_time = victory.music_at
            play_mode.update()
            self.assertEqual(victory.clear_time, active_time)
            self.assertEqual(play_mode.result.time_label, f'00:{active_time:05.2f}')
            self.assertEqual(play_mode.result.completed_count, 2)
            play_mode.render()
            activate()
            self.assertIs(game_framework.stack[-1], MAIN_MENU)
            self.assertIsNone(play_mode.victory)

    def test_defeat_reports_quest_progress_and_can_start_a_new_run(self):
        self.press(pico2d.SDLK_RETURN)
        player, wave = play_mode.player, play_mode.waves
        game_framework.frame_time = .25
        play_mode.update()
        player.combat.take_damage(player.combat.hp)
        play_mode.update()
        result = play_mode.result
        self.assertFalse(result.cleared)
        self.assertEqual(result.wave_number, 1)
        self.assertEqual(result.time_label, '00:00.25')
        self.assertEqual(result.completed_count, 0)
        self.assertEqual({quest['id']: status for quest, status, _ in result.rows},
                         {'parry_streak': '최고 0/7회', 'multi_parry': '최고 0/3개',
                          'restrained_beam': '보스 처치 필요', 'no_damage': '체력 감소 100'})
        self.assertAlmostEqual(wave.elapsed, .25)
        play_mode.render()
        self.press(pico2d.SDLK_RETURN)
        self.assertIsNot(play_mode.player, player)
        self.assertIsNone(play_mode.result)
        self.assertEqual(play_mode.quest_run.damage_taken, 0)

    def test_pause_settings_route_the_ui_sample_independently_from_gameplay(self):
        self.press(pico2d.SDLK_RETURN)
        self.assertTrue(game_audio.play_effect('beam'))
        beam_channel = game_audio.MOTION_CHANNELS['beam']
        self.press(pico2d.SDLK_ESCAPE)
        self.assertTrue(pico2d.Mix_Paused(beam_channel))
        self.mouse(339, 148)
        self.mouse(339, 148, pico2d.SDL_MOUSEBUTTONUP)
        self.assertEqual(game_audio.volumes, {'music': 35, 'effects': 100, 'ui': 51})
        self.assertEqual(pico2d.Mix_Volume(game_audio.UI_CHANNEL, -1), 65)
        self.assertEqual(pico2d.Mix_Volume(beam_channel, -1), 128)
        self.assertFalse(pico2d.Mix_Paused(game_audio.UI_CHANNEL))
        self.assertTrue(pico2d.Mix_GetChunk(game_audio.UI_CHANNEL))

    def test_audio_preferences_roundtrip_with_partial_settings(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'Shield Attack' / 'audio.json'
            game_audio.set_volume('music', 14)
            game_audio.set_volume('effects', 53)
            game_audio.set_volume('ui', 30)
            game_audio.save_settings(path)
            game_audio.volumes.update(game_audio.DEFAULT_VOLUMES)
            game_audio.load_settings(path)
            self.assertEqual(game_audio.volumes, {'music': 14, 'effects': 53, 'ui': 30})
            path.write_text('{"music": -5, "ui": "loud"}', encoding='utf-8')
            game_audio.load_settings(path)
            self.assertEqual(game_audio.volumes, {'music': 0, 'effects': 100, 'ui': 100})
