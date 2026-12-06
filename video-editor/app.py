"""영상 편집 앱: 브라우저 화면 + 내 컴퓨터에서 돌아가는 편집 서버.

실행: python app.py  → 브라우저가 자동으로 열린다.
"""
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from vedit import cuts as cutmod
from vedit import media, shorts as shortmod
from vedit.transcribe import transcribe

APP_DIR = Path(__file__).resolve().parent
WORK_ROOT = APP_DIR / "작업폴더"
FINAL_DIR_NAME = "완성본"
SHORTS_DIR_NAME = "쇼츠"
PORT = int(os.environ.get("VEDIT_PORT", "8765"))

app = Flask(__name__, static_folder=None)
JOBS = {}
LOCK = threading.Lock()


def new_job(name):
    jid = uuid.uuid4().hex[:10]
    work = WORK_ROOT / jid
    work.mkdir(parents=True, exist_ok=True)
    job = {"id": jid, "name": name, "work": work, "stage": "uploading", "progress": 0.0,
           "message": "파일 복사 중", "error": None, "cuts": [], "duration": 0,
           "shorts": [], "final_path": None, "short_paths": [], "preview": False}
    JOBS[jid] = job
    return job


def update(job, **kw):
    with LOCK:
        job.update(kw)


def public(job):
    keys = ["id", "name", "stage", "progress", "message", "error", "cuts", "duration",
            "shorts", "final_path", "short_paths", "preview", "final_duration",
            "has_video", "transcript"]
    return {k: job.get(k) for k in keys}


def worker(fn):
    def run(job, *a):
        try:
            fn(job, *a)
        except Exception as e:  # 화면에 사람이 읽을 수 있는 오류를 보여 준다
            traceback.print_exc()
            update(job, stage="error", error=str(e), message="오류가 났어요")
    return lambda job, *a: threading.Thread(target=run, args=(job, *a), daemon=True).start()


# ---------------- 1단계: 분석 ----------------

