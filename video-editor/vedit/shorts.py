"""2단계: 완성본에서 쇼츠 구간 3개 고르기, 세로로 자르고 자막 입히기."""
import re
import shutil
from pathlib import Path

HOOK_WORDS = [
    "비밀", "꿀팁", "팁", "이유", "진짜", "절대", "실수", "방법", "처음", "최고", "최악",
    "놀라", "중요", "핵심", "충격", "반전", "사실", "몰랐", "꼭", "무조건", "바로", "정답",
    "문제", "결과", "차이", "추천", "후회", "망했", "대박", "공개", "알려", "조심", "주의",
]
END_RE = re.compile(r"[.?!…]$|(요|다|죠|까|네|니다|어요|아요|세요)[.?!]?$")


def sentences(words, pause=0.7):
    """단어들을 문장 단위로 묶는다 (문장부호, 문장 끝 말투, 긴 쉼 기준)."""
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and w["start"] - words[i - 1]["end"] >= pause:
            out.append(cur)
            cur = []
        cur.append(w)
        gap_after = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 9
        if re.search(r"[.?!…]$", w["text"]) or (
                gap_after >= 0.3 and re.search(r"(요|다|죠|까)$", w["text"])):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"start": s[0]["start"], "end": s[-1]["end"], "words": s,
             "text": " ".join(w["text"] for w in s)} for s in out]


