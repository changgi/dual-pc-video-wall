@echo off
chcp 65001 >nul
setlocal
REM 같은 네트워크 안에서 프레임 단위로 맞추는 재생 (wallsync, 권장)
REM 왼쪽 PC가 기준(소리 남), 오른쪽 PC가 따라감(소리 꺼짐)
REM
REM 사용법: start-wall-lan.bat left  "영상파일경로" [half^|fill]
REM         start-wall-lan.bat right "영상파일경로" [half^|fill] 왼쪽PC의IP주소
REM 예:     start-wall-lan.bat left  "C:\Videos\myvideo.mp4" fill
REM         start-wall-lan.bat right "C:\Videos\myvideo.mp4" fill 192.168.0.10
REM 베젤 보정: set BEZEL=0.04   반복 재생: set LOOP=1   포트 변경: set PORT=8765

if "%~2"=="" goto usage
set "SIDE=%~1"
set "VIDEO=%~2"
set "MODE=%~3"
set "LEADER=%~4"
if "%MODE%"=="" set "MODE=half"
if "%PORT%"=="" set "PORT=8765"
if "%BEZEL%"=="" set "BEZEL=0"

if /i not "%SIDE%"=="left" if /i not "%SIDE%"=="right" goto usage
if /i "%SIDE%"=="right" if "%LEADER%"=="" goto noleader
if not exist "%VIDEO%" goto novideo

set "X=0"
if /i "%SIDE%"=="right" set "X=iw*(1+%BEZEL%)/(2+%BEZEL%)"
set "VF=crop=iw/(2+%BEZEL%):ih:%X%:0"
if /i "%MODE%"=="fill" set "VF=crop=iw/(2+%BEZEL%):iw*9/(16*(2+%BEZEL%)):%X%:(ih-iw*9/(16*(2+%BEZEL%)))/2"

REM mpv 찾기: 환경변수 MPV 로 직접 지정 가능
if defined MPV if not exist "%MPV%" set "MPV="
if not defined MPV for /f "delims=" %%i in ('where mpv.exe 2^>nul') do if not defined MPV set "MPV=%%i"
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

set "OPTS="
if "%LOOP%"=="1" set "OPTS=--loop"

echo 위치: %SIDE% / 모드: %MODE% / 포트: %PORT% / 베젤: %BEZEL%
echo 필터: %VF%
if /i "%SIDE%"=="left" goto runleader

echo 기준 PC: %LEADER%
%PY% "%WALLSYNC%" follower --video "%VIDEO%" --vf "%VF%" --mpv "%MPV%" --leader %LEADER% --port %PORT% --mute %OPTS%
goto :eof

:runleader
echo 이 PC가 기준입니다. 오른쪽 PC가 연결되면 재생이 시작됩니다.
echo 오른쪽 PC에는 이 PC의 IP 주소를 넣으세요:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do echo    %%a
%PY% "%WALLSYNC%" leader --video "%VIDEO%" --vf "%VF%" --mpv "%MPV%" --port %PORT% %OPTS%
goto :eof

:usage
echo 사용법: start-wall-lan.bat left  "영상파일경로" [half^|fill]
echo         start-wall-lan.bat right "영상파일경로" [half^|fill] 왼쪽PC의IP주소
pause
exit /b 1
:noleader
echo [오류] 오른쪽 PC에는 왼쪽 PC의 IP 주소가 필요합니다.
echo 예: start-wall-lan.bat right "%VIDEO%" %MODE% 192.168.0.10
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
