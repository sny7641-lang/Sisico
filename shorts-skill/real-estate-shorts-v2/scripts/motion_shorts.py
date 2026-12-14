#!/usr/bin/env python3
"""움직이는 부동산 쇼츠 렌더러 (모션 스타일).

참고한 형식: 1~2초마다 화면 변화, 말하는 단어에 맞춰 켜지는 자막(현재 단어 노란 상자),
숫자 올라가기, 그래프 그려지기, 중간 노란 반전 화면, 댓글 키워드 마무리.

motion.json 예시는 SKILL.md 참고. 장면 type: count, compare, chart, stat, interrupt, table, cta, end
나레이션(say)에서 {화면표시|읽는말} 로 자막과 읽기를 다르게 쓸 수 있다: "{+1,300만원|천3백만 원}"

사용: python motion_shorts.py 프로젝트폴더 [--only-audio] [--preview 장면번호]
필요: pip install pillow edge-tts, ffmpeg
"""
import argparse, asyncio, json, math, os, re, subprocess, sys, datetime as dt
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).resolve().parent

FONT_DIR = next((p for p in (HERE / "fonts", HERE.parent / "fonts") if p.exists()), HERE / "fonts")
FONT_BLACK = [str(FONT_DIR / "Pretendard-Black.otf")]
FONT_BOLD = [str(FONT_DIR / "Pretendard-ExtraBold.otf"), "C:/Windows/Fonts/malgunbd.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
             "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf",
             "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"]
FONT_REG = [str(FONT_DIR / "Pretendard-Medium.otf"), "C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
            "/usr/share/fonts/truetype/nanum/NanumSquareR.ttf",
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]

THEME = {"bg": (14, 14, 14), "card": (26, 26, 26), "line": (48, 48, 48), "text": (245, 245, 245),
         "dim": (120, 120, 120), "accent": (255, 196, 0), "brand": (212, 18, 122)}


def pick(paths, override=None):
    if override:
        return override
    for p in paths:
        if Path(p).exists():
            return p
    sys.exit("한글 폰트를 찾지 못했습니다. motion.json 의 font_bold / font_regular 로 지정하세요.")


_fc = {}


def F(size, bold=True):
    """bold: True=굵게, False=보통, "black"=가장 굵게(큰 숫자용)"""
    key = (int(size), bold)
    if key not in _fc:
        path = FK if bold == "black" else (FB if bold else FR)
        _fc[key] = ImageFont.truetype(path, int(size))
    return _fc[key]


