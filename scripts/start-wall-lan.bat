@echo off
chcp 65001 >nul
setlocal
REM 같은 네트워크 안에서 프레임 단위로 맞추는 재생 (wallsync, 권장)
REM 왼쪽(또는 0-0 칸) PC가 기준(소리 남), 나머지 PC가 따라감(소리 꺼짐)
REM
REM 2대:  start-wall-lan.bat left  "영상파일경로" [half^|fill]
REM       start-wall-lan.bat right "영상파일경로" [half^|fill] [왼쪽PC의IP주소]
REM 여러 대 (예: 2x2):  set GRID=2x2  후  위치를 열-행 으로 (왼쪽 위가 0-0)
REM       start-wall-lan.bat 0-0 "영상파일경로" fill
REM       start-wall-lan.bat 1-1 "영상파일경로" fill [기준PC의IP주소]
REM IP 주소를 생략하면 같은 네트워크에서 기준 PC를 자동으로 찾습니다.
REM 베젤 보정: set BEZEL=0.04   반복 재생: set LOOP=1   포트 변경: set PORT=8765
REM mpv 옵션 추가: set MPV_ARGS=--screen=1   (예: 두 번째 모니터에 띄우기)
REM 화면 지연 보정: set OFFSET_MS=30   (따라오는 PC 화면이 늦게 보이면 양수, 빨리 보이면 음수)

if "%~2"=="" goto usage
set "SIDE=%~1"
set "VIDEO=%~2"
set "MODE=%~3"
set "LEADER=%~4"
REM 이 PC 전용 설정 파일 (scripts\wall-local.cfg, 한 줄에 이름=값). 실행 전에 set 한 값이 우선
if exist "%~dp0wall-local.cfg" for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%~dp0wall-local.cfg") do call :applycfg "%%a" "%%b"
if "%MODE%"=="" set "MODE=half"
if "%PORT%"=="" set "PORT=8765"
if "%BEZEL%"=="" set "BEZEL=0"
if "%GRID%"=="" set "GRID=2x1"

set "CELL=%SIDE%"
if /i "%SIDE%"=="left" set "CELL=0-0"
if /i "%SIDE%"=="right" set "CELL=1-0"
if /i not "%MODE%"=="half" if /i not "%MODE%"=="fill" goto usage
if not exist "%VIDEO%" goto novideo

REM mpv 찾기: 환경변수 MPV 로 직접 지정 가능
if defined MPV if not exist "%MPV%" set "MPV="
if not defined MPV for /f "delims=" %%i in ('where mpv.exe 2^>nul') do if not defined MPV set "MPV=%%i"
if not defined MPV if exist "%ProgramFiles%\MPV Player\mpv.exe" set "MPV=%ProgramFiles%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\MPV Player\mpv.exe" set "MPV=%ProgramFiles(x86)%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles%\mpv\mpv.exe" set "MPV=%ProgramFiles%\mpv\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\mpv\mpv.exe" set "MPV=%ProgramFiles(x86)%\mpv\mpv.exe"
if not defined MPV if exist "%LOCALAPPDATA%\Programs\mpv\mpv.exe" set "MPV=%LOCALAPPDATA%\Programs\mpv\mpv.exe"
if not defined MPV goto nompv

REM 파이썬 찾기 (py 실행기 우선)
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY goto nopython

set "WALLSYNC=%~dp0..\wallsync\wallsync.py"
if not exist "%WALLSYNC%" goto nowallsync

set "OPTS=--grid %GRID% --cell %CELL% --fit %MODE% --bezel %BEZEL% --port %PORT%"
if "%LOOP%"=="1" set "OPTS=%OPTS% --loop"

echo 배열: %GRID% / 이 PC의 칸: %CELL% / 모드: %MODE% / 포트: %PORT% / 베젤: %BEZEL%
if "%CELL%"=="0-0" goto runleader

if "%LEADER%"=="" echo 기준 PC를 자동으로 찾습니다.
if not "%LEADER%"=="" echo 기준 PC: %LEADER%
if not "%LEADER%"=="" set "OPTS=%OPTS% --leader %LEADER%"
if not "%OFFSET_MS%"=="" set "OPTS=%OPTS% --offset %OFFSET_MS%"
if not "%OFFSET_MS%"=="" echo 화면 지연 보정: %OFFSET_MS% ms
%PY% "%WALLSYNC%" follower --video "%VIDEO%" --mpv "%MPV%" --mute %OPTS% -- %MPV_ARGS%
if errorlevel 1 pause
goto :eof

:runleader
echo 이 PC가 기준입니다. 나머지 PC가 모두 연결되면 재생이 시작됩니다.
echo 자동으로 못 찾는 PC에는 아래 IP 주소 중 같은 네트워크의 것을 넣으세요:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do echo    %%a
%PY% "%WALLSYNC%" leader --video "%VIDEO%" --mpv "%MPV%" %OPTS% -- %MPV_ARGS%
if errorlevel 1 pause
goto :eof

:applycfg
for %%k in (GRID BEZEL LOOP PORT OFFSET_MS MPV MPV_ARGS) do if /i "%~1"=="%%k" if not defined %%k set "%%k=%~2"
goto :eof

:usage
echo 사용법: start-wall-lan.bat left  "영상파일경로" [half^|fill]
echo         start-wall-lan.bat right "영상파일경로" [half^|fill] [왼쪽PC의IP주소]
echo 여러 대: set GRID=2x2 후 위치를 열-행 으로 (예: 0-0, 1-0, 0-1, 1-1)
pause
exit /b 1
:novideo
echo [오류] 영상 파일이 없습니다: %VIDEO%
pause
exit /b 1
:nompv
echo [오류] mpv.exe 를 찾지 못했습니다. install.ps1 을 실행하거나 set "MPV=전체경로" 로 지정하세요.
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
