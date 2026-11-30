"""썸네일 2종 (1080x1920). 배경은 실제 59B 사진(밝기·색만 조정)."""
from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageEnhance, ImageFilter
import pathlib
R = pathlib.Path(__file__).resolve().parent.parent
IMG = R.parent / "hillstate-59b/img"
FD = pathlib.Path.home() / ".claude/tools/fonts"
W, H = 1080, 1920
F = lambda n, s: ImageFont.truetype(str(FD / f"Pretendard-{n}.otf"), s)

def bg(name, dark=0.55):
    im = ImageOps.exif_transpose(Image.open(IMG / name)).convert("RGB")
    r = max(W / im.width, H / im.height); im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2; im = im.crop((x, y, x + W, y + H))
    im = ImageEnhance.Brightness(im).enhance(dark)
    g = Image.new("L", (1, H)); [g.putpixel((0, i), int(150 * max(0, (i - H * .45) / (H * .55)))) for i in range(H)]
    im.paste((8, 14, 16), (0, 0), g.resize((W, H)))
    return im

def stroke_text(d, xy, t, font, fill, sw=14, anchor="ma"):
    d.text(xy, t, font=font, fill=fill, stroke_width=sw, stroke_fill="black", anchor=anchor)

def chip(d, cy, t, font, fg, bgc, h=84):
    w = d.textlength(t, font=font) + h * 0.85; d.rounded_rectangle(((W - w) / 2, cy, (W + w) / 2, cy + h), h // 2, fill=bgc)
    d.text((W / 2, cy + h / 2), t, font=font, fill=fg, anchor="mm")

def logo(im, y):
    lg = Image.open(IMG / "logo.png").convert("RGBA"); s = 200 / lg.width; lg = lg.resize((200, round(lg.height * s)))
    im.paste(lg, ((W - 200) // 2, y), lg)

def stats(d, y, hide_sale=False):
    rows = [("매매", "4.95억 → ???" if hide_sale else "4.95억 → 5억", "#F2C14E"), ("전세", "3.4억 → 3.5억", "#3FD0B0"), ("월세", "10건 → 18건", "#8FA8FF")]
    for i, (k, v, c) in enumerate(rows):
        yy = y + i * 118
        d.rounded_rectangle((110, yy, 970, yy + 100), 26, fill=(10, 18, 22))
        d.rounded_rectangle((132, yy + 20, 262, yy + 80), 30, fill=c)
        d.text((197, yy + 50), k, font=F("ExtraBold", 38), fill="#0c1519", anchor="mm")
        d.text((940, yy + 50), v + ("" if "?" in v else " ▲"), font=F("ExtraBold", 52), fill="white", anchor="rm")

def note(d):
    d.text((W / 2, 1745), "실제 사진 · 밝기 보정 · 국토부 실거래 중간값", font=F("Medium", 30), fill="#cfd8da", anchor="ma")

# A: 전세 1,000만↑ 매매는?
im = bg("p06.jpg", 0.62); d = ImageDraw.Draw(im)
chip(d, 300, "힐스테이트운정 59B 실거래", F("Bold", 44), "white", "#12A383")
stroke_text(d, (W / 2, 430), "전세", F("Black", 170), "white")
stroke_text(d, (W / 2, 620), "1,000만↑", F("Black", 190), "#FFD43B")
stroke_text(d, (W / 2, 840), "매매는?", F("Black", 170), "white")
d.text((W / 2, 1065), "앞 3개월 vs 뒤 3개월 · 중간값", font=F("Bold", 40), fill="#cfd8da", anchor="ma")
stats(d, 1140, hide_sale=True)
logo(im, 1530)
note(d)
im.save(R / "thumb_A.jpg", quality=92)

# B: 오르는 중? 내리는 중?
im = bg("p13.jpg", 0.5); d = ImageDraw.Draw(im)
chip(d, 262, "힐스테이트운정 59B", F("ExtraBold", 72), "white", "#12A383", h=124)
stroke_text(d, (W / 2, 430), "25평 실거래", F("Black", 140), "white")
stroke_text(d, (W / 2, 610), "오르는 중?", F("Black", 170), "#FF7A6B")
stroke_text(d, (W / 2, 800), "내리는 중?", F("Black", 170), "#8FD3FF")
d.text((W / 2, 1050), "6개월 101건 · 앞뒤 3개월 비교", font=F("Bold", 40), fill="#cfd8da", anchor="ma")
stats(d, 1140)
AFTER = ["5억 ▲", "3.5억 ▲", "18건 ▲"]
for i, t in enumerate(AFTER):  # 화살표 뒤(최근 3개월) 값만 살짝 블러
    yy = 1140 + i * 118
    x0 = 940 - d.textlength(t, font=F("ExtraBold", 52)) - 12
    box = (int(x0), yy + 8, 962, yy + 92)
    im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(7)), box[:2])
d = ImageDraw.Draw(im)
logo(im, 1530)
note(d)
im.save(R / "thumb_B.jpg", quality=92)
