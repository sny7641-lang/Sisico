#!/usr/bin/env python3
"""힐스테이트운정 59B 6개월 실거래 쇼츠 (HyperFrames).

Run from the project root, in order:
  python3 work/tts.py   # narration phrases -> work/ph/*.wav, work/durs.json
  python3 work/mix.py   # timeline.json + assets/audio/mix.wav
  python3 work/gen.py   # index.html + compositions/*.html
Numbers come from work/stats.py (data/trades_59_user_2026-11-30.tsv, 사장님 제공 목록).
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "work"))
from stats import S  # noqa: E402

COMP = ROOT / "compositions"
COMP.mkdir(exist_ok=True)
W, H = 1080, 1920

TL = json.loads((ROOT / "work/timeline.json").read_text())
TOTAL = TL["total"]
PHR = TL["phr"]

order = []
for p in PHR:
    if p["scene"] not in order:
        order.append(p["scene"])
first = {s: min(p["a"] for p in PHR if p["scene"] == s) for s in order}
SCENES = []
for i, s in enumerate(order):
    a = 0.0 if i == 0 else round(first[s] - 0.2, 2)
    b = TOTAL if i == len(order) - 1 else round(first[order[i + 1]] - 0.2, 2)
    SCENES.append((s, a, b))
START = {s: a for s, a, _ in SCENES}


def at(scene, k):
    ps = [p for p in PHR if p["scene"] == scene]
    return round(ps[k]["a"] - START[scene], 2)


def won(v):
    e, r = divmod(int(v), 10000)
    if e == 0:
        return f"{r:,}"
    return f"{e}억 {r:,}" if r else f"{e}억"


FONT_FACE = """
@font-face { font-family: 'Pretendard'; src: url('assets/fonts/Pretendard-Regular.woff2') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Pretendard'; src: url('assets/fonts/Pretendard-SemiBold.woff2') format('woff2'); font-weight: 600; }
@font-face { font-family: 'Pretendard'; src: url('assets/fonts/Pretendard-Bold.woff2') format('woff2'); font-weight: 700; }
@font-face { font-family: 'Pretendard'; src: url('assets/fonts/Pretendard-ExtraBold.woff2') format('woff2'); font-weight: 800; }
"""
PALETTE = """
  --bg: #0c1519; --panel: #13232a; --line: #27424c;
  --ink: #f3f1ea; --muted: #93a7ad; --hill: #3fd0b0; --hill-soft: rgba(63,208,176,.16);
  --gold: #f2c14e; --pru: #8fa8ff; --up: #ff7a6b;
"""


def scene(cid, css, body, js):
    return f"""<template>
  <style>
    {FONT_FACE}
    #{cid} {{ position: absolute; inset: 0; font-family: 'Pretendard', sans-serif; color: var(--ink); {PALETTE} }}
    {css}
  </style>
  <div id="{cid}" data-composition-id="{cid}" data-width="{W}" data-height="{H}">
{body}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      const q = (s) => document.querySelector("#{cid} " + s);
{js}
      window.__timelines["{cid}"] = tl;
    }})();
  </script>