def _loudness(path, duration):
    """1초 단위 소리 크기(0~1 범위로 맞춤). 실패하면 None."""
    try:
        import numpy as np
        from .media import load_audio
        audio = load_audio(path)
        n = int(len(audio) // 16000)
        if n == 0:
            return None
        rms = np.sqrt((audio[: n * 16000].reshape(n, 16000) ** 2).mean(axis=1) + 1e-9)
        db = 20 * np.log10(rms)
        lo, hi = np.percentile(db, 10), np.percentile(db, 95)
        return np.clip((db - lo) / max(hi - lo, 1e-6), 0, 1)
    except Exception:
        return None


def pick_shorts(words, media_path, duration, count=3, min_len=30, max_len=60):
    sents = sentences(words)
    if not sents:
        return []
    loud = _loudness(media_path, duration)
    avg_loud = float(loud.mean()) if loud is not None and len(loud) else None
    all_chars = sum(len(w["text"]) for w in words)
    avg_rate = all_chars / max(1.0, sum(s["end"] - s["start"] for s in sents))

    cands = []
    for i in range(len(sents)):
        start = max(0.0, sents[i]["start"] - 0.15)
        for j in range(i, len(sents)):
            end = min(duration, sents[j]["end"] + 0.35)
            length = end - start
            if length > max_len:
                break
            if length < min_len:
                continue
            cands.append(_score(sents, i, j, start, end, loud, avg_loud, avg_rate))

    # 영상이 너무 짧으면 가능한 만큼만
    if not cands and duration >= 15:
        end = min(duration, max_len)
        j = max(k for k, s in enumerate(sents) if s["start"] < end)
        cands.append(_score(sents, 0, j, 0.0, min(end, sents[j]["end"] + 0.35),
                            loud, avg_loud, avg_rate))

    chosen = _best_set(cands, count)
    for n, c in enumerate(chosen):
        c["id"] = n
        c["enabled"] = True
        c["start"] = round(c["start"], 2)
        c["end"] = round(c["end"], 2)
    return chosen


def _best_set(cands, count):
    """서로 겹치지 않는 구간 count개의 점수 합이 가장 크게 고른다. 안 되면 가능한 만큼."""
    import bisect
    cands = sorted(cands, key=lambda c: c["end"])
    ends = [c["end"] for c in cands]
    n = len(cands)
    NEG = float("-inf")
    # best[i][k]: 앞에서 i개 후보까지 보고 k개를 골랐을 때 최고 점수
    best = [[NEG] * (count + 1) for _ in range(n + 1)]
    take = [[False] * (count + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        best[i][0] = 0.0
    prev = [bisect.bisect_right(ends, c["start"] + 1e-6) for c in cands]
    for i in range(1, n + 1):
        c = cands[i - 1]
        for k in range(1, count + 1):
            skip = best[i - 1][k]
            use = best[prev[i - 1]][k - 1] + c["score"] if best[prev[i - 1]][k - 1] > NEG else NEG
            if use > skip:
                best[i][k], take[i][k] = use, True
            else:
                best[i][k] = skip
    k = max((k for k in range(count + 1) if best[n][k] > NEG), default=0)
    chosen, i = [], n
    while k > 0 and i > 0:
        if take[i][k]:
            chosen.append(cands[i - 1])
            i, k = prev[i - 1], k - 1
        else:
            i -= 1
    return sorted(chosen, key=lambda c: c["start"])


def _score(sents, i, j, start, end, loud, avg_loud, avg_rate):
    first = sents[i]["text"]
    body = " ".join(s["text"] for s in sents[i:j + 1])
    last = sents[j]["text"]
    length = end - start
    score, reasons = 0.0, []

    if "?" in first or re.search(r"(나요|까요|을까|ㄹ까|는지|왜|어떻게|뭘까|무엇)", first):
        score += 3
        reasons.append("질문으로 시작해서 첫 3초에 궁금증을 만들어요")
    hooks = [h for h in HOOK_WORDS if h in first]
    if hooks:
        score += 2 + 0.5 * min(len(hooks), 3)
        reasons.append(f"첫 문장에 눈길을 끄는 말('{hooks[0]}')이 있어요")
    body_hooks = {h for h in HOOK_WORDS if h in body} - set(hooks)
    if len(body_hooks) >= 2:
        score += min(len(body_hooks), 5) * 0.4
        reasons.append("중간에도 핵심 단어(" + ", ".join(sorted(body_hooks)[:3]) + ")가 이어져요")
    if re.search(r"\d|첫째|둘째|셋째|첫 번째|두 번째|세 가지|두 가지|가지", body):
        score += 1.2
        reasons.append("숫자나 목록이 있어 정보가 정리돼 보여요")
    if END_RE.search(last.strip()):
        score += 2
        reasons.append("말이 문장 끝에서 깔끔하게 끝나요")
    else:
        score -= 1.5

    chars = sum(len(w["text"]) for s in sents[i:j + 1] for w in s["words"])
    talk = sum(s["end"] - s["start"] for s in sents[i:j + 1])
    rate = chars / max(talk, 1)
    if rate > avg_rate * 1.1:
        score += 1.5
        reasons.append("평소보다 말에 속도감이 있어요")
    fill = talk / length
    score += 2 * fill
    if fill > 0.85:
        reasons.append("쉬는 틈 없이 말이 꽉 차 있어요")

    if loud is not None and avg_loud:
        seg = loud[int(start): max(int(start) + 1, int(end))]
        if len(seg):
            ratio = float(seg.mean()) / avg_loud
            score += 3 * (ratio - 1)
            if ratio > 1.08:
                reasons.append("목소리에 힘이 들어간 구간이에요")

    score -= abs(length - 45) / 15  # 45초 안팎을 가장 선호
    if not reasons:
        reasons.append("한 주제를 처음부터 끝까지 이야기하는 구간이에요")

    title = first if len(first) <= 40 else first[:38] + "…"
    return {"start": start, "end": end, "score": round(score, 2), "reasons": reasons,
            "title": title, "text": body}


# ---------- 자막 ----------

def _ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _ass_escape(text):
    return text.replace("\\", "＼").replace("{", "(").replace("}", ")").replace("\n", " ")


def subtitle_lines(words, start, end, max_chars=14, max_dur=2.8):
    """쇼츠 구간 안의 단어들을 짧은 자막 줄로 묶는다 (시간은 쇼츠 기준)."""
    ws = [w for w in words if start <= (w["start"] + w["end"]) / 2 <= end]
    lines, cur = [], []

    def flush():
        if cur:
            lines.append({"start": max(0.0, cur[0]["start"] - start),
                          "end": min(end, cur[-1]["end"]) - start,
                          "text": " ".join(w["text"] for w in cur)})
            cur.clear()

    for i, w in enumerate(ws):
        if cur:
            text_len = len(" ".join(x["text"] for x in cur + [w]))
            gap = w["start"] - cur[-1]["end"]
            if text_len > max_chars or gap > 0.6 or w["end"] - cur[0]["start"] > max_dur:
                flush()
        cur.append(w)
        if re.search(r"[.?!,…]$", w["text"]):
            flush()
    flush()
    # 줄 사이 빈틈이 짧으면 이어서 보여 줘서 깜빡임을 줄인다
    for a, b in zip(lines, lines[1:]):
        if 0 < b["start"] - a["end"] < 0.4:
            a["end"] = b["start"]
    for ln in lines:
        ln["text"] = re.sub(r"[,.]$", "", ln["text"]).strip()
    return [ln for ln in lines if ln["text"] and ln["end"] > ln["start"]]


def write_ass(lines, path, font_name):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body = "".join(
        f"Dialogue: 0,{_ass_time(l['start'])},{_ass_time(l['end'])},Default,,0,0,0,,"
        f"{_ass_escape(l['text'])}\n" for l in lines)
    Path(path).write_text(head + body, encoding="utf-8")


def render_short(src, words, short, out_path, workdir, index, on_progress=None):
    """세로 9:16 (1080x1920)로 가운데를 잘라 내고 자막을 입힌다."""
    from .media import korean_font, run_ffmpeg
    workdir = Path(workdir)
    fonts = workdir / "fonts"
    fonts.mkdir(exist_ok=True)
    font_path, font_name = korean_font()
    if font_path and not (fonts / Path(font_path).name).exists():
        shutil.copy(font_path, fonts / Path(font_path).name)

    start, end = float(short["start"]), float(short["end"])
    ass_name = f"short_{index}.ass"
    write_ass(subtitle_lines(words, start, end), workdir / ass_name, font_name)

    crop = ("crop=w='trunc(min(iw,ih*9/16)/2)*2':h='trunc(min(ih,iw*16/9)/2)*2',"
            "scale=1080:1920,setsar=1,"
            f"subtitles={ass_name}:fontsdir=fonts")
    args = ["-ss", f"{start:.3f}", "-i", str(src), "-t", f"{end - start:.3f}",
            "-vf", crop, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out_path)]
    run_ffmpeg(args, cwd=str(workdir), total=end - start, on_progress=on_progress)