@worker
def analyze(job, model_name, min_silence):
    src = job["src"]
    info = media.probe(src)
    if not info["has_audio"]:
        raise RuntimeError("이 영상에는 소리가 없어서 받아쓸 수 없어요.")
    update(job, stage="analyzing", duration=info["duration"], has_video=info["has_video"],
           message="소리 없는 구간 찾는 중", progress=0.02)

    def make_preview():
        # 브라우저에서 어떤 형식이든 재생되도록 작은 미리보기 파일을 따로 만든다
        try:
            args = ["-i", str(src)]
            if info["has_video"]:
                args += ["-vf", "scale=-2:'min(540,ih)'", "-c:v", "libx264", "-preset",
                         "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p"]
            args += ["-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                     str(job["work"] / "preview.mp4")]
            media.run_ffmpeg(args)
            update(job, preview=True)
        except Exception:
            traceback.print_exc()

    pv = threading.Thread(target=make_preview, daemon=True)
    pv.start()

    silences = media.detect_silences(src, min_len=min_silence)
    update(job, message="말소리 받아쓰는 중 (처음 한 번은 받아쓰기 모델을 내려받아요)",
           progress=0.05)

    def prog(p):
        update(job, progress=0.05 + 0.9 * p,
               message=f"말소리 받아쓰는 중 {int(p * 100)}%")

    result = transcribe(src, model_name=model_name, on_progress=prog)
    words = result["words"]
    (job["work"] / "transcript.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    found = cutmod.find_cuts(words, silences, info["duration"])
    pv.join()
    update(job, words=words, cuts=found, stage="review", progress=1.0,
           transcript=result["segments"],
           message="자를 곳을 확인하고 '확인' 버튼을 눌러 주세요")


# ---------------- 1단계: 완성본 저장 ----------------

@worker
def render_final(job, enabled_ids):
    for c in job["cuts"]:
        c["enabled"] = c["id"] in enabled_ids
    keeps = cutmod.keep_segments(job["cuts"], job["duration"])
    out = media.unique_path(media.output_dir(FINAL_DIR_NAME),
                            Path(job["name"]).stem + "_완성본", ".mp4")
    update(job, stage="rendering", progress=0.0, message="완성본 만드는 중")
    total = cutmod.render_cut(job["src"], keeps, out, job["work"], job.get("has_video", True),
                              on_progress=lambda p: update(job, progress=p,
                                                           message=f"완성본 만드는 중 {int(p*100)}%"))
    final_words = cutmod.map_words(job["words"], keeps)
    update(job, final_path=str(out), final_duration=total, final_words=final_words,
           stage="shorts_analyzing", progress=0.0, message="쇼츠로 쓸 구간 고르는 중")

    picks = shortmod.pick_shorts(final_words, out, total)
    if not picks:
        update(job, stage="done", shorts=[],
               message="완성본을 저장했어요. 영상이 짧거나 말이 적어서 쇼츠 구간은 찾지 못했어요.")
        return
    update(job, shorts=picks, stage="shorts_review", progress=1.0,
           message="쇼츠 구간을 확인하고 '쇼츠 만들기'를 눌러 주세요")


# ---------------- 2단계: 쇼츠 ----------------

@worker
def render_shorts(job, chosen):
    folder = media.output_dir(SHORTS_DIR_NAME)
    stem = Path(job["name"]).stem
    paths = []
    update(job, stage="shorts_rendering", progress=0.0)
    for n, s in enumerate(chosen):
        out = media.unique_path(folder, f"{stem}_쇼츠{n + 1}", ".mp4")

        def prog(p, n=n):
            update(job, progress=(n + p) / len(chosen),
                   message=f"쇼츠 {n + 1}/{len(chosen)} 만드는 중 {int(p * 100)}%")

        shortmod.render_short(job["final_path"], job["final_words"], s, out, job["work"],
                              n + 1, on_progress=prog)
        paths.append(str(out))
        update(job, short_paths=list(paths))
    update(job, stage="done", progress=1.0, message="모두 끝났어요!")


# ---------------- 웹 화면 / API ----------------

@app.get("/")
def index():
    return send_from_directory(APP_DIR / "static", "index.html")


@app.put("/api/upload")
def upload():
    name = Path(request.args.get("name", "video.mp4")).name
    name = re.sub(r'[\\/:*?"<>|]', "_", name) or "video.mp4"
    model_name = request.args.get("model", "medium")
    if model_name not in ("small", "medium", "large-v3"):
        model_name = "medium"
    min_silence = min(3.0, max(0.3, float(request.args.get("silence", 0.6))))
    job = new_job(name)
    # 원본은 건드리지 않고, 작업 폴더에 복사본을 만든다
    src = job["work"] / ("source" + (Path(name).suffix.lower() or ".mp4"))
    with open(src, "wb") as f:
        while True:
            chunk = request.stream.read(4 * 1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
    job["src"] = src
    update(job, stage="analyzing", message="영상 확인 중")
    analyze(job, model_name, min_silence)
    return jsonify({"id": job["id"]})


def get_job(jid):
    job = JOBS.get(jid)
    if not job:
        abort(404)
    return job


@app.get("/api/job/<jid>")
def job_state(jid):
    return jsonify(public(get_job(jid)))


@app.post("/api/job/<jid>/render")
def job_render(jid):
    job = get_job(jid)
    if job["stage"] != "review":
        return jsonify({"error": "지금은 완성본을 만들 수 없어요"}), 409
    ids = set(request.json.get("enabled", []))
    render_final(job, ids)
    return jsonify({"ok": True})


@app.post("/api/job/<jid>/shorts")
def job_shorts(jid):
    job = get_job(jid)
    if job["stage"] != "shorts_review":
        return jsonify({"error": "지금은 쇼츠를 만들 수 없어요"}), 409
    chosen = []
    total = job.get("final_duration", 0)
    for s in request.json.get("shorts", []):
        start, end = max(0.0, float(s["start"])), min(total, float(s["end"]))
        if end - start >= 1:
            chosen.append({"start": start, "end": end})
    if not chosen:
        return jsonify({"error": "만들 쇼츠를 하나 이상 골라 주세요"}), 400
    render_shorts(job, chosen)
    return jsonify({"ok": True})


@app.get("/media/<jid>/<kind>")
def job_media(jid, kind):
    job = get_job(jid)
    if kind == "preview":
        p = job["work"] / "preview.mp4"
    elif kind == "final" and job.get("final_path"):
        p = Path(job["final_path"])
    elif kind.startswith("short") and kind[5:].isdigit():
        i = int(kind[5:])
        if i >= len(job["short_paths"]):
            abort(404)
        p = Path(job["short_paths"][i])
    else:
        abort(404)
    if not p.exists():
        abort(404)
    return send_file(p, mimetype="video/mp4", conditional=True)


@app.post("/api/open/<which>")
def open_dir(which):
    name = {"final": FINAL_DIR_NAME, "shorts": SHORTS_DIR_NAME}.get(which)
    if not name:
        abort(404)
    media.open_folder(media.output_dir(name))
    return jsonify({"ok": True})


def cleanup_old_work(days=7):
    """일주일 지난 작업용 복사본은 지운다 (원본·완성본·쇼츠는 그대로)."""
    if not WORK_ROOT.exists():
        return
    limit = time.time() - days * 86400
    for d in WORK_ROOT.iterdir():
        if d.is_dir() and d.stat().st_mtime < limit:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    cleanup_old_work()
    url = f"http://127.0.0.1:{PORT}"
    print(f"\n  영상 편집 앱이 켜졌어요: {url}\n  이 창을 닫으면 앱이 꺼져요.\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=PORT, threaded=True)