</template>
"""


COMMON = """
.kicker { position: absolute; left: 90px; right: 280px; top: 230px; font-size: 36px; font-weight: 700; color: var(--hill); }
.title  { position: absolute; left: 90px; right: 280px; top: 290px; font-size: 88px; font-weight: 800; line-height: 1.1; letter-spacing: -.02em; }
.title b { color: var(--gold); }
.badge { display: inline-block; padding: 4px 22px; border-radius: 24px; font-size: 44px; font-weight: 800; color: #0c1519; vertical-align: 14px; }
.fine { position: absolute; left: 90px; right: 90px; top: 1290px; font-size: 26px; color: var(--muted); font-weight: 600; }
.info { position: absolute; left: 70px; right: 70px; height: 150px; border-radius: 28px; background: var(--hill-soft); border: 2px solid var(--hill); display: flex; align-items: center; justify-content: space-between; padding: 0 40px; }
.info span { font-size: 38px; font-weight: 800; }
.info b { font-size: 54px; font-weight: 800; color: var(--hill); }
.info b small { font-size: 30px; color: var(--muted); margin-left: 10px; }
"""
UP = "{ opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.45, ease: 'power3.out' }"
POP = "{ opacity: 0, scale: 0.8 }, { opacity: 1, scale: 1, duration: 0.4, ease: 'back.out(1.8)' }"
MON = ["6월", "7월", "8월", "9월", "10월", "11월"]

# ---------------- S1: hook + 6-month stacked bars ----------------
mx = max(sum(m.values()) for m in S["monthly"])
BAR_H = 430
bars = []
for i, (m, lab) in enumerate(zip(S["monthly"], MON)):
    segs = "".join(
        f'<span class="sg {c}" style="height:{round(m[k] / mx * BAR_H)}px"></span>'
        for k, c in (("월세", "w"), ("전세", "j"), ("매매", "s")))
    bars.append(f'<div class="col" id="s1-c{i}"><div class="n">{sum(m.values())}</div><div class="stk">{segs}</div><div class="m">{lab}</div></div>')
s1 = scene("s1", COMMON + f"""
#s1 .title {{ font-size: 110px; }}
#s1 .sum {{ position: absolute; left: 90px; right: 90px; top: 430px; display: flex; gap: 18px; }}
#s1 .sum div {{ flex: 1; height: 120px; border-radius: 24px; background: var(--panel); border: 2px solid var(--line); display: flex; flex-direction: column; align-items: center; justify-content: center; font-size: 30px; font-weight: 700; color: var(--muted); }}
#s1 .sum b {{ font-size: 54px; font-weight: 800; }}
#s1 .chart {{ position: absolute; left: 90px; right: 90px; top: 600px; height: {BAR_H + 110}px; display: flex; align-items: flex-end; gap: 22px; }}
#s1 .col {{ flex: 1; display: flex; flex-direction: column; align-items: center; }}
#s1 .col .n {{ font-size: 34px; font-weight: 800; margin-bottom: 8px; }}
#s1 .col .stk {{ width: 100%; display: flex; flex-direction: column-reverse; border-radius: 14px; overflow: hidden; transform-origin: bottom center; }}
#s1 .s, #s1 .sg.s {{ background: var(--gold); }} #s1 .sg.j {{ background: var(--hill); }} #s1 .sg.w {{ background: var(--pru); }}
#s1 .col .m {{ margin-top: 12px; font-size: 32px; font-weight: 700; color: var(--muted); }}
""", f"""
    <div class="kicker" id="s1-k">힐스테이트운정 59B · 최근 6개월</div>
    <div class="title" id="s1-t">실거래 <b>{S['total']}건</b></div>
    <div class="sum" id="s1-sum"><div>매매<b style="color:var(--gold)">{S['sale']}</b></div><div>전세<b style="color:var(--hill)">{S['jeon']}</b></div><div>월세<b style="color:var(--pru)">{S['wol']}</b></div></div>
    <div class="chart">{''.join(bars)}</div>
    <div class="fine" style="top:1250px">59B · 전용 59.98㎡ · 25평형 · 2026.6.1~11.27 계약</div>
""", f"""
      tl.fromTo(q('#s1-k'), {UP}, 0.05);
      tl.fromTo(q('#s1-t'), {POP}, 0.15);
      tl.fromTo(q('#s1-sum'), {UP}, {at('s1', 1)});
""" + "".join(
    f"      tl.fromTo(q('#s1-c{i} .stk'), {{ scaleY: 0 }}, {{ scaleY: 1, duration: 0.5, ease: 'power3.out' }}, {0.5 + i * 0.12:.2f});\n"
    f"      tl.fromTo(q('#s1-c{i} .n'), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2 }}, {0.8 + i * 0.12:.2f});\n"
    for i in range(6)))

# ---------------- S2: sale — monthly median line ----------------
CX0, CX1, CY0, CY1 = 140, 940, 560, 1000   # plot box (px in 1080 frame)
LO, HI = 46000, 52000
pts = []
for i, (m, n, med) in enumerate(S["sale_monthly"]):
    x = CX0 + (CX1 - CX0) * i / 5
    y = CY1 - (CY1 - CY0) * (med - LO) / (HI - LO)
    pts.append((x, y, n, med, MON[i]))
poly = " ".join(f"{x:.0f},{y:.0f}" for x, y, *_ in pts)
y_lo = CY1 - (CY1 - CY0) * (S["sale_min"] - LO) / (HI - LO)
y_hi = CY1 - (CY1 - CY0) * (S["sale_max"] - LO) / (HI - LO)
dots = "".join(
    f'<g class="dot" id="s2-p{i}"><circle cx="{x:.0f}" cy="{y:.0f}" r="14"/><text x="{x:.0f}" y="{y - 32:.0f}" class="v">{med / 10000:.2f}</text>'
    f'<text x="{x:.0f}" y="{CY1 + 70}" class="m">{lab}</text><text x="{x:.0f}" y="{CY1 + 110}" class="c">{n}건</text></g>'
    for i, (x, y, n, med, lab) in enumerate(pts))
s2 = scene("s2", COMMON + """
#s2 svg { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; overflow: visible; }
#s2 .band { fill: rgba(242,193,78,.12); }
#s2 .bl { stroke: rgba(242,193,78,.55); stroke-width: 3; stroke-dasharray: 10 10; }
#s2 .bt { fill: var(--gold); font: 700 28px Pretendard; }
#s2 polyline { fill: none; stroke: var(--gold); stroke-width: 8; stroke-linejoin: round; stroke-linecap: round; }
#s2 circle { fill: var(--bg); stroke: var(--gold); stroke-width: 7; }
#s2 text { text-anchor: middle; font-family: Pretendard; }
#s2 .v { fill: var(--ink); font-size: 34px; font-weight: 800; }
#s2 .m { fill: var(--muted); font-size: 30px; font-weight: 700; }
#s2 .c { fill: var(--muted); font-size: 26px; font-weight: 600; }
#s2 .unit { position: absolute; left: 90px; top: 500px; font-size: 26px; color: var(--muted); font-weight: 600; }
""", f"""
    <div class="kicker" id="s2-k">매매 · 월별 중간값</div>
    <div class="title" id="s2-t"><span class="badge" style="background:var(--gold)">매매</span> <b>{won(S['sale_med'])}</b></div>
    <div class="unit">억 원 · 6개월 {S['sale']}건 중간값 {won(S['sale_med'])}만 원</div>
    <svg viewBox="0 0 1080 1920">
      <g id="s2-band"><rect class="band" x="{CX0 - 50}" y="{y_hi:.0f}" width="{CX1 - CX0 + 100}" height="{y_lo - y_hi:.0f}"/>
      <line class="bl" x1="{CX0 - 50}" x2="{CX1 + 50}" y1="{y_hi:.0f}" y2="{y_hi:.0f}"/><line class="bl" x1="{CX0 - 50}" x2="{CX1 + 50}" y1="{y_lo:.0f}" y2="{y_lo:.0f}"/>
      <text class="bt" x="540" y="{CY1 + 190}" style="font-size:38px">최저 {won(S['sale_min'])}  ·  최고 {won(S['sale_max'])}</text></g>
      <polyline id="s2-line" points="{poly}" pathLength="1" style="stroke-dasharray:1;stroke-dashoffset:1"/>
      {dots}
    </svg>
""", f"""
      tl.fromTo(q('#s2-k'), {UP}, 0.0);
      tl.fromTo(q('#s2-t'), {UP}, 0.1);
      tl.fromTo(q('#s2-line'), {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: 1.6, ease: 'power2.inOut' }}, 0.5);
