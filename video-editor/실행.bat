@echo off
chcp 65001 > nul
cd /d "%~dp0"
title 영상 편집기

where py > nul 2>&1 && (set PY=py -3) || (set PY=python)

if not exist ".venv\Scripts\python.exe" (
  echo 처음 실행이라 필요한 프로그램을 설치하고 있어요. 몇 분 걸릴 수 있어요...
  %PY% -m venv .venv || goto nopython
  ".venv\Scripts\python.exe" -m pip install --upgrade pip > nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
".venv\Scripts\python.exe" app.py
pause
exit /b

:nopython
echo 파이썬이 설치되어 있지 않아요. https://www.python.org/downloads/ 에서 설치할 때
echo "Add python.exe to PATH" 에 체크한 뒤 다시 실행해 주세요.
pause
exit /b

:fail
echo 설치 중 문제가 생겼어요. 인터넷 연결을 확인하고 다시 실행해 주세요.
pause
