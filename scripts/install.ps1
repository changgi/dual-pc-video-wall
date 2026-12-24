# Dual PC Video Wall - 자동 설치 스크립트
# 관리자 권한으로 실행 필요

param(
    [ValidateSet("left", "right")]
    [string]$Position = "left"
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Dual PC Video Wall 설치 스크립트" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 관리자 권한 확인
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "[오류] 관리자 권한으로 실행해주세요!" -ForegroundColor Red
    Write-Host "PowerShell을 관리자로 실행 후 다시 시도하세요." -ForegroundColor Yellow
    exit 1
}

# winget 확인
$wingetPath = Get-Command winget -ErrorAction SilentlyContinue
if (-not $wingetPath) {
    Write-Host "[오류] winget이 설치되어 있지 않습니다." -ForegroundColor Red
    Write-Host "Windows 10 1709 이상 또는 Windows 11이 필요합니다." -ForegroundColor Yellow
    exit 1
}

Write-Host "[1/4] mpv 설치 중..." -ForegroundColor Green
winget install -e --id shinchiro.mpv --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[2/4] SyncPlay 설치 중..." -ForegroundColor Green
winget install -e --id Syncplay.Syncplay --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[3/4] FFmpeg 설치 중 (영상 분할용)..." -ForegroundColor Green
winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[4/4] mpv 설정 파일 복사 중..." -ForegroundColor Green

# mpv 설정 디렉토리 생성
$mpvConfigDir = "$env:APPDATA\mpv"
if (-not (Test-Path $mpvConfigDir)) {
    New-Item -ItemType Directory -Path $mpvConfigDir -Force | Out-Null
}

# 위치에 따른 설정 파일 복사
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$configDir = Join-Path (Split-Path -Parent $scriptDir) "config"

if ($Position -eq "left") {
    $configFile = Join-Path $configDir "mpv-left.conf"
    Write-Host "왼쪽 PC 설정 적용" -ForegroundColor Yellow
} else {
    $configFile = Join-Path $configDir "mpv-right.conf"
    Write-Host "오른쪽 PC 설정 적용" -ForegroundColor Yellow
}

if (Test-Path $configFile) {
    Copy-Item $configFile "$mpvConfigDir\mpv.conf" -Force
    Write-Host "설정 파일 복사 완료: $mpvConfigDir\mpv.conf" -ForegroundColor Green
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  설치 완료!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "다음 단계:" -ForegroundColor Yellow
Write-Host "1. SyncPlay 실행"
Write-Host "2. 같은 방 이름으로 접속"
Write-Host "3. 영상 파일 열기"
Write-Host ""
Write-Host "이 PC 위치: $Position" -ForegroundColor Cyan
