"""주제 한 줄 → 로컬 qwen3:8b(Ollama)로 대본 4~6문장 + 제목 3개 → plan.json 초안.

사용법:
    python draft.py "겨울철 전기요금 아끼는 법"
    python draft.py "주제" -o plan2.json      # 다른 이름으로 저장
    python draft.py "주제" --force            # 있는 파일 덮어쓰기

숫자·통계·사실 주장이 들어간 문장은 "확인필요": true 와 "확인할점"이 붙는다.
영상으로 만들기 전에 꼭 직접 확인하고, 확인이 끝나면 그 두 줄은 지워도 된다.
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen3:8b"
COLORS = ["#1e3a8a", "#7c2d12", "#14532d", "#581c87", "#334155", "#9f1239"]

SCHEMA = {
    "type": "object",
    "properties": {
        "titles": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 3},
        "cuts": {
            "type": "array", "minItems": 4, "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "narration": {"type": "string"},
                    "caption": {"type": "string"},
                    "fact_check": {"type": "string"},
                },
                "required": ["narration", "caption", "fact_check"],
            },
        },
    },
    "required": ["titles", "cuts"],
}

PROMPT = """너는 한국어 유튜브 쇼츠 대본 작가야. 주제: {topic}

규칙:
- 대본은 4~6문장. 한 문장이 컷 하나가 된다. 문장마다 소리 내 읽어 5초 안팎.
- 첫 문장은 시청자를 붙잡는 질문이나 강한 한마디로 시작.
- 마지막 문장은 짧은 정리나 행동 유도.
- caption은 그 문장의 핵심만 15자 이내로 줄인 화면 자막.
- 제목 3개는 각각 25자 이내, 서로 다른 느낌으로.
- 모르는 숫자·통계·연도를 지어내지 마. 꼭 필요하면 넣되, fact_check에 무엇을 확인해야 하는지 적어.
- 숫자나 사실 주장이 없는 문장은 fact_check를 빈 문자열로.
JSON으로만 답해."""


def ask(topic):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT.format(topic=topic)}],
        "format": SCHEMA,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.7},
    }
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 내 PC 안이라 프록시 안 씀
    try:
        with opener.open(req, timeout=600) as r:
            data = json.loads(r.read().decode("utf-8"))
    except OSError as e:
        sys.exit(f"[오류] Ollama에 연결하지 못했어요. Ollama 앱이 켜져 있는지 확인해 주세요. ({e})")
    text = data["message"]["content"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    return json.loads(text)


def main():
    ap = argparse.ArgumentParser(description="주제 한 줄 → plan.json 초안")
    ap.add_argument("topic")
    ap.add_argument("-o", "--out", default="plan.json")
    ap.add_argument("--force", action="store_true", help="있는 파일 덮어쓰기")
    a = ap.parse_args()

    out = Path(a.out)
    if out.exists() and not a.force:
        sys.exit(f"[중단] {out} 가 이미 있어요. 덮어쓰려면 --force, 아니면 -o 새이름.json")

    print(f"[생성 중] {MODEL} 로 초안 쓰는 중… (처음엔 1~2분 걸릴 수 있어요)")
    res = ask(a.topic)
    titles = [t.strip() for t in res["titles"]][:3]
    cuts = []
    for i, c in enumerate(res["cuts"][:6]):
        cut = {"media": COLORS[i % len(COLORS)],
               "caption": c["caption"].strip(),
               "narration": c["narration"].strip()}
        note = c.get("fact_check", "").strip()
        if note or re.search(r"\d|퍼센트|프로|만 원|억|조사|연구|통계", cut["narration"]):
            cut["확인필요"] = True
            cut["확인할점"] = note or "숫자·사실이 들어 있어요. 출처를 확인하세요."
        cuts.append(cut)

    plan = {"title": titles[0] if titles else a.topic,
            "title_candidates": titles,
            "topic": a.topic,
            "note": "AI 초안입니다. '확인필요' 표시된 문장은 사실을 꼭 확인하세요. media는 지금 단색이니 그림/영상 경로로 바꾸세요.",
            "cuts": cuts}
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[저장] {out.resolve()}")
    print("제목 후보:")
    for t in titles:
        print("  -", t)
    for i, c in enumerate(cuts, 1):
        mark = "  ⚠ 확인필요: " + c["확인할점"] if c.get("확인필요") else ""
        print(f"  {i}. {c['narration']}{mark}")


if __name__ == "__main__":
    main()
