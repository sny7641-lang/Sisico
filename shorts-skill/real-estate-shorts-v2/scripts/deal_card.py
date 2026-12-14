#!/usr/bin/env python3
"""실거래 브리핑 쇼츠 재료 만들기.

호갱노노 수집 결과(매매_25_30_34평.txt)를 읽어 한 평형의
  img/chart.png  최근 12개월 거래 점그래프 + 월평균 선
  img/table.png  최근 거래 6건 표
를 만들고, 첫 장면에 쓸 숫자(최근 3개월 평균 - 그 전 3개월 평균)를 계산해
scenes.json 초안까지 써 준다. 이미 scenes.json 이 있으면 scenes.draft.json 으로 쓴다.

입력은 둘 중 하나:
  - 호갱노노 수집 txt (hogangnono-collect 결과, 타입까지 나옴)
  - fetch : 호갱노노 공개 월별 실거래(로그인 불필요)를 바로 받아 씀. 타입은 안 나오고,
            호갱노노가 '저층'으로 표시한 거래는 표에는 넣되 평균에서는 뺀다.

사용: python deal_card.py fetch 프로젝트폴더 --size 34 [--apt aPW60]
      python deal_card.py 매매_25_30_34평.txt 프로젝트폴더 --size 34
      [--complex 산내마을9단지] [--types 113A,113B,114C] [--today 2026-12-14] [--font 경로] [--bold-font 경로]
"""
import argparse, datetime as dt, json, re, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (17, 20, 24)
ACCENT = (179, 32, 42)
UP, DOWN = (230, 80, 80), (80, 150, 240)

AREA_NO = {25: 0, 30: 5, 34: 7}  # 호갱노노 평형 번호 (산내마을9단지)
DEFAULT_TYPES = {  # 힐스테이트운정 산내마을9단지
    25: ["85A", "85B"],
    30: ["98B", "98C", "99A"],
    34: ["113A", "113B", "114C"],
}
FONTS = {
    "regular": ["C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
                "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"],
    "bold": ["C:/Windows/Fonts/malgunbd.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
             "/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf",
             "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"],
}


def font_path(kind, override):
    if override:
        return override
    for p in FONTS[kind]:
        if Path(p).exists():
            return p
    sys.exit("한글 폰트를 찾지 못했습니다. --font / --bold-font 로 지정하세요.")


def parse_price(s):
    """'4억 9,500' -> 49500, '5억' -> 50000, '9,800' -> 9800 (만원). 전월세(3,000/145)는 None."""
    s = s.strip()
    if "/" in s:
        return None
    m = re.fullmatch(r"(?:(\d+)억)?\s*([\d,]+)?", s)
    if not m or not (m.group(1) or m.group(2)):
        return None
    eok = int(m.group(1) or 0)
    man = int((m.group(2) or "0").replace(",", ""))
    return eok * 10000 + man


def won(v, sign=False):
    v = int(round(v))
    neg = v < 0
    v = abs(v)
    eok, man = divmod(v, 10000)
    if eok and man:
        s = f"{eok}억 {man:,}"
    elif eok:
        s = f"{eok}억"
    else:
        s = f"{man:,}만"
    if sign:
        s = ("-" if neg else "+") + s
    return s


def read_deals(path):
    text = Path(path).read_text(encoding="utf-8")
    deals = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l.rstrip() for l in block.strip().splitlines() if l.strip()]
        if not lines:
            continue
        m = re.match(r"(\d{2})\.(\d{2})\.(\d{2})\t([0-9A-Za-z]+)", lines[0])
        if not m:
            continue
        date = dt.date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
        typ = m.group(4)
        rest = lines[1:]
        price_i = next((k for k, l in enumerate(rest) if parse_price(l) is not None), None)
        if price_i is None:
            continue
        tags = rest[:price_i]
        if any("취소" in t for t in tags):
            continue
        floor = rest[price_i + 1] if price_i + 1 < len(rest) else ""
        deals.append({"date": date, "type": typ, "price": parse_price(rest[price_i]),
                      "floor": floor, "tags": tags})
    return deals


