"""The battle-end animation runs on its own clock after simulation stops."""

from math import pi

import game_audio
from presentation_data import VISUALS
from sprites import CLIPS, clip_duration


class VictorySequence:
    def __init__(self, player, boss):
        self.player, self.boss = player, boss
        self.elapsed = 0.0
        self.landed = self.roaring = self.done = False
        self.fall_speed = VISUALS['victory']['fall_speed']
        self.collapse = clip_duration('boss', 'collapse')
        fall_duration = self.collapse / self.fall_speed
        frames = CLIPS['boss', 'collapse']['frames']
        self.landing_at = fall_duration * (frames - 1) / frames
        self.roar_at = fall_duration + VISUALS['victory']['landing_hold_s']
        self.music_at = self.roar_at + clip_duration('hero', 'roar')
        player.pause()
        player.knockback = None
        player.moving = False
        player.visual_motion, player.visual_time = 'idle', 0.0
        game_audio.stop_music()
        game_audio.stop_effect('beam')

    def update(self, dt):
        if self.done:
            return
        self.elapsed += dt
        self.boss.death_age = min(self.collapse, self.elapsed * self.fall_speed)
        if not self.landed and self.elapsed >= self.landing_at:
            self.landed = True
            game_audio.play_effect('boss_fall')
        if not self.roaring and self.elapsed >= self.roar_at:
            self.roaring = True
            self.player.visual_angle = -pi / 2
            self.player.visual_motion = 'roar'
            game_audio.play_effect('hero_roar')
        if self.roaring:
            self.player.visual_time = self.elapsed - self.roar_at
        if self.elapsed >= self.music_at:
            self.done = True
            self.player.visual_motion, self.player.visual_time = 'idle', 0.0
            game_audio.play_music('victory_music', loop=False)

    def camera_zoom(self):
        camera = self.player.camera
        dx = abs(self.player.x - self.boss.x) + self.boss.height
        dy = abs(self.player.y - self.boss.y) * camera.floor_y_ratio + self.boss.height
        return min(1.0, camera.width_px / (2 * dx * camera.base_pixels_per_meter),
                   camera.height_px / (2 * dy * camera.base_pixels_per_meter))
