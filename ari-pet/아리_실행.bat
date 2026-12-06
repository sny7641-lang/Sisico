@echo off
chcp 65001 > nul
cd /d "%~dp0"

where py > nul 2>&1 && (set PY=py -3) || (set PY=python)

if not exist ".venv\Scripts\pythonw.exe" (
  echo 처음 실행이라 필요한 프로그램을 설치하고 있어요. 1~2분 걸려요...
  %PY% -m venv .venv || goto nopython
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto fail
)
start "" ".venv\Scripts\pythonw.exe" ari.py
exit /b

:nopython
echo 파이썬이 설치되어 있지 않아요. https://www.python.org/downloads/ 에서 설치할 때
echo "Add python.exe to PATH" 에 체크한 뒤 다시 실행해 주세요.
pause
exit /b

:fail
echo 설치 중 문제가 생겼어요. 인터넷 연결을 확인하고 다시 실행해 주세요.
pause
