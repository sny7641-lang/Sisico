"""python -m pytest tests  (또는 python tests/test_cuts.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vedit.cuts import find_cuts, keep_segments, map_words  # noqa: E402
from vedit.shorts import _best_set, subtitle_lines  # noqa: E402


def W(*items):
    """("단어", 시작, 끝) 목록을 단어 사전 목록으로."""
    return [{"text": t, "start": s, "end": e} for t, s, e in items]


def types(cuts):
    return [(c["type"], c["start"], c["end"]) for c in cuts]


def test_retake_keeps_last_take():
    words = W(("오늘은", 0.0, 0.4), ("영상", 0.5, 0.8), ("편집을", 0.9, 1.3),
              ("오늘은", 3.0, 3.4), ("영상", 3.5, 3.8), ("편집을", 3.9, 4.3),
              ("쉽게", 4.4, 4.7), ("해요.", 4.8, 5.1))
    cuts = find_cuts(words, [], 6.0)
    assert ("retake", 0.0, 3.0) in types(cuts)


def test_retake_with_interjection_between():
    words = W(("제가", 0.0, 0.3), ("말씀드릴", 0.4, 0.9), ("것은", 1.0, 1.3),
              ("아", 2.0, 2.2), ("다시", 2.3, 2.6),
              ("제가", 3.2, 3.5), ("말씀드릴", 3.6, 4.1), ("것은", 4.2, 4.5), ("이거예요.", 4.6, 5.0))
    cuts = find_cuts(words, [], 6.0)
    assert ("retake", 0.0, 3.2) in types(cuts)


def test_no_retake_for_different_sentences():
    words = W(("첫째,", 0.0, 0.4), ("소리를", 0.5, 0.9), ("자르세요.", 1.0, 1.5),
              ("둘째,", 2.0, 2.4), ("자막을", 2.5, 2.9), ("넣으세요.", 3.0, 3.5))
    assert not [c for c in find_cuts(words, [], 4.0) if c["type"] == "retake"]


def test_stutter_and_filler():
    words = W(("그", 0.0, 0.1), ("그러니까", 0.2, 0.7), ("음", 1.2, 1.5),
              ("제가", 1.9, 2.1), ("제가", 2.2, 2.4), ("할게요.", 2.5, 2.9))
    t = types(find_cuts(words, [], 3.0))
    assert ("stutter", 0.0, 0.2) in t
    assert ("stutter", 1.9, 2.2) in t
    assert ("filler", 1.2, 1.5) in t


def test_silence_padding_and_edges():
    cuts = find_cuts([], [(0.0, 1.0), (5.0, 6.0), (9.0, None)], 10.0)
    assert types(cuts) == [("silence", 0.0, 0.88), ("silence", 5.12, 5.88),
                           ("silence", 9.12, 10.0)]


def test_keep_segments_and_mapping():
    cuts = [{"start": 1, "end": 2, "enabled": True}, {"start": 1.5, "end": 3, "enabled": True},
            {"start": 5, "end": 6, "enabled": False}]
    keeps = keep_segments(cuts, 8)
    assert keeps == [(0.0, 1), (3, 8)]
    mapped = map_words(W(("가", 0.2, 0.5), ("나", 1.2, 1.8), ("다", 3.5, 4.0)), keeps)
    assert [m["text"] for m in mapped] == ["가", "다"]
    assert mapped[1]["start"] == 1.5


def test_best_set_prefers_three_non_overlapping():
    cands = [{"start": 0, "end": 55, "score": 10}, {"start": 0, "end": 30, "score": 6},
             {"start": 31, "end": 61, "score": 6}, {"start": 62, "end": 95, "score": 6},
             {"start": 56, "end": 110, "score": 9}]
    chosen = _best_set(cands, 3)
    assert len(chosen) == 3


def test_subtitle_lines_relative_to_short():
    words = W(("안녕하세요.", 10.0, 10.8), ("오늘은", 11.0, 11.4), ("영상", 11.5, 11.8))
    lines = subtitle_lines(words, 10.0, 12.0)
    assert lines[0]["text"] == "안녕하세요" and lines[0]["start"] == 0.0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("통과", name)