def fetch_monthly(apt, size, save_to):
    """호갱노노 공개 월별 실거래 (로그인 불필요). 원본 JSON 도 저장해 둔다."""
    if size not in AREA_NO:
        sys.exit("--size 는 25, 30, 34 중 하나 (다른 단지는 AREA_NO 수정)")
    url = f"https://hogangnono.com/api/v2/apts/{apt}/monthly-reports?tradeType=0&areaNo={AREA_NO[size]}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                               "Referer": f"https://hogangnono.com/apt/{apt}"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    Path(save_to).write_text(raw, encoding="utf-8")
    return read_monthly(save_to)


def read_monthly(path):
    rep = json.loads(Path(path).read_text(encoding="utf-8"))["data"]["shortTermReport"]
    deals = []
    for m in rep:
        # 월 시작이 UTC 로 적혀 있음 (예: 2026-10-31T15:00Z = 한국 11월 1일)
        mon = dt.datetime.fromisoformat(m["date"].replace("Z", "+00:00")) + dt.timedelta(hours=9)
        for t in m.get("trades", []):
            low = bool(t.get("isLowerFloor"))
            deals.append({"date": dt.date(mon.year, mon.month, t["day"]), "type": "",
                          "price": t["price"], "floor": f"{t['floor']}층",
                          "tags": ["저층"] if low else [], "low": low})
    return deals


def months_back(d, n):
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12; y -= 1
    return dt.date(y, m, min(d.day, 28))


def base_card(title, sub, fonts):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    reg, bold = fonts
    d.text((W // 2, 170), title, font=ImageFont.truetype(bold, 68), fill="white", anchor="ma")
    d.text((W // 2, 262), sub, font=ImageFont.truetype(reg, 34), fill=(170, 175, 185), anchor="ma")
    return img, d


def draw_chart(deals, today, title, sub, fonts, out):
    img, d = base_card(title, sub, fonts)
    reg, bold = fonts
    x0, x1, y0, y1 = 250, 1000, 380, 900
    start = months_back(today, 12)
    pts = [x for x in deals if x["date"] >= start]
    if not pts:
        sys.exit("최근 12개월 거래가 없습니다.")
    lo = min(p["price"] for p in pts); hi = max(p["price"] for p in pts)
    pad = max(1000, (hi - lo) * 0.15)
    lo, hi = lo - pad, hi + pad
    span_days = (today - start).days or 1
    X = lambda dd: x0 + (x1 - x0) * (dd - start).days / span_days
    Y = lambda v: y1 - (y1 - y0) * (v - lo) / (hi - lo)
    f_ax = ImageFont.truetype(reg, 28)
    for k in range(5):  # 가로 눈금
        v = lo + (hi - lo) * k / 4
        y = Y(v)
        d.line([(x0, y), (x1, y)], fill=(50, 55, 62), width=2)
        d.text((x0 - 14, y), won(round(v / 100) * 100), font=f_ax, fill=(150, 155, 165), anchor="rm")
    for k in range(0, 13, 3):  # 세로 눈금 (3개월마다)
        md = months_back(today, 12 - k)
        d.text((X(md), y1 + 18), f"{md.year % 100}.{md.month:02d}", font=f_ax,
               fill=(150, 155, 165), anchor="ma")
    # 월평균 선
    monthly = {}
    for p in [q for q in pts if not q.get("low")]:
        monthly.setdefault((p["date"].year, p["date"].month), []).append(p["price"])
    line = [(X(dt.date(y, m, 15)), Y(sum(v) / len(v))) for (y, m), v in sorted(monthly.items())]
    if len(line) > 1:
        d.line(line, fill=(255, 200, 80), width=6, joint="curve")
    for p in pts:
        cx, cy = X(p["date"]), Y(p["price"])
        if p.get("low"):
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], outline=(150, 155, 165), width=3)
        else:
            d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill="white", outline=BG, width=3)
    last = max(pts, key=lambda p: p["date"])
    cx, cy = X(last["date"]), Y(last["price"])
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], outline=ACCENT, width=6)
    lab = f"최근 {won(last['price'])}"
    f_l = ImageFont.truetype(bold, 36)
    tw = d.textlength(lab, font=f_l)
    lx = min(max(cx, x0 + tw / 2 + 10), x1 - tw / 2 - 10)
    ly = cy - 80 if cy - 80 > y0 else cy + 30
    d.rounded_rectangle([lx - tw / 2 - 16, ly - 6, lx + tw / 2 + 16, ly + 50], 10, fill=ACCENT)
    d.text((lx, ly), lab, font=f_l, fill="white", anchor="ma")
    legend = "● 거래  ○ 저층  ━ 월평균(저층 제외)" if any(p.get("low") for p in pts) else "● 거래  ━ 월평균"
    d.text((W - 60, y1 + 70), legend, font=f_ax, fill=(150, 155, 165), anchor="ra")
    img.save(out)


