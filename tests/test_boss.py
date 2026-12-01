"""Boss attack geometry, defense choices and the final wave."""

from math import pi
from unittest import TestCase
from unittest.mock import Mock, call, patch

from test_combat import advance
from test_scale import read_canvas, scene
from test_waves import controller, elapse
from orc_boss import BOSS, CHARGE, ROCK, SLAM, SWING, OrcBoss
from projectile import Projectile
from sprites import CLIPS, SpriteLibrary, frame_index
from wave_data import RANGED
import game_world
import game_audio
import game_framework
import pico2d
import play_mode


def encounter(player_x=6, player_y=0):
    _, player, _ = scene()
    player.x, player.y = player_x, player_y
    player.combat.aim = pi
    boss = OrcBoss('orc', player)
    player.targets = [boss]
    return player, boss


def defend(player, method):
    if method == 'guard':
        player.combat.right_down()
        advance(player, [], 1.01)
    elif method == 'parry':
        player.combat.right_down()


class BossTests(TestCase):
    def tearDown(self):
        game_world.clear()

    def test_render_plays_the_full_charge_stride_and_attack_follow_through(self):
        _, boss = encounter()
        boss.state = 'charge'
        charge = CLIPS['boss', 'charge']
        windup, stride = charge['phases']
        self.assertEqual((windup, stride, charge['frames']), (8, 16, 24))
        for step in range(stride + 1):
            boss.visual_time = (step + .5) / charge['fps']
            self.assertEqual(boss.pose(), ('charge', windup + step % stride))
        for action, active in (('slam', 'rocks'), ('swing', 'swing')):
            with self.subTest(action=action):
                boss.pattern = action
                boss.state, boss.age = 'windup', 0
                self.assertEqual(boss.pose(), (action, 0))
                boss.state = active
                self.assertEqual(boss.pose(), (action, 8))
                boss.recover()
                self.assertEqual(boss.pose(), (action, 16))
                self.assertEqual(CLIPS['boss', action]['frames'], 24)

    def test_charge_recovery_animates_one_second_then_waits_in_idle_pose(self):
        for staggered, action in ((False, 'recover'), (True, 'stagger')):
            with self.subTest(action=action):
                player, boss = encounter()
                boss.begin('charge')
                boss.staggered = staggered
                boss.recover()
                position = boss.x, boss.y
                self.assertEqual(CLIPS['boss', action]['frames'], 16)
                self.assertEqual(boss.pose(), (action, 0))
                advance(player, [boss], .99)
                self.assertEqual(boss.pose(), (action, 15))
                advance(player, [boss], .02)
                self.assertEqual(boss.pose(), ('idle', None))
                advance(player, [boss], 1.98)
                self.assertEqual(boss.pose(), ('idle', None))
                self.assertEqual(boss.state, 'recovery')
                self.assertEqual(boss.attack_count, 1)
                self.assertEqual((boss.x, boss.y), position)
                advance(player, [boss], .02)
                self.assertEqual(boss.state, 'idle')

    def test_recovery_and_idle_share_the_rendered_rest_pose_in_all_directions(self):
        width, height = 640, 480
        pico2d.open_canvas(width, height)
        try:
            _, player, camera = scene(width, height)
            boss = OrcBoss('orc', player)
            camera.follow(boss)
            sprites = SpriteLibrary()
            pico2d.clear_canvas()
            empty = read_canvas(width, height)

            def frame(action, index, angle):
                pico2d.clear_canvas()
                sprites.draw('boss', action, boss, camera, angle, frame=index)
                return read_canvas(width, height)

            for facing in range(8):
                angle = (facing - 2) * pi / 4
                idle = frame('idle', 0, angle)
                self.assertNotEqual(idle, empty)
                for action in ('recover', 'stagger'):
                    with self.subTest(action=action, facing=facing):
                        initial = frame(action, 0, angle)
                        self.assertNotIn(initial, (idle, empty))
                        last = CLIPS['boss', action]['frames'] - 1
                        self.assertEqual(frame(action, last, angle), idle)
        finally:
            pico2d.close_canvas()

    def test_charge_can_miss_get_parried_or_chip_a_guard(self):
        for method in ('dodge', 'hit', 'parry', 'guard', 'rear-parry', 'rear-guard'):
            with self.subTest(method=method):
                player, boss = encounter()
                boss.begin('charge')
                advance(player, [boss], CHARGE['windup_s'] - .035)
                if method == 'dodge':
                    player.y = CHARGE['width_m']
                if method.startswith('rear-'):
                    player.combat.aim = 0
                defend(player, method.removeprefix('rear-'))
                advance(player, [boss], 1.2)
                self.assertEqual(boss.state, 'recovery')
                self.assertEqual(boss.angle, 0)
                self.assertEqual(boss.staggered, method == 'parry')
                damage = (CHARGE['damage'] if method in ('hit', 'rear-parry', 'rear-guard') else
                          CHARGE['damage'] / 4 if method == 'guard' else 0)
                self.assertEqual(player.combat.hp, 100 - damage)
                self.assertEqual(player.combat.energy, 20 if method == 'parry' else 0)
                if method == 'guard':
                    self.assertAlmostEqual(player.x, 6 + CHARGE['guard_push_m'])
                if method == 'parry':
                    self.assertLess(boss.x, 1)
                else:
                    self.assertAlmostEqual(boss.x, CHARGE['length_m'], places=3)
                pos = (boss.x, boss.y)
                advance(player, [boss], 2.97 - boss.age)
                self.assertEqual(boss.state, 'recovery')
                self.assertEqual((boss.x, boss.y), pos)
                advance(player, [boss], .04)
                self.assertEqual(boss.state, 'idle')

    def test_slam_ignores_guard_and_parry_but_leaves_room_to_dodge(self):
        for method in ('guard', 'parry', 'dodge'):
            with self.subTest(method=method):
                player, boss = encounter()
                boss.begin('slam')
                advance(player, [boss], SLAM['windup_s'] - .04)
                if method == 'dodge':
                    player.x = SLAM['radius_m'] + player.width
                self.assertIsNone(boss.eruption)
                defend(player, method)
                advance(player, [boss], .07)
                self.assertEqual(boss.state, 'rocks')
                self.assertEqual(len(boss.rocks), ROCK['count'])
                self.assertEqual(len(boss.eruption.spikes), SLAM['spikes'])
                self.assertEqual(player.combat.hp, 100 if method == 'dodge' else 100 - SLAM['damage'])
                self.assertEqual(player.combat.energy, 0)

    def test_each_falling_rock_has_its_own_guard_or_parry(self):
        for method in ('hit', 'guard', 'parry', 'outside'):
            with self.subTest(method=method):
                player, boss = encounter(player_x=15)
                if method == 'guard':
                    defend(player, method)
                boss.begin('slam')
                advance(player, [boss], SLAM['windup_s'] + ROCK['flight_s'] - .05)
                first = boss.rocks[0]
                player.x += ROCK['radius_m'] + (player.width if method == 'outside' else .25)
                player.combat.aim = pi if method == 'outside' else 0
                if method in ('parry', 'outside'):
                    defend(player, 'parry')
                advance(player, [boss], .12)
                self.assertTrue(first.spent)
                damage = ROCK['damage'] if method == 'hit' else 0
                self.assertEqual(player.combat.hp, 100 - damage)
                self.assertEqual(player.combat.energy, 10 if method == 'parry' else 0)

    def test_sweep_parry_charges_and_guard_pushes_without_damage(self):
        for aim, protected in ((pi, True), (pi / 2, True), (-pi / 2, False), (0, False)):
            for method in ('guard', 'parry'):
                with self.subTest(method=method, aim=aim):
                    player, boss = encounter()
                    player.combat.aim = aim
                    if method == 'guard':
                        defend(player, method)
                    boss.begin('swing')
                    advance(player, [boss], SWING['windup_s'] - .035)
                    if method == 'parry':
                        defend(player, method)
                    advance(player, [boss], SWING['swing_s'] + BOSS['push_s'] + .04)
                    self.assertEqual(player.combat.hp, 100 if protected else 100 - SWING['damage'])
                    self.assertEqual(player.combat.energy, 10 if protected and method == 'parry' else 0)
                    expected_x = 6 + player.arena.radius / 2 if protected and method == 'guard' else 6
                    self.assertAlmostEqual(player.x, expected_x)

    def test_boss_enters_wave_four_with_survivors_and_victory_stops_attacks(self):
        player, waves = controller()
        waves.load(3)
        elapse(waves, waves.remaining_s)
        survivors = list(waves.enemies)
        waves.resolve_step()
        self.assertTrue(waves.boss_pending)
        self.assertIsNone(waves.remaining_s)
        self.assertEqual(waves.enemies, survivors)
        elapse(waves, BOSS['arrival_s'] / 2)
        self.assertTrue(waves.boss_pending)
        elapse(waves, BOSS['arrival_s'] / 2)
        self.assertIsInstance(waves.boss, OrcBoss)
        self.assertEqual(waves.enemies, survivors + [waves.boss])
        bolt = Projectile('survivor-bolt', 10, 0, pi, RANGED['ranged'], player)
        waves.add_projectile(bolt)
        self.assertFalse(waves.won)
        waves.boss.take_damage(waves.boss.hp)
        waves.resolve_step()
        self.assertTrue(waves.won)
        self.assertEqual(waves.number, 4)
        self.assertEqual(waves.projectiles, [])
        self.assertNotIn(bolt, game_world.world[1])

    def test_lethal_beam_renders_a_slow_collapse_then_a_locked_victory_roar(self):
        pico2d.open_canvas(640, 360)
        previous_frame_time = game_framework.frame_time

        def step(seconds):
            game_framework.frame_time = seconds
            play_mode.update()

        try:
            play_mode.init()
            player, waves = play_mode.player, play_mode.waves
            player.x = -6
            waves.load(4)
            step(BOSS['arrival_s'] + .02)
            boss = waves.boss
            boss.hp = 20
            waves.add_projectile(Projectile('outside-beam', 0, -14, 0, RANGED['ranged'], player))
            player.combat.aim, player.combat.energy = 0, 40
            player.pressed_keys.add(pico2d.SDLK_d)
            position = player.x, player.y
            clear_time = play_mode.run_time
            audio = Mock()
            with patch.object(game_audio, 'play_effect', audio.effect), \
                 patch.object(game_audio, 'play_music', audio.music):
                self.assertTrue(player.combat.fire())
                self.assertTrue(waves.won)
                step(player.effects.stopped_for + .5)
                victory = play_mode.victory
                self.assertAlmostEqual(boss.death_age, .5 * victory.fall_speed)
                self.assertIsNone(player.combat.beam)
                self.assertFalse(waves.projectiles)
                self.assertFalse(player.pressed_keys)
                self.assertFalse(victory.landed)
                self.assertEqual(victory.clear_time, clear_time)
                self.assertAlmostEqual(victory.music_at - victory.roar_at, 3.0)
                overview = victory.camera_zoom()

                step(victory.landing_at - victory.elapsed + .01)
                collapse = CLIPS['boss', 'collapse']
                self.assertEqual(frame_index(collapse, boss.death_age), collapse['frames'] - 1)
                self.assertFalse(victory.roaring)
                step(victory.roar_at - victory.elapsed + .1)
                self.assertEqual(player.visual_motion, 'roar')
                self.assertEqual(player.visual_angle, -pi / 2)
                self.assertGreater(victory.camera_zoom(), overview)
                self.assertIsNone(play_mode.result)
                play_mode.render()
                self.assertIn(('hero', 'roar', False), player.sprites.clips)

                step(victory.music_at - victory.elapsed + .01)
                step(3.0)
                self.assertTrue(victory.done)
                self.assertIsNotNone(play_mode.result)
                self.assertEqual(play_mode.run_time, clear_time)
                self.assertGreater(victory.camera_zoom(), 1)
                self.assertEqual(player.camera.to_screen(*position), (320, 180))
                self.assertEqual(player.visual_motion, 'idle')
                self.assertEqual((player.x, player.y), position)
                self.assertEqual(boss.death_age, victory.collapse)
                with patch.object(player.sprites, 'draw', wraps=player.sprites.draw) as draw:
                    play_mode.render()
                    self.assertTrue(any(item.args[:3] == ('boss', 'collapse', boss)
                                        for item in draw.call_args_list))
                self.assertEqual(audio.mock_calls[-3:], [call.effect('boss_fall'),
                                                        call.effect('hero_roar'),
                                                        call.music('victory_music', loop=False)])
        finally:
            game_framework.frame_time = previous_frame_time
            play_mode.finish()
            pico2d.close_canvas()
