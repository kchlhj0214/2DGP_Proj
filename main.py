"""Shield Attack entry point."""

import argparse
from ctypes import byref
from pathlib import Path

import pico2d
from pico2d import pico2d as canvas

import display
import game_audio
import game_framework
from tools.generate_data import generate


ACHIEVEMENTS_FILE = 'achievements.json'


def desktop_size():
    # pico2d가 공개하는 SDL API로 현재 모니터 해상도를 읽는다.
    if pico2d.SDL_Init(pico2d.SDL_INIT_VIDEO) != 0:
        raise RuntimeError('화면 정보를 읽을 수 없습니다.')
    try:
        mode = pico2d.SDL_DisplayMode()
        if pico2d.SDL_GetCurrentDisplayMode(0, byref(mode)) != 0:
            raise RuntimeError('현재 모니터 해상도를 읽을 수 없습니다.')
        return mode.w, mode.h
    finally:
        pico2d.SDL_QuitSubSystem(pico2d.SDL_INIT_VIDEO)


def main():
    # 항상 시트 검증과 코드 생성을 먼저 마친다.
    generate()
    import play_mode
    from main_menu import GAME_TITLE, MAIN_MENU
    from game_data import VIEWPORTS
    from quests import RECORDS

    report = Path.cwd() / 'patch-test.txt'
    play_mode.test_path = report if report.is_file() else None

    viewport = VIEWPORTS['main']
    desktop_width, desktop_height = desktop_size()
    logical_width, logical_height = viewport['window_width_px'], viewport['window_height_px']
    scale = min(1.0,
                desktop_width * viewport['desktop_fit_ratio'] / logical_width,
                desktop_height * viewport['desktop_fit_ratio'] / logical_height)
    pico2d.open_canvas(logical_width, logical_height, sync=True, full=False)
    audio_settings = game_audio.settings_path()
    show_fps = canvas.print_fps
    try:
        display.configure_window(int(logical_width * scale), int(logical_height * scale))
        # pico2d rewrites the window caption on every event poll to show its FPS.
        canvas.print_fps = lambda: None
        pico2d.SDL_SetWindowTitle(canvas.window, GAME_TITLE.encode('utf-8'))
        game_audio.load_settings(audio_settings)
        RECORDS.load(audio_settings.with_name(ACHIEVEMENTS_FILE))
        game_audio.start()
        game_framework.run(play_mode if play_mode.test_path is not None else MAIN_MENU)
    finally:
        game_audio.save_settings(audio_settings)
        RECORDS.save()
        game_audio.finish()
        canvas.print_fps = show_fps
        pico2d.close_canvas()


def cli(argv=None):
    parser = argparse.ArgumentParser(description='Shield Attack')
    parser.add_argument('--reset-achievements', action='store_true', help='저장된 업적 달성 기록 초기화')
    args = parser.parse_args(argv)
    if not args.reset_achievements:
        main()
        return

    path = game_audio.settings_path().with_name(ACHIEVEMENTS_FILE)
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        parser.exit(1, f'업적 기록을 초기화하지 못했습니다.\n{error}\n')
    print('저장된 업적 달성 기록을 초기화했습니다.')


if __name__ == '__main__':
    cli()
