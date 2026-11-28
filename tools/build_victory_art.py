"""Add a front-facing roar to the existing hero idle sprite."""

import json
from pathlib import Path

from PIL import Image, ImageDraw


ASSETS = Path(__file__).resolve().parents[1] / 'assets/pixellab-sprites'
POSES = ((0, 0), (2, 1), (4, 3), (5, 4), (5, 4), (2, 2), (0, 0))


def front_pose(idle, lift, mouth):
    frame = idle.copy()
    if mouth:
        draw = ImageDraw.Draw(frame)
        draw.polygon(((123, 81), (126, 79), (131, 79), (134, 81),
                      (132, 82 + mouth), (125, 82 + mouth)), fill='#25171a')
        draw.line((126, 81, 131, 81), fill='#e1ad86')
        draw.line((127, 81 + mouth, 131, 81 + mouth), fill='#874534')
    if lift:
        # Stretch the upper body with the stance and feet held at the idle anchor.
        upper = frame.crop((0, 52, frame.width, 149))
        frame.paste((0, 0, 0, 0), (0, 52 - lift, frame.width, 149))
        frame.paste(upper.resize((frame.width, 97 + lift), Image.Resampling.NEAREST), (0, 52 - lift))
    return frame


def build(folder=ASSETS):
    atlas_path = folder / 'atlas.json'
    atlas = json.loads(atlas_path.read_text(encoding='utf-8'))
    cell, directions = atlas['cell_px'], atlas['directions']
    with Image.open(folder / 'hero-idle.png') as image:
        idle_sheet = image.convert('RGBA')
    size = (cell * len(POSES), cell * len(directions))
    sheet = Image.new('RGBA', size)
    for facing, direction in enumerate(directions):
        y = facing * cell
        idle = idle_sheet.crop((0, y, cell, y + cell))
        for index, (lift, mouth) in enumerate(POSES):
            frame = front_pose(idle, lift, mouth) if direction == 'S' else idle
            sheet.paste(frame, (index * cell, y))
    sheet.save(folder / 'hero-roar.png', optimize=True)
    flash = Image.new('RGBA', size, 'white')
    flash.putalpha(sheet.getchannel('A'))
    flash.save(folder / 'hero-roar-flash.png', optimize=True)
    atlas['clips'] = [clip for clip in atlas['clips']
                      if (clip['actor'], clip['action']) != ('hero', 'roar')]
    atlas['clips'].append({'actor': 'hero', 'action': 'roar', 'frames': len(POSES),
                           'loop': False, 'file': 'hero-roar.png', 'fps': 8})
    atlas_path.write_text(json.dumps(atlas, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    build()
