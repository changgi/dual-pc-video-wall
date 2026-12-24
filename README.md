# Dual PC Video Wall

일체형 PC 2대를 나란히 놓고, 하나의 영상을 좌우로 이어서 동기화 재생하는 비디오 월 도구 모음입니다.

```
┌─────────────┬─────────────┐
│ 일체형PC #1 │ 일체형PC #2 │
│   (왼쪽)    │   (오른쪽)   │
└─────────────┴─────────────┘
```

두 PC는 서로 다른 컴퓨터라서 케이블로 화면을 잇는 방식이 아닙니다. 각 PC가 같은 영상 파일을 열어 자기 쪽 절반만 보여 주고, [Syncplay](https://syncplay.pl)가 두 PC의 재생 위치를 네트워크로 맞춥니다. 합창단의 두 파트가 같은 악보를 보고 지휘자(Syncplay)의 박자에 맞추는 것과 같습니다.

## 요구사항

- Windows 10/11 일체형 PC 2대 (화면 해상도가 같을 것, 예: 둘 다 1920×1080)
- 두 PC가 인터넷 또는 같은 네트워크에 연결 (유선 LAN 권장)
- 같은 영상 파일을 양쪽 PC의 같은 경로에 복사

## 빠른 시작

### 1. 설치 (양쪽 PC 모두)

PowerShell을 관리자 권한으로 열고 이 폴더에서 실행합니다.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\install.ps1 -Position left     # 오른쪽 PC는 right
```

mpv(재생기), Syncplay(동기화), FFmpeg(영상 분할용)가 설치됩니다. 직접 설치하려면:

```powershell
winget install -e --id shinchiro.mpv
winget install -e --id Syncplay.Syncplay
winget install -e --id Gyan.FFmpeg
```

설치 후에는 **새 창을 열어야** 프로그램 경로가 인식됩니다.

### 2. 영상 복사

양쪽 PC의 같은 위치에 같은 파일을 둡니다. 예: `C:\Videos\myvideo.mp4`

### 3. 실행

왼쪽 PC:

```bat
scripts\start-wall.bat left "C:\Videos\myvideo.mp4" fill wall01
```

오른쪽 PC:

```bat
scripts\start-wall.bat right "C:\Videos\myvideo.mp4" fill wall01
```

인수는 `위치 영상경로 [모드] [방이름] [서버주소]` 순서입니다.

| 인수 | 값 | 기본값 |
|------|-----|--------|
| 위치 | `left` / `right` | (필수) |
| 모드 | `half` / `fill` (아래 설명) | `half` |
| 방이름 | 두 PC가 같은 값. 남과 겹치지 않게 고유하게 | `videowall` |
| 서버주소 | Syncplay 서버 | `syncplay.pl:8995` (공용) |

한쪽에서 스페이스바로 재생/일시정지하면 다른 쪽도 따라옵니다. 오른쪽 PC는 소리가 자동으로 꺼집니다(양쪽에서 동시에 나면 울리기 때문).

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
scripts\start-wall.bat left "C:\Videos\myvideo.mp4" fill wall01
```

값은 `두 화면의 그림 사이 간격 ÷ 화면 한 대의 그림 가로 폭`입니다. 예: 그림 폭이 50cm이고 두 그림 사이(양쪽 테두리 합)가 2cm면 `2 ÷ 50 = 0.04`. 양쪽 PC에 **같은 값**을 넣어야 합니다. 테두리에 가려지는 만큼 그림이 덜 보이게 됩니다.

## 반복 재생

전시처럼 계속 돌릴 때는 실행 전에 `set LOOP=1`을 넣습니다. 영상이 끝나고 처음으로 돌아가는 순간 두 PC가 잠깐 어긋났다가 Syncplay가 다시 맞출 수 있습니다.

## 프로젝트 구조

```
dual-pc-video-wall/
├── README.md
├── LICENSE
├── scripts/
│   ├── install.ps1      # 프로그램 설치
│   ├── start-wall.bat   # Syncplay + mpv 동기화 재생 (평소에 쓰는 것)
│   ├── play-left.bat    # 왼쪽 단독 재생 (화면 맞춤 확인용, 동기화 없음)
│   ├── play-right.bat   # 오른쪽 단독 재생
│   ├── split-video.ps1  # 영상을 미리 좌/우 파일로 분할
│   └── make-test-video.ps1  # 화면 맞춤용 격자 시험 영상 생성
└── config/
    ├── mpv-left.conf    # (선택) mpv 기본 설정을 왼쪽용으로 고정
    └── mpv-right.conf   # (선택) 오른쪽용
```

`config/`의 파일은 `start-wall.bat`을 쓰면 필요 없습니다. mpv를 어떻게 열어도 항상 절반만 보이게 고정하고 싶을 때만 `install.ps1 -Position left -ApplyMpvConfig`로 적용하세요(기존 설정은 `mpv.conf.bak`으로 백업).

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

`myvideo_left.mp4`, `myvideo_right.mp4`가 생깁니다(오른쪽 파일은 소리 없음). `-Fill`을 빼면 half 방식으로 나눕니다. 이 경우 두 PC가 서로 다른 파일을 열게 되므로 Syncplay가 "파일이 다르다"고 알릴 수 있지만 재생 위치 동기화는 그대로 됩니다. 분할 파일은 mpv로 그냥 전체화면 재생하면 되고, Syncplay 창에서 직접 파일을 여세요(`start-wall.bat`은 자르기 필터를 또 적용하므로 분할 파일에는 쓰지 않습니다).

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
| 두 화면이 살짝 어긋남 | 유선 LAN 사용. 공용 서버 대신 같은 네트워크 안에 Syncplay 서버를 두면 지연이 줄어듦 |
| 가운데 이음매에서 그림이 꺾여 보임 | 베젤 보정 값(`set BEZEL=...`)을 양쪽 PC에 같은 값으로 설정 |
| `mpv.exe 를 찾지 못했습니다` | 실행 전에 `set "MPV=C:\설치경로\mpv.exe"`로 위치 지정 |
| `Syncplay.exe 를 찾지 못했습니다` | 실행 전에 `set "SYNCPLAY=C:\설치경로\Syncplay.exe"`로 위치 지정 |
| 방 접속 실패 | 방화벽에서 Syncplay 허용, 서버 주소 확인 |
| 스크립트 실행이 차단됨 | `Set-ExecutionPolicy -Scope Process Bypass` 후 실행 |

## 검증 상태

Windows 11 (PowerShell 5.1, 사용자 폴더 이름에 공백이 있는 PC)에서 확인한 것:

- `.ps1` 3종 문법 검사 통과, 한글 메시지 정상 출력
- `make-test-video.ps1`로 1920×1080 시험 영상 생성
- `split-video.ps1 -Fill`로 좌/우 960×540 파일 생성 (경로에 공백 포함)
- `.bat` 3종의 사용법 안내, 잘못된 위치·없는 영상·프로그램 미설치 오류 처리, 베젤 보정 필터 문자열 생성
- winget 패키지 ID 3종(`shinchiro.mpv`, `Syncplay.Syncplay`, `Gyan.FFmpeg`)이 실제로 조회됨

아직 확인하지 못한 것:

- `install.ps1`의 실제 설치 (관리자 권한 설치는 실행해 보지 않음)
- mpv·Syncplay가 설치된 상태에서의 실제 재생과 두 PC 간 동기화
- 실제 화면에서 베젤 보정 이음매가 자연스러운지

## 라이선스

MIT License

## 만든 사람

Song Chang-gi
GitHub: https://github.com/changgi
Email: chgsong@naver.com
