@echo off
setlocal
cd /d "%~dp0"
title 외과 학습 피드백 v3.4 검토용 데모

rem ===== 이 창은 프로그램(Streamlit 서버)이 돌아가는 창입니다. 닫으면 프로그램이 멈춥니다. =====
rem 배포(공개) 모드 그대로 실행합니다: 방문자마다 기록 분리, 키는 .streamlit\secrets.toml 에서만 읽음.
set "PORT=8501"

rem ===== 1) 파이썬 찾기: 이 폴더 .venv -> 없으면 새로 만들기 =====
set "VPY="
if exist ".venv\Scripts\python.exe" set "VPY=.venv\Scripts\python.exe"
if not defined VPY goto :makeenv
"%VPY%" -c "import streamlit, pandas" >nul 2>nul
if not errorlevel 1 goto :run

:makeenv
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :nopython
echo [준비] 이 폴더 안에 파이썬 환경(.venv)을 만듭니다. 처음 한 번만, 1~3분 걸립니다...
%PY% -m venv .venv
if errorlevel 1 goto :fail
set "VPY=.venv\Scripts\python.exe"
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :fail

:run
echo.
echo  ==========================================================
echo   외과 학습 피드백 v3.4 검토용 데모를 시작합니다.
echo   문제은행: data\question_bank.json
echo   브라우저 주소: http://localhost:%PORT%  (이 컴퓨터에서만 열립니다)
echo   AI 피드백: .streamlit\secrets.toml 에 키가 있으면 켜집니다(없으면 채점·해설만).
echo   끝낼 때: 이 창에서 Ctrl+C 를 누르거나 창을 닫으세요.
echo   오류가 나면: 이 창에 빨간 글씨(Traceback)가 나옵니다. 그 부분을 캡처하세요.
echo  ==========================================================
echo.
start "" /b "%VPY%" tools\open_browser.py http://localhost:%PORT%
"%VPY%" -m streamlit run app.py --server.port %PORT% --server.address 127.0.0.1
echo.
echo 프로그램이 멈췄습니다. 위쪽에 오류 메시지가 있으면 README_데모실행.md 의 '문제가 생기면'을 보세요.
pause
exit /b 0

:nopython
echo [오류] 파이썬 3.10 이상을 찾지 못했습니다. https://www.python.org 에서 설치할 때 "Add python.exe to PATH"를 체크하세요.
pause
exit /b 1

:fail
echo [오류] 파이썬 환경 준비에 실패했습니다. 인터넷 연결을 확인한 뒤 다시 실행하세요.
pause
exit /b 1
