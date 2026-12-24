# 영상 분할 스크립트
# FFmpeg를 사용하여 영상을 좌/우 또는 상/하로 분할

param(
    [Parameter(Mandatory=$true)]
    [string]$InputFile,

    [ValidateSet("horizontal", "vertical", "2x2")]
    [string]$Layout = "horizontal",

    [string]$OutputDir = "",

    # horizontal 전용: 16:9 영상의 가운데 띠(32:9)만 잘라 두 화면을 꽉 채움
    [switch]$Fill
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  영상 분할 스크립트" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# FFmpeg 확인
$ffmpegPath = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpegPath) {
    Write-Host "[오류] FFmpeg가 설치되어 있지 않습니다." -ForegroundColor Red
    Write-Host "winget install Gyan.FFmpeg 로 설치하세요." -ForegroundColor Yellow
    exit 1
}

# 입력 파일 확인
if (-not (Test-Path $InputFile)) {
    Write-Host "[오류] 입력 파일을 찾을 수 없습니다: $InputFile" -ForegroundColor Red
    exit 1
}

# 출력 디렉토리 설정
if ([string]::IsNullOrEmpty($OutputDir)) {
    $OutputDir = Split-Path -Parent $InputFile
}

$baseName = [System.IO.Path]::GetFileNameWithoutExtension($InputFile)
$extension = [System.IO.Path]::GetExtension($InputFile)

Write-Host "입력 파일: $InputFile" -ForegroundColor White
Write-Host "출력 위치: $OutputDir" -ForegroundColor White
Write-Host "분할 방식: $Layout" -ForegroundColor White
Write-Host ""

switch ($Layout) {
    "horizontal" {
        # 좌우 분할 (2대)
        Write-Host "[1/2] 왼쪽 절반 생성 중..." -ForegroundColor Green
        $leftOutput = Join-Path $OutputDir "${baseName}_left${extension}"
        $h = "ih"; $y = "0"
        if ($Fill) { $h = "iw*9/32"; $y = "(ih-iw*9/32)/2" }
        ffmpeg -i $InputFile -vf "crop=iw/2:${h}:0:${y}" -c:a copy $leftOutput -y

        Write-Host "[2/2] 오른쪽 절반 생성 중..." -ForegroundColor Green
        $rightOutput = Join-Path $OutputDir "${baseName}_right${extension}"
        ffmpeg -i $InputFile -vf "crop=iw/2:${h}:iw/2:${y}" -an $rightOutput -y

        Write-Host ""
        Write-Host "완료!" -ForegroundColor Green
        Write-Host "PC1 (왼쪽): $leftOutput" -ForegroundColor Cyan
        Write-Host "PC2 (오른쪽): $rightOutput" -ForegroundColor Cyan
    }

    "vertical" {
        # 상하 분할 (2대)
        Write-Host "[1/2] 위쪽 절반 생성 중..." -ForegroundColor Green
        $topOutput = Join-Path $OutputDir "${baseName}_top${extension}"
        ffmpeg -i $InputFile -vf "crop=iw:ih/2:0:0" -c:a copy $topOutput -y

        Write-Host "[2/2] 아래쪽 절반 생성 중..." -ForegroundColor Green
        $bottomOutput = Join-Path $OutputDir "${baseName}_bottom${extension}"
        ffmpeg -i $InputFile -vf "crop=iw:ih/2:0:ih/2" -c:a copy $bottomOutput -y

        Write-Host ""
        Write-Host "완료!" -ForegroundColor Green
        Write-Host "PC1 (위): $topOutput" -ForegroundColor Cyan
        Write-Host "PC2 (아래): $bottomOutput" -ForegroundColor Cyan
    }

    "2x2" {
        # 4분할 (4대)
        Write-Host "[1/4] 좌상단 생성 중..." -ForegroundColor Green
        $tlOutput = Join-Path $OutputDir "${baseName}_topleft${extension}"
        ffmpeg -i $InputFile -vf "crop=iw/2:ih/2:0:0" -c:a copy $tlOutput -y

        Write-Host "[2/4] 우상단 생성 중..." -ForegroundColor Green
        $trOutput = Join-Path $OutputDir "${baseName}_topright${extension}"
        ffmpeg -i $InputFile -vf "crop=iw/2:ih/2:iw/2:0" -c:a copy $trOutput -y

        Write-Host "[3/4] 좌하단 생성 중..." -ForegroundColor Green
        $blOutput = Join-Path $OutputDir "${baseName}_bottomleft${extension}"
        ffmpeg -i $InputFile -vf "crop=iw/2:ih/2:0:ih/2" -c:a copy $blOutput -y

        Write-Host "[4/4] 우하단 생성 중..." -ForegroundColor Green
        $brOutput = Join-Path $OutputDir "${baseName}_bottomright${extension}"
        ffmpeg -i $InputFile -vf "crop=iw/2:ih/2:iw/2:ih/2" -c:a copy $brOutput -y

        Write-Host ""
        Write-Host "완료!" -ForegroundColor Green
        Write-Host "PC1 (좌상): $tlOutput" -ForegroundColor Cyan
        Write-Host "PC2 (우상): $trOutput" -ForegroundColor Cyan
        Write-Host "PC3 (좌하): $blOutput" -ForegroundColor Cyan
        Write-Host "PC4 (우하): $brOutput" -ForegroundColor Cyan
    }
}

Write-Host ""
Write-Host "각 PC에 해당하는 파일을 복사하고 SyncPlay로 동기화 재생하세요." -ForegroundColor Yellow
