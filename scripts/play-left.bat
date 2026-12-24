@echo off
chcp 65001 >nul
REM 왼쪽 PC용 재생 스크립트
REM 사용법: play-left.bat "영상파일경로"

if "%~1"=="" (
    echo 사용법: play-left.bat "영상파일경로"
    echo 예: play-left.bat "C:\Videos\myvideo.mp4"
    pause
    exit /b 1
)

echo ========================================
echo   왼쪽 PC - 비디오 월 재생
echo ========================================
echo.
echo 영상: %~1
echo 모드: 왼쪽 절반 (crop=iw/2:ih:0:0)
echo.

mpv --fs --no-border --vf=crop=iw/2:ih:0:0 "%~1"