def hexc(h):
    if isinstance(h, (list, tuple)):
        return tuple(h)
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = clamp(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def prog(t, start, dur):
    return clamp((t - start) / dur) if dur > 0 else float(t >= start)


def won(v, sign=False):
    v = int(round(v)); neg = v < 0; v = abs(v)
    eok, man = divmod(v, 10000)
    s = f"{eok}억 {man:,}" if eok and man else (f"{eok}억" if eok else f"{man:,}만")
    return (("-" if neg else "+") + s) if sign else s


# ---------------------------------------------------------------- 그리기 도우미
def fit_font(d, text, max_w, size, bold=True, min_size=30):
    while size > min_size and d.textlength(text, font=F(size, bold)) > max_w:
        size -= 4
    return F(size, bold)


def paste_scaled(base, layer, scale, cx, cy, alpha=1.0):
    """layer(RGBA)를 scale 배로 키워 (cx,cy) 중심에 붙인다."""
    if scale <= 0.01 or alpha <= 0.01:
        return
    w, h = layer.size
    if abs(scale - 1) > 0.005:
        layer = layer.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BICUBIC)
    if alpha < 0.999:
        a = layer.getchannel("A").point(lambda p: int(p * alpha))
        layer.putalpha(a)
    base.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def text_layer(text, font, fill, stroke=0, stroke_fill=(0, 0, 0), pad=20, box=None, radius=18):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = tmp.textbbox((0, 0), text, font=font, stroke_width=stroke)
    w, h = r - l + pad * 2, b - t + pad * 2
    im = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if box:
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=box)
    d.text((pad - l, pad - t), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return im


def card(d, box, fill=None, outline=None, width=3, r=28):
    d.rounded_rectangle(box, r, fill=fill or THEME["card"], outline=outline or THEME["line"], width=width)


def make_bg(color, dot):
    im = Image.new("RGBA", (W, H), color + (255,))
    d = ImageDraw.Draw(im)
    for y in range(18, H, 36):
        for x in range(18, W, 36):
            d.point([(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)], fill=dot)
    return im


def glow_bg():
    im = make_bg(THEME["bg"], (34, 34, 34, 255))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.ellipse([W / 2 - 520, 280, W / 2 + 520, 1000], fill=THEME["accent"] + (34,))
    g = g.filter(ImageFilter.GaussianBlur(140))
    im.alpha_composite(g)
    return im


# ---------------------------------------------------------------- 장면들
def sc_count(img, d, s, t, D):
    if s.get("small"):
        p = ease_back(prog(t, 0, 0.35))
        paste_scaled(img, text_layer(s["small"], F(54), THEME["text"]), 0.6 + 0.4 * p, W / 2, 360, clamp(p * 1.3))
    # 뒤로 올라가는 선
    pts = [(80, 760), (260, 720), (380, 740), (520, 650), (660, 680), (820, 560), (1000, 500)]
    q = ease_out(prog(t, 0.1, 1.1))
    n = q * (len(pts) - 1)
    seg = pts[:int(n) + 1]
    if int(n) < len(pts) - 1:
        a, b = pts[int(n)], pts[int(n) + 1]; f = n - int(n)
        seg = seg + [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)]
    if len(seg) > 1:
        d.line(seg, fill=THEME["accent"] + (110,), width=12, joint="curve")
    c = ease_out(prog(t, 0.15, 0.9))
    val = s["from"] + (s["to"] - s["from"]) * c
    txt = s.get("fmt", "{:,}").format(int(round(val)))
    pulse = 1 + 0.08 * math.sin(math.pi * prog(t, 1.05, 0.25))
    big = fit_font(d, s.get("fmt", "{:,}").format(s["to"]), 960, s.get("size", 200), bold="black")
    paste_scaled(img, text_layer(txt, big, THEME["accent"], stroke=6, stroke_fill=(0, 0, 0)), pulse, W / 2, 610)
    labels = s.get("label") or []
    if isinstance(labels, str):
        labels = [labels]
    for i, lb in enumerate(labels):  # 설명 줄이 하나씩 나타나며 화면이 계속 바뀌게
        p = prog(t, 0.7 + i * 0.8, 0.3)
        f = fit_font(d, lb, 940, 44, bold=(i == 0))
        col = (235, 235, 235) if i == 0 else (175, 175, 175)
        paste_scaled(img, text_layer(lb, f, col), 1, W / 2, 840 + i * 78 + 24 * (1 - p), p)


