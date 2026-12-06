# 나만의 쇼츠 편집기

## 처음 한 번: 설치 (윈도우)
PowerShell을 열고 이 폴더에서:
```
powershell -ExecutionPolicy Bypass -File install_windows.ps1
```
Python, ffmpeg, Ollama, edge-tts, faster-whisper, pillow를 깔고 qwen3:8b(약 5GB)를 받습니다. 이미 있는 건 건너뜁니다.

## 쓰는 순서
1. 초안: `python draft.py "주제 한 줄"` → `plan.json` 생성 (CPU만 있으면 몇 분 걸릴 수 있음)
2. `plan.json` 열어서 고치기
   - `⚠ 확인필요`가 붙은 문장은 숫자·사실을 직접 확인
   - `media`의 색 코드(#1e3a8a)를 내 사진/영상 경로로 바꾸기 (예: `"img/1.jpg"`)
   - `title`을 `title_candidates` 중에서 고르기
3. 영상 만들기: `python editor.py plan.json` → `out/제목.mp4`, `out/제목.srt`
4. 한 컷만 고치고 다시 돌리면 그 컷만 새로 만듭니다. 전부 새로: `--force`

## 테스트
`python editor.py test_plan.json` → `out/테스트 영상.mp4` (단색 컷 3개, 약 15초)
