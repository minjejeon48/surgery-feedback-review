@echo off
setlocal
cd /d "%~dp0"
title 외과 학습 피드백 v3.4 - 검토자 접속 코드 만들기
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
  where py >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo 파이썬을 찾지 못했습니다. 코드를 직접 정해도 됩니다: 사람마다 다르게, 영문과 숫자로 10자 이상.
  pause
  exit /b 1
)
echo 검토자 접속 코드 12개를 만듭니다(인터넷 연결 없음).
%PY% tools\make_access_codes.py 12
echo.
echo 만든 파일은 이 폴더 바깥(한 단계 위 폴더)에 있습니다. GitHub에 올리지 마세요.
pause