def sc_compare(img, d, s, t, D):
    if s.get("title"):
        d.text((W / 2, 250), s["title"], font=F(50), fill=THEME["text"], anchor="ma")
    items = s["items"]
    for i, it in enumerate(items):
        p = ease_out(prog(t, 0.1 + i * 0.35, 0.4))
        x0 = 90 + i * 470
        off = (1 - p) * 120
        lay = Image.new("RGBA", (430, 560), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        hi = it.get("hi")
        card(ld, [0, 0, 429, 559], outline=THEME["accent"] if hi else THEME["line"], width=5 if hi else 3)
        ld.text((215, 50), it["label"], font=F(40), fill=THEME["accent"] if hi else (190, 190, 190), anchor="ma")
        f = fit_font(ld, it["value"], 380, 84)
        ld.text((215, 200), it["value"], font=f, fill=THEME["text"], anchor="ma")
        ld.text((215, 330), it.get("unit", "만원"), font=F(38, False), fill=(170, 170, 170), anchor="ma")
        if it.get("sub"):
            ld.rounded_rectangle([135, 420, 295, 490], 35, fill=THEME["accent"] if hi else (60, 60, 60))
            ld.text((215, 432), it["sub"], font=F(38), fill=(0, 0, 0) if hi else THEME["text"], anchor="ma")
        paste_scaled(img, lay, 1, x0 + 215, 660 + off, p)
    if s.get("delta"):
        p = ease_back(prog(t, 0.95, 0.35))
        paste_scaled(img, text_layer(s["delta"], F(64), (0, 0, 0), box=THEME["accent"] + (255,), pad=24),
                     0.4 + 0.6 * p, W / 2, 1010, clamp(p * 1.5))


def sc_versus(img, d, s, t, D):
    """직전 기간 vs 최근 기간 비교: 무엇과 무엇을 비교하는지 화면에 다 보이게."""
    p = ease_out(prog(t, 0, 0.3))
    paste_scaled(img, text_layer(s["title"], F(50), THEME["text"]), 1, W / 2, 270 + 20 * (1 - p), p)
    if s.get("sub"):
        d.text((W / 2, 340), s["sub"], font=F(34, False), fill=(160, 160, 160), anchor="ma")
    L, R = s["left"], s["right"]
    for k, it in enumerate((L, R)):
        st = 0.25 + k * 0.9
        q = ease_out(prog(t, st, 0.35))
        if q <= 0:
            continue
        hi = k == 1
        lay = Image.new("RGBA", (440, 520), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        card(ld, [0, 0, 439, 519], outline=THEME["accent"] if hi else (70, 70, 70), width=6 if hi else 3)
        chip = it["label"]
        cw = ld.textlength(chip, font=F(40))
        ld.rounded_rectangle([220 - cw / 2 - 26, 36, 220 + cw / 2 + 26, 104], 34,
                             fill=THEME["accent"] if hi else (64, 64, 64))
        ld.text((220, 48), chip, font=F(40), fill=(0, 0, 0) if hi else THEME["text"], anchor="ma")
        ld.text((220, 130), it["period"], font=F(36, False), fill=(185, 185, 185), anchor="ma")
        v = it["value"]
        if hi and s.get("count_up", True):  # 오른쪽 값은 왼쪽 값에서 올라가며 바뀜
            v = L["value"] + (R["value"] - L["value"]) * ease_out(prog(t, st + 0.2, 0.8))
        ld.text((220, 210), won(round(v / 100) * 100), font=fit_font(ld, "6억 6,600", 400, 92, bold="black"),
                fill=THEME["accent"] if hi else THEME["text"], anchor="ma")
        ld.text((220, 330), "만원", font=F(40, False), fill=(170, 170, 170), anchor="ma")
        ld.text((220, 420), it["note"], font=F(36), fill=(210, 210, 210), anchor="ma")
        x = 285 if k == 0 else 795
        paste_scaled(img, lay, 1, x, 670 + 60 * (1 - q), q)
    a = ease_out(prog(t, 0.95, 0.3))
    if a > 0:  # 가운데 화살표
        cx, cy = 540, 670
        d.polygon([(cx - 22 + 0 * a, cy - 34), (cx + 26, cy), (cx - 22, cy + 34)],
                  fill=THEME["accent"] + (int(255 * a),))
    c = ease_back(prog(t, 2.0, 0.4))
    if c > 0:
        pulse = 1 + 0.06 * math.sin(math.pi * prog(t, 2.4, 0.3))
        lay = text_layer(s["delta"], F(76, "black"), (0, 0, 0), box=THEME["accent"] + (255,), pad=26, radius=22)
        paste_scaled(img, lay, (0.5 + 0.5 * c) * pulse, W / 2, 1030, clamp(c * 1.5))


def sc_chart(img, d, s, t, D, deals):
    card(d, [70, 200, 1010, 1080])
    d.text((110, 240), s.get("title", ""), font=F(46), fill=THEME["text"])
    d.text((110, 304), s.get("sub", ""), font=F(30, False), fill=(150, 150, 150))
    x0, x1, y0, y1 = 250, 960, 420, 960
    today = dt.date.fromisoformat(s["today"]) if s.get("today") else dt.date.today()
    start = dt.date(today.year - 1, today.month, 1)
    pts = sorted([p for p in deals if p["date"] >= start], key=lambda p: p["date"])
    normal = [p["price"] for p in pts if not p.get("low")]
    lo, hi = min(p["price"] for p in pts), max(p["price"] for p in pts)
    pad = max(800, (hi - lo) * 0.12); lo -= pad; hi += pad
    span = (today - start).days or 1
    X = lambda dd: x0 + (x1 - x0) * (dd - start).days / span
    Y = lambda v: y1 - (y1 - y0) * (v - lo) / (hi - lo)
    for k in range(4):
        v = lo + (hi - lo) * (k + 0.5) / 4
        d.line([(x0, Y(v)), (x1, Y(v))], fill=(40, 40, 40), width=2)
        d.text((x0 - 16, Y(v)), won(round(v / 100) * 100), font=F(28, False), fill=(130, 130, 130), anchor="rm")
    for k in range(0, 13, 4):
        m = (start.month - 1 + k) % 12 + 1; y = start.year + (start.month - 1 + k) // 12
        md = dt.date(y, m, 1)
        d.text((X(md), y1 + 22), f"{y % 100}.{m:02d}", font=F(28, False), fill=(130, 130, 130), anchor="ma")
    monthly = {}
    for p in pts:
        if not p.get("low"):
            monthly.setdefault((p["date"].year, p["date"].month), []).append(p["price"])
    line = [(X(dt.date(y, m, 15)), Y(sum(v) / len(v))) for (y, m), v in sorted(monthly.items())]
    q = ease_out(prog(t, 0.15, max(0.8, D * 0.55)))
    xcut = x0 + (x1 - x0) * q
    seg = [pt for pt in line if pt[0] <= xcut]
    if seg and len(seg) < len(line):
        a, b = line[len(seg) - 1], line[len(seg)]
        f = clamp((xcut - a[0]) / (b[0] - a[0] + 1e-6))
        seg.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    if len(seg) > 1:
        d.line(seg, fill=THEME["accent"], width=8, joint="curve")
    for p in pts:
        cx, cy = X(p["date"]), Y(p["price"])
        if cx <= xcut:
            r = 9 * ease_back(clamp((xcut - cx) / 40))
            if p.get("low"):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(140, 140, 140), width=3)
            else:
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=THEME["text"])
    last = pts[-1]
    pp = ease_back(prog(t, 0.2 + max(0.8, D * 0.55), 0.35))
    if pp > 0:
        cx, cy = X(last["date"]), Y(last["price"])
        d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], outline=THEME["accent"], width=6)
        lab = text_layer(f"최근 {won(last['price'])}", F(40), (0, 0, 0), box=THEME["accent"] + (255,), pad=16)
        paste_scaled(img, lab, 0.5 + 0.5 * pp, min(cx - lab.width / 2 + 40, x1 - lab.width / 2) , cy - 80, clamp(pp * 1.5))
    d.text((960, 1030), "● 거래  ○ 저층  ━ 월평균(저층 제외)", font=F(26, False), fill=(130, 130, 130), anchor="rm")