""" + "".join(f"      tl.fromTo(q('#s2-p{i}'), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.25 }}, {0.5 + i * 0.3:.2f});\n" for i in range(6)) + f"""
      tl.fromTo(q('#s2-band'), {{ opacity: 0 }}, {{ opacity: 1, duration: 0.5 }}, {at('s2', 2)});
""")

# ---------------- S3: jeonse new vs renewal ----------------
s3 = scene("s3", COMMON + """
#s3 .cmp { position: absolute; left: 70px; right: 70px; top: 480px; height: 360px; display: flex; gap: 22px; }
#s3 .bx { flex: 1; border-radius: 30px; background: var(--panel); border: 2px solid var(--line); display: flex; flex-direction: column; align-items: center; justify-content: center; }
#s3 .bx.new { border-color: var(--hill); background: var(--hill-soft); }
#s3 .bx small { font-size: 36px; font-weight: 800; color: var(--muted); }
#s3 .bx.new small { color: var(--hill); }
#s3 .bx b { font-size: 84px; font-weight: 800; letter-spacing: -.03em; margin: 10px 0 6px; }
#s3 .bx em { font-style: normal; font-size: 30px; color: var(--muted); font-weight: 600; }
#s3 .gap { position: absolute; left: 0; right: 0; top: 880px; text-align: center; }
#s3 .gap span { display: inline-block; padding: 12px 36px; border-radius: 40px; background: var(--line); font-size: 44px; font-weight: 800; }
""", f"""
    <div class="kicker" id="s3-k">전세 · 중간값</div>
    <div class="title" id="s3-t"><span class="badge" style="background:var(--hill)">전세</span> <b>{S['jeon']}건</b></div>
    <div class="cmp"><div class="bx new" id="s3-a"><small>신규 계약</small><b>{won(S['jn_med'])}</b><em>{S['jeon_new']}건 · {won(S['jn_min'])}~{won(S['jn_max'])}</em></div>
    <div class="bx" id="s3-b"><small>갱신 계약</small><b>{won(S['jr_med'])}</b><em>{S['jeon_renew']}건</em></div></div>
    <div class="gap" id="s3-g"><span>차이 {S['jn_med'] - S['jr_med']:,.0f}만 원</span></div>
    <div class="fine" style="top:1010px">갱신 계약은 기존 세입자 재계약 (인상 상한 5% 적용 가능)</div>
