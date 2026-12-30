# Dual PC Video Wall

[![test](https://github.com/changgi/dual-pc-video-wall/actions/workflows/test.yml/badge.svg)](https://github.com/changgi/dual-pc-video-wall/actions/workflows/test.yml)

🌐 프로젝트 소개 페이지: https://changgi.github.io/dual-pc-video-wall/

일체형 PC 2대를 나란히 놓고, 하나의 영상을 좌우로 이어서 동기화 재생하는 비디오 월 도구 모음입니다.

```
┌─────────────┬─────────────┐
│ 일체형PC #1 │ 일체형PC #2 │
│   (왼쪽)    │   (오른쪽)   │
└─────────────┴─────────────┘
```

두 PC는 서로 다른 컴퓨터라서 케이블로 화면을 잇는 방식이 아닙니다. 각 PC가 같은 영상 파일을 열어 자기 쪽 절반만 보여 주고, 동기화 도구가 두 PC의 재생 위치를 네트워크로 맞춥니다. 합창단의 두 파트가 같은 악보를 보고 지휘자의 박자에 맞추는 것과 같습니다.

동기화 방식은 두 가지를 넣었습니다.

| 방식 | 실행 파일 | 맞는 정도(측정값) | 쓰는 곳 |
|------|-----------|-------------------|---------|
| **wallsync** (권장) | `start-wall-lan.bat` | 대체로 한 프레임(33ms) 이내 | PC들이 같은 공유기·같은 네트워크에 있을 때 (2대 이상) |
| Syncplay | `start-wall.bat` | 20~110ms 어긋난 채 유지 | 두 PC가 서로 직접 연결되지 않을 때(인터넷 경유) |

Syncplay는 여러 사람이 떨어져서 같이 영화를 보는 용도라, 1.3초 넘게 벌어지기 전에는 차이를 고치지 않습니다. 한 화면처럼 이어 붙이는 비디오 월에서는 그 정도 차이도 이음매에서 움직임이 어긋나 보입니다. 그래서 이 저장소에 프레임 단위로 맞추는 `wallsync`를 따로 만들었습니다. 측정 방법과 한계는 아래 "검증 상태"에 있습니다.

## 요구사항

- Windows 10/11 일체형 PC 2대 (화면 해상도가 같을 것, 예: 둘 다 1920×1080)
- 두 PC가 같은 네트워크에 연결 (유선 LAN 권장). Syncplay 방식은 인터넷만 되면 됨
- 같은 영상 파일을 양쪽 PC의 같은 경로에 복사

## 빠른 시작

### 1. 설치 (양쪽 PC 모두)

PowerShell을 관리자 권한으로 열고 이 폴더에서 실행합니다.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\install.ps1 -Position left     # 오른쪽 PC는 right
```

mpv(재생기), Python(wallsync 실행용), Syncplay, FFmpeg(영상 분할용)가 설치됩니다. 왼쪽(기준) PC는 `-OpenFirewall`을 붙이면 wallsync가 쓰는 UDP 8765 포트 수신 규칙도 추가합니다(개인·도메인 네트워크만). 직접 설치하려면:

```powershell
winget install -e --id shinchiro.mpv
winget install -e --id Python.Python.3.12
winget install -e --id Syncplay.Syncplay
winget install -e --id Gyan.FFmpeg
```

설치 후에는 **새 창을 열어야** 프로그램 경로가 인식됩니다.

### 2. 영상 복사

양쪽 PC의 같은 위치에 같은 파일을 둡니다. 예: `C:\Videos\myvideo.mp4`

### 3. 실행 (wallsync, 권장)

왼쪽 PC를 먼저 실행합니다. 오른쪽 PC가 연결될 때까지 멈춘 채 기다립니다.

```bat
scripts\start-wall-lan.bat left "C:\Videos\myvideo.mp4" fill
```

오른쪽 PC를 실행하면 같은 네트워크에서 왼쪽 PC를 자동으로 찾아 연결하고, 양쪽이 같이 재생을 시작합니다.

```bat
scripts\start-wall-lan.bat right "C:\Videos\myvideo.mp4" fill
```

자동으로 못 찾으면(오른쪽 창에 `기준 PC 응답이 없습니다`가 나옴) 끝에 왼쪽 PC의 IP 주소를 붙입니다. 주소는 왼쪽 PC 창에 표시됩니다.

```bat
scripts\start-wall-lan.bat right "C:\Videos\myvideo.mp4" fill 192.168.0.10
```

- 왼쪽 PC가 기준입니다. 왼쪽에서 일시정지(스페이스바)하거나 화살표 키로 건너뛰면 오른쪽이 따라옵니다. 오른쪽 PC에서 조작한 것은 곧 왼쪽 상태로 되돌아갑니다.
- 소리는 왼쪽 PC에서만 납니다.
- 처음 실행할 때 왼쪽 PC에 Windows 방화벽 창이 뜨면 "허용"을 눌러야 오른쪽 PC가 연결됩니다.
- 오른쪽 PC는 맞추는 동안 재생 속도를 잠깐씩(보통 0.5초 이내) 2~25% 올리거나 내립니다.
- 검은 창에 5초마다 `차이 +3 ms` 같은 상태가 나옵니다.
- 왼쪽 PC가 꺼져도 오른쪽은 혼자 계속 재생하고, 왼쪽이 다시 켜지면 다시 맞춥니다.
- mpv 옵션을 더 주려면 실행 전에 `set MPV_ARGS=--screen=1`처럼 넣습니다(예: 두 번째 모니터에 띄우기).

#### 처음 연결할 때: 재생 없이 연결만 확인

영상을 틀기 전에 두 PC가 서로 통하는지만 볼 수 있습니다. 왼쪽 PC에서 먼저 실행하고, 오른쪽 PC에서 실행하면 됩니다.

```bat
scripts\check-network.bat left
scripts\check-network.bat right
```

오른쪽 창에 `성공: 20회 중 20회 응답 ... 왕복 시간 최소 0.4 / 중앙 0.5 / 최대 0.9 ms`처럼 나오면 준비된 것입니다. `실패`가 나오면 창에 적힌 세 가지(왼쪽 PC 실행 여부, 방화벽, 같은 네트워크인지)를 차례로 확인하고, 자동으로 못 찾는 경우 `check-network.bat right 192.168.0.10`처럼 왼쪽 PC 주소를 붙입니다.

#### PC가 3대 이상일 때 (예: 2×2, 4대 한 줄)

실행 전에 `set GRID=가로x세로`로 배열을 알려 주고, 위치를 `열-행`으로 적습니다. 왼쪽 위가 `0-0`이고 그 PC가 기준입니다.

```
2x2 배열            4x1 배열
┌─────┬─────┐      ┌─────┬─────┬─────┬─────┐
│ 0-0 │ 1-0 │      │ 0-0 │ 1-0 │ 2-0 │ 3-0 │
├─────┼─────┤      └─────┴─────┴─────┴─────┘
│ 0-1 │ 1-1 │
└─────┴─────┘
```

```bat
set GRID=2x2
scripts\start-wall-lan.bat 0-0 "C:\Videos\myvideo.mp4" fill
scripts\start-wall-lan.bat 1-1 "C:\Videos\myvideo.mp4" fill
```

기준 PC는 나머지 PC가 모두 연결되면 재생을 시작합니다. 2×2 배열은 전체 비율이 16:9라 일반 영상이 잘리지 않고 꽉 찹니다.

### 3-1. 실행 (Syncplay, 인터넷 경유)

두 PC가 서로 직접 연결되지 않는 환경에서만 쓰세요.

```bat
scripts\start-wall.bat left  "C:\Videos\myvideo.mp4" fill wall01
scripts\start-wall.bat right "C:\Videos\myvideo.mp4" fill wall01
```

인수는 `위치 영상경로 [모드] [방이름] [서버주소]` 순서입니다. 방이름은 두 PC가 같아야 하고 남과 겹치지 않게 고유하게 정합니다(기본 `videowall`). 서버 기본값은 공용 서버 `syncplay.pl:8995`입니다.

두 PC가 접속한 뒤 한쪽에서 스페이스바를 누르면 같이 재생됩니다. 이를 위해 스크립트가 영상 폴더에 `syncplay.ini`를 만듭니다(Syncplay 기본 설정으로는 "모두 준비됨" 표시 전에 재생을 되돌리기 때문). 오른쪽 PC는 소리가 꺼집니다.

## 모드 고르기: half 와 fill

화면 2대를 붙이면 전체 비율이 32:9(가로로 아주 긴 띠)가 됩니다. 영상 비율에 따라 모드를 고릅니다.

| 영상 | 모드 | 결과 |
|------|------|------|
| 32:9 (예: 3840×1080) | `half` | 좌우로 반 나눠 그대로 꽉 참 |
| 16:9 (일반 영상) | `fill` | 영상 가운데 띠만 잘라 두 화면을 꽉 채움. **위아래가 각각 25%씩 잘림** |
| 16:9 | `half` | 잘리지 않지만 각 화면 좌우에 검은 여백이 생겨 가운데가 끊김 |

16:9 영상을 `half`로 틀면 각 화면이 세로로 긴 조각(8:9)을 받는데, mpv는 영상을 늘리지 않고 비율을 지키므로 좌우에 검은 띠가 남습니다. 신문 한 면을 반으로 접어 두 개의 가로 액자에 넣는 셈입니다. 화면을 빈틈없이 채우려면 `fill`을 쓰거나 처음부터 32:9로 영상을 만드세요.

```
16:9 원본            fill 로 쓰는 영역
┌──────────────┐     ┌──────────────┐
│              │     │░░░ 잘림 ░░░░░│
│              │  →  │ 왼쪽  │ 오른쪽│
│              │     │░░░ 잘림 ░░░░░│
└──────────────┘     └──────────────┘
```

사용하는 mpv 필터:

| 모드 | 왼쪽 | 오른쪽 |
|------|------|--------|
| half | `crop=iw/2:ih:0:0` | `crop=iw/2:ih:iw/2:0` |
| fill | `crop=iw/2:iw*9/32:0:(ih-iw*9/32)/2` | `crop=iw/2:iw*9/32:iw/2:(ih-iw*9/32)/2` |

`iw`, `ih`는 영상의 가로·세로 픽셀 수입니다. `crop=가로:세로:x시작:y시작` 형식이며, `iw*9/32`는 "가로의 9/32 높이"로 32:9 띠의 높이를 뜻합니다.

## 베젤(화면 테두리) 보정

두 화면 사이에는 테두리가 있어서, 보정 없이 틀면 그림이 테두리를 건너뛰어 이어집니다. 창문 두 짝으로 바깥 풍경을 볼 때 창틀 뒤 풍경은 가려지는 게 자연스러운데, 보정이 없으면 창틀 뒤가 없는 것처럼 풍경이 당겨 붙는 셈입니다. 사선이나 지나가는 물체가 이음매에서 꺾여 보이면 이 값을 넣으세요.

```bat
set BEZEL=0.04
scripts\start-wall-lan.bat left "C:\Videos\myvideo.mp4" fill
```

값은 `두 화면의 그림 사이 간격 ÷ 화면 한 대의 그림 가로 폭`입니다. 예: 그림 폭이 50cm이고 두 그림 사이(양쪽 테두리 합)가 2cm면 `2 ÷ 50 = 0.04`. 양쪽 PC에 **같은 값**을 넣어야 합니다. 테두리에 가려지는 만큼 그림이 덜 보이게 됩니다.

## 화면 지연 보정 (모니터마다 표시 속도가 다를 때)

재생 위치를 맞춰도 모니터가 화면을 내보내는 속도가 다르면 눈에는 어긋나 보일 수 있습니다. 두 사람이 동시에 말해도 한쪽 스피커가 멀리 있으면 늦게 들리는 것과 같습니다. 이럴 때는 따라오는 PC에서 실행 전에 보정값을 넣습니다.

```bat
set OFFSET_MS=30
scripts\start-wall-lan.bat right "C:\Videos\myvideo.mp4" fill
```

오른쪽 화면이 **늦게** 보이면 양수(그만큼 앞서 재생), **빨리** 보이면 음수를 넣습니다. 맞출 때는 막대가 화면을 가로지르는 시험 영상이 편합니다.

```powershell
.\scripts\make-test-video.ps1 -Shape wide -Sweep     # 32:9, half 모드용
.\scripts\make-test-video.ps1 -Shape normal -Sweep   # 16:9, fill 모드용
```

흰 세로 막대가 2초마다 왼쪽 끝에서 오른쪽 끝까지 지나가고, 1초·3초·5초...에 한가운데 이음매를 지납니다. 막대가 이음매에서 잠깐 사라졌다 나타나면 오른쪽이 늦은 것(양수로), 양쪽에 동시에 보이면 오른쪽이 빠른 것(음수로)입니다. 3840 폭 영상에서 막대는 1초에 1920픽셀을 가므로 33 ms(한 프레임) 어긋남이 약 64픽셀 틈으로 보입니다.

## 맞춘 값을 PC에 저장하기 (설정 파일)

현장에서 맞춘 테두리 보정값과 화면 지연 보정값은 PC마다 다릅니다. 매번 `set`으로 다시 넣지 않도록, PC마다 설정 파일 하나에 적어 둘 수 있습니다. 피아노를 조율한 뒤 그 상태가 악기에 남아 있는 것처럼, 한 번 맞춘 값이 그 PC에 남습니다.

`config\wall-local.cfg.example`을 `scripts\wall-local.cfg`로 복사해 값을 고칩니다.

```
BEZEL=0.04
OFFSET_MS=30
LOOP=1
```

한 줄에 `이름=값`을 등호 앞뒤 띄어쓰기 없이 적습니다. 쓸 수 있는 이름은 `GRID`, `BEZEL`, `LOOP`, `PORT`, `OFFSET_MS`, `MPV`, `MPV_ARGS`입니다. 실행 전에 `set`으로 넣은 값이 있으면 그 값이 우선하므로, 파일은 그대로 두고 한 번만 다른 값으로 시험해 볼 수 있습니다. 이 파일은 `start-wall-lan.bat`만 읽고, 저장소에는 올라가지 않습니다(PC마다 달라야 하므로).

## PC를 켜면 바로 재생되게 (바로가기)

전시처럼 매일 켜고 끄는 곳에서는 바로가기를 만들어 둡니다. `-Startup`을 붙이면 시작프로그램에 들어가 로그인과 함께 실행됩니다.

```powershell
.\scripts\make-shortcut.ps1 -Position left  -Video "C:\Videos\myvideo.mp4" -Mode fill -Loop -Startup
.\scripts\make-shortcut.ps1 -Position right -Video "C:\Videos\myvideo.mp4" -Mode fill -Loop -Startup
```

`-Grid 2x2`, `-Bezel 0.04`, `-OffsetMs 30`, `-Leader 192.168.0.10`도 줄 수 있습니다. 켜는 순서는 상관없습니다. 왼쪽 PC는 오른쪽이 연결될 때까지 기다리고, 오른쪽 PC는 왼쪽을 찾을 때까지 계속 시도합니다. 그만두려면 만들어진 바로가기(`Video Wall (left).lnk`)를 지우면 됩니다.

## 반복 재생

전시처럼 계속 돌릴 때는 양쪽 PC에서 실행 전에 `set LOOP=1`을 넣습니다. wallsync는 끝에서 처음으로 넘어가는 순간 잠깐(측정값 최대 0.3초) 어긋났다가 다시 맞춥니다.

## 프로젝트 구조

```
dual-pc-video-wall/
├── README.md
├── LICENSE
├── wallsync/
│   └── wallsync.py      # 같은 네트워크용 동기화 도구 (파이썬 표준 라이브러리만 사용)
├── tests/
│   ├── measure_sync.py  # 동기화 정확도 측정 (--network, --grid, --check)
│   ├── test_wallsync.py # mpv 없이 도는 회귀 시험 (격자 계산·상수·배치 파일 검사)
│   └── logpos.lua       # 측정용 mpv 스크립트
├── scripts/
│   ├── install.ps1      # 프로그램 설치
│   ├── start-wall-lan.bat  # wallsync 로 동기화 재생 (평소에 쓰는 것)
│   ├── check-network.bat   # 재생 없이 두 PC 사이 연결만 확인
│   ├── make-shortcut.ps1   # 바탕화면·시작프로그램 바로가기 만들기
│   ├── start-wall.bat   # Syncplay 로 동기화 재생 (인터넷 경유)
│   ├── play-left.bat    # 왼쪽 단독 재생 (화면 맞춤 확인용, 동기화 없음)
│   ├── play-right.bat   # 오른쪽 단독 재생
│   ├── split-video.ps1  # 영상을 미리 좌/우 파일로 분할
│   ├── make-test-video.ps1  # 화면 맞춤용 격자 시험 영상 생성
│   ├── gate_selftest.py # 게이트 자기시험 — 결함을 넣어 실제로 멈추는지
│   └── verify_doc_sync.py   # 문서–코드 수치 동기화 게이트
└── config/
    ├── wall-local.cfg.example  # PC마다 다른 보정값을 적어 두는 설정 파일의 본보기
    ├── mpv-left.conf    # (선택) mpv 기본 설정을 왼쪽용으로 고정
    └── mpv-right.conf   # (선택) 오른쪽용
```

`config/`의 파일은 `start-wall-lan.bat`이나 `start-wall.bat`을 쓰면 필요 없습니다. mpv를 어떻게 열어도 항상 절반만 보이게 고정하고 싶을 때만 `install.ps1 -Position left -ApplyMpvConfig`로 적용하세요(기존 설정은 `mpv.conf.bak`으로 백업).

## 화면 맞춤 확인

격자 시험 영상을 만들어 이음매와 동기화를 눈으로 확인할 수 있습니다. 화면에 흐르는 숫자가 양쪽에서 같으면 동기화가 맞는 것입니다.

```powershell
.\scripts\make-test-video.ps1 -Shape wide      # 32:9, half 모드용
.\scripts\make-test-video.ps1 -Shape normal    # 16:9, fill 모드용
```

동기화 없이 한 PC에서 자기 쪽 화면만 확인할 수도 있습니다.

```bat
scripts\play-left.bat "C:\Videos\myvideo.mp4" fill
```

## 대안: 영상을 미리 분할

PC 성능이 낮아 실시간 자르기가 버겁다면 파일을 미리 나눠 둡니다.

```powershell
.\scripts\split-video.ps1 -InputFile "C:\Videos\myvideo.mp4" -Layout horizontal -Fill
```

`myvideo_left.mp4`, `myvideo_right.mp4`가 생깁니다(오른쪽 파일은 소리 없음). `-Fill`을 빼면 half 방식으로 나눕니다. 분할 파일은 자르기 필터 없이 재생해야 하므로 `start-wall-lan.bat` 대신 wallsync를 직접 실행합니다.

```bat
py -3 wallsync\wallsync.py leader   --video "C:\Videos\myvideo_left.mp4"
py -3 wallsync\wallsync.py follower --video "C:\Videos\myvideo_right.mp4" --leader 192.168.0.10 --mute
```

`-Layout vertical`(상하 2대), `-Layout 2x2`(4대)도 지원합니다.

## 다른 배열의 필터

| 배열 | 위치 | 필터 |
|------|------|------|
| 상하 2대 | 위 / 아래 | `crop=iw:ih/2:0:0` / `crop=iw:ih/2:0:ih/2` |
| 2×2 4대 | 좌상 / 우상 | `crop=iw/2:ih/2:0:0` / `crop=iw/2:ih/2:iw/2:0` |
| 2×2 4대 | 좌하 / 우하 | `crop=iw/2:ih/2:0:ih/2` / `crop=iw/2:ih/2:iw/2:ih/2` |

2×2는 전체가 16:9이므로 일반 영상이 잘림 없이 꽉 찹니다.

## 문제 해결

| 증상 | 확인할 것 |
|------|-----------|
| 화면 좌우에 검은 띠 | 16:9 영상을 `half`로 재생 중. `fill`로 바꾸기 |
| 두 화면이 살짝 어긋남 | Syncplay 방식이면 `start-wall-lan.bat`으로 바꾸기. 유선 LAN 사용 |
| 오른쪽 PC에 `기준 PC 응답이 없습니다` | 왼쪽 PC가 먼저 실행 중인지 확인. 명령 끝에 왼쪽 PC의 IP 주소를 직접 붙이기. 왼쪽 PC 방화벽에서 UDP 8765 허용(`install.ps1 -OpenFirewall`). 두 PC가 같은 네트워크인지 확인 |
| `파이썬을 찾지 못했습니다` | `install.ps1` 실행 후 새 창에서 다시 시도 |
| 가운데 이음매에서 그림이 꺾여 보임 | 베젤 보정 값(`set BEZEL=...`)을 양쪽 PC에 같은 값으로 설정 |
| `mpv.exe 를 찾지 못했습니다` | 실행 전에 `set "MPV=C:\설치경로\mpv.exe"`로 위치 지정 |
| `Syncplay.exe 를 찾지 못했습니다` | 실행 전에 `set "SYNCPLAY=C:\설치경로\Syncplay.exe"`로 위치 지정 |
| 방 접속 실패 | 방화벽에서 Syncplay 허용, 서버 주소 확인 |
| 스크립트 실행이 차단됨 | `Set-ExecutionPolicy -Scope Process Bypass` 후 실행 |

## 검증 상태

### 동기화 정확도 측정

Linux 한 대에서 mpv 여러 개를 화면 출력 없이 실행하고, 0.25초마다 기준 쪽과 따라오는 쪽의 재생 위치 차이를 쟀습니다(30fps 영상, 640×360). `python3 tests/measure_sync.py`로 다시 잴 수 있습니다(`--network`, `--grid` 옵션 포함). 잴 때마다 값이 조금씩 달라집니다.

| 상황 | 중앙값 | 90% | 최대 |
|------|--------|-----|------|
| 평소 재생 | 0~15 ms | 2~27 ms | 40 ms |
| 기준 PC가 건너뛴 직후 3초 | 35 ms | 101 ms | 134 ms |
| 늦게 합류한 직후 3초 | 9 ms | 40 ms | 73 ms |
| 반복 재생에서 처음으로 넘어가는 순간 전후 | 15 ms | 52 ms | 52 ms |
| 일시정지 후 재개 직후 3초 | 23 ms | 26 ms | 26 ms |
| 2×2 배열 (기준 1대 + 3대, 자동 찾기) | 13~15 ms | 18~19 ms | 37 ms |

네트워크 지연을 흉내 낸 중계기를 사이에 넣고 잰 값(재생 시작 6초 뒤부터):

| 네트워크 | 중앙값 | 90% | 최대 |
|----------|--------|-----|------|
| 유선 LAN 수준 (왕복 1 ms, 흔들림 1 ms) | 15 ms | 19 ms | 20 ms |
| 와이파이 수준 (왕복 6 ms, 흔들림 10 ms, 유실 1%) | 2 ms | 33 ms | 35 ms |
| 나쁜 와이파이 (왕복 20 ms, 흔들림 40 ms, 유실 5%) | 3 ms | 35 ms | 64 ms |
| 가는 길만 느림 (30 ms / 2 ms) | 17 ms | 18 ms | 49 ms |

가는 길과 오는 길의 지연이 다르면 그 차이의 절반만큼 치우칩니다(왕복 시간의 절반을 편도 시간으로 보기 때문).

같은 조건(지연 없음)에서 Syncplay 1.7.6은 재생 시작 뒤 77~112 ms, 건너뛴 뒤 9~54 ms 어긋난 채로 유지됐습니다.

이 측정의 한계:

- 위치가 프레임 단위(33 ms)로 기록되므로, 표의 30 ms대 값은 "한 프레임 차이로 찍힌 순간"이고 그보다 작은 차이는 구분하지 못합니다.
- 같은 컴퓨터 안에서 잰 값입니다. 네트워크 지연은 흉내 낸 것이고, 모니터마다 다른 표시 지연은 반영되지 않았습니다.
- 화면 출력 없이 잰 값이라 실제 화면에서 이음매가 어떻게 보이는지는 확인하지 못했습니다.

### Linux 에서 확인한 것

- mpv 0.37 + Syncplay 1.7.6 으로 `start-wall.bat`과 같은 형태의 명령을 실행해, 자르기 필터·음소거 옵션이 mpv까지 전달되고(640×360 → 320×180) 건너뛰기가 상대 PC로 전달되는 것
- Syncplay 기본 설정에서는 한쪽의 재생 시작이 되돌려지고, 영상 폴더의 `syncplay.ini`(`readyatstart`, `unpauseaction = Always`)가 있으면 한 번에 같이 재생되는 것
- wallsync의 건너뛰기·늦은 합류·반복·일시정지 따라가기, 2×2 배열 4대 동시 재생, 기준 PC 자동 찾기(같은 컴퓨터 안에서)
- 격자 자르기 계산이 기존 FFmpeg 식과 같은 결과를 내는 것(1920×1080, 베젤 0.04 → 940×528)

### Windows 11 에서 확인한 것 (PowerShell 5.1, 사용자 폴더 이름에 공백이 있는 PC)

- `.ps1` 문법 검사 통과, 한글 메시지 정상 출력
- `make-test-video.ps1`로 1920×1080 시험 영상 생성, `split-video.ps1 -Fill`로 좌/우 960×540 파일 생성
- `.bat`의 사용법 안내, 잘못된 위치·없는 영상·프로그램 미설치 오류 처리, 베젤 보정 필터 문자열 생성
- winget 패키지 ID 4종(`shinchiro.mpv`, `Python.Python.3.12`, `Syncplay.Syncplay`, `Gyan.FFmpeg`)이 실제로 조회됨
- `start-wall-lan.bat`이 파이썬을 찾아 wallsync 를 실행하고, mpv 가 바로 꺼지면 오류로 끝나는 것. 2대(left/right)와 격자(`GRID=2x2`, `1-1`) 인수 처리, 잘못된 칸·모드 거부
- 격자 자르기 계산 결과가 Linux 와 같음
- `start-wall.bat`이 영상 폴더에 `syncplay.ini`를 만들고, 이미 있으면 그대로 두는 것
- wallsync 의 이름 있는 파이프 통신: mpv 대신 같은 방식으로 응답하는 가짜 서버를 띄워 요청 200회를 주고받음 (Python 3.14). 실제 mpv 와의 통신은 아래 자동 검사에서 확인

### 자동 검사 (GitHub Actions)

코드를 올릴 때마다 Linux 와 Windows 서버에서 실제 mpv 를 설치해 아래를 돌립니다. 결과는 저장소의 Actions 탭에서 볼 수 있습니다.

| 검사 | Linux | Windows |
|------|-------|---------|
| 동기화 정확도 (건너뛰기·늦은 합류·반복·일시정지) | ○ | ○ (이름 있는 파이프 통신) |
| 네트워크 지연·흔들림·유실 흉내 | ○ | - |
| 2×2 격자 4대 + 기준 PC 자동 찾기 | ○ | ○ |
| `start-wall-lan.bat` 좌·우 실제 실행 | - | ○ |
| `.ps1` 문법 (PowerShell 5.1) | - | ○ |
| `install.ps1` 실제 설치(winget)와 방화벽 규칙 추가 | - | ○ |
| 설치 직후 `start-wall-lan.bat`이 mpv 를 스스로 찾아 좌·우 실행 | - | ○ |
| `start-wall.bat`(Syncplay, 서버를 같은 컴퓨터에 띄움) 좌·우 실행 | - | ○ |
| 화면 지연 보정(`--offset 100` → 측정 차이 약 100 ms) | ○ | ○ |
| `check-network.bat` 좌·우, `make-shortcut.ps1`, 막대 시험 영상 생성 | - | ○ |
| 회귀 시험 44개 (mpv 없이 도는 격자 계산·상수·배치 파일 검사) | ○ | ○ |
| 게이트 자기시험(8케이스) · 문서–코드 수치 동기화 | ○ | - |

합격 기준은 안정 구간에서 차이의 중앙값 40 ms, 90% 값 80 ms 이내입니다. 첫 실행(Windows Server, mpv 실물)에서 평소 재생 중앙값 0~7 ms, 격자 13~16 ms 가 나왔습니다.

설치 검사에서 실제 결함을 하나 잡았습니다. winget 의 mpv 는 `C:\Program Files\MPV Player`에 설치되는데 배치 파일이 그 위치를 보지 않아 설치 직후 "mpv.exe 를 찾지 못했습니다"가 났고, 지금은 고쳐져 있습니다.

이 밖에 기준 PC가 꺼졌다 다시 켜지는 경우를 Linux 에서 따로 시험했습니다. 따라오는 PC는 혼자 계속 재생하다가, 기준 PC가 돌아오면 다시 찾아 맞춥니다(다시 맞춘 뒤 중앙값 10 ms).

### 아직 확인하지 못한 것

실제 장비에서 처음 돌릴 때는 [첫 실행 점검표](docs/FIRST-RUN.md)를 순서대로 따라가며 결과를 적어 두면, 아래 항목을 현장에서 확인할 수 있습니다.

- 실제 일체형 PC 두 대와 실제 모니터에서의 재생. 자동 검사는 한 컴퓨터 안에서 화면 출력 없이 돌리므로, 화면에서 이음매가 어떻게 보이는지와 모니터마다 다른 표시 지연, 베젤 보정의 실제 모습은 확인하지 못했습니다.
- 서로 다른 두 PC 사이에서의 기준 PC 자동 찾기. 같은 컴퓨터 안에서는 Linux·Windows 모두 동작했지만, 네트워크 장치가 여러 개인 PC에서는 못 찾을 수 있어 IP 직접 입력을 남겨 두었습니다.
- Syncplay 방식에서 공용 서버(`syncplay.pl`)를 거친 실행. 자동 검사는 같은 컴퓨터에 서버를 띄워 확인합니다.

## 🚦 게이트 (자기시험 · 문서 수치)

```bash
python3 tests/test_wallsync.py               # 회귀 시험 44개 — mpv 없이 도는 격자 계산·상수·배치 파일 검사
python3 scripts/gate_selftest.py             # 게이트 자기시험 — 결함을 넣어 실제로 멈추는지(8케이스)
python3 scripts/verify_doc_sync.py --gate    # 문서–코드 수치 동기화 — 지난 값이 현재 주장으로 남으면 실패
```

`scripts/gate_selftest.json` 이 `tests/test_wallsync.py` 회귀 시험 44개를 결함 주입 대상으로 삼는다(격자 자르기 계산 · 반복 재생 경계 · 건너뛰기 문턱 · 오른쪽 음소거 · 방화벽 포트 · winget mpv 경로 · 화면 지연 보정).
문서 수치는 `scripts/doc_sync_facts.json`(기본 포트 8765 · 상태 출력 5초마다 · 속도 조절 2~25% · 보정 0.5초 이내 · Syncplay 서버 8995 · 회귀 시험 44개 · 게이트 8케이스)을 저장소 실물과 대조한다.

## 라이선스

MIT License

## 만든 사람

Song Chang-gi
GitHub: https://github.com/changgi
Email: chgsong@naver.com
