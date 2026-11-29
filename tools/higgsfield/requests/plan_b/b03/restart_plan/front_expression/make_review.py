"""Place unchanged crops from reference and Blender renders on a comparison sheet."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


def draw_review(reference, renders, output):
    w, h = 414, 443
    gap, title = 12, 42
    board = Image.new('RGB', (w * 3 + gap * 4, (h + title) * 2 + gap * 3), '#efebe6')
    draw = ImageDraw.Draw(board)
    font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 24, index=1)
    items = [
        ('기준 원화 · 정면', reference, (664, 99, 886, 300)),
        ('Tripo 초안 · 정면', renders/'before_front.png', (354, 379, 758, 742)),
        ('Blender 수정 · 정면', renders/'after_front.png', (354, 379, 758, 742)),
        ('Tripo 초안 · 흉상', renders/'before_front.png', None),
        ('Blender 수정 · 흉상', renders/'after_front.png', None),
        ('Blender 수정 · 55도 고각', renders/'after_high_55.png', None),
    ]
    for i, (label, path, crop) in enumerate(items):
        x = gap + i % 3 * (w + gap)
        y = gap + i // 3 * (h + gap + title)
        draw.text((x + 4, y + 4), label, fill='#302623', font=font)
        with Image.open(path) as raw:
            image = (raw.crop(crop) if crop else raw).convert('RGBA')
            image.thumbnail((w, h), Image.Resampling.LANCZOS)
            if crop:
                image = image.resize((w, round(w * image.height / image.width)), Image.Resampling.LANCZOS)
            board.paste(image, (x + (w - image.width)//2, y + title + (h - image.height)//2), image)
    board.save(output, quality=94, subsampling=0)


if __name__ == '__main__':
    draw_review(*map(Path, sys.argv[1:]))