""", f"""
      tl.fromTo(q('#s3-k'), {UP}, 0.0);
      tl.fromTo(q('#s3-t'), {UP}, 0.1);
      tl.fromTo(q('#s3-a'), {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: 'power3.out' }}, {at('s3', 1)});
      tl.fromTo(q('#s3-b'), {{ opacity: 0, x: 40 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: 'power3.out' }}, {at('s3', 2)});
      tl.fromTo(q('#s3-g'), {POP}, {at('s3', 2) + 1.0});
""")

# ---------------- S4: monthly rent ----------------
wm = [m["월세"] for m in S["monthly"]]
wmax = max(wm)
wbars = "".join(
    f'<div class="wc{" hi" if n == wmax else ""}" id="s4-w{i}"><div class="n">{n}</div><div class="b" style="height:{round(n / wmax * 230)}px"></div><div class="m">{MON[i]}</div></div>'
    for i, n in enumerate(wm))
s4 = scene("s4", COMMON + """
#s4 .big { position: absolute; left: 70px; right: 70px; top: 470px; height: 250px; border-radius: 30px; background: rgba(143,168,255,.12); border: 2px solid var(--pru); display: flex; flex-direction: column; align-items: center; justify-content: center; }
#s4 .big small { font-size: 32px; color: var(--muted); font-weight: 700; }
#s4 .big b { font-size: 110px; font-weight: 800; color: var(--pru); letter-spacing: -.02em; }
#s4 .big b small { font-size: 44px; color: var(--ink); }
#s4 .wch { position: absolute; left: 110px; right: 110px; top: 790px; height: 360px; display: flex; align-items: flex-end; gap: 26px; }
#s4 .wc { flex: 1; display: flex; flex-direction: column; align-items: center; }
#s4 .wc .b { width: 100%; border-radius: 12px; background: rgba(143,168,255,.45); transform-origin: bottom center; }
#s4 .wc.hi .b { background: var(--pru); }
#s4 .wc .n { font-size: 32px; font-weight: 800; margin-bottom: 6px; }
#s4 .wc.hi .n { color: var(--pru); }
#s4 .wc .m { margin-top: 10px; font-size: 28px; font-weight: 700; color: var(--muted); }
""", f"""
    <div class="kicker" id="s4-k">월세 · 보증금 3천 기준</div>
    <div class="title" id="s4-t"><span class="badge" style="background:var(--pru)">월세</span> <b>{S['wol']}건</b></div>
    <div class="big" id="s4-big"><small>보증금 / 월세 (만 원)</small><b>3,000 <small>/</small> {S['w3_med']}</b></div>
    <div class="wch">{wbars}</div>
    <div class="fine" style="top:1180px">월세 금액: 보증금 3,000만 원 신규 계약 {len(S['w3'])}건 ({min(S['w3'])}~{max(S['w3'])}만 원) 중간값</div>
