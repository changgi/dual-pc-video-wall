# 화면 맞춤용 시험 영상 생성 (격자 + 움직이는 무늬 + 시간 표시)
# 두 화면의 이음매와 동기화 상태를 눈으로 확인할 때 사용

param(
    # wide = 32:9 (3840x1080, half 모드용) / normal = 16:9 (1920x1080, fill 모드용)
    [ValidateSet("wide", "normal")]
    [string]$Shape = "wide",

    [int]$Seconds = 60,

    [string]$OutputFile = ""
)

$ffmpegPath = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpegPath) {
    Write-Host "[오류] FFmpeg가 설치되어 있지 않습니다. install.ps1 을 먼저 실행하세요." -ForegroundColor Red
    exit 1
}

if ($Shape -eq "wide") { $size = "3840x1080" } else { $size = "1920x1080" }
if ([string]::IsNullOrEmpty($OutputFile)) { $OutputFile = "test-$Shape.mp4" }

ffmpeg -y -f lavfi -i "testsrc2=size=${size}:rate=30:duration=$Seconds" `
    -vf "drawgrid=w=240:h=270:t=2:c=white@0.5" -pix_fmt yuv420p $OutputFile

if ($LASTEXITCODE -eq 0) {
    Write-Host "생성 완료: $OutputFile ($size, ${Seconds}초)" -ForegroundColor Green
    Write-Host "양쪽 PC의 같은 경로에 복사한 뒤 start-wall.bat 으로 재생하세요." -ForegroundColor Yellow
} else {
    Write-Host "[오류] 영상 생성에 실패했습니다." -ForegroundColor Red
    exit 1
}
