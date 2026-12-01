"""Pack the generated four-pose victory sheet into the hero sprite atlas."""

import argparse
import json
from pathlib import Path

from PIL import Image


ASSETS = Path(__file__).resolve().parents[1] / 'assets/pixellab-sprites'
FPS = 8
# Idle, inhale, lift, held roar with a second pose, and return to idle.
POSES = (-1, 0, 0, 1, 2, 2, 2, 2, 3, 3, 3, 2,
         2, 2, 2, 3, 3, 3, 2, 2, 1, 1, 0, -1)
COLUMNS = 8


def keyframes(source, idle, origin):
    middle, gutter = source.width // 2, round(source.height * .46)
    ground = idle.getbbox()[3]
    height = ground - idle.getbbox()[1]
    for top, bottom in ((0, gutter), (gutter, source.height)):
        for left, right in ((0, middle), (middle, source.width)):
            pose = source.crop((left, top, right, bottom))
            mask = pose.getchannel('A').point(lambda alpha: 255 if alpha >= 128 else 0)
            bounds = mask.getbbox()
            if not bounds:
                raise ValueError('Each quadrant of the transparent sheet must contain one pose.')
            pose = pose.crop(bounds)
            if top == left == 0:
                scale = height / pose.height
            feet = mask.crop((bounds[0], bounds[3] - 18, bounds[2], bounds[3])).getbbox()
            foot_center = round((feet[0] + feet[2]) / 2 * scale)
            pose = pose.resize((round(pose.width * scale), round(pose.height * scale)),
                               Image.Resampling.NEAREST)
            frame = Image.new('RGBA', idle.size)
            frame.paste(pose, (origin[0] - foot_center, ground - pose.height))
            yield frame


def build(source, folder=ASSETS):
    atlas_path = folder / 'atlas.json'
    atlas = json.loads(atlas_path.read_text(encoding='utf-8'))
    cell = atlas['cell_px']
    with Image.open(folder / 'hero-idle.png') as image:
        idle = image.crop((0, 0, cell, cell)).convert('RGBA')
    with Image.open(source) as image:
        frames = list(keyframes(image.convert('RGBA'), idle, atlas['origin_px']))
    size = (cell * COLUMNS, cell * (len(POSES) // COLUMNS))
    sheet = Image.new('RGBA', size)
    for index, pose in enumerate(POSES):
        row, col = divmod(index, COLUMNS)
        sheet.paste(idle if pose == -1 else frames[pose], (col * cell, row * cell))
    sheet.save(folder / 'hero-roar.png', optimize=True)
    flash = Image.new('RGBA', size, 'white')
    flash.putalpha(sheet.getchannel('A'))
    flash.save(folder / 'hero-roar-flash.png', optimize=True)
    clip = next(clip for clip in atlas['clips'] if (clip['actor'], clip['action']) == ('hero', 'roar'))
    clip.update(frames=len(POSES), fps=FPS, columns=COLUMNS, front_only=True)
    atlas_path.write_text(json.dumps(atlas, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Generated transparent 2-by-2 pose sheet')
    build(parser.parse_args().source)
