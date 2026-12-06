"""ffmpeg 호출, 바탕화면/글꼴 찾기 같은 바깥 도구 관련 코드."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_FFMPEG = None


def ffmpeg_exe():
    """libass(자막)가 들어 있는 imageio-ffmpeg 내장 ffmpeg을 먼저 쓰고, 없으면 PATH의 ffmpeg."""
    global _FFMPEG
    if _FFMPEG:
        return _FFMPEG
    try:
        import imageio_ffmpeg
        _FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        _FFMPEG = shutil.which("ffmpeg")
    if not _FFMPEG:
        raise RuntimeError("ffmpeg을 찾지 못했습니다. requirements.txt 설치를 확인해 주세요.")
    return _FFMPEG


_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # 윈도에서 검은 창이 뜨지 않게


def run_ffmpeg(args, cwd=None, total=None, on_progress=None):
    """ffmpeg을 실행하고, total(초)이 주어지면 진행률(0~1)을 on_progress로 알려 준다."""
    cmd = [ffmpeg_exe(), "-hide_banner", "-nostdin", "-y"] + list(args)
    proc = subprocess.Popen(
        cmd, cwd=cwd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
        creationflags=_NO_WINDOW,
    )
    tail, lines = [], []
    buf = b""
    while True:
        chunk = proc.stderr.read(1024)
        if not chunk:
            break
        buf += chunk
        parts = re.split(rb"[\r\n]", buf)
        buf = parts.pop()
        for line in parts:
            text = line.decode("utf-8", "replace")
            lines.append(text)
            tail.append(text)
            del tail[:-40]
            if total and on_progress:
                m = re.search(r"time=(\d+):(\d+):([\d.]+)", text)
                if m:
                    t = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
                    on_progress(min(1.0, t / total))
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg 오류:\n" + "\n".join(tail[-12:]))
    return "\n".join(lines)


_VERSION = None


def ffmpeg_major():
    global _VERSION
    if _VERSION is None:
        out = subprocess.run([ffmpeg_exe(), "-version"], capture_output=True,
                             creationflags=_NO_WINDOW).stdout.decode("utf-8", "replace")
        m = re.search(r"version \D*(\d+)", out)
        _VERSION = int(m[1]) if m else 7
    return _VERSION


def filter_script_args(filename):
    """필터 내용을 파일로 넘기는 인자. ffmpeg 7부터 방식이 바뀌었다."""
    if ffmpeg_major() >= 7:
        return ["-/filter_complex", filename]
    return ["-filter_complex_script", filename]


def probe(path):
    """길이(초), 화면 크기, 소리 유무를 ffmpeg -i 출력에서 읽는다."""
    proc = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, creationflags=_NO_WINDOW,
    )
    text = proc.stderr.decode("utf-8", "replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text)
    if not m:
        raise RuntimeError("영상 파일을 읽지 못했습니다. 지원하는 영상 형식인지 확인해 주세요.")
    duration = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    width = height = None
    vm = re.search(r"Stream .*Video: .*?(\d{2,5})x(\d{2,5})", text)
    if vm:
        width, height = int(vm[1]), int(vm[2])
        rot = re.search(r"rotat\w* of (-?[\d.]+)|rotate\s*:\s*(-?\d+)", text)
        if rot and abs(round(float(rot[1] or rot[2]))) % 180 == 90:
            width, height = height, width
    return {
        "duration": duration,
        "width": width,
        "height": height,
        "has_video": vm is not None,
        "has_audio": re.search(r"Stream .*Audio:", text) is not None,
    }


def load_audio(path, sr=16000):
    """ffmpeg으로 소리만 꺼내 16kHz 모노 float32 배열로 돌려준다."""
    import numpy as np
    proc = subprocess.run(
        [ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", str(sr), "-f", "f32le", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW,
    )
    if proc.returncode != 0:
        raise RuntimeError("소리를 읽지 못했어요: " + proc.stderr.decode("utf-8", "replace")[-300:])
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def detect_silences(path, noise_db=-35, min_len=0.6):
    out = run_ffmpeg(["-i", str(path), "-vn", "-af",
                      f"silencedetect=noise={noise_db}dB:d={min_len}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    pairs = []
    for i, s in enumerate(starts):
        pairs.append((max(0.0, s), ends[i] if i < len(ends) else None))
    return pairs  # 끝이 None이면 파일 끝까지 무음


def desktop_dir():
    """바탕화면 경로. 윈도는 OneDrive로 옮겨진 바탕화면도 찾는다."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD),
                            ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

            fid = GUID(0xB4BFCC3A, 0xDB2C, 0x424C,
                       (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41))
            ptr = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None,
                                                          ctypes.byref(ptr)) == 0:
                path = Path(ptr.value)
                ctypes.windll.ole32.CoTaskMemFree(ptr)
                return path
        except Exception:
            pass
    home = Path.home()
    if sys.platform.startswith("linux"):
        try:
            out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True)
            if out.returncode == 0 and out.stdout.strip() and Path(out.stdout.strip()) != home:
                return Path(out.stdout.strip())
        except Exception:
            pass
    for name in ("Desktop", "바탕화면", "바탕 화면"):
        if (home / name).is_dir():
            return home / name
    return home / "Desktop"


def output_dir(name):
    d = desktop_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def unique_path(folder, stem, ext):
    p = Path(folder) / f"{stem}{ext}"
    n = 2
    while p.exists():
        p = Path(folder) / f"{stem}_{n}{ext}"
        n += 1
    return p


_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\malgunbd.ttf",
    r"C:\Windows\Fonts\malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/Library/Fonts/AppleGothic.ttf",
    "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]


def korean_font():
    """(글꼴 파일 경로, 글꼴 이름)을 돌려준다. 자막을 입힐 때 이 파일을 작업 폴더로 복사해 쓴다."""
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            name = None
            try:
                from PIL import ImageFont
                name = ImageFont.truetype(p, 20).getname()[0]
            except Exception:
                pass
            return p, name or Path(p).stem
    return None, "Arial"


def open_folder(path):
    path = str(path)
    if sys.platform == "win32":
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