def sc_stat(img, d, s, t, D):
    card(d, [110, 260, 970, 1060], outline=THEME["accent"], width=4)
    p0 = ease_back(prog(t, 0, 0.3))
    chip = text_layer(s.get("chip", "NEW"), F(36), THEME["text"], box=THEME["brand"] + (255,), pad=14)
    paste_scaled(img, chip, 0.5 + 0.5 * p0, W / 2, 340, clamp(p0 * 1.5))
    d.text((W / 2, 420), s.get("top", ""), font=F(44), fill=(200, 200, 200), anchor="ma")
    for i, ln in enumerate(s.get("lines", [])):
        p = ease_out(prog(t, 0.3 + i * 0.3, 0.3))
        paste_scaled(img, text_layer(ln, F(70), THEME["text"]), 1, W / 2, 560 + i * 110 + 30 * (1 - p), p)
    if s.get("note"):
        pn = ease_back(prog(t, s.get("note_at", 2.2), 0.35))
        if pn > 0:
            lay = text_layer(s["note"], fit_font(d, s["note"], 800, 40), (0, 0, 0),
                             box=THEME["accent"] + (255,), pad=18, radius=14)
            paste_scaled(img, lay, 0.6 + 0.4 * pn, W / 2, 1000, clamp(pn * 1.5))
    pb = ease_back(prog(t, 0.3 + len(s.get("lines", [])) * 0.3, 0.4))
    big = fit_font(d, s["big"], 820, 130, bold="black")
    paste_scaled(img, text_layer(s["big"], big, THEME["accent"], stroke=4), 0.4 + 0.6 * pb, W / 2,
                 560 + len(s.get("lines", [])) * 110 + 90, clamp(pb * 1.5))


