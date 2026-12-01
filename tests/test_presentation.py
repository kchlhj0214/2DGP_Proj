"""Stand-alone checks for damage feedback and the real parry displacement."""

from math import dist, hypot, pi
from unittest import TestCase
from unittest.mock import Mock, call, patch

from test_combat import actor, advance
from test_scale import pico2d, read_canvas

import game_framework
import game_world
import play_mode
from combat_data import ENEMIES
from enemy import MeleeEnemy
from impact_effects import ImpactEffects
from minimap import MiniMap
from presentation_data import VISUALS
from projectile import Projectile
from ranged_enemy import RangedEnemy
from sprites import clip_duration
from wave_data import RANGED, SETTINGS


class PresentationTests(TestCase):
    def test_minimap_tracks_visible_arrivals_and_living_enemies(self):
        pico2d.open_canvas(640, 360)
        try:
            play_mode.init()
            waves, player = play_mode.waves, play_mode.player
            minimap = next(obj for obj in game_world.world[2] if isinstance(obj, MiniMap))
            with patch.object(minimap, 'draw_actor') as marker:
                minimap.draw()
                self.assertEqual(marker.call_args_list, [call(player, 'hero')])
                marker.reset_mock()

                arrival = waves.queue[0]
                arrival.visible = .5
                live = waves.make_enemy(arrival.gate, 'ranged', 0)
                dead = waves.make_enemy(arrival.gate, 'melee', 1)
                dead.hp = 0
                waves.enemies.extend((live, dead))
                minimap.draw()
                self.assertEqual(marker.call_args_list, [call(arrival.enemy, 'melee'),
                                                        call(live, 'ranged'), call(player, 'hero')])
        finally:
            play_mode.finish()
            pico2d.close_canvas()

    def test_parry_arc_stays_visible_at_the_edge_during_the_wave_overview(self):
        pico2d.open_canvas(640, 360)
        try:
            play_mode.init()
            player = play_mode.player
            camera = player.camera
            camera.zoom = play_mode.waves.camera_zoom()
            player.combat.aim = pi / 2
            player.combat.right_down()
            player.combat.advance(.11)
            radius = player.combat.settings['parry_radius_m']
            x, y = camera.to_screen(player.x, player.y + radius)
            x, y = round(x), round(camera.height_px - 1 - y)

            def arc_pixels():
                pico2d.clear_canvas()
                player.draw()
                raw = read_canvas(640, 360)
                offsets = [(row * 640 + col) * 4 for row in range(y - 2, y + 3)
                           for col in range(x - 2, x + 3)]
                return {raw[offset:offset + 3] for offset in offsets}

            self.assertIn(bytes((111, 255, 169)), arc_pixels())
            player.combat.advance(player.combat.window - .11)
            self.assertIn(bytes((239, 166, 76)), arc_pixels())
            self.assertNotIn(bytes((111, 255, 169)), arc_pixels())
        finally:
            play_mode.finish()
            pico2d.close_canvas()

    def test_parry_snaps_up_and_recovers_without_changing_input_lock(self):
        player, enemy = actor()
        combat = player.combat
        combat.right_down()
        self.assertEqual(combat.parry_frame(), 0)
        combat.advance(.11)
        self.assertEqual(combat.parry_frame(), 8)
        combat.advance(.11)
        self.assertEqual(combat.receive('parry', enemy, 10, 10), 'parry')
        self.assertEqual(combat.parry_frame(), 8)
        combat.advance(.24)
        self.assertEqual(combat.parry_frame(), 15)
        self.assertEqual(combat.state, 'raising')
        combat.advance(.54)
        self.assertEqual(combat.state, 'guard')

    def test_defeated_enemies_render_unique_deaths_until_finished(self):
        player, melee = actor()
        ranged = RangedEnemy('ranged', RANGED['ranged'], 4, 0, player, Mock())
        player.sprites = Mock()
        elapsed = game_framework.frame_time
        try:
            for enemy, motion in ((melee, 'collapse'), (ranged, 'ash')):
                with self.subTest(motion=motion):
                    start = enemy.x, enemy.y
                    player.sprites.draw.reset_mock()
                    enemy.take_damage(enemy.hp)
                    self.assertEqual(enemy.state, 'dead')
                    enemy.draw()
                    self.assertEqual(player.sprites.draw.call_args.args[:2],
                                     (enemy.sprite_actor, motion))
                    self.assertEqual(player.sprites.draw.call_args.args[-1], 0.0)
                    duration = clip_duration(enemy.sprite_actor, motion)
                    game_framework.frame_time = duration / 2
                    enemy.update()
                    enemy.draw()
                    self.assertEqual(player.sprites.draw.call_args.args[-1], duration / 2)
                    enemy.update()
                    enemy.draw()
                    self.assertEqual(player.sprites.draw.call_count, 2)
                    self.assertEqual((enemy.x, enemy.y), start)
        finally:
            game_framework.frame_time = elapsed

    def test_parry_moves_collision_box_but_does_not_push_through_enemy(self):
        for blocked in (False, True):
            player, enemy = actor()
            if blocked:
                gap = SETTINGS['main']['enemy_gap_m']
                blocker = MeleeEnemy('wall', ENEMIES['melee'], enemy.x + enemy.width + gap + .2, 0, player)
                player.targets.append(blocker)
            before = enemy.get_bb()
            advance(player, [enemy], .55)
            player.combat.right_down()
            advance(player, [enemy], .95)
            moved = enemy.get_bb()[0] - before[0]
            expected = .2 if blocked else enemy.height * VISUALS['parry']['push_height_ratio']
            self.assertAlmostEqual(moved, expected, places=5)
            self.assertEqual(enemy.state, 'stunned')
            self.assertEqual((player.x, player.y), (0, 0))

    def test_success_pushes_nearby_enemies_in_the_parry_cone_once(self):
        player, melee = actor(3, 3)
        ranged = RangedEnemy('ranged', RANGED['ranged'], 3, -3, player, Mock())
        outside = [MeleeEnemy(name, ENEMIES['melee'], x, y, player)
                   for name, x, y in (('rear', -3, 0), ('flank', -.5, 5), ('distant', 7, 0))]
        dead = MeleeEnemy('dead', ENEMIES['melee'], 3, 0, player)
        dead.take_damage(dead.hp)
        player.targets.extend([ranged, *outside, dead])
        bullet = Projectile('shot', 1, 0, pi, RANGED['ranged'], player)
        player.combat.right_down()
        self.assertEqual(player.combat.receive('shot', bullet, 10, 10), 'parry')
        self.assertEqual((melee.recoil_age, ranged.recoil_age), (0, 0))
        self.assertEqual(ranged.pose(), ('stagger', 0))
        self.assertTrue(all(enemy.recoil_age is None for enemy in [*outside, dead]))
        advance(player, [melee, ranged], .12)
        self.assertGreater(hypot(melee.x, melee.y), hypot(3, 3))
        self.assertGreater(hypot(ranged.x, ranged.y), hypot(3, 3))
        self.assertEqual(ranged.shots, 0)
        self.assertEqual(ranged.pose()[0], 'stagger')
        self.assertGreater(ranged.pose()[1], 0)
        recoil = (melee.recoil_age, ranged.recoil_age)
        self.assertEqual(player.combat.receive('sword', melee, 10, 10), 'parry')
        self.assertEqual((melee.recoil_age, ranged.recoil_age), recoil)
        advance(player, [melee, ranged], VISUALS['parry']['push_s'])
        self.assertNotEqual(ranged.pose()[0], 'stagger')

    def test_three_equal_sound_triggers_and_stronger_max_shake(self):
        def fire(energy, mixer_ready):
            player, enemy = actor()
            # The pulse starts once per damage tick, independent of the number of targets.
            player.targets.append(MeleeEnemy('second', ENEMIES['melee'], 3.0, 0, player))
            effects = player.effects = ImpactEffects(player.camera)
            effects.sound = Mock()
            player.combat.energy = energy
            with patch('game_audio.play_effect', return_value=mixer_ready) as mixer:
                def assert_pulses(count):
                    self.assertEqual(mixer.call_args_list.count(call('beam')), count)
                    self.assertEqual(effects.sound.play.call_count, 0 if mixer_ready else count)

                self.assertTrue(player.combat.fire())
                assert_pulses(1)
                effects.update(.01)
                strength = hypot(player.camera.shake_x, player.camera.shake_y)
                advance(player, [], .49)
                assert_pulses(1)
                advance(player, [], .01)
                assert_pulses(2)
                advance(player, [], .50)
                assert_pulses(3)
                advance(player, [], .50)
                assert_pulses(3)
            self.assertEqual(enemy.hp, 60 - 3 * energy / 2)
            return strength

        for mixer_ready in (True, False):
            with self.subTest(mixer_ready=mixer_ready):
                self.assertGreater(fire(40, mixer_ready), fire(10, mixer_ready))

    def test_beam_has_obtuse_tip_and_full_width_after_the_taper(self):
        for step in range(8):
            player, _ = actor()
            player.combat.aim = step*pi/4
            player.combat.energy = 40
            player.combat.fire()
            beam = player.combat.beam
            tip, left, far_left, far_right, right = beam.polygon()
            self.assertEqual(tip, beam.origin())
            self.assertNotEqual(tip, (player.x,player.y))
            self.assertAlmostEqual(dist(left,right), 4.2)
            self.assertAlmostEqual(dist(far_left,far_right), 4.2)
            # A negative dot product proves the two flare edges form an obtuse angle.
            self.assertLess(sum((a-c)*(b-c) for a,b,c in zip(left,right,tip)), 0)

    def test_hp_loss_freezes_world_not_feedback_and_blocks_do_not_flash(self):
        pico2d.open_canvas(1280, 720)
        try:
            play_mode.init()
            play_mode.waves.single_mode = 'melee'
            play_mode.waves.load()
            player, enemy = play_mode.player, play_mode.enemies[0]
            effects = player.effects

            def flash_pixels(color):
                pico2d.clear_canvas()
                player.draw()
                pixels = read_canvas(1280, 720)
                return sum(pixels[i:i + 4] == color
                           for i in range(0, len(pixels), 4))

            red, white = b'\xfa\x37\x34\xff', b'\xff\xff\xff\xff'
            self.assertIsNotNone(effects.sound)
            player.combat.state = 'guard'
            player.combat.aim = 0
            enemy.x, enemy.y = 2, 0
            self.assertEqual(player.combat.receive('blocked', enemy, 10, 10), 'block')
            self.assertFalse(effects.numbers)
            self.assertIsNone(effects.player_flash_color())
            enemy.x = -2
            self.assertEqual(player.combat.receive('actual', enemy, 10, 10), 'hit')
            self.assertEqual(effects.numbers[0].amount, 10)
            self.assertEqual(effects.player_flash_color(), 'red')
            self.assertGreater(flash_pixels(red), 100)
            previous = player.combat.time
            game_framework.frame_time = effects.config['hitstop_s'] / 2
            play_mode.update()
            self.assertEqual(player.combat.time, previous)
            self.assertGreater(effects.time, 0)
            phase = effects.config['player_flash_phase_s']
            game_framework.frame_time = phase
            play_mode.update()
            self.assertGreater(player.combat.time, previous)
            self.assertEqual(effects.player_flash_color(), 'white')
            self.assertGreater(flash_pixels(white), 100)
            self.assertEqual(flash_pixels(red), 0)

            self.assertEqual(player.combat.receive('invulnerable', enemy, 10, 10), 'invulnerable')
            self.assertEqual(effects.player_flash_color(), 'white')
            game_framework.frame_time = phase
            play_mode.update()
            self.assertEqual(effects.player_flash_color(), 'red')
            self.assertGreater(flash_pixels(red), 100)
            play_mode.update()
            self.assertIsNone(effects.player_flash_color())
            self.assertEqual(flash_pixels(red), 0)
        finally:
            play_mode.finish()
            pico2d.close_canvas()
