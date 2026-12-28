# 바탕화면(또는 시작프로그램)에 비디오 월 실행 바로가기를 만듦
# 전시처럼 PC를 켜면 바로 재생되게 할 때는 -Startup 을 붙임
#
# 예: .\make-shortcut.ps1 -Position left  -Video "C:\Videos\myvideo.mp4" -Mode fill -Loop
#     .\make-shortcut.ps1 -Position right -Video "C:\Videos\myvideo.mp4" -Mode fill -Loop -Startup

param(
    # left / right, 또는 격자 칸 (예: 0-0, 1-1)
    [Parameter(Mandatory=$true)]
    [string]$Position,

    [Parameter(Mandatory=$true)]
    [string]$Video,

    [ValidateSet("half", "fill")]
    [string]$Mode = "fill",

    # 3대 이상일 때 배열 (예: 2x2). 비우면 2대(2x1)
    [string]$Grid = "",

    # 기준 PC의 IP 주소. 비우면 자동으로 찾음
    [string]$Leader = "",

    [double]$Bezel = 0,

    [int]$OffsetMs = 0,

    [switch]$Loop,

    # 바탕화면 대신 시작프로그램 폴더에 만듦 (로그인하면 자동 실행)
    [switch]$Startup,

    # 바로가기를 만들 폴더를 직접 지정 (시험용)
    [string]$OutputDir = ""
)

$bat = Join-Path $PSScriptRoot "start-wall-lan.bat"
if (-not (Test-Path $bat)) {
    Write-Host "[오류] start-wall-lan.bat 을 찾지 못했습니다: $bat" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $Video)) {
    Write-Host "[주의] 영상 파일이 지금은 없습니다: $Video" -ForegroundColor Yellow
}

# cmd 가 실행할 한 줄: 환경변수 설정 뒤 배치 파일 호출
$sets = @()
if ($Grid)          { $sets += "set GRID=$Grid" }
if ($Bezel -ne 0)   { $sets += "set BEZEL=" + $Bezel.ToString([System.Globalization.CultureInfo]::InvariantCulture) }
if ($OffsetMs -ne 0){ $sets += "set OFFSET_MS=$OffsetMs" }
if ($Loop)          { $sets += "set LOOP=1" }
$call = "`"$bat`" $Position `"$Video`" $Mode"
if ($Leader) { $call += " $Leader" }
$line = (($sets + $call) -join "&& ")

if ($OutputDir) { $dir = $OutputDir }
elseif ($Startup) { $dir = [Environment]::GetFolderPath("Startup") }
else { $dir = [Environment]::GetFolderPath("Desktop") }
$lnk = Join-Path $dir "Video Wall ($Position).lnk"

$shell = New-Object -ComObject WScript.Shell
$sc = $shell.CreateShortcut($lnk)
$sc.TargetPath = "$env:SystemRoot\System32\cmd.exe"
$sc.Arguments = "/c `"$line`""
$sc.WorkingDirectory = $PSScriptRoot
$sc.WindowStyle = 7   # 최소화된 창으로 시작
$sc.Description = "dual-pc-video-wall ($Position)"
$sc.Save()

Write-Host "바로가기를 만들었습니다: $lnk" -ForegroundColor Green
Write-Host "실행 내용: cmd /c `"$line`"" -ForegroundColor Gray
if ($Startup) {
    Write-Host "이 PC에 로그인하면 자동으로 실행됩니다. 그만두려면 이 바로가기를 지우세요." -ForegroundColor Yellow
}
