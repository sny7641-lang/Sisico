#!/bin/bash
# 맥/리눅스용 실행 파일 (맥에서는 더블클릭)
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "처음 실행이라 필요한 프로그램을 설치하고 있어요. 몇 분 걸릴 수 있어요..."
  python3 -m venv .venv || { echo "파이썬3를 먼저 설치해 주세요: https://www.python.org/downloads/"; read -r; exit 1; }
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt || { echo "설치 중 문제가 생겼어요."; read -r; exit 1; }
fi
.venv/bin/python app.py