def sc_interrupt(img, d, s, t, D):
    if "_ybg" not in CACHE:
        CACHE["_ybg"] = make_bg(THEME["accent"], (230, 170, 0, 255))
    img.alpha_composite(CACHE["_ybg"])
    y = 420
    for i, (txt, kind) in enumerate(s["lines"]):
        p = ease_back(prog(t, i * 0.3, 0.3))
        size = {"s": 72, "m": 110, "b": 160}[kind]
        f = fit_font(d, txt, 960, size)
        lay = text_layer(txt, f, (20, 20, 20) if kind != "b" else THEME["brand"],
                         stroke=0 if kind != "b" else 8, stroke_fill=(255, 255, 255))
        paste_scaled(img, lay, 0.6 + 0.4 * p, W / 2, y + lay.height / 2, clamp(p * 1.5))
        y += lay.height + 10


def sc_table(img, d, s, t, D):
    card(d, [70, 200, 1010, 1080])
    d.text((110, 240), s.get("title", ""), font=F(46), fill=THEME["text"])
    cols = s.get("cols", [(130, "la"), (560, "ma"), (970, "ra")])
    hy = 340
    for (x, anc), name in zip(cols, s["head"]):
        d.text((x, hy), name, font=F(32, False), fill=(140, 140, 140), anchor=anc)
    d.line([(100, hy + 56), (980, hy + 56)], fill=(60, 60, 60), width=2)
    hl = s.get("highlight", -1)
    hp = prog(t, s.get("hl_at", 1.0), 0.3)
    for i, row in enumerate(s["rows"]):
        p = ease_out(prog(t, 0.1 + i * 0.12, 0.25))
        if p <= 0:
            continue
        yy = hy + 90 + i * 88
        if i == hl and hp > 0:
            d.rounded_rectangle([90, yy - 22, 990, yy + 70], 16, fill=(int(60 + 120 * hp), 20, int(40 + 60 * hp)))
        fill = THEME["text"] if i != hl else (255, 255, 255)
        for (x, anc), v in zip(cols, row):
            d.text((x + (1 - p) * 60, yy), v, font=F(50), fill=fill + (int(255 * p),), anchor=anc)
    if s.get("stamp") and hl >= 0:
        sp = prog(t, s.get("hl_at", 1.0) + 0.25, 0.25)
        if sp > 0:
            lay = text_layer(s["stamp"], F(80), THEME["brand"], pad=26)
            fr = ImageDraw.Draw(lay)
            fr.rounded_rectangle([4, 4, lay.width - 5, lay.height - 5], 18, outline=THEME["brand"], width=8)
            lay = lay.rotate(-10, expand=True, resample=Image.BICUBIC)
            paste_scaled(img, lay, 1.8 - 0.8 * ease_out(sp), 740, hy + 90 + len(s["rows"]) * 88 + 70, clamp(sp * 2))


