@echo off
setlocal
cd /d "%~dp0"
title 외과 학습 피드백 v3.4 - 점검
set "VPY="
if exist ".venv\Scripts\python.exe" set "VPY=.venv\Scripts\python.exe"
if not defined VPY (
  echo 먼저 1_데모_실행.bat 을 한 번 실행해 파이썬 환경을 만드세요.
  pause
  exit /b 1
)
echo 문제은행 형식 검사와 자동 테스트를 실행합니다(외부 AI 호출 없음, 1분 안팎).
"%VPY%" tools\selfcheck.py
pause
