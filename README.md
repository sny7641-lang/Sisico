# 시시코단어장

카드로 외우고, 퀴즈로 확인하는 영어 단어 공부 앱 (스마트폰용).

- **플래시카드**: 간격 반복(1·2·4·7·15일)으로 오늘 복습할 단어만 보여줍니다.
- **퀴즈**: 뜻 고르기(4지선다) / 철자 쓰기.
- **기본 단어장 (총 4,457개 + 일상 회화 153개)**: 모든 단어에 한국어 뜻·예문 포함.
  - 교육과정 초등 필수 801 / 중·고 필수 1,200 / 고등 심화 1,000 — 교육부 2022 개정 영어과 교육과정 [별표 3] 기본 어휘
  - 수능 기출 빈출 1,574 — 2014~2026학년도 수능 영어 13개년 문제지·듣기 대본에서 3개 연도 이상 나온 단어 (초등 단어 제외)
  - 토익 빈출 1,250 — TOEIC Service List 1.2
  - 일상 회화 153 — 직접 정리
- **검색**: 입력하는 즉시 영어 철자나 한국어 뜻으로 검색. 앱 단어장 4,600여 개 + 오프라인 영한사전 약 9만 5천 개(Wiktionary + Kengdic). 안드로이드 앱에서는 검색하면 **네이버 사전 뜻**을 받아와 결과 맨 위에 보여 주고 바로 내 단어에 추가할 수 있음(네이버가 공식 제공하는 API가 아니라서 네이버가 바꾸면 안 될 수 있고, 그때는 오프라인 사전 결과만 표시. 웹·아티팩트 버전은 지원 안 함). **네이버 사전** 버튼은 앱 안에서 네이버 사전을 열고, 복사한 뜻을 내 단어로 저장. 사전에도 없으면 인터넷으로 영영 뜻(Free Dictionary API)과 한국어 기계 번역(MyMemory)을 무료로 가져오고, 네이버 사전 바로가기 제공.
- **문장 번역**: 문장(영어 3단어 이상, 한국어 2단어 이상)을 입력하거나 말하면 바로 번역. 구글 번역의 무료 웹 주소를 쓰며 공식 API가 아니라 막힐 수 있음.
- **음성 검색 (안드로이드)**: 검색 탭과 위젯 창의 🎤 버튼으로 영어·한국어를 말해서 찾습니다.
- **홈 화면 위젯 (안드로이드)**: 앱 아이콘 크기의 로고 위젯(그려지는 애니메이션)을 누르면 앱을 열지 않고 작은 창에서 단어를 검색해 네이버 사전 뜻을 봅니다. (안드로이드 위젯은 글자 입력이 안 돼서 창이 뜨는 방식.) 거기서 저장한 단어는 다음에 앱을 열 때 단어장에 들어갑니다. 코드: `native/android/`, `tools/add_widget.py`.
- **Claude 사전 (선택, 유료)**: 키를 넣은 경우에만 버튼이 보임. 사전에 없는 단어는 검색 탭에서 Claude에게 물어 뜻·예문을 받아 기기에 저장. 본인 Anthropic API 키 필요(단어장 탭 → Claude 사전 설정). 코드: `src/claude-lookup.js` → `npm run build:claude` → `www/claude-lookup.js`.
- **단어장**: 단어 추가·검색·삭제, `단어, 뜻` 형식으로 여러 줄 붙여넣기.
- 발음 듣기, 연속 학습일, 다크 모드. 데이터는 기기 안에 저장됩니다.

## 안드로이드 앱(APK) 설치

1. 이 저장소의 **Releases → "시시코단어장 (최신 빌드)"** 에서 `sisico-vocab.apk` 를 휴대폰으로 내려받습니다.
2. 파일을 열고, "출처를 알 수 없는 앱 설치"를 허용하면 설치됩니다.

`www/` 를 고쳐서 푸시하면 GitHub Actions(`.github/workflows/android.yml`)가 APK를 다시 빌드해 같은 릴리스에 올립니다.
같은 서명 키(`assets/debug.keystore`)로 빌드하므로 새 APK를 덮어 설치해도 단어가 유지됩니다.

## 직접 빌드

```bash
npm ci
npx cap add android
npm run android:icons
npx cap sync android
python3 tools/add_widget.py
cd android && ./gradlew assembleDebug   # Android SDK 필요
```

## 아이폰

`www/` 폴더를 HTTPS로 호스팅(예: GitHub Pages)한 뒤 Safari에서 열고 **공유 → 홈 화면에 추가** 하면 앱처럼 쓸 수 있습니다 (PWA, 오프라인 지원).

## 단어 데이터와 출처

| 파일 | 내용 | 출처·라이선스 |
|---|---|---|
| `data/sources/edu_2022_basic_vocab.tsv` | 교육과정 기본 어휘 3,000 (초등/중고/그 외 구분) | 교육부 2022 개정 영어과 교육과정 [별표 3], 한국교육과정평가원 KICE Word Lister 자료 |
| `data/sources/csat_2014_2026_counts.json` | 단어별 수능 출제 연도 수·빈도 | 한국교육과정평가원 공개 기출문제에서 `tools/count_csat.py`로 집계 (시험 원문은 저장하지 않음) |
| `data/sources/TSL_1.2_*.csv` | TOEIC Service List | Browne, C. & Culligan, B. — CC BY-SA 4.0 |
| `data/sources/NGSL_*`, `NAWL_*` | 단어 변화형 → 기본형 매핑 | NGSL Project — CC BY-SA 4.0 |
| `data/sources/tatoeba_eng_kor.tsv` | 영어–한국어 예문 쌍 | Tatoeba (manythings.org 정리본) — CC BY 2.0 FR |
| `data/dict/*.tsv` | 한국어 뜻, Tatoeba에 없는 단어의 예문 | 직접 작성 |

| `data/dictionary/kowiktionary_en.jsonl` | 검색용 영한사전 1순위 (한국어 위키낱말사전의 영어 표제어) | 한국어 Wiktionary, kaikki.org 추출 — CC BY-SA 4.0 |
| `data/dictionary/wiktionary_en_ko.jsonl` | 검색용 영한사전 (한국어 번역이 있는 영어 표제어) | English Wiktionary, kaikki.org 추출 — CC BY-SA 4.0 (`tools/filter_wiktionary.py`) |
| `data/dictionary/extra.tsv` | 자주 쓰이지만 위 자료가 부실한 단어 964개의 뜻 | 직접 작성 |
| `data/dictionary/kengdic.tsv` | 검색용 한영사전 (영어 뜻으로 거꾸로 색인) | Kengdic (Joe Speigle) — MPL 2.0 / LGPL 2.0+ |

`python3 tools/build_dictionary.py` 는 검색 사전 `www/dictionary.js` 를 만듭니다.
`python3 tools/build_decks.py` 를 실행하면 위 자료로 `www/decks.js` 를 다시 만듭니다.

## Claude 아티팩트 버전

`python3 tools/build_artifact.py` 가 `www/index.html` 에서 아티팩트용 `artifact/index.html` 을 만듭니다.
아티팩트로 열면 검색 탭에서 사전에 없는 단어를 Claude에게 바로 물어볼 수 있고(`sample` 기능, 보는 사람의 Claude 사용량 사용), API 키가 필요 없습니다.
