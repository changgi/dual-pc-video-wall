# 🖥️ Dual PC Video Wall

일체형 PC 2대로 하나의 영상을 동기화 재생하는 비디오 월 시스템

```
┌─────────────┬─────────────┐
│ 일체형PC #1 │ 일체형PC #2 │
│   (왼쪽)    │   (오른쪽)   │
└─────────────┴─────────────┘
```

## 📋 요구사항

- Windows 10/11 일체형 PC 2대
- 같은 네트워크(WiFi 또는 LAN) 연결
- 동일한 영상 파일 (양쪽 PC에 복사)

## 🚀 빠른 시작

### 1단계: 양쪽 PC에 소프트웨어 설치

PowerShell을 **관리자 권한**으로 실행 후 (또는 `scripts\install.ps1 -Position left|right` 한 번 실행):

```powershell
# winget으로 설치
winget install -e --id shinchiro.mpv
winget install -e --id Syncplay.Syncplay
winget install -e --id Gyan.FFmpeg   # 영상 분할을 쓸 때만
```

또는 직접 다운로드:
- [mpv](https://mpv.io/installation/)
- [SyncPlay](https://syncplay.pl/download/)

### 2단계: 영상 파일 준비

**양쪽 PC의 같은 경로**에 동일한 영상 파일을 복사합니다.

```
예: C:\Videos\myvideo.mp4
```

### 3단계: SyncPlay 설정

양쪽 PC에서 SyncPlay 실행 후 동일하게 설정:

| 설정 항목 | 값 |
|----------|-----|
| 서버 주소 | `syncplay.pl:8995` (공용) 또는 한쪽 PC의 IP |
| 방 이름 | 같은 이름 (예: `myroom123`) |
| 사용자 이름 | 각각 다르게 (예: `PC1`, `PC2`) |
| 미디어 플레이어 | mpv 경로 선택 |

### 4단계: mpv 추가 인수 설정

SyncPlay 설정 → 추가 플레이어 인수:

**PC #1 (왼쪽 절반):**
```
--fs --vf=crop=iw/2:ih:0:0
```

**PC #2 (오른쪽 절반):**
```
--fs --vf=crop=iw/2:ih:iw/2:0
```

### 5단계: 재생

1. 양쪽 SyncPlay가 같은 방에 접속 확인
2. 한쪽에서 영상 파일 열기
3. 자동 동기화 재생!

---

## 📁 프로젝트 구조

```
dual-pc-video-wall/
├── README.md
├── LICENSE
├── scripts/
│   ├── install.ps1      # 자동 설치 스크립트
│   ├── split-video.ps1  # 영상 분할 스크립트
│   ├── play-left.bat    # 왼쪽 PC 재생
│   └── play-right.bat   # 오른쪽 PC 재생
└── config/
    ├── mpv-left.conf    # 왼쪽 PC mpv 설정
    └── mpv-right.conf   # 오른쪽 PC mpv 설정
```

---

## 🎬 배열 옵션

### 좌우 배열 (기본)
```
┌───────┬───────┐
│ PC #1 │ PC #2 │
└───────┴───────┘
```

| PC | crop 필터 |
|----|-----------|
| 왼쪽 | `crop=iw/2:ih:0:0` |
| 오른쪽 | `crop=iw/2:ih:iw/2:0` |

### 상하 배열
```
┌───────┐
│ PC #1 │
├───────┤
│ PC #2 │
└───────┘
```

| PC | crop 필터 |
|----|-----------|
| 위 | `crop=iw:ih/2:0:0` |
| 아래 | `crop=iw:ih/2:0:ih/2` |

### 2x2 배열 (4대)
```
┌───────┬───────┐
│ PC #1 │ PC #2 │
├───────┼───────┤
│ PC #3 │ PC #4 │
└───────┴───────┘
```

| PC | crop 필터 |
|----|-----------|
| 좌상 | `crop=iw/2:ih/2:0:0` |
| 우상 | `crop=iw/2:ih/2:iw/2:0` |
| 좌하 | `crop=iw/2:ih/2:0:ih/2` |
| 우하 | `crop=iw/2:ih/2:iw/2:ih/2` |

---

## 🔧 대안: 영상 미리 분할

동기화가 불안정하면 FFmpeg로 영상을 미리 분할:

```powershell
# 왼쪽 절반 (PC1용)
ffmpeg -i input.mp4 -vf "crop=iw/2:ih:0:0" left.mp4

# 오른쪽 절반 (PC2용)
ffmpeg -i input.mp4 -vf "crop=iw/2:ih:iw/2:0" right.mp4
```

> 분할한 두 파일에는 소리가 똑같이 들어갑니다. 양쪽 PC에서 동시에 소리가 나면 울릴 수 있으니 한쪽 PC는 음소거(mpv에서 `m` 키)하세요.

또는 `scripts/split-video.ps1` 스크립트 사용:

```powershell
.\scripts\split-video.ps1 -InputFile "C:\Videos\myvideo.mp4" -Layout "horizontal"
```

---

## ⚠️ 문제 해결

| 문제 | 해결 방법 |
|------|-----------|
| 싱크가 안 맞음 | 유선 LAN 연결 권장, WiFi 지연 발생 가능 |
| 영상이 늘어남 | 원본 32:9 또는 21:9 비율 영상 사용 |
| mpv가 실행 안 됨 | SyncPlay에서 mpv.exe 경로 직접 지정 |
| 방 접속 실패 | 방화벽에서 SyncPlay 허용 |

---

## 📺 최적 영상 비율

| 배열 | 최적 비율 | 해상도 예시 |
|------|-----------|-------------|
| 좌우 2대 | 32:9 | 3840×1080 |
| 상하 2대 | 8:9 | 1920×2160 |
| 2×2 (4대) | 16:9 | 3840×2160 (4K) |

일반 16:9 영상을 좌우 2대에 나누면 각 화면이 8:9가 되어 세로로 늘어나 보입니다.
원본 비율을 유지하려면 처음부터 32:9 영상을 제작하거나, `--keepaspect` 옵션을 사용하세요.

---

## 📄 라이선스

MIT License

## 👤 Author

Song Chang-gi (카일)  
GitHub: https://github.com/changgi  
Email: chgsong@naver.com