""", f"""
      tl.fromTo(q('#s4-k'), {UP}, 0.0);
      tl.fromTo(q('#s4-t'), {UP}, 0.1);
      tl.fromTo(q('#s4-big'), {POP}, {at('s4', 1)});
""" + "".join(f"      tl.fromTo(q('#s4-w{i} .b'), {{ scaleY: 0 }}, {{ scaleY: 1, duration: 0.4, ease: 'power3.out' }}, {at('s4', 2) - 0.3 + i * 0.08:.2f});\n" for i in range(6)))

# ---------------- S5: outro ----------------
s5 = scene("s5", """
#s5 .logo { position: absolute; left: 50%; top: 250px; width: 440px; margin-left: -220px; border-radius: 44px; box-shadow: 0 24px 60px rgba(0,0,0,.5); }
#s5 .ask { position: absolute; left: 60px; right: 60px; top: 735px; text-align: center; font-size: 46px; font-weight: 800; color: var(--hill); }
#s5 .name { position: absolute; left: 60px; right: 60px; top: 810px; text-align: center; font-size: 76px; font-weight: 800; letter-spacing: -.02em; }
#s5 .tel { position: absolute; left: 60px; right: 60px; top: 905px; text-align: center; font-size: 112px; font-weight: 800; color: var(--gold); }
#s5 .note { position: absolute; left: 60px; right: 60px; top: 1290px; text-align: center; font-size: 26px; color: var(--muted); line-height: 1.5; }
""", """
    <img class="logo" id="s5-logo" src="assets/images/logo.png" alt="현대베스트부동산" />
    <div class="ask" id="s5-ask">힐스테이트운정 59B 매매 · 전월세 상담</div>
    <div class="name" id="s5-name">현대베스트부동산</div>
    <div class="tel" id="s5-tel">031-949-6649</div>
    <div class="note" id="s5-n">국토부 실거래 2026.6.1~11.27 계약 · 59B(전용 59.98㎡)<br/>시세 예측·투자 권유 아님</div>
""", """
      tl.fromTo(q('#s5-logo'), { opacity: 0, scale: 0.8 }, { opacity: 1, scale: 1, duration: 0.5, ease: 'back.out(1.8)' }, 0.0);
      tl.fromTo(q('#s5-ask'), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.4, ease: 'power3.out' }, 0.25);
      tl.fromTo(q('#s5-name'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.4, ease: 'power3.out' }, 0.4);
      tl.fromTo(q('#s5-tel'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.4, ease: 'power3.out' }, 0.55);
      tl.fromTo(q('#s5-tel'), { scale: 1 }, { scale: 1.06, duration: 0.3, yoyo: true, repeat: 1, ease: 'power2.out' }, 3.6);
      tl.fromTo(q('#s5-n'), { opacity: 0 }, { opacity: 1, duration: 0.4 }, 0.7);
