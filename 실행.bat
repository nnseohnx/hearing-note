@echo off
chcp 65001 > nul
cd /d "%~dp0"
if not exist .venv (
  echo 처음 실행: 필요한 프로그램을 설치합니다. 1~2분 걸립니다...
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate
)
start "" /b cmd /c "timeout /t 4 > nul & start http://127.0.0.1:5000"
python app.py
pause
