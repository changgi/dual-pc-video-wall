@echo off
chcp 65001 >nul
setlocal
REM 재생 없이 두 PC 사이의 연결만 확인 (자동 찾기 · 방화벽 · 왕복 시간)
REM
REM 왼쪽(기준) PC:   check-network.bat left
REM 오른쪽 PC:       check-network.bat right [왼쪽PC의IP주소]
REM 포트 변경: set PORT=8765

set "SIDE=%~1"
set "LEADER=%~2"
if "%PORT%"=="" set "PORT=8765"
if /i not "%SIDE%"=="left" if /i not "%SIDE%"=="right" goto usage

set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY goto nopython

set "WALLSYNC=%~dp0..\wallsync\wallsync.py"
if not exist "%WALLSYNC%" goto nowallsync

if /i "%SIDE%"=="left" goto listen
set "OPTS=--port %PORT%"
if not "%LEADER%"=="" set "OPTS=%OPTS% --leader %LEADER%"
%PY% "%WALLSYNC%" check %OPTS%
pause
goto :eof

:listen
echo 이 PC의 IP 주소:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do echo    %%a
%PY% "%WALLSYNC%" check --listen --port %PORT%
goto :eof

:usage
echo 사용법: check-network.bat left
echo         check-network.bat right [왼쪽PC의IP주소]
pause
exit /b 1
:nopython
echo [오류] 파이썬을 찾지 못했습니다. install.ps1 을 실행하거나 python.org 에서 설치하세요.
pause
exit /b 1
:nowallsync
echo [오류] wallsync.py 를 찾지 못했습니다: %WALLSYNC%
pause
exit /b 1