def sc_cta(img, d, s, t, D):
    p = ease_back(prog(t, 0, 0.35))
    paste_scaled(img, text_layer(s.get("title", "댓글에 단지 이름"), F(86), THEME["accent"], stroke=4),
                 0.6 + 0.4 * p, W / 2, 330, clamp(p * 1.5))
    lp = ease_back(prog(t, 0.25, 0.35))
    like = text_layer("♥ 좋아요" if s.get("heart", True) else "좋아요", F(70), (0, 0, 0),
                      box=THEME["accent"] + (255,), pad=34, radius=60)
    paste_scaled(img, like, 0.5 + 0.5 * lp, W / 2, 540, clamp(lp * 1.5))
    # 댓글 입력칸 + 타이핑
    card(d, [100, 690, 980, 800], r=55)
    word = s.get("typing", "산내마을9단지")
    n = int(len(word) * prog(t, 0.6, 0.9))
    txt = word[:n] if n else "댓글 추가..."
    d.text((160, 722), txt + ("|" if n and int(t * 3) % 2 == 0 else ""), font=F(46, n > 0),
           fill=THEME["text"] if n else (110, 110, 110))
    rp = ease_out(prog(t, 1.7, 0.35))
    if rp > 0:
        lay = Image.new("RGBA", (880, 150), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([0, 0, 879, 149], 28, fill=(32, 32, 32), outline=THEME["accent"], width=3)
        ld.text((36, 26), s.get("reply_from", "답글"), font=F(30, False), fill=(170, 170, 170))
        ld.text((36, 74), s.get("reply", "실거래 정리해 드렸어요"), font=F(42), fill=THEME["text"])
        paste_scaled(img, lay, 1, W / 2, 900 + 40 * (1 - rp), rp)


def sc_end(img, d, s, t, D, proj):
    if "_logo" not in CACHE:
        lg = Image.open(proj / s["logo"]).convert("RGBA")
        lw = 720
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        m = Image.new("L", lg.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, lg.width - 1, lg.height - 1], 40, fill=255)
        lg.putalpha(m)
        CACHE["_logo"] = lg
    lg = CACHE["_logo"]
    p = ease_back(prog(t, 0, 0.45))
    paste_scaled(img, lg, 0.7 + 0.3 * p, W / 2, 210 + lg.height / 2, clamp(p * 1.4))
    for i, ln in enumerate(s.get("lines", [])):
        q = ease_out(prog(t, 0.4 + i * 0.2, 0.3))
        paste_scaled(img, text_layer(ln, F(40, i > 0), THEME["text"] if i == 0 else (190, 190, 190)),
                     1, W / 2, 210 + lg.height + 70 + i * 64 + 20 * (1 - q), q)


# ---------------------------------------------------------------- 자막
def parse_say(say):
    """'{표시|읽기}' 를 풀어 (표시문, 읽는문, 표시글자→읽기위치 표). '/' 는 자막 끊는 자리."""
    say = re.sub(r"\s*/\s*", " \u2016 ", say).strip()
    disp, read, mp = [], [], []
    for m in re.finditer(r"\{([^|}]*)\|([^}]*)\}|([^{]+)", say):
        if m.group(3) is not None:
            for ch in m.group(3):
                mp.append(len(read)); disp.append(ch)
                if ch != "\u2016":
                    read.append(ch)
        else:
            rs = len(read)
            read.extend(m.group(2))
            for ch in m.group(1):
                mp.append(rs); disp.append(ch)
    return "".join(disp), re.sub(r"\s+", " ", "".join(read)).strip(), mp


def word_times(say, words):
    disp, read, mp = parse_say(say)
    # 음성 단어들을 읽는문 위치에 맞춘다
    cur, bpos = 0, []
    for w in words:
        i = read.find(w["text"], cur)
        if i < 0:
            i = cur
        bpos.append((i, w["t"])); cur = i + len(w["text"])
    toks, i = [], 0
    for m in re.finditer(r"\S+", disp):
        if m.group(0) == "\u2016":
            if toks:
                toks[-1]["br"] = True
            continue
        rpos = mp[m.start()]
        tt = None
        for pos, t0 in bpos:
            if pos <= rpos:
                tt = t0
            else:
                break
        toks.append({"text": m.group(0), "t": tt if tt is not None else 0.0})
    return toks


def chunk_words(d, toks, max_w=860):
    chunks, cur, curw = [], [], 0
    f = F(64)
    if any(tk.get("br") for tk in toks):  # 대본에 '/' 로 끊을 자리를 정했으면 그대로
        for tk in toks:
            cur.append(tk)
            if tk.get("br"):
                chunks.append(cur); cur = []
        if cur:
            chunks.append(cur)
        return chunks
    for tk in toks:
        w = d.textlength(tk["text"], font=f) + 30
        if cur and (curw + w > max_w or len(cur) >= 3):
            chunks.append(cur); cur, curw = [], 0
        cur.append(tk); curw += w
        if tk["text"][-1] in ",.?!":  # 쉼표·마침표에서 끊어 말 덩어리를 지킨다
            chunks.append(cur); cur, curw = [], 0
    if cur:
        chunks.append(cur)
    # 한 단어만 남은 덩어리는 앞 덩어리에 붙인다 (폭이 되면)
    out = []
    for c in chunks:
        if out and len(c) == 1 and len(out[-1]) < 3 and out[-1][-1]["text"][-1] not in ",.?!" and \
                sum(d.textlength(x["text"], font=f) + 30 for x in out[-1] + c) <= max_w:
            out[-1] = out[-1] + c
        else:
            out.append(c)
    return out


