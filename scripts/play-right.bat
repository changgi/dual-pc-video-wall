@echo off
chcp 65001 >nul
REM 오른쪽 PC용 재생 스크립트
REM 사용법: play-right.bat "영상파일경로"

if "%~1"=="" (
    echo 사용법: play-right.bat "영상파일경로"
    echo 예: play-right.bat "C:\Videos\myvideo.mp4"
    pause
    exit /b 1
)

echo ========================================
echo   오른쪽 PC - 비디오 월 재생
echo ========================================
echo.
echo 영상: %~1
echo 모드: 오른쪽 절반 (crop=iw/2:ih:iw/2:0)
echo.

mpv --fs --no-border --vf=crop=iw/2:ih:iw/2:0 "%~1"