def draw_table(deals, title, sub, fonts, out, n=6):
    img, d = base_card(title, sub, fonts)
    reg, bold = fonts
    f_h = ImageFont.truetype(reg, 32)
    f_r = ImageFont.truetype(bold, 44)
    if any(p["type"] for p in deals):
        cols = [(110, "계약일", "la"), (420, "타입", "ma"), (610, "층", "ma"), (990, "가격", "ra")]
    else:
        cols = [(110, "계약일", "la"), (520, "층", "ma"), (990, "가격", "ra")]
    y = 370
    for x, name, anc in cols:
        d.text((x, y), name, font=f_h, fill=(150, 155, 165), anchor=anc)
    y += 60
    d.line([(90, y), (W - 90, y)], fill=(70, 75, 82), width=2)
    rows = sorted(deals, key=lambda p: p["date"], reverse=True)[:n]
    for i, p in enumerate(rows):
        yy = y + 26 + i * 92
        if i == 0:
            d.rounded_rectangle([80, yy - 16, W - 80, yy + 66], 14, fill=(40, 30, 34))
        fl = p["floor"].split("/")[-1]
        if p.get("low"):
            fl += " 저층"
        vals = [p["date"].strftime("%y.%m.%d")] + ([p["type"]] if len(cols) == 4 else []) + [fl, won(p["price"])]
        for (x, _, anc), v in zip(cols, vals):
            d.text((x, yy), v, font=f_r, fill="white" if i else (255, 210, 120), anchor=anc)
    img.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("txt", help="호갱노노 수집 txt 경로, 또는 fetch")
    ap.add_argument("project")
    ap.add_argument("--size", type=int, required=True, help="평형 (예: 34)")
    ap.add_argument("--types", help="이 평형의 타입들, 쉼표 구분 (기본: 산내마을9단지)")
    ap.add_argument("--complex", default="산내마을9단지")
    ap.add_argument("--apt", default="aPW60", help="호갱노노 단지 ID (fetch 때)")
    ap.add_argument("--today", help="기준일 YYYY-MM-DD (기본: 오늘)")
    ap.add_argument("--font"); ap.add_argument("--bold-font")
    a = ap.parse_args()

    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    proj = Path(a.project)
    proj.mkdir(parents=True, exist_ok=True)
    if a.txt == "fetch":
        deals = [x for x in fetch_monthly(a.apt, a.size, proj / f"monthly_{a.size}.json") if x["date"] <= today]
        source = "호갱노노 월별 실거래(국토부 신고)"
    elif a.txt.endswith(".json"):
        deals = [x for x in read_monthly(a.txt) if x["date"] <= today]
        source = "호갱노노 월별 실거래(국토부 신고)"
    else:
        types = a.types.split(",") if a.types else DEFAULT_TYPES.get(a.size)
        if not types:
            sys.exit("--types 를 지정하세요 (예: --types 113A,113B,114C)")
        deals = [x for x in read_deals(a.txt) if x["type"] in types and x["date"] <= today]
        source = "국토부 실거래 신고(호갱노노)"
    if not deals:
        sys.exit(f"{a.size}평({','.join(types)}) 매매 기록이 없습니다.")
    fonts = (font_path("regular", a.font), font_path("bold", a.bold_font))

    (proj / "img").mkdir(parents=True, exist_ok=True)
    has_low = any(x.get("low") for x in deals)
    title = f"{a.complex} {a.size}평 매매"
    draw_chart(deals, today, title, f"최근 12개월 · {source}", fonts, proj / "img" / "chart.png")
    draw_table(deals, title, "최근 거래 순" + (" · 저층은 평균에서 제외" if has_low else " · 거래취소 제외"),
               fonts, proj / "img" / "table.png")

    m3, m6 = months_back(today, 3), months_back(today, 6)
    normal = [x for x in deals if not x.get("low")]
    recent = [x["price"] for x in normal if x["date"] >= m3]
    before = [x["price"] for x in normal if m6 <= x["date"] < m3]
    last = max(deals, key=lambda x: x["date"])
    summary = {
        "평형": a.size, "최근거래": {"날짜": last["date"].isoformat(), "가격": won(last["price"]),
                                  "층": last["floor"]},
        "최근3개월": {"건수": len(recent), "평균": won(round(sum(recent) / len(recent), -2)) if recent else None},
        "그전3개월": {"건수": len(before), "평균": won(round(sum(before) / len(before), -2)) if before else None},
    }
    if recent and before:
        diff = sum(recent) / len(recent) - sum(before) / len(before)
        diff = round(diff / 100) * 100
        summary["평균차이"] = won(diff, sign=True) if diff else "변동 없음"
        big = won(diff, sign=True) if diff else "보합"
        small = f"{a.size}평 실거래 평균, 3개월 전보다"
        verb = "높습니다" if diff > 0 else "낮습니다"
        hook_nar = (f"{a.complex} {a.size}평, 최근 3개월 평균이 그 전보다 {won(abs(diff))}원 {verb}."
                    if diff else f"{a.complex} {a.size}평, 최근 3개월 평균이 그 전과 같습니다.")
    else:
        big, small = won(last["price"]), f"{a.size}평 최근 실거래"
        hook_nar = f"{a.complex} {a.size}평, 최근 실거래 {won(last['price'])}원입니다."
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    draft = {
        "output": "shorts.mp4", "voice": "ko-KR-InJoonNeural", "rate": "+15%",
        "accent": "#B3202A", "series": "운정 실거래 브리핑 #?",
        "footer": ["○○부동산 · 031-000-0000"],
        "office": {"name": "○○부동산", "phone": "031-000-0000", "address": "경기 파주시 ○○로 00",
                   "reg_no": "등록번호 ○○○○", "broker": "대표 공인중개사 ○○○"},
        "code": "B01", "next": "이번 달 운정 시세 정리 (긴 영상)",
        "scenes": [
            {"image": "img/chart.png", "zoom": 1.0, "hook": {"big": big + ("원" if big.endswith("만") else ""), "small": small},
             "narration": hook_nar, "caption": ""},
            {"image": "img/chart.png", "zoom": 1.04,
             "narration": f"최근 거래는 {last['date'].month}월 {last['date'].day}일, "
                          f"{won(last['price'])}원이었습니다.",
             "caption_y": 1000},
            {"image": "img/table.png", "zoom": 1.0,
             "narration": "최근 거래를 층별로 보면 이렇습니다.", "caption_y": 1010},
            {"image": "img/table.png", "zoom": 1.0,
             "narration": "(대표님 한 줄 의견: 예) 저층 위주라 평균이 낮아 보입니다.)",
             "caption_y": 1010},
            {"end_card": True, "seconds": 4,
             "narration": "자세한 시세는 고정 댓글의 긴 영상에서 보세요."},
        ],
    }
    out = proj / "scenes.json"
    if out.exists():
        out = proj / "scenes.draft.json"
    out.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"이미지: {proj/'img'/'chart.png'}, {proj/'img'/'table.png'}\n초안: {out}")


if __name__ == "__main__":
    main()
