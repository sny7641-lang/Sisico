#!/usr/bin/env python3
"""힐스테이트운정 → 운정중앙역 경로 비교 쇼츠 (1080x1920, 30fps).
사용: python3 route_shorts.py 폰트폴더(Pretendard) [--stills 폴더]
필요: pillow, edge-tts, ffmpeg. 지도 자료 © OpenStreetMap contributors (ODbL)."""
import asyncio, json, math, os, ssl, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import edge_tts, edge_tts.communicate as ec

HERE = Path(__file__).resolve().parent
FONTS = Path(sys.argv[1])
DATA = json.loads((HERE / "map_data.json").read_text())
W, H, FPS = 1080, 1920, 30
MT, MH = 290, 960                        # 지도 영역
LAT0, LAT1, LONC = 37.7150, 37.7290, 126.7334
K = math.cos(math.radians(37.722))
SC = MH / (LAT1 - LAT0)                  # 위도 1도당 픽셀
BG, INK, MUTE = (16, 20, 32), (255, 255, 255), (170, 180, 200)
COL = {"foot": (20, 160, 90), "bike": (35, 110, 230), "bus": (235, 125, 0),
       "car": (212, 18, 122), "all": (255, 205, 40)}
NAVY, YEL = (28, 36, 60), (255, 205, 40)


def font(n, w="Black"):
    return ImageFont.truetype(str(FONTS / f"{w}.otf"), n)


def xy(p, s=1):
    lon, lat = p
    return ((W / 2 + (lon - LONC) * K * SC) * s, ((LAT1 - lat) * SC) * s)


def pill(d, cx, cy, text, f, fill, fg=INK, outline=INK, pad=18):
    w = d.textlength(text, font=f)
    h = f.size + 20
    d.rounded_rectangle([cx - w / 2 - pad, cy - h / 2, cx + w / 2 + pad, cy + h / 2], h / 2,
                        fill=fill, outline=outline, width=3)
    d.text((cx, cy), text, font=f, fill=fg, anchor="mm")


def base_map():
    s = 2
    im = Image.new("RGB", (W * s, MH * s), (238, 236, 230))
    d = ImageDraw.Draw(im)
    pts = lambda g: [xy(p, s) for p in g]
    for kind, color in (("green", (205, 231, 196)), ("water", (175, 211, 240)),
                        ("home", (255, 226, 150)), ("building", (208, 204, 196))):
        for k, g in DATA["ways"]:
            if k == kind and len(g) > 2:
                d.polygon(pts(g), fill=color)
                if kind == "home":
                    d.line(pts(g), fill=(230, 160, 20), width=8, joint="curve")
    major = {"trunk": 34, "trunk_link": 20, "primary": 30, "secondary": 28, "tertiary": 26,
             "primary_link": 18, "secondary_link": 16, "tertiary_link": 16,
             "residential": 16, "unclassified": 16, "living_street": 10, "service": 7}
    for pass_ in (0, 1):
        for k, g in DATA["ways"]:
            if k in major:
                w = major[k] + (6 if pass_ == 0 else 0)
                col = (196, 192, 184) if pass_ == 0 else (
                    (250, 214, 130) if k.startswith("trunk") else (255, 255, 255))
                d.line(pts(g), fill=col, width=w, joint="curve")
            elif pass_ == 1 and k in ("footway", "path", "pedestrian", "cycleway", "steps"):
                d.line(pts(g), fill=(200, 188, 168), width=3)
    f = font(27 * s, "ExtraBold")
    for name, p in (("교하로", (126.73745, 37.72335)), ("와석순환로", (126.7388, 37.7199)),
                    ("심학산로", (126.7345, 37.71640)), ("산내초", (126.73665, 37.72262)),
                    ("운정고", (126.7376, 37.7206))):
        d.text(xy(p, s), name, font=f, fill=(95, 95, 100), anchor="mm",
               stroke_width=6, stroke_fill="white")
    return im.reduce(2)


def along(pts, t):
    """경로의 앞 t(0~1) 구간과 끝점."""
    segs = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    goal, acc, out = sum(segs) * t, 0, [pts[0]]
    for (a, b), L in zip(zip(pts, pts[1:]), segs):
        if acc + L >= goal and L:
            r = (goal - acc) / L
            out.append((a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r))
            return out, out[-1]
        acc += L
        out.append(b)
    return out, pts[-1]


