"""나만의 쇼츠 편집기 - plan.json을 읽어 세로 1080x1920 mp4를 만든다.

사용법:
    python editor.py plan.json          # out/ 폴더에 영상 생성
    python editor.py plan.json --force  # 캐시 무시하고 전부 다시 렌더

plan.json 예시:
{
  "title": "영상 제목",
  "voice": "ko-KR-InJoonNeural",          (생략 가능)
  "cuts": [
    {"media": "img/a.jpg", "caption": "화면 자막", "narration": "읽어 줄 문장"},
    {"media": "clip/b.mp4", "caption": "...", "narration": "..."},
    {"media": "#1e3a8a",   "caption": "...", "narration": "..."}   <- 단색 배경
  ]
}
media 경로는 plan.json이 있는 폴더 기준이다.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30
VOICE = "ko-KR-InJoonNeural"
PAD_SEC = 0.35          # 나레이션 뒤 여유
FONT_SIZE = 84
CAPTION_BOTTOM = 330    # 자막 아래 끝이 화면 바닥에서 떨어진 거리(px)
RENDER_VERSION = "1"    # 렌더 방식이 바뀌면 올려서 캐시를 무효화

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/malgunbd.ttf", 0),
    ("C:/Windows/Fonts/malgun.ttf", 0),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 6),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 1),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"[오류] 명령 실패: {' '.join(map(str, cmd))}\n{r.stderr[-1500:]}")
    return r.stdout


def duration_of(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def load_font():
    for path, idx in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, FONT_SIZE, index=idx)
    sys.exit("[오류] 한글 글꼴을 찾지 못했어요. editor.py의 FONT_CANDIDATES에 글꼴 경로를 넣어 주세요.")


def wrap(text, font, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if font.getlength(test) <= max_w:
                cur = test
                continue
            if cur:
                lines.append(cur)
            cur = ""
            for ch in word:  # 한 단어가 너무 길면 글자 단위로 자른다
                if font.getlength(cur + ch) > max_w and cur:
                    lines.append(cur)
                    cur = ""
                cur += ch
        lines.append(cur)
    return [l for l in lines if l]


def caption_png(text, path, font):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if text.strip():
        d = ImageDraw.Draw(img)
        lines = wrap(text, font, W - 160)
        line_h = int(FONT_SIZE * 1.3)
        y = H - CAPTION_BOTTOM - line_h * len(lines)
        # 읽기 쉽게 반투명 띠
        d.rounded_rectangle([40, y - 30, W - 40, H - CAPTION_BOTTOM + 20], 28, fill=(0, 0, 0, 120))
        for line in lines:
            x = (W - font.getlength(line)) / 2
            d.text((x, y), line, font=font, fill="white", stroke_width=6, stroke_fill="black")
            y += line_h
    img.save(path)


async def _tts(text, voice, path):
    import edge_tts
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    await edge_tts.Communicate(text, voice, proxy=proxy).save(str(path))


def narration(text, voice, path):
    if not text.strip():  # 나레이션 없는 컷은 2초 무음
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "2", str(path)])
        return
    asyncio.run(_tts(text, voice, path))


def media_input(media, base, dur):
    """ffmpeg 입력 인자와 '1080x1920으로 꽉 채우기' 필터를 돌려준다."""
    fill = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", media):
        color = "0x" + media.lstrip("#")
        return ["-f", "lavfi", "-i", f"color=c={color}:s={W}x{H}:r={FPS}:d={dur:.3f}"], "setsar=1"
    p = (base / media).resolve()
    if not p.exists():
        sys.exit(f"[오류] 파일이 없어요: {p}")
    ext = p.suffix.lower()
    if ext in IMAGE_EXT:
        return ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(p)], fill
    if ext in VIDEO_EXT:  # 짧으면 반복, 길면 잘라 쓴다. 원래 소리는 뺀다.
        return ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", str(p)], fill
    sys.exit(f"[오류] 모르는 파일 형식이에요: {p.name}")


def cut_key(cut, base, voice):
    media = cut.get("media", "")
    stamp = ""
    p = base / media
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", media) and p.exists():
        st = p.stat()
        stamp = f"{st.st_size}:{st.st_mtime_ns}"
    raw = json.dumps([RENDER_VERSION, media, stamp, cut.get("caption", ""),
                      cut.get("narration", ""), voice], ensure_ascii=False)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def render_cut(i, cut, base, voice, cache, font):
    key = cut_key(cut, base, voice)
    out = cache / f"cut{i:02d}_{key}.mp4"
    if out.exists():
        print(f"  컷 {i}: 바뀐 것 없음 → 건너뜀")
        return out, duration_of(out)
    print(f"  컷 {i}: 렌더 중…")
    voice_mp3 = cache / f"cut{i:02d}_{key}.mp3"
    cap_png = cache / f"cut{i:02d}_{key}.png"
    narration(cut.get("narration", ""), voice, voice_mp3)
    dur = duration_of(voice_mp3) + PAD_SEC
    caption_png(cut.get("caption", ""), cap_png, font)
    inp, vf = media_input(cut.get("media", "#000000"), base, dur)
    run(["ffmpeg", "-y", *inp, "-i", str(cap_png), "-i", str(voice_mp3),
         "-filter_complex", f"[0:v]{vf}[bg];[bg][1:v]overlay=0:0,format=yuv420p[v];"
                            f"[2:a]apad,aresample=44100[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "160k", "-ac", "2", str(out)])
    for f in cache.glob(f"cut{i:02d}_*"):  # 이 자리의 예전 버전 정리
        if key not in f.name:
            f.unlink()
    return out, duration_of(out)


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def safe_name(title):
    return re.sub(r'[\\/:*?"<>|]+', "_", title).strip() or "shorts"


def main():
    ap = argparse.ArgumentParser(description="plan.json → 세로 쇼츠 mp4")
    ap.add_argument("plan", nargs="?", default="plan.json")
    ap.add_argument("--out", default="out")
    ap.add_argument("--force", action="store_true", help="캐시 무시하고 전부 다시 렌더")
    a = ap.parse_args()

    plan_path = Path(a.plan).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    base = plan_path.parent
    voice = plan.get("voice", VOICE)
    cuts = plan.get("cuts", [])
    if not cuts:
        sys.exit("[오류] plan.json에 cuts가 비어 있어요.")

    out_dir = Path(a.out).resolve()
    cache = out_dir / ".cache" / safe_name(plan.get("title", "shorts"))
    cache.mkdir(parents=True, exist_ok=True)
    if a.force:
        for f in cache.glob("cut*"):
            f.unlink()

    font = load_font()
    print(f"[시작] {plan.get('title', '')} — 컷 {len(cuts)}개")
    parts, t, srt = [], 0.0, []
    for i, cut in enumerate(cuts, 1):
        path, dur = render_cut(i, cut, base, voice, cache, font)
        parts.append(path)
        if cut.get("caption", "").strip():
            srt.append(f"{len(srt) + 1}\n{srt_time(t)} --> {srt_time(t + dur)}\n{cut['caption']}\n")
        t += dur

    lst = cache / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    name = safe_name(plan.get("title", "shorts"))
    final = out_dir / f"{name}.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", "-movflags", "+faststart", str(final)])
    (out_dir / f"{name}.srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"[완료] {final}  ({duration_of(final):.1f}초)")


if __name__ == "__main__":
    main()
