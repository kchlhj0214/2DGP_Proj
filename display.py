"""Resizable SDL window with fixed game coordinates and an F11 fullscreen toggle."""

import pico2d
from pico2d import pico2d as canvas


def configure_window(width, height):
    logical_size = pico2d.get_canvas_width(), pico2d.get_canvas_height()
    # SDL fits the canvas to the window and converts mouse events to the same coordinates.
    if pico2d.SDL_RenderSetLogicalSize(canvas.renderer, *logical_size) != 0:
        raise RuntimeError('게임 화면의 출력 크기를 설정할 수 없습니다.')
    pico2d.SDL_SetWindowResizable(canvas.window, pico2d.SDL_TRUE)
    if (width, height) != logical_size:
        pico2d.SDL_SetWindowSize(canvas.window, width, height)
        pico2d.SDL_SetWindowPosition(canvas.window, pico2d.SDL_WINDOWPOS_CENTERED, pico2d.SDL_WINDOWPOS_CENTERED)


def toggle_fullscreen():
    flags = pico2d.SDL_GetWindowFlags(canvas.window)
    target = 0 if flags & pico2d.SDL_WINDOW_FULLSCREEN else pico2d.SDL_WINDOW_FULLSCREEN_DESKTOP
    pico2d.SDL_SetWindowFullscreen(canvas.window, target)


def clear_canvas():
    # SDL clears the entire output, including the area outside the logical viewport.
    pico2d.SDL_SetRenderDrawColor(canvas.renderer, 0, 0, 0, 255)
    pico2d.SDL_RenderClear(canvas.renderer)


def get_events():
    events = pico2d.get_events()
    if any(event.type == pico2d.SDL_QUIT for event in events):
        return events
    width, height = pico2d.get_canvas_width(), pico2d.get_canvas_height()
    forwarded = []
    for event in events:
        if event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_F11:
            toggle_fullscreen()
        elif event.type == pico2d.SDL_MOUSEBUTTONDOWN and not (0 <= event.x < width and 0 <= event.y < height):
            continue
        else:
            forwarded.append(event)
    return forwarded
