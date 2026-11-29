"""Lay out the supplied reference and inspection renders for comparison."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


def sheet(items, output, columns, width, height):
    gap = 12
    label = 40
    rows = (len(items) + columns - 1) // columns
    board = Image.new('RGB', (columns * (width + gap) + gap, rows * (height + label + gap) + gap), '#eeebe7')
    pen = ImageDraw.Draw(board)
    font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 18, index=1)
    for idx, (title, path) in enumerate(items):
        x = gap + idx % columns * (width + gap)
        y = gap + idx // columns * (height + label + gap)
        pen.text((x + 7, y + 6), title, fill='#27201e', font=font)
        with Image.open(path) as im:
            tile = im.convert('RGBA')
            tile.thumbnail((width, height), Image.Resampling.LANCZOS)
            board.paste(tile, (x + (width - tile.width) // 2, y + label + (height - tile.height) // 2), tile)
    board.save(output, quality=93, subsampling=0)


folder = Path(sys.argv[1])
reference = Path(sys.argv[2])
out = Path(sys.argv[3])
if len(sys.argv) > 4 and sys.argv[4] == 'orientation':
    sheet([(str(yaw) + '°', folder / f'surface_yaw_{yaw}.png') for yaw in (0, 90, 180, 270)], out, 4, 280, 320)
else:
    names = [('정면', 'front'), ('왼쪽 사선', 'left_threequarter'), ('오른쪽 사선', 'right_threequarter'),
             ('왼쪽 측면', 'left_profile'), ('오른쪽 측면', 'right_profile'), ('후면', 'back'), ('55도 고각', 'high_55')]
    items = [('정면 기준', reference)]
    items += [(label, folder / f'surface_{name}.png') for label, name in names]
    items += [('형상 · ' + label, folder / f'clay_{name}.png') for label, name in names]
    sheet(items, out, 4, 295, 328)
