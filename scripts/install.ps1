# Dual PC Video Wall - 자동 설치 스크립트
# 관리자 권한으로 실행 필요

param(
    [ValidateSet("left", "right")]
    [string]$Position = "left",

    # 지정하면 이 PC의 mpv 기본 설정을 비디오 월용으로 덮어씀 (mpv가 항상 절반만 표시)
    [switch]$ApplyMpvConfig,

    # 지정하면 wallsync 용 방화벽 규칙(UDP 8765 수신 허용)을 추가함. 기준(왼쪽) PC에서만 필요
    [switch]$OpenFirewall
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

Write-Host "[1/5] mpv 설치 중..." -ForegroundColor Green
winget install -e --id shinchiro.mpv --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[2/5] SyncPlay 설치 중..." -ForegroundColor Green
winget install -e --id Syncplay.Syncplay --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[3/5] FFmpeg 설치 중 (영상 분할용)..." -ForegroundColor Green
winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "[4/5] Python 설치 중 (wallsync 동기화용)..." -ForegroundColor Green
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements

if ($OpenFirewall) {
    $ruleName = "dual-pc-video-wall wallsync (UDP 8765)"
    if (-not (Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol UDP -LocalPort 8765 -Action Allow -Profile Private,Domain | Out-Null
        Write-Host "방화벽 규칙 추가: $ruleName (개인/도메인 네트워크만)" -ForegroundColor Yellow
    } else {
        Write-Host "방화벽 규칙이 이미 있습니다: $ruleName" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "[5/5] mpv 설정 파일..." -ForegroundColor Green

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

if (-not $ApplyMpvConfig) {
    Write-Host "mpv 기본 설정은 건드리지 않았습니다. (start-wall.bat 사용 시 불필요)" -ForegroundColor Yellow
} elseif (Test-Path $configFile) {
    $target = "$mpvConfigDir\mpv.conf"
    if (Test-Path $target) {
        Copy-Item $target "$target.bak" -Force
        Write-Host "기존 설정 백업: $target.bak" -ForegroundColor Yellow
    }
    Copy-Item $configFile $target -Force
    Write-Host "설정 파일 복사 완료: $target" -ForegroundColor Green
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  설치 완료!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "다음 단계:" -ForegroundColor Yellow
Write-Host "1. 새 창(터미널)을 열기 - 설치된 프로그램 경로가 새 창부터 적용됩니다"
Write-Host "2. 양쪽 PC의 같은 경로에 영상 파일 복사"
Write-Host "3. scripts\start-wall-lan.bat $Position ""영상경로"" fill 실행 (오른쪽 PC는 끝에 왼쪽 PC의 IP 주소)"
Write-Host ""
Write-Host "이 PC 위치: $Position" -ForegroundColor Cyan