def draw_caption(img, d, chunks, t, y=1170, light=False):
    if not chunks or t < chunks[0][0]["t"]:
        return
    ch = chunks[0]
    for c in chunks:
        if t >= c[0]["t"]:
            ch = c
    f = F(64)
    widths = [d.textlength(w["text"], font=f) for w in ch]
    total = sum(widths) + 26 * (len(ch) - 1)
    x = W / 2 - total / 2 - 30
    active = max([i for i, w in enumerate(ch) if t >= w["t"]] or [0])
    for i, (w, ww) in enumerate(zip(ch, widths)):
        if i == active:
            d.rounded_rectangle([x - 12, y - 8, x + ww + 12, y + 84], 14,
                                fill=(20, 20, 20) if light else THEME["accent"])
            d.text((x, y), w["text"], font=f, fill=THEME["accent"] if light else (0, 0, 0))
        elif light:  # 노란 배경 위
            d.text((x, y), w["text"], font=f, fill=(20, 20, 20) if i < active else (150, 110, 0))
        else:
            col = THEME["text"] if i < active else (140, 140, 140)
            d.text((x, y), w["text"], font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0))
        x += ww + 26


# ---------------------------------------------------------------- 음성
def tts(cfg, proj):
    if os.environ.get("SSL_CERT_FILE"):  # 회사망·프록시 환경용 (보통 PC에서는 해당 없음)
        try:
            import certifi
            certifi.where = lambda: os.environ["SSL_CERT_FILE"]
        except ImportError:
            pass
    try:
        import edge_tts
    except ImportError:
        sys.exit("pip install edge-tts")
    (proj / "audio").mkdir(exist_ok=True)
    voice, rate = cfg.get("voice", "ko-KR-InJoonNeural"), cfg.get("rate", "+15%")

    async def one(text, mp3):
        words = []
        with open(mp3, "wb") as fo:
            c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            async for ch in c.stream():
                if ch["type"] == "audio":
                    fo.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append({"t": ch["offset"] / 1e7, "d": ch["duration"] / 1e7, "text": ch["text"]})
        return words

    for i, s in enumerate(cfg["scenes"]):
        if not s.get("say"):
            continue
        _, read, _ = parse_say(s["say"])
        mp3, js = proj / "audio" / f"m{i + 1:02d}.mp3", proj / "audio" / f"m{i + 1:02d}.json"
        meta = {"read": read, "voice": voice, "rate": rate}
        if js.exists() and mp3.exists():
            old = json.loads(js.read_text(encoding="utf-8"))
            if all(old.get(k) == v for k, v in meta.items()):
                continue
        words = asyncio.run(one(read, mp3))
        js.write_text(json.dumps({**meta, "words": words}, ensure_ascii=False), encoding="utf-8")
        print(f"  음성 {i + 1}: {read}")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True).stdout
    return float(out.strip())


# ---------------------------------------------------------------- 조립
CACHE = {}


