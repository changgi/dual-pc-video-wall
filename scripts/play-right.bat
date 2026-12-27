@echo off
chcp 65001 >nul
setlocal
REM 오른쪽 PC 단독 재생 (동기화 없이 화면 맞춤 확인용)
REM 사용법: play-right.bat "영상파일경로" [half^|fill]
REM   half : 영상을 좌우로 그대로 반 나눔 (32:9 영상용, 기본값)
REM   fill : 16:9 영상의 가운데 띠만 잘라 두 화면을 꽉 채움 (위아래가 잘림)

if "%~1"=="" goto usage
set "MODE=%~2"
if "%MODE%"=="" set "MODE=half"

REM 베젤 보정: 실행 전에 set BEZEL=0.04 (테두리 폭 / 화면 한 대의 가로 폭)
if "%BEZEL%"=="" set "BEZEL=0"
set "VF=crop=iw/(2+%BEZEL%):ih:iw*(1+%BEZEL%)/(2+%BEZEL%):0"
if /i "%MODE%"=="fill" set "VF=crop=iw/(2+%BEZEL%):iw*9/(16*(2+%BEZEL%)):iw*(1+%BEZEL%)/(2+%BEZEL%):(ih-iw*9/(16*(2+%BEZEL%)))/2"

echo 오른쪽 PC - 모드: %MODE%
echo 필터: %VF%
REM mpv 찾기: 환경변수 MPV 로 직접 지정 가능 (예: set "MPV=D:\tools\mpv\mpv.exe")
if defined MPV if not exist "%MPV%" set "MPV="
if not defined MPV for /f "delims=" %%i in ('where mpv.exe 2^>nul') do if not defined MPV set "MPV=%%i"
if not defined MPV if exist "%ProgramFiles%\MPV Player\mpv.exe" set "MPV=%ProgramFiles%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\MPV Player\mpv.exe" set "MPV=%ProgramFiles(x86)%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles%\mpv\mpv.exe" set "MPV=%ProgramFiles%\mpv\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\mpv\mpv.exe" set "MPV=%ProgramFiles(x86)%\mpv\mpv.exe"
if not defined MPV if exist "%LOCALAPPDATA%\Programs\mpv\mpv.exe" set "MPV=%LOCALAPPDATA%\Programs\mpv\mpv.exe"
if not defined MPV goto nompv
"%MPV%" --fs --border=no "--vf=%VF%" "%~1"
goto :eof

:nompv
echo [오류] mpv.exe 를 찾지 못했습니다. install.ps1 을 실행하거나 set "MPV=전체경로" 로 지정하세요.
pause
exit /b 1

:usage
echo 사용법: play-right.bat "영상파일경로" [half^|fill]
echo 예: play-right.bat "C:\Videos\myvideo.mp4" fill
pause
exit /b 1
