@echo off
chcp 65001 >nul
setlocal
REM SyncPlay + mpv 한 번에 실행 (양쪽 PC에서 각각 실행)
REM 사용법: start-wall.bat left^|right "영상파일경로" [half^|fill] [방이름] [서버주소]
REM 예:     start-wall.bat left  "C:\Videos\myvideo.mp4" fill wall01
REM         start-wall.bat right "C:\Videos\myvideo.mp4" fill wall01

if "%~2"=="" goto usage
set "SIDE=%~1"
set "VIDEO=%~2"
set "MODE=%~3"
set "ROOM=%~4"
set "HOST=%~5"
if "%MODE%"=="" set "MODE=half"
if "%ROOM%"=="" set "ROOM=videowall"
if "%HOST%"=="" set "HOST=syncplay.pl:8995"

set "X=0"
if /i "%SIDE%"=="right" set "X=iw/2"
if /i not "%SIDE%"=="left" if /i not "%SIDE%"=="right" goto usage

set "VF=crop=iw/2:ih:%X%:0"
if /i "%MODE%"=="fill" set "VF=crop=iw/2:iw*9/32:%X%:(ih-iw*9/32)/2"

REM 오른쪽 PC는 소리를 꺼서 울림을 막음
set "MUTE="
if /i "%SIDE%"=="right" set "MUTE=--mute=yes"

if not exist "%VIDEO%" goto novideo

set "SYNCPLAY="
if exist "%ProgramFiles%\Syncplay\Syncplay.exe" set "SYNCPLAY=%ProgramFiles%\Syncplay\Syncplay.exe"
if exist "%ProgramFiles(x86)%\Syncplay\Syncplay.exe" set "SYNCPLAY=%ProgramFiles(x86)%\Syncplay\Syncplay.exe"
if "%SYNCPLAY%"=="" goto nosyncplay

set "MPV="
for /f "delims=" %%i in ('where mpv.exe 2^>nul') do if not defined MPV set "MPV=%%i"
if "%MPV%"=="" goto nompv

echo 위치: %SIDE% / 모드: %MODE% / 방: %ROOM% / 서버: %HOST%
echo 필터: %VF%
"%SYNCPLAY%" --no-gui -a %HOST% -n PC-%SIDE% -r %ROOM% --player-path "%MPV%" "%VIDEO%" -- --fs --border=no "--vf=%VF%" %MUTE%
goto :eof

:usage
echo 사용법: start-wall.bat left^|right "영상파일경로" [half^|fill] [방이름] [서버주소]
pause
exit /b 1
:novideo
echo [오류] 영상 파일이 없습니다: %VIDEO%
pause
exit /b 1
:nosyncplay
echo [오류] Syncplay.exe 를 찾지 못했습니다. install.ps1 을 먼저 실행하세요.
pause
exit /b 1
:nompv
echo [오류] mpv.exe 를 찾지 못했습니다. 새 창을 열어 다시 실행하거나 install.ps1 을 실행하세요.
pause
exit /b 1
