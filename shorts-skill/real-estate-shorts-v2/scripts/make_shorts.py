#!/usr/bin/env python3
"""부동산 쇼츠 조립기 v2: scenes.json -> 1080x1920 30fps MP4.

v1과 같은 scenes.json 을 그대로 읽고, 아래가 추가됐다.
- 장면에 사진 대신 짧은 영상(mp4/mov)을 쓸 수 있다: "video": "clip/01.mp4", "start": 2.0
- 첫 장면 숫자 강조: "hook": {"big": "-2,000만", "small": "34평 실거래"}
- 하단 사무소 정보는 한 줄짜리 얇은 띠(footer 첫 줄만). 나머지 법정 표시사항은 마지막 안내 장면에.
- 마지막 안내 장면: {"end_card": true} -> 사무소 정보 + 매물 표시사항 + 문의 코드 + 다음 영상 안내
- 시리즈 표시: 전체 설정 "series": "운정 실거래 브리핑 #12" (왼쪽 위 작은 꼬리표)
- 자막 위치 조정: 장면별 "caption_y" (기본 1080, 화면 위에서부터 px)

사용: python make_shorts.py 프로젝트폴더 [--font 경로] [--bold-font 경로] [--only 장면번호...]
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS)]
AENC = ["-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2"]
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

# 쇼츠/릴스 화면에서 가려지는 곳: 아래 약 25%(제목·채널명), 오른쪽 약 140px(좋아요 버튼)
SAFE_BOTTOM = H - 480
FOOTER_Y = SAFE_BOTTOM - 80

FONT_CANDIDATES = {
    "regular": ["C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
                "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"],
    "bold": ["C:/Windows/Fonts/malgunbd.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
             "/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf",
             "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"],
}


def find_font(kind, override):
    if override:
        return override
    for p in FONT_CANDIDATES[kind]:
        if Path(p).exists():
            return p
    sys.exit("한글 폰트를 찾지 못했습니다. --font / --bold-font 로 지정하세요.")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg 오류:\n" + r.stderr[-2000:])


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return float(out.strip())


def wrap(draw, text, font, max_w):
    # "6억 6,600만원" 처럼 금액 중간에서 줄이 바뀌지 않게 붙여 둔다
    text = re.sub(r"(\d억) (\d)", "\\1\u00a0\\2", text)
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if draw.textlength(test, font=font) <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def text_block(draw, lines, font, cx, y, fill, stroke, stroke_w, gap=1.25):
    lh = int(font.size * gap)
    for i, ln in enumerate(lines):
        draw.text((cx, y + i * lh), ln, font=font, fill=fill, anchor="ma",
                  stroke_width=stroke_w, stroke_fill=stroke)
    return y + len(lines) * lh


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def draw_end_card(d, cfg, scene, fonts):
    """마지막 안내 장면: 사무소 정보 + 매물 표시사항 + 문의 코드 + 다음 영상."""
    reg, bold = fonts
    accent = cfg.get("accent", "#B3202A")
    office = cfg.get("office", {})
    footer = cfg.get("footer", [])
    y = 170
    f_t = ImageFont.truetype(bold, 74)
    f_m = ImageFont.truetype(bold, 46)
    f_s = ImageFont.truetype(reg, 34)
    title = scene.get("title", office.get("name") or (footer[0] if footer else ""))
    y = text_block(d, wrap(d, title, f_t, W - 160), f_t, W // 2, y, "white", accent, 6, 1.15)
    if office.get("phone"):
        d.rounded_rectangle([140, y + 20, W - 140, y + 130], 24, fill=accent)
        d.text((W // 2, y + 42), office["phone"], font=f_m, fill="white", anchor="ma")
        y += 160
    info = []
    for k in ("address", "reg_no", "broker"):
        if office.get(k):
            info.append(office[k])
    if not office:
        info = footer[1:]
    y = text_block(d, info, f_s, W // 2, y + 10, (235, 235, 235), "black", 2, 1.4)
    legal = scene.get("legal", cfg.get("legal", []))
    if legal:
        y += 24
        d.line([(160, y), (W - 160, y)], fill=(255, 255, 255, 120), width=2)
        y = text_block(d, legal, ImageFont.truetype(reg, 30), W // 2, y + 22,
                       (220, 220, 220), "black", 2, 1.35)
    code = scene.get("code", cfg.get("code"))
    if code:
        y += 30
        msg = f"전화 주실 때 \"영상 보고 연락했어요 ({code})\" 라고 말씀해 주세요"
        y = text_block(d, wrap(d, msg, f_s, W - 200), f_s, W // 2, y, (255, 230, 150), "black", 2, 1.35)
    nxt = scene.get("next", cfg.get("next"))
    if nxt and y < SAFE_BOTTOM - 140:
        d.rounded_rectangle([120, SAFE_BOTTOM - 130, W - 120, SAFE_BOTTOM - 30], 20,
                            outline="white", width=3)
        d.text((W // 2, SAFE_BOTTOM - 105), f"다음 영상 ▶ {nxt}", font=ImageFont.truetype(bold, 38),
               fill="white", anchor="ma")


def make_overlay(scene, cfg, fonts, out):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    reg, bold = fonts
    accent = cfg.get("accent", "#B3202A")

    if scene.get("end_card"):
        draw_end_card(d, cfg, scene, fonts)
        img.save(out)
        return

    if scene.get("hook"):
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, 170))  # 뒤 화면을 어둡게 해서 숫자만 보이게

    # 시리즈 꼬리표
    if cfg.get("series"):
        f_se = ImageFont.truetype(bold, 32)
        tw = d.textlength(cfg["series"], font=f_se)
        d.rounded_rectangle([40, 70, 40 + tw + 36, 122], 12, fill=accent)
        d.text((58, 78), cfg["series"], font=f_se, fill="white")

    # 첫 장면 숫자 강조
    hook = scene.get("hook")
    if hook:
        f_big = ImageFont.truetype(bold, int(hook.get("size", 170)))
        f_small = ImageFont.truetype(bold, 58)
        y = int(hook.get("y", 480))
        if hook.get("small"):
            y = text_block(d, wrap(d, hook["small"], f_small, W - 140), f_small, W // 2, y,
                           "white", "black", 6, 1.2) + 10
        big = hook["big"]
        bw = d.textlength(big, font=f_big)
        bh = int(f_big.size * 1.2)
        d.rounded_rectangle([W / 2 - bw / 2 - 40, y, W / 2 + bw / 2 + 40, y + bh], 28,
                            fill=hook.get("color", accent))
        d.text((W // 2, y + int(f_big.size * 0.08)), big, font=f_big, fill="white", anchor="ma")
        if hook.get("note"):
            f_n = ImageFont.truetype(reg, 40)
            text_block(d, wrap(d, hook["note"], f_n, W - 160), f_n, W // 2, y + bh + 24,
                       "white", "black", 4)

    # 상단 제목 카드 (v1 호환)
    tc = scene.get("title_card")
    if tc:
        f_title = ImageFont.truetype(bold, 92)
        f_sub = ImageFont.truetype(reg, 44)
        y = 170
        y = text_block(d, wrap(d, tc["title"], f_title, W - 120), f_title, W // 2, y,
                       accent, "white", 7, 1.15)
        if tc.get("sub"):
            d.line([(W // 2 - 300, y + 14), (W // 2 + 300, y + 14)], fill="white", width=3)
            text_block(d, wrap(d, tc["sub"], f_sub, W - 160), f_sub, W // 2, y + 36,
                       "white", "black", 3)

    # 지도 라벨
    f_lab = ImageFont.truetype(bold, 40)
    for lab in scene.get("labels", []):
        tw = d.textlength(lab["text"], font=f_lab)
        x, y = lab["x"], lab["y"]
        d.rounded_rectangle([x - tw / 2 - 18, y - 10, x + tw / 2 + 18, y + 58], 8,
                            fill=accent, outline="white", width=3)
        d.text((x, y), lab["text"], font=f_lab, fill="white", anchor="ma")

    # 자막 (오른쪽 버튼 자리를 피해 폭을 좁게)
    cap = scene.get("caption", scene.get("narration", ""))
    if cap:
        f_cap = ImageFont.truetype(bold, int(scene.get("caption_size", 64)))
        lines = wrap(d, cap, f_cap, W - 260)
        y0 = int(scene.get("caption_y", 1080))
        text_block(d, lines, f_cap, W // 2 - 30, y0, "white", "black", 8)

    # AI 이미지 표기
    if scene.get("ai"):
        f_ai = ImageFont.truetype(reg, 30)
        d.text((W - 40, 140), "AI 생성 이미지 · 실제와 다를 수 있음", font=f_ai,
               fill=(255, 255, 255, 230), anchor="ra", stroke_width=2, stroke_fill="black")
    if scene.get("note"):
        f_no = ImageFont.truetype(reg, 28)
        d.text((W // 2, FOOTER_Y - 50), scene["note"], font=f_no, fill=(230, 230, 230),
               anchor="ma", stroke_width=2, stroke_fill="black")

    # 얇은 사무소 띠 (한 줄)
    footer = cfg.get("footer")
    if footer:
        f_ft = ImageFont.truetype(bold, 34)
        d.rectangle([0, FOOTER_Y, W, FOOTER_Y + 62], fill=(0, 0, 0, 150))
        d.text((W // 2, FOOTER_Y + 12), footer[0], font=f_ft, fill="white", anchor="ma")
    img.save(out)


def prepare_still(src, out):
    im = Image.open(src).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H)).resize((W * 2, H * 2), Image.LANCZOS)
    im.save(out, quality=95)


def render_scene(i, scene, cfg, proj, fonts, tmp):
    audio = proj / scene["audio"] if scene.get("audio") else None
    if audio and not audio.exists():
        sys.exit(f"음성 없음: {audio} (tts.py 를 먼저 실행하세요)")
    dur = (duration(audio) + 0.35) if audio else float(scene.get("seconds", 3.5))
    frames = int(round(dur * FPS))

    ov = tmp / f"ov{i:02d}.png"
    make_overlay(scene, cfg, fonts, ov)

    src_name = scene.get("video") or scene.get("image")
    if scene.get("end_card") and not src_name:
        bg = Image.new("RGB", (W, H), hex_rgb(cfg.get("end_bg", "#111418")))
        base = tmp / f"base{i:02d}.jpg"
        bg.save(base, quality=95)
        src, is_video = base, False
        scene = {**scene, "zoom": 1.0}
    else:
        src = proj / src_name
        if not src.exists():
            sys.exit(f"파일 없음: {src}")
        is_video = src.suffix.lower() in VIDEO_EXT

    if is_video:
        start = float(scene.get("start", 0))
        inp = ["-stream_loop", "-1", "-ss", f"{start:.2f}", "-i", str(src)]
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"fps={FPS},setsar=1,format=rgba[bg];[bg][1:v]overlay=0:0,format=yuv420p")
    else:
        base = tmp / f"base{i:02d}.jpg"
        if not scene.get("end_card"):
            prepare_still(src, base)
        inp = ["-i", str(base)]
        zoom_to = float(scene.get("zoom", 1.08))
        move = scene.get("move", "center")
        yexpr = {"center": "ih/2-(ih/zoom/2)", "up": f"(ih-ih/zoom)*(1-on/{frames})",
                 "down": f"(ih-ih/zoom)*on/{frames}"}[move]
        zexpr = f"1+({zoom_to}-1)*on/{frames}"
        vf = (f"[0:v]zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='{yexpr}':d={frames}:s={W}x{H}:fps={FPS},"
              f"format=rgba[bg];[bg][1:v]overlay=0:0,format=yuv420p")
    if scene.get("fade_in", i > 0):
        vf += ",fade=t=in:st=0:d=0.2"
    vf += "[v]"

    out_tmp = tmp / f"scene{i:02d}.part.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", *inp, "-i", str(ov)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-filter_complex", vf + f";[2:a]apad,atrim=0:{dur:.3f}[a]",
            "-map", "[v]", "-map", "[a]", "-frames:v", str(frames), *ENC, *AENC, str(out_tmp)]
    run(cmd)
    final = tmp / f"scene{i:02d}.mp4"
    out_tmp.replace(final)
    return final, dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--font")
    ap.add_argument("--bold-font")
    ap.add_argument("--only", type=int, nargs="*", help="이 장면 번호만 다시 렌더 (1부터)")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg 가 설치되어 있지 않습니다. (윈도우: winget install Gyan.FFmpeg)")
    proj = Path(a.project).resolve()
    cfg = json.loads((proj / "scenes.json").read_text(encoding="utf-8"))
    fonts = (find_font("regular", a.font), find_font("bold", a.bold_font))
    tmp = proj / "build"
    tmp.mkdir(exist_ok=True)

    parts, total = [], 0.0
    for i, sc in enumerate(cfg["scenes"]):
        f = tmp / f"scene{i:02d}.mp4"
        if a.only and (i + 1) not in a.only and f.exists():
            parts.append(f); total += duration(f); continue
        f, dur = render_scene(i, sc, cfg, proj, fonts, tmp)
        parts.append(f); total += dur
        print(f"  장면 {i+1}/{len(cfg['scenes'])} 완료 ({dur:.1f}초)")

    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    joined = tmp / "joined.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])

    out = proj / cfg.get("output", "shorts.mp4")
    bgm = cfg.get("bgm")
    if bgm and (proj / bgm).exists():
        vol = cfg.get("bgm_volume", 0.12)
        run(["ffmpeg", "-y", "-v", "error", "-i", str(joined), "-stream_loop", "-1", "-i", str(proj / bgm),
             "-filter_complex", f"[1:a]volume={vol},afade=t=out:st={max(total-1.5,0):.2f}:d=1.5[b];"
             f"[0:a][b]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", *AENC, str(out)])
    else:
        shutil.copy(joined, out)
    print(f"완성: {out}  ({total:.1f}초)")
    if total > 35:
        print("  참고: 35초가 넘습니다. 쇼츠는 20~30초가 가장 좋습니다.")


if __name__ == "__main__":
    main()
