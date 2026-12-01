"""콜로세움 전투와 웨이브 디버그 모드."""

import sys

import pico2d

import display
import game_audio
import game_framework
import game_world
from arena import Arena
from battle_result import BattleResult, QuestNotices
from camera import Camera
from game_data import ARENAS, CHARACTERS, VIEWPORTS
from player import Player
from combat_data import SYSTEMS
from combat_hud import CombatHUD
from wave_manager import WaveManager
from impact_effects import ImpactEffects
from minimap import MiniMap
from sprites import SpriteLibrary
from patch_autopilot import PatchRound
from pause_menu import PauseMenu
from presentation_data import VISUALS
from quests import QuestRun
from victory import VictorySequence

player = arena = camera = None
focused = True
paused = False
enemies = []
projectiles = []
waves = None
test_path = autopilot = None
pause_menu = None
victory = None
result = None
quest_run = quest_notices = None
run_time = 0.0


def init():
    global player, arena, camera, focused, paused, enemies, projectiles, waves, autopilot
    global quest_run, quest_notices
    finish()
    viewport = VIEWPORTS['main']
    camera = Camera(pico2d.get_canvas_width(), pico2d.get_canvas_height(), viewport['height_m'],
                    VISUALS['arena']['floor_y_ratio'])
    arena = Arena(ARENAS['arena'], viewport, camera)
    arena.load_art()
    quest_run = QuestRun(save_enabled=test_path is None)
    quest_notices = QuestNotices(quest_run)
    player = Player(CHARACTERS['player'], viewport, arena, camera, quest_run)
    player.sprites = SpriteLibrary()
    player.effects = ImpactEffects(camera, load_media=True)
    game_world.add_object(arena, 0)
    game_world.add_object(player, 1)
    enemies, projectiles = [], []
    player.targets = enemies
    player.projectiles = projectiles
    waves = WaveManager(player, enemies, projectiles)
    game_world.add_object(waves, 0)
    waves.load()
    game_world.add_object(CombatHUD(sys.modules[__name__]), 2)
    game_world.add_object(MiniMap(camera, arena, player, waves), 2)
    focused = True
    paused = False
    autopilot = PatchRound(sys.modules[__name__], test_path) if test_path is not None else None


def handle_events():
    global focused, paused, pause_menu, victory, result, quest_run
    events = display.get_events()
    if any(event.type == pico2d.SDL_QUIT for event in events):
        game_framework.quit()
        return
    if autopilot is not None:
        return
    # pico2d.get_events는 WINDOWEVENT를 반환하지 않으므로 포커스를 조회한다.
    has_focus = bool(pico2d.SDL_GetKeyboardFocus())
    if focused and not has_focus:
        pause()
        if pause_menu:
            pause_menu.input.dragging = False
    elif has_focus and not focused and not paused:
        resume()
    focused = has_focus
    if not focused:
        return
    for event in events:
        if quest_notices.achievement_reset.handle(event, quest_run.records):
            continue
        is_key = event.type == pico2d.SDL_KEYDOWN
        if not paused and is_key and event.key == pico2d.SDLK_ESCAPE:
            if pause_menu is None:
                pause_menu = PauseMenu()
            pause_menu.open()
            paused = True
            pause()
            break
        if is_key and (not paused or not pause_menu.confirm) and (victory is None or victory.done):
            if event.key == pico2d.SDLK_r:
                init()
                break
            if (result is None or victory is not None) and waves.handle_key(event.key):
                if result is not None:
                    result.close()
                    result = None
                    quest_run = QuestRun(save_enabled=test_path is None)
                    player.combat.quests = quest_run
                    quest_notices.reset(quest_run)
                victory = None
                break
        if paused:
            action = pause_menu.handle(event)
        elif result is not None:
            action = result.handle(event)
        else:
            if not waves.won:
                player.handle_event(event)
            continue
        if action == 'continue':
            paused = False
            resume()
        elif action == 'restart':
            init()
        elif action == 'menu':
            from main_menu import MAIN_MENU
            game_framework.change_mode(MAIN_MENU)
        else:
            continue
        game_audio.play_effect('button')
        break


def resolve_battle_end():
    global victory, result
    if waves.won:
        waves.resolve_step()
        quest_run.finish(cleared=True)
        victory = VictorySequence(player, waves.boss, run_time)
    else:
        quest_run.finish(cleared=False)
        result = BattleResult(False, run_time, waves.number, quest_run)


def update():
    global run_time, result
    if focused and not paused:
        # 실제 경과 시간을 버리지 않고 작게 나눠 회전 칼의 충돌 누락을 방지한다.
        elapsed = game_framework.frame_time
        remaining = elapsed
        effects = player.effects
        if victory is None and result is None and (waves.won or player.combat.hp <= 0):
            resolve_battle_end()

        def battle_over():
            return waves.won

        try:
            while remaining > 1e-10:
                stop = effects.stopped_for
                if stop > 1e-10:
                    frozen = min(remaining, stop)
                    if victory is None and player.combat.hp > 0:
                        run_time += frozen
                    effects.update(frozen)
                    remaining -= frozen
                    continue
                if victory is not None:
                    victory.update(remaining)
                    if victory.done and result is None:
                        quest_run.records.save()
                        result = BattleResult(True, victory.clear_time, waves.number, quest_run)
                if victory is not None or result is not None:
                    effects.update(remaining)
                    break
                step = min(remaining, SYSTEMS['main']['step_s'])
                deadline = waves.remaining_s
                if deadline is not None and player.combat.hp > 0:
                    step = min(step, deadline)
                if player.combat.hp > 0:
                    run_time += step
                game_framework.frame_time = step
                effects.update(step)
                game_world.update(battle_over)
                for projectile in projectiles[:]:
                    if not projectile.active:
                        projectiles.remove(projectile)
                        game_world.remove_object(projectile)
                if waves.won or player.combat.hp <= 0:
                    resolve_battle_end()
                else:
                    waves.resolve_step()
                remaining -= step
        finally:
            game_framework.frame_time = elapsed
        quest_notices.update(elapsed)
    camera.follow(player)
    if autopilot is not None:
        autopilot.update(game_framework.frame_time)


def render():
    display.clear_canvas()
    camera.zoom = victory.camera_zoom() if victory else waves.camera_zoom()
    pico2d.draw_rectangle(0, 0, camera.width_px, camera.height_px,
                          15, 21, 29, filled=True)
    foreground = player if victory and victory.roaring else None
    game_world.render(draw_ground_effects, foreground)
    player.effects.draw()
    if result is not None:
        result.draw()
    quest_notices.draw()
    if paused and pause_menu:
        pause_menu.draw()
    pico2d.update_canvas()


def draw_ground_effects():
    if waves.won:
        return
    for enemy in enemies:
        enemy.draw_warning()
    beam = player.combat.beam
    if beam:
        beam.draw()


def pause():
    player.pause()
    game_audio.pause()


def resume():
    player.pause()
    game_audio.resume()


def finish():
    global player, arena, camera, enemies, projectiles, waves, autopilot, pause_menu, paused, victory
    global run_time, result, quest_run, quest_notices
    game_world.clear()
    if pause_menu:
        pause_menu.ui.close()
        pause_menu = None
    if player is not None:
        game_audio.stop_scene()
        player.sprites = player.effects = None
        arena.art = ()
    player = arena = camera = None
    enemies = []
    projectiles = []
    waves = None
    autopilot = None
    paused = False
    if result is not None:
        result.close()
        result = None
    if quest_notices is not None:
        quest_notices.close()
        quest_notices = None
    quest_run = None
    victory = None
    run_time = 0.0
