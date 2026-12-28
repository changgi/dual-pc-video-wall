# 화면 맞춤용 시험 영상 생성 (격자 + 움직이는 무늬 + 시간 표시)
# 두 화면의 이음매와 동기화 상태를 눈으로 확인할 때 사용

param(
    # wide = 32:9 (3840x1080, half 모드용) / normal = 16:9 (1920x1080, fill 모드용)
    [ValidateSet("wide", "normal")]
    [string]$Shape = "wide",

    [int]$Seconds = 60,

    # 지정하면 흰 세로 막대가 2초마다 화면 전체를 가로지르는 영상을 만듦 (이음매에서 동기화를 눈으로 맞출 때)
    [switch]$Sweep,

    [string]$OutputFile = ""
)

$ffmpegPath = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpegPath) {
    Write-Host "[오류] FFmpeg가 설치되어 있지 않습니다. install.ps1 을 먼저 실행하세요." -ForegroundColor Red
    exit 1
}

if ($Shape -eq "wide") { $size = "3840x1080" } else { $size = "1920x1080" }
if ([string]::IsNullOrEmpty($OutputFile)) {
    if ($Sweep) { $OutputFile = "test-$Shape-sweep.mp4" } else { $OutputFile = "test-$Shape.mp4" }
}

if ($Sweep) {
    # 막대는 1초, 3초, 5초...에 화면 한가운데(2대 배열의 이음매)를 지남
    ffmpeg -y -f lavfi -i "testsrc2=size=${size}:rate=30:duration=$Seconds" `
        -f lavfi -i "color=white:size=24x1080:rate=30:duration=$Seconds" `
        -filter_complex "[0:v]eq=brightness=-0.35[bg];[bg][1:v]overlay=x='mod(t*W/2\,W)':y=0:shortest=1,drawgrid=w=240:h=270:t=2:c=white@0.4" `
        -pix_fmt yuv420p $OutputFile
} else {
    ffmpeg -y -f lavfi -i "testsrc2=size=${size}:rate=30:duration=$Seconds" `
        -vf "drawgrid=w=240:h=270:t=2:c=white@0.5" -pix_fmt yuv420p $OutputFile
}

if ($LASTEXITCODE -eq 0) {
    Write-Host "생성 완료: $OutputFile ($size, ${Seconds}초)" -ForegroundColor Green
    Write-Host "양쪽 PC의 같은 경로에 복사한 뒤 start-wall-lan.bat 으로 재생하세요." -ForegroundColor Yellow
    if ($Sweep) {
        Write-Host "막대가 이음매를 지날 때 끊기거나 겹쳐 보이면 따라오는 PC에서 set OFFSET_MS=값 으로 맞추세요." -ForegroundColor Yellow
    }
} else {
    Write-Host "[오류] 영상 생성에 실패했습니다." -ForegroundColor Red
    exit 1
}
