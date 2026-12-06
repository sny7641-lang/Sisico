"""내 컴퓨터 안에서 받아쓰기 (faster-whisper). 인터넷은 처음 모델을 내려받을 때만 쓴다."""

_MODELS = {}

# 머뭇거림을 지우지 말고 들리는 대로 받아쓰도록 유도하는 문장
_VERBATIM_PROMPT = "음, 어, 그러니까 그 그게요, 음."


def _load(model_name):
    if model_name in _MODELS:
        return _MODELS[model_name]
    from faster_whisper import WhisperModel
    device, compute = "cpu", "int8"
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            device, compute = "cuda", "float16"
    except Exception:
        pass
    try:
        model = WhisperModel(model_name, device=device, compute_type=compute)
    except Exception:
        if device == "cpu":
            raise
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
    _MODELS[model_name] = model
    return model


def transcribe(path, model_name="medium", language="ko", on_progress=None):
    """단어 단위 시간과 함께 받아쓴다.

    돌려주는 값: {"words": [{"start", "end", "text"}], "segments": [{"start", "end", "text"}]}
    """
    from .media import load_audio
    model = _load(model_name)
    audio = load_audio(path)
    segments, info = model.transcribe(
        audio,
        language=language or None,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
        condition_on_previous_text=False,
        initial_prompt=_VERBATIM_PROMPT,
        beam_size=5,
    )
    total = info.duration or 1
    words, segs = [], []
    for seg in segments:
        segs.append({"start": seg.start, "end": seg.end, "text": seg.text.strip()})
        for n, w in enumerate(seg.words or []):
            text = w.word.strip()
            if not text:
                continue
            # 앞에 띄어쓰기가 없는 조각("필수" + "에요")은 앞 단어에 붙인다
            if n > 0 and words and not w.word.startswith(" "):
                words[-1]["text"] += text
                words[-1]["end"] = float(w.end)
            else:
                words.append({"start": float(w.start), "end": float(w.end), "text": text})
        if on_progress:
            on_progress(min(1.0, seg.end / total))
    return {"words": words, "segments": segs}
