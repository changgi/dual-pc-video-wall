@echo off
chcp 65001 >nul
setlocal
REM SyncPlay + mpv 한 번에 실행 (양쪽 PC에서 각각 실행)
REM 사용법: start-wall.bat left^|right "영상파일경로" [half^|fill] [방이름] [서버주소]
REM 예:     start-wall.bat left  "C:\Videos\myvideo.mp4" fill wall01
REM         start-wall.bat right "C:\Videos\myvideo.mp4" fill wall01
REM 베젤 보정: 실행 전에 set BEZEL=0.04 (두 화면 사이 테두리 폭 / 화면 한 대의 가로 폭)
REM 반복 재생: 실행 전에 set LOOP=1

if "%~2"=="" goto usage
set "SIDE=%~1"
set "VIDEO=%~2"
set "MODE=%~3"
set "ROOM=%~4"
set "HOST=%~5"
if "%MODE%"=="" set "MODE=half"
if "%ROOM%"=="" set "ROOM=videowall"
if "%HOST%"=="" set "HOST=syncplay.pl:8995"

if "%BEZEL%"=="" set "BEZEL=0"
set "X=0"
if /i "%SIDE%"=="right" set "X=iw*(1+%BEZEL%)/(2+%BEZEL%)"
if /i not "%SIDE%"=="left" if /i not "%SIDE%"=="right" goto usage

set "VF=crop=iw/(2+%BEZEL%):ih:%X%:0"
if /i "%MODE%"=="fill" set "VF=crop=iw/(2+%BEZEL%):iw*9/(16*(2+%BEZEL%)):%X%:(ih-iw*9/(16*(2+%BEZEL%)))/2"

REM 오른쪽 PC는 소리를 꺼서 울림을 막음
set "MUTE="
if /i "%SIDE%"=="right" set "MUTE=--mute=yes"
set "LOOPOPT="
if "%LOOP%"=="1" set "LOOPOPT=--loop-file=inf"

if not exist "%VIDEO%" goto novideo

REM Syncplay 찾기: 환경변수 SYNCPLAY 로 직접 지정 가능
if defined SYNCPLAY if not exist "%SYNCPLAY%" set "SYNCPLAY="
REM 창 없이(--no-gui) 쓸 때는 콘솔용 실행 파일을 우선 사용
if not defined SYNCPLAY if exist "%ProgramFiles(x86)%\Syncplay\SyncplayConsole.exe" set "SYNCPLAY=%ProgramFiles(x86)%\Syncplay\SyncplayConsole.exe"
if not defined SYNCPLAY if exist "%ProgramFiles%\Syncplay\SyncplayConsole.exe" set "SYNCPLAY=%ProgramFiles%\Syncplay\SyncplayConsole.exe"
if not defined SYNCPLAY if exist "%ProgramFiles%\Syncplay\Syncplay.exe" set "SYNCPLAY=%ProgramFiles%\Syncplay\Syncplay.exe"
if not defined SYNCPLAY if exist "%ProgramFiles(x86)%\Syncplay\Syncplay.exe" set "SYNCPLAY=%ProgramFiles(x86)%\Syncplay\Syncplay.exe"
if not defined SYNCPLAY if exist "%LOCALAPPDATA%\Programs\Syncplay\Syncplay.exe" set "SYNCPLAY=%LOCALAPPDATA%\Programs\Syncplay\Syncplay.exe"
if not defined SYNCPLAY goto nosyncplay

REM mpv 찾기: 환경변수 MPV 로 직접 지정 가능 (예: set "MPV=D:\tools\mpv\mpv.exe")
if defined MPV if not exist "%MPV%" set "MPV="
if not defined MPV for /f "delims=" %%i in ('where mpv.exe 2^>nul') do if not defined MPV set "MPV=%%i"
if not defined MPV if exist "%ProgramFiles%\MPV Player\mpv.exe" set "MPV=%ProgramFiles%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\MPV Player\mpv.exe" set "MPV=%ProgramFiles(x86)%\MPV Player\mpv.exe"
if not defined MPV if exist "%ProgramFiles%\mpv\mpv.exe" set "MPV=%ProgramFiles%\mpv\mpv.exe"
if not defined MPV if exist "%ProgramFiles(x86)%\mpv\mpv.exe" set "MPV=%ProgramFiles(x86)%\mpv\mpv.exe"
if not defined MPV if exist "%LOCALAPPDATA%\Programs\mpv\mpv.exe" set "MPV=%LOCALAPPDATA%\Programs\mpv\mpv.exe"
if not defined MPV goto nompv

REM Syncplay 기본값은 "모두 준비됨" 표시 전에는 재생을 되돌립니다.
REM 영상 폴더에 설정 파일을 두어, 한쪽에서 스페이스바를 누르면 바로 같이 재생되게 합니다.
for %%F in ("%VIDEO%") do set "VDIR=%%~dpF"
if exist "%VDIR%syncplay.ini" goto haveini
if exist "%VDIR%.syncplay" goto haveini
> "%VDIR%syncplay.ini" echo [client_settings]
>> "%VDIR%syncplay.ini" echo readyatstart = True
>> "%VDIR%syncplay.ini" echo unpauseaction = Always
>> "%VDIR%syncplay.ini" echo sharedplaylistenabled = False
>> "%VDIR%syncplay.ini" echo [gui]
>> "%VDIR%syncplay.ini" echo showosd = False
echo 설정 파일을 만들었습니다: %VDIR%syncplay.ini
:haveini

echo 위치: %SIDE% / 모드: %MODE% / 방: %ROOM% / 서버: %HOST% / 베젤: %BEZEL%
echo 두 PC가 모두 접속한 뒤, 한쪽에서 스페이스바를 누르면 같이 재생됩니다.
echo 필터: %VF%
"%SYNCPLAY%" --no-gui -a %HOST% -n PC-%SIDE% -r %ROOM% --player-path "%MPV%" "%VIDEO%" -- --fs --border=no "--vf=%VF%" %MUTE% %LOOPOPT% %MPV_ARGS%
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
echo [오류] Syncplay.exe 를 찾지 못했습니다. install.ps1 을 실행하거나 set "SYNCPLAY=전체경로" 로 지정하세요.
pause
exit /b 1
:nompv
echo [오류] mpv.exe 를 찾지 못했습니다. install.ps1 을 실행하거나 set "MPV=전체경로" 로 지정하세요.
pause
exit /b 1