def main():
    global FB, FR, FK
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--only-audio", action="store_true")
    ap.add_argument("--preview", type=int, nargs="*", help="이 장면들의 중간 프레임만 PNG로 저장")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    cfg = json.loads((proj / "motion.json").read_text(encoding="utf-8"))
    FB, FR = pick(FONT_BOLD, cfg.get("font_bold")), pick(FONT_REG, cfg.get("font_regular"))
    FK = pick(FONT_BLACK + FONT_BOLD, cfg.get("font_black"))
    for k in ("accent", "brand", "bg"):
        if cfg.get(k):
            THEME[k] = hexc(cfg[k])

    tts(cfg, proj)
    if a.only_audio:
        return

    deals = []
    if cfg.get("deals"):
        sys.path.insert(0, str(HERE))
        from deal_card import read_monthly, read_deals
        src = proj / cfg["deals"]
        deals = read_monthly(src) if src.suffix == ".json" else read_deals(src)

    scenes = []
    for i, s in enumerate(cfg["scenes"]):
        js = proj / "audio" / f"m{i + 1:02d}.json"
        mp3 = proj / "audio" / f"m{i + 1:02d}.mp3"
        words = json.loads(js.read_text(encoding="utf-8"))["words"] if s.get("say") else []
        dur = (duration(mp3) + s.get("pad", 0.2)) if s.get("say") else s.get("seconds", 2.5)
        dur = max(dur, s.get("min", 0))
        toks = word_times(s["say"], words) if s.get("say") else []
        scenes.append((s, dur, toks, mp3 if s.get("say") else None))
    total = sum(x[1] for x in scenes)

    base = glow_bg()
    dd = ImageDraw.Draw(Image.new("RGBA", (W, H)))

    def frame(si, t):
        s, D, toks, _ = scenes[si]
        img = base.copy()
        d = ImageDraw.Draw(img)
        typ = s["type"]
        if typ == "count": sc_count(img, d, s, t, D)
        elif typ == "compare": sc_compare(img, d, s, t, D)
        elif typ == "versus": sc_versus(img, d, s, t, D)
        elif typ == "chart": sc_chart(img, d, s, t, D, deals)
        elif typ == "stat": sc_stat(img, d, s, t, D)
        elif typ == "interrupt": sc_interrupt(img, d, s, t, D)
        elif typ == "table": sc_table(img, d, s, t, D)
        elif typ == "cta": sc_cta(img, d, s, t, D)
        elif typ == "end": sc_end(img, d, s, t, D, proj)
        # 장면 시작 펀치 줌
        z = 1 + 0.05 * (1 - ease_out(t / 0.25)) if t < 0.25 else 1 + 0.02 * (t / D)
        if z > 1.001:
            cw, chh = int(W / z), int(H / z)
            img = img.crop(((W - cw) // 2, (H - chh) // 2, (W - cw) // 2 + cw, (H - chh) // 2 + chh)).resize((W, H), Image.BILINEAR)
            d = ImageDraw.Draw(img)
        if cfg.get("series") and typ not in ("interrupt", "end"):
            tag = text_layer(cfg["series"], F(32), (0, 0, 0), box=THEME["accent"] + (255,), pad=12, radius=10)
            img.alpha_composite(tag, (44, 90))
        draw_caption(img, d, chunk_words(dd, toks), t, y=cfg.get("caption_y", 1170), light=(typ == "interrupt"))
        if cfg.get("footer") and typ != "end":
            d.text((W / 2, 1300), cfg["footer"], font=F(30, False),
                   fill=(60, 60, 60) if typ == "interrupt" else (150, 150, 150), anchor="ma")
        if t < 0.08:
            img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(70 * (1 - t / 0.08)))))
        return img.convert("RGB")

    if a.preview:
        for n in a.preview:
            s, D, _, _ = scenes[n - 1]
            for frac in (0.3, 0.9):
                frame(n - 1, D * frac).save(proj / f"preview_{n:02d}_{int(frac * 100)}.png")
        print("미리보기 저장:", proj)
        return

    build = proj / "build"; build.mkdir(exist_ok=True)
    # 오디오: 장면별 음성 + 무음을 이어 붙임
    ins, flt = [], []
    for k, (s, D, _, mp3) in enumerate(scenes):
        if mp3:
            ins += ["-i", str(mp3)]
        else:
            ins += ["-f", "lavfi", "-t", f"{D:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
        flt.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{D:.3f}[a{k}]")
    flt.append("".join(f"[a{k}]" for k in range(len(scenes))) + f"concat=n={len(scenes)}:v=0:a=1[out]")
    voice = build / "voice.m4a"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(flt), "-map", "[out]",
                        "-c:a", "aac", "-b:a", "160k", str(voice)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-1500:])

    out = proj / cfg.get("output", "shorts_motion.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", str(voice), "-map", "0:v", "-map", "1:a",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                           "-c:a", "copy", "-shortest", str(out)], stdin=subprocess.PIPE)
    for si, (s, D, _, _) in enumerate(scenes):
        n = int(round(D * FPS))
        for fi in range(n):
            ff.stdin.write(frame(si, fi / FPS).tobytes())
        print(f"  장면 {si + 1}/{len(scenes)} ({s['type']}, {D:.1f}초)")
    ff.stdin.close(); ff.wait()
    print(f"완성: {out} ({total:.1f}초)")


if __name__ == "__main__":
    main()