def dashed(d, pts, color, width, phase, on=26, off=18):
    dist = -phase % (on + off) - (on + off)
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    while dist < total:
        a, b = max(dist, 0), min(dist + on, total)
        if b > a and total:
            s1, _ = along(pts, b / total)
            _, p0 = along(pts, a / total)
            acc, seg = 0, [p0]
            for p, q in zip(s1, s1[1:]):
                acc += math.dist(p, q)
                if acc > a:
                    seg.append(q)
            d.line(seg, fill=color, width=width, joint="curve")
        dist += on + off


def rpts(n):
    return [xy(p, 2) for p in DATA["routes"][n]["pts"]]


ROUTE = {n: rpts(n) for n in DATA["routes"]}
HOME_PT = ROUTE["foot"][0]
STN_PT = xy((126.72828, 37.71646), 2)


def map_layer(base, mode, prog, t):
    """mode 별 경로. prog 0~1 그려진 정도, t 초."""
    ov = Image.new("RGBA", (W * 2, MH * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def solid(pts, color, width=22):
        if len(pts) > 1:
            d.line(pts, fill="white", width=width + 12, joint="curve")
            d.line(pts, fill=color, width=width, joint="curve")

    def dot(p, color, r=26):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color, outline="white", width=9)

    head = None
    if mode in ("foot", "bike", "car"):
        pts, head = along(ROUTE[mode], prog)
        solid(pts, COL[mode])
    elif mode == "bus":
        w, r = ROUTE["buswalk"], ROUTE["busride"]
        if prog < 0.45:
            pts, head = along(w, prog / 0.45)
            dashed(d, pts, COL["foot"], 18, 0, 14, 18)
        else:
            dashed(d, w, COL["foot"], 18, t * 40, 14, 18)
            pts, head = along(r, (prog - 0.45) / 0.55)
            dashed(d, pts, COL["bus"], 24, 0, 40, 18)
    elif mode in ("all", "sum"):
        for n, c in (("foot", COL["foot"]), ("car", COL["car"])):
            pts, _ = along(ROUTE[n], prog)
            solid(pts, c, 26 if n == "foot" else 10)
        dashed(d, along(ROUTE["busride"], prog)[0], COL["bus"], 18, t * 50)
        dashed(d, along(ROUTE["buswalk"], prog)[0], COL["bus"], 14, t * 50, 14, 18)
        if prog >= 1:
            for i, n in enumerate(("foot", "car", "busride")):
                _, p = along(ROUTE[n], (t * .3 + i * .3) % 1)
                dot(p, COL[{"busride": "bus"}.get(n, n)], 20)
    if head:
        dot(head, COL["foot" if mode == "bus" and prog < .45 else mode])
        if prog >= 1:  # 도착 후 다시 흘러가는 점
            _, p = along(ROUTE["busride" if mode == "bus" else mode], (t * .35) % 1)
            dot(p, COL[mode], 18)
    pulse = 30 + 14 * (1 + math.sin(t * 5)) / 2
    for p, c in ((HOME_PT, NAVY), (STN_PT, (200, 30, 40))):
        d.ellipse([p[0] - pulse, p[1] - pulse, p[0] + pulse, p[1] + pulse], outline=c, width=7)
        d.ellipse([p[0] - 18, p[1] - 18, p[0] + 18, p[1] + 18], fill=c, outline="white", width=6)

    im = Image.alpha_composite(base.convert("RGBA"), ov.reduce(2))
    d = ImageDraw.Draw(im)
    f, fs = font(36), font(27, "ExtraBold")
    hx, hy = xy((126.7342, 37.7250))
    pill(d, hx, hy, "힐스테이트운정", f, NAVY)
    gx, gy = xy(DATA["routes"]["foot"]["pts"][0])
    pill(d, gx - 100, gy + 8, "동쪽 출입구", fs, (255, 255, 255), NAVY, NAVY, 10)
    sx, sy = xy((126.72828, 37.71646))
    pill(d, sx + 20, sy + 58, "운정중앙역 GTX-A", f, (200, 30, 40))
    if mode in ("bus", "all", "sum"):
        bx, by = xy((126.73301, 37.72821))
        d.ellipse([bx - 13, by - 13, bx + 13, by + 13], fill=COL["bus"], outline="white", width=4)
        pill(d, bx - 215, by, "산내마을3단지 정류장", fs, COL["bus"])
    d.text((W - 14, MH - 10), "© OpenStreetMap contributors", font=font(20, "Medium"),
           fill=(80, 80, 80), anchor="rd", stroke_width=3, stroke_fill="white")
    return im.convert("RGB")


# ── 대본: (장면, 화면 큰 글자, [(자막, 읽는 말)])
SCENES = [
    ("all", ("운정중앙역 가는 길", "뭐가 제일 빠를까?"), [
        ("힐스테이트운정 → 운정중앙역\n4가지 방법 비교", "힐스테이트운정에서 운정중앙역, 뭐가 제일 빠를까요?")]),
    ("foot", ("① 걸어서", ""), [
        ("동쪽 출입구에서 1.6km\n약 21분", "걸으면 일점육 킬로미터, 약 이십일 분."),
        ("교하로 → 와석순환로 남쪽\n→ 심학산로 서쪽", "와석순환로를 따라 내려가, 심학산로에서 서쪽으로 가면 역입니다.")]),
    ("bike", ("② 자전거", ""), [
        ("약 7분\n걷기(21분)보다 14분 빠름", "자전거는 약 칠 분. 걷기보다 십사 분 빠릅니다.")]),
    ("bus", ("③ 072번 마을버스", ""), [
        ("산내마을3단지 정류장까지\n먼저 걸어서 약 8분", "버스는 산내마을 삼단지 정류장까지 먼저 팔 분을 걸어야 합니다."),
        ("배차 15분(2024년 파주시 발표)\n대기 0~15분 + 탑승 약 6분", "공칠이 번 배차는 십오 분, 타는 시간은 약 육 분."),
        ("합치면 15~30분\n걷기 21분보다 늦을 수도", "합치면 십오에서 삼십 분. 걷는 것보다 늦을 수도 있습니다.")]),
    ("car", ("④ 택시 · 승용차", ""), [
        ("신호 포함 약 5분\n걷기보다 16분 빠름", "택시나 차는 약 오 분."),
        ("택시 기본요금 거리(1.6km) 안\n낮 4,800원 안팎", "택시비는 낮에 사천팔백 원 안팎."),
        ("환승주차장 942면, 개방일 확인\n2027년 1월부터 유료 예정", "환승주차장은 내년 일월부터 유료 예정입니다.")]),
    ("sum", ("한눈에 비교", "단지 동쪽 출입구 → 운정중앙역"), [
        ("집에서 출입구까지는 별도\n버스는 출발 전 앱에서 확인", "빠른 순서는 차, 자전거. 그 다음은 걷기와 버스가 비슷합니다.")]),
    ("end", ("", ""), [("", "현대베스트 부동산이었습니다.")]),
]
INFO = {  # 큰 숫자, 설명, 기준
    "foot": ("약 21분", "1.6km", "시속 4.5km로 걸을 때 · 신호 대기 제외"),
    "bike": ("약 7분", "1.55km", "개인 자전거 기준 · 걷기 21분과 비교"),
    "bus": ("15~30분", "정류장 걷기 8분 포함", "추정 · 버스 구간 경로는 예상선(점선)"),
    "car": ("약 5분", "1.5km", "신호 포함 추정 · 교통상황 따라 다름"),
}


def info_panel(d, mode, k):
    y = 1270
    if mode in INFO:
        big, dist, basis = INFO[mode]
        d.rounded_rectangle([40, y, W - 40, y + 215], 28, fill=(32, 40, 62))
        d.rounded_rectangle([40, y, 58, y + 215], 8, fill=COL[mode])
        d.text((90, y + 92), big, font=font(100), fill=YEL, anchor="lm")
        d.text((W - 72, y + 92), dist, font=font(56 if len(dist) < 8 else 40, "ExtraBold"),
               fill=INK, anchor="rm")
        d.text((W / 2, y + 178), basis, font=font(36, "ExtraBold"), fill=MUTE, anchor="mm")
    elif mode in ("all", "sum"):
        rows = (("택시·차", "약 5분", "car"), ("자전거", "약 7분", "bike"),
                ("도보", "약 21분", "foot"), ("버스 072", "15~30분", "bus"))
        for i, (n, v, c) in enumerate(rows):
            x, yy = 40 + (i % 2) * 505, y + (i // 2) * 112
            d.rounded_rectangle([x, yy, x + 495, yy + 100], 22, fill=COL[c])
            d.text((x + 24, yy + 50), n, font=font(36, "ExtraBold"), fill=INK, anchor="lm")
            d.text((x + 471, yy + 50), "?" if mode == "all" else v, font=font(52), fill=INK, anchor="rm")


def end_card(t):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    logo = Image.open(HERE / "logo.png").convert("RGBA")
    s = min(760 / logo.width, 560 / logo.height) * (0.92 + 0.08 * min(t / .5, 1))
    logo = logo.resize((int(logo.width * s), int(logo.height * s)), Image.LANCZOS)
    im.paste(logo, ((W - logo.width) // 2, 720 - logo.height // 2), logo)
    d.text((W / 2, 1130), "현대베스트부동산", font=font(84), fill=INK, anchor="mm")
    d.text((W / 2, 1250), "031-949-6649", font=font(100), fill=YEL, anchor="mm")
    d.text((W / 2, 1400), "힐스테이트운정 산내마을9단지 생활 정보", font=font(40, "ExtraBold"),
           fill=MUTE, anchor="mm")
    d.text((W / 2, 1480), "2026년 12월 조사 · 시간은 지도 기준 추정치", font=font(34, "Medium"),
           fill=MUTE, anchor="mm")
    return im


def frame(base, mode, title, cap, t, prog, dur):
    if mode == "end":
        return end_card(t)
    im = Image.new("RGB", (W, H), BG)
    im.paste(map_layer(base, mode, prog, t), (0, MT))
    d = ImageDraw.Draw(im)
    a, b = title
    if mode in ("all", "sum"):
        d.text((W / 2, 125), a, font=font(88), fill=INK, anchor="mm")
        d.text((W / 2, 228), b, font=font(72 if mode == "all" else 44), fill=YEL, anchor="mm")
    else:
        d.text((W / 2, 90), "힐스테이트운정 → 운정중앙역", font=font(40, "ExtraBold"), fill=MUTE, anchor="mm")
        pill(d, W / 2, 200, a, font(72), COL[mode], pad=42)
    info_panel(d, mode, prog)
    for i, line in enumerate(cap.split("\n")):
        d.text((W / 2, 1548 + i * 76), line, font=font(56), fill=INK, anchor="mm",
               stroke_width=3, stroke_fill="black")
    d.rectangle([0, MT + MH, W * min(t / dur, 1), MT + MH + 8], fill=COL["all"])
    return im


async def tts(text, out):
    if os.path.exists("/root/.ccr/ca-bundle.crt"):
        ec.SSL_CTX.load_verify_locations("/root/.ccr/ca-bundle.crt")
    await edge_tts.Communicate(text, "ko-KR-SunHiNeural", rate="+27%",
                               proxy=os.environ.get("HTTPS_PROXY")).save(str(out))


def seconds(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(p)], text=True))


def main():
    tmp = Path(tempfile.mkdtemp())
    base = base_map()
    stills = Path(sys.argv[sys.argv.index("--stills") + 1]) if "--stills" in sys.argv else None
    clips, timeline = [], []
    for si, (mode, title, phrases) in enumerate(SCENES):
        parts = []
        for pi, (cap, say) in enumerate(phrases):
            a = tmp / f"a{si}_{pi}.mp3"
            asyncio.run(tts(say, a))
            gap = 0.9 if mode == "end" else (0.45 if pi == len(phrases) - 1 else 0.15)
            n = math.ceil((seconds(a) + gap) * FPS)
            wav = tmp / f"a{si}_{pi}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-af", f"apad,atrim=0:{n / FPS}",
                            "-ar", "48000", "-ac", "2", str(wav)], check=True)
            parts.append((cap, n))
            clips.append(wav)
        timeline.append((mode, title, parts))
    lst = tmp / "a.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    total = sum(n for _, _, p in timeline for _, n in p)
    print(f"길이 {total / FPS:.1f}초")
    out = HERE / "힐스테이트운정_운정중앙역_가는길.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-f", "concat", "-safe", "0", "-i", str(lst),
                           "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-15:TP=-1.5", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                           "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    done = 0
    for mode, title, parts in timeline:
        dur = sum(n for _, n in parts) / FPS
        i = 0
        for cap, n in parts:
            for _ in range(n):
                t = i / FPS
                draw = 1.2 if mode == "all" else 0.6 if mode == "sum" else dur * 0.8
                p = min(t / draw, 1)
                p = p * p * (3 - 2 * p) if mode in ("all", "sum") else p
                img = frame(base, mode, title, cap, t, p, dur)
                ff.stdin.write(img.tobytes())
                if stills and done % FPS == 0:
                    img.resize((360, 640)).save(stills / f"{done // FPS:03d}.png")
                i += 1
                done += 1
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg 실패")
    print("완성", out)


if __name__ == "__main__":
    main()
