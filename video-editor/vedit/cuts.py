"""1단계: 잘라 낼 곳 찾기 (무음, 다시 말한 부분, 말 더듬기, 머뭇거림)."""
import re
from difflib import SequenceMatcher

FILLERS = {"음", "어", "으", "흠", "엄", "에", "아", "음음", "어어", "으음", "음…", "어…"}

TYPE_LABEL = {
    "silence": "소리 없음",
    "retake": "다시 말함",
    "stutter": "말 더듬음",
    "filler": "머뭇거림",
}


def norm(text):
    return re.sub(r"[^0-9a-zA-Z가-힣]", "", text)


def _phrases(words, gap=0.35):
    """말 사이가 잠깐 끊기거나 문장부호가 나오면 한 덩어리로 끊는다."""
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and w["start"] - words[i - 1]["end"] >= gap:
            out.append(cur)
            cur = []
        cur.append(i)
        if re.search(r"[.?!,…]$", w["text"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _similar_start(a, b):
    """a(먼저 한 말)가 b(다시 한 말)의 앞부분과 비슷하면 True."""
    if len(a) < 3 or len(b) < 3:
        return a == b and len(a) >= 2
    head = b[: len(a) + 2]
    return SequenceMatcher(None, a, head).ratio() >= 0.75


def find_cuts(words, silences, duration, pad=0.12, min_silence_cut=0.35):
    cuts = []

    # 1) 소리 없는 구간 (말 앞뒤로 조금씩 여유를 남김)
    for s, e in silences:
        e = duration if e is None else e
        a = 0.0 if s <= 0.05 else s + pad
        b = duration if e >= duration - 0.05 else e - pad
        if b - a >= min_silence_cut:
            cuts.append({"start": a, "end": b, "type": "silence", "text": ""})

    texts = [norm(w["text"]) for w in words]

    # 2) 같은 말을 다시 한 부분: 앞 덩어리를 버리고 마지막에 한 말을 남긴다
    phrases = _phrases(words)
    ptext = ["".join(texts[i] for i in p) for p in phrases]
    i = 0
    while i < len(phrases):
        a = ptext[i]
        hit = None
        for j in range(i + 1, min(i + 5, len(phrases))):
            if words[phrases[j][0]]["start"] - words[phrases[i][-1]]["end"] > 15:
                break
            b = ptext[j]
            if j == i + 1:
                ok = _similar_start(a, b)
            else:
                # 사이에 "아 다시" 같은 짧은 말이 끼어 있을 때는 더 엄격하게 본다
                between = sum(len(ptext[k]) for k in range(i + 1, j))
                ok = between <= 12 and _similar_start(a, b) and len(a) >= 4
            if ok:
                hit = j
        if hit is not None:
            start = words[phrases[i][0]]["start"]
            end = words[phrases[hit][0]]["start"]
            spoken = " ".join(words[k]["text"] for p in phrases[i:hit] for k in p)
            cuts.append({"start": start, "end": end, "type": "retake", "text": spoken})
            i = hit
        else:
            i += 1

    # 3) 말 더듬기: "그 그 그러니까", "제가 제가"
    for k in range(len(words) - 1):
        a, b = texts[k], texts[k + 1]
        if not a or words[k + 1]["start"] - words[k]["end"] > 1.0:
            continue
        if a == b or (len(a) <= 2 and b.startswith(a) and len(b) > len(a)):
            cuts.append({"start": words[k]["start"], "end": words[k + 1]["start"],
                         "type": "stutter", "text": words[k]["text"]})

    # 4) 머뭇거림: 혼자 떨어져 있는 "음", "어"
    for k, w in enumerate(words):
        if texts[k] not in FILLERS and w["text"].strip(" ,.…") not in FILLERS:
            continue
        before = w["start"] - words[k - 1]["end"] if k else 1
        after = words[k + 1]["start"] - w["end"] if k + 1 < len(words) else 1
        if before >= 0.15 or after >= 0.15:
            cuts.append({"start": w["start"], "end": w["end"], "type": "filler",
                         "text": w["text"]})

    cuts = [c for c in cuts if c["end"] - c["start"] >= 0.08]
    cuts.sort(key=lambda c: (c["start"], c["end"]))
    for n, c in enumerate(cuts):
        c["id"] = n
        c["enabled"] = True
        c["label"] = TYPE_LABEL[c["type"]]
        c["start"] = round(c["start"], 3)
        c["end"] = round(c["end"], 3)
    return cuts


def keep_segments(cuts, duration, min_keep=0.08):
    """켜져 있는 자를 곳을 합쳐서, 남길 구간 목록을 만든다."""
    spans = sorted((c["start"], c["end"]) for c in cuts if c.get("enabled", True))
    merged = []
    for s, e in spans:
        s, e = max(0.0, s), min(duration, e)
        if e <= s:
            continue
        if merged and s <= merged[-1][1] + 0.02:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    keeps, t = [], 0.0
    for s, e in merged:
        if s - t >= min_keep:
            keeps.append((t, s))
        t = max(t, e)
    if duration - t >= min_keep:
        keeps.append((t, duration))
    return keeps


def map_words(words, keeps, min_overlap=0.06):
    """원본 시간의 단어들을 완성본 시간으로 옮긴다. 남은 부분이 거의 없는 단어는 빠진다."""
    import bisect
    offsets, offset = [], 0.0
    for s, e in keeps:
        offsets.append(offset)
        offset += e - s
    ends = [e for _, e in keeps]
    out = []
    for w in words:
        k = bisect.bisect_right(ends, w["start"])
        first = last = None
        kept = 0.0
        while k < len(keeps) and keeps[k][0] < w["end"]:
            s, e = keeps[k]
            ov = min(e, w["end"]) - max(s, w["start"])
            if ov > 0:
                kept += ov
                if first is None:
                    first = offsets[k] + max(w["start"], s) - s
                last = offsets[k] + min(w["end"], e) - s
            k += 1
        if first is not None and kept >= min(min_overlap, (w["end"] - w["start"]) * 0.5):
            out.append({"start": round(first, 3), "end": round(max(last, first + 0.05), 3),
                        "text": w["text"]})
    return out


def render_cut(src, keeps, out_path, workdir, has_video=True, on_progress=None):
    """남길 구간만 이어 붙여 새 파일로 저장한다. src는 작업용 복사본이다."""
    from .media import run_ffmpeg, filter_script_args
    n = len(keeps)
    if n == 0:
        raise RuntimeError("남길 구간이 없습니다. 자를 곳을 몇 개 꺼 주세요.")
    lines = []
    if has_video:
        lines.append(f"[0:v]split={n}" + "".join(f"[vs{i}]" for i in range(n)) + ";")
    lines.append(f"[0:a]asplit={n}" + "".join(f"[as{i}]" for i in range(n)) + ";")
    concat_in = ""
    for i, (s, e) in enumerate(keeps):
        d = e - s
        fade = min(0.01, d / 4)
        if has_video:
            lines.append(f"[vs{i}]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}];")
        lines.append(
            f"[as{i}]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d={fade:.3f},afade=t=out:st={d - fade:.3f}:d={fade:.3f}[a{i}];")
        concat_in += (f"[v{i}]" if has_video else "") + f"[a{i}]"
    v = 1 if has_video else 0
    lines.append(f"{concat_in}concat=n={n}:v={v}:a=1" + ("[v]" if has_video else "") + "[a]")
    script = workdir / "cut_filter.txt"
    script.write_text("\n".join(lines), encoding="utf-8")
    total = sum(e - s for s, e in keeps)
    args = ["-i", str(src)] + filter_script_args(script.name)
    if has_video:
        args += ["-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-pix_fmt", "yuv420p"]
    args += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
             str(out_path)]
    run_ffmpeg(args, cwd=str(workdir), total=total, on_progress=on_progress)
    return total
