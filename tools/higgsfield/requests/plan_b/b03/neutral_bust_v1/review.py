"""Compose the eight reopened Blender renders beside the front drawing.

python review.py /path/to/rendered/views /path/to/review.png
"""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[6]
SOURCE = ROOT / "assets/characters/plan_b_viya/candidate_03/references/front.png"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size, index=1)


def plate(views, output):
    tiles = [
        ("reference", "기준 원화", "정면 발췌"),
        ("front", "정면", "중립 흉상"),
        ("structure", "두상", "헤어를 숨긴 같은 모델"),
        ("left45", "사선", "−45°"),
        ("right45", "반대 사선", "+45°"),
        ("overhead", "게임 고각", "내려다보는 각도 55°"),
        ("left90", "측면", "−90°"),
        ("right90", "반대 측면", "+90°"),
        ("rear", "후면", "180°"),
    ]
    margin, gap, tile = 32, 14, 464
    title, caption = 98, 50
    width = margin*2 + tile*3 + gap*2
    height = title + (tile+caption)*3 + gap*2 + 25
    sheet = Image.new("RGB", (width,height), '#faf8f5')
    pen = ImageDraw.Draw(sheet)
    pen.text((margin,18), "비야  /  중립 흉상", font=font(33,True), fill="#2c2525")
    pen.text((width-margin,33), "PLAN B   /   B-03", font=font(19), fill="#725c58", anchor="ra")
    pen.line((margin,78,width-margin,78), fill="#c9bdb7", width=2)
    for i,(key,heading,detail) in enumerate(tiles):
        left = margin+(i%3)*(tile+gap)
        top = title+(i//3)*(tile+caption+gap)
        if key == "reference":
            with Image.open(SOURCE) as art:
                image = art.crop((514,0,1022,508)).convert("RGB")
        else:
            with Image.open(views/f"{key}.png") as raw:
                image = Image.new("RGBA", raw.size, '#dfd9d5')
                image.alpha_composite(raw.convert("RGBA"))
        sheet.paste(ImageOps.contain(image,(tile,tile),Image.Resampling.LANCZOS).convert("RGB"),(left,top))
        pen.text((left+2,top+tile+5), heading, font=font(21,True), fill="#302627")
        pen.text((left+tile-3,top+tile+8), detail, font=font(16), fill="#776763", anchor="ra")
    sheet.save(output,optimize=True)


if __name__ == "__main__":
    plate(Path(sys.argv[1]),Path(sys.argv[2]))