""")


# ---------------- Captions ----------------
def cap_size(text, base=62, minimum=44, maxw=920):
    est = sum(0.28 if c == " " else 0.3 if c in ",." else 0.58 if c.isascii() else 1.0 for c in text)
    size = base
    while size > minimum and est * size > maxw:
        size -= 2
    return size


cap_divs, cap_js = [], []
last = order[-1]
for i, p in enumerate(PHR):
    if p["scene"] == last:
        continue
    plain = p["text"].replace("[[", "").replace("]]", "")
    html = re.sub(r"\[\[(.+?)\]\]", r"<b>\1</b>", p["text"])
    a = round(p["a"] - 0.05, 2)
    b = round(p["b"] + 0.12, 2)
    if i + 1 < len(PHR):
        b = min(b, round(PHR[i + 1]["a"] - 0.05, 2))
    cap_divs.append(f'    <div class="cg" id="cap-{i}"><span style="font-size:{cap_size(plain)}px">{html}</span></div>')
    cap_js.append(
        f"      tl.fromTo(q('#cap-{i}'), {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.14, ease: 'power2.out' }}, {a});\n"
        f"      tl.to(q('#cap-{i}'), {{ opacity: 0, duration: 0.08 }}, {round(b - 0.08, 2)});\n"
        f"      tl.set(q('#cap-{i}'), {{ opacity: 0, visibility: 'hidden' }}, {b});")
caps = scene("caps", """
#caps .cg { position: absolute; left: 0; right: 0; top: 1390px; text-align: center; opacity: 0; }
#caps .cg span { display: inline-block; padding: 12px 28px; border-radius: 18px; background: rgba(4,10,12,.72); font-weight: 700; color: #fff; letter-spacing: -.01em; }
#caps .cg b { color: #FFD43B; font-weight: 800; }
""", "\n".join(cap_divs), "\n".join(cap_js))

for name, html in [("s1", s1), ("s2", s2), ("s3", s3), ("s4", s4), ("s5", s5), ("caps", caps)]:
    (COMP / f"{name}.html").write_text(html, encoding="utf-8")

hosts = "\n".join(
    f'      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{a}" data-duration="{round(b - a, 2)}" data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:2"></div>'
    for cid, a, b in SCENES)
outro_start = START[last]
index = f"""<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/js/gsap.min.js"></script>
    <style>
      {FONT_FACE}
      :root {{ {PALETTE} }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: var(--bg); }}
      #root {{ width: 100%; height: 100%; position: relative; font-family: 'Pretendard', sans-serif; }}
      #bg {{ position: absolute; inset: 0; z-index: 0; background:
              radial-gradient(900px 700px at 15% 12%, rgba(63,208,176,.20), transparent 70%),
              radial-gradient(800px 800px at 90% 80%, rgba(242,193,78,.10), transparent 70%), var(--bg); }}
      #grid {{ position: absolute; inset: -80px; z-index: 1; opacity: .35;
              background-image: linear-gradient(rgba(255,255,255,.05) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,.05) 2px, transparent 2px);
              background-size: 80px 80px; }}
      #logo {{ position: absolute; right: 36px; top: 178px; width: 170px; height: auto; z-index: 6; border-radius: 22px; box-shadow: 0 10px 30px rgba(0,0,0,.45); }}
      #foot {{ position: absolute; left: 0; right: 0; bottom: 0; height: 120px; z-index: 6; background: rgba(4,10,12,.85); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; font-family: 'Pretendard', sans-serif; }}
      #foot b {{ color: #fff; font-size: 34px; font-weight: 800; }}
      #foot span {{ color: var(--muted); font-size: 24px; font-weight: 600; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
      <div id="bg"></div>
      <div id="grid"></div>
      <img id="logo" src="assets/images/logo.png" alt="현대베스트부동산 031-949-6649" />
      <div id="foot"><b>현대베스트부동산 031-949-6649</b><span>국토부 실거래 기준 · 시세 예측 아님</span></div>
{hosts}
      <div id="caps" data-composition-id="caps" data-composition-src="compositions/caps.html" data-start="0" data-duration="{TOTAL}" data-track-index="2" data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index:5"></div>
      <audio id="mix" src="assets/audio/mix.wav" data-start="0" data-duration="{TOTAL}" data-track-index="3"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.to(['#logo', '#foot'], {{ opacity: 0, duration: 0.3 }}, {outro_start - 0.15});
      tl.fromTo('#grid', {{ x: 0, y: 0 }}, {{ x: -80, y: -80, duration: {TOTAL}, ease: 'none' }}, 0);
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
(ROOT / "index.html").write_text(index, encoding="utf-8")
print("scenes:", SCENES)
