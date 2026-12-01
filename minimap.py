"""Fixed overhead map of the arena and visible combatants."""

import pico2d

from camera import Camera
from wave_data import GATES


MARKERS = {'hero': ((122, 241, 230), 4), 'melee': ((255, 123, 97), 2.5),
           'ranged': ((208, 153, 250), 3), 'boss': ((255, 202, 111), 5)}


class MiniMap:
    def __init__(self, camera, arena, player, waves):
        self.player, self.waves = player, waves
        self.scale = camera.height_px / 720
        self.extent = round(84 * self.scale)
        margin = round(14 * self.scale)
        self.x = camera.width_px - self.extent - margin
        self.y = camera.height_px - self.extent - margin
        self.portal = round(74 * self.scale)
        self.projection = Camera(self.portal * 2, self.portal * 2, waves.portal_distance * 2)
        self.rim = round(arena.radius * self.projection.pixels_per_meter)

    def update(self):
        pass

    def draw(self):
        if self.waves.won:
            return
        x, y, edge = self.x, self.y, self.extent
        pico2d.draw_rectangle(x - edge, y - edge, x + edge, y + edge, 18, 21, 30, filled=True)
        pico2d.draw_rectangle(x - edge, y - edge, x + edge, y + edge, 99, 77, 62)
        pico2d.draw_circle(x, y, self.rim, 41, 42, 50, filled=True)
        pico2d.draw_circle(x, y, self.rim, 141, 110, 83)
        for gate in GATES.values():
            dx, dy = gate['x_ratio'], gate['y_ratio']
            gx, gy = x + dx * self.portal, y + dy * self.portal
            pico2d.draw_line(x + dx * self.rim, y + dy * self.rim, gx, gy, 141, 110, 83)
            pico2d.draw_circle(gx, gy, max(1, round(2 * self.scale)), 183, 144, 106, filled=True)

        for entry in self.waves.queue:
            if entry.visible > 0:
                self.draw_actor(entry.enemy, entry.enemy.sprite_actor)
        for enemy in self.waves.enemies:
            if enemy.hp > 0:
                self.draw_actor(enemy, enemy.sprite_actor)
        self.draw_actor(self.player, 'hero')

    def draw_actor(self, actor, kind):
        # Use the same ground anchor as the sprites and the gate walk-in animation.
        local_x, local_y = self.projection.to_screen(actor.x, actor.y - actor.height / 2)
        x = self.x + round(local_x) - self.portal
        y = self.y + round(local_y) - self.portal
        color, size = MARKERS[kind]
        radius = max(2, round(size * self.scale))
        if kind in ('hero', 'melee'):
            pico2d.draw_circle(x, y, radius + 1, 13, 16, 24, filled=True)
            pico2d.draw_circle(x, y, radius, *color, filled=True)
        else:
            pico2d.draw_rectangle(x - radius - 1, y - radius - 1, x + radius + 1, y + radius + 1,
                                  13, 16, 24, filled=True)
            pico2d.draw_rectangle(x - radius, y - radius, x + radius, y + radius, *color, filled=True)
