@echo off
cd /d "%~dp0"
if not exist ".env" echo [안내] .env 파일이 없습니다. .env.example을 복사해 .env로 만들고 키를 입력하세요.
start "" http://127.0.0.1:8000
python -m uvicorn main:app --port 8000
pause
