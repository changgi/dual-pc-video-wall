#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wallsync·배치 스크립트 회귀 시험 — mpv 없이 도는 단위 시험.

    python3 tests/test_wallsync.py          (또는 python -m unittest discover -s tests)

실제 mpv 를 띄워 동기화 정확도를 재는 검사는 tests/measure_sync.py 가 따로 맡는다.
여기서는 mpv·ffmpeg 없이도 도는 것만 시험한다 — 격자 자르기 계산, 반복 재생 경계,
동기화 상수 기본값, 가짜 mpv 로 본 apply_grid, 배치·설치 스크립트의 기본값 일치.

왜 정적 검사까지 넣나
  2026-12-27 자동 검사에서 winget 이 설치한 mpv(`C:\\Program Files\\MPV Player`)를
  배치 파일이 찾지 못하는 결함이 있었다. 배치 파일은 mpv 없이도 소스를 읽어
  "오른쪽 PC 음소거", "기본 포트 8765", "방 이름 videowall" 같은 약속이 남아 있는지
  바로 확인할 수 있다. 약속이 깨지면 scripts/gate_selftest.py 의 결함 주입 시험이
  이 시험을 통해 빨간불이 되는지 확인한다.
"""
import io
import os
import pathlib
import re
import types
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
WALLSYNC_DIR = ROOT / "wallsync"
if str(WALLSYNC_DIR) not in os.sys.path:
    os.sys.path.insert(0, str(WALLSYNC_DIR))

# 게이트 자기시험(scripts/gate_selftest.py)은 wallsync.py 를 잠깐 고쳐 시험을 돌린 뒤
# 원래 바이트로 되돌린다. .pyc 는 "수정 시각(초) + 크기"로 최신 여부를 가리므로,
# 같은 초 안에 되돌아오면 결함이 든 .pyc 가 남아 다음 시험이 잘못된 상수를 읽는다.
# 시험은 .pyc 를 쓰지 않게 해 그 틈을 없앤다.
os.sys.dont_write_bytecode = True

import wallsync  # noqa: E402  (wallsync/wallsync.py — 표준 라이브러리만 씀)


def read_text(rel):
    return (ROOT / rel).read_text(encoding="utf-8-sig", errors="replace")


class GridCropTest(unittest.TestCase):
    """grid_crop — README 에 적은 계산 예와 격자 칸 배치."""

    def test_readme_example_1920_1080_bezel_004(self):
        # README: "격자 자르기 계산이 기존 FFmpeg 식과 같은 결과를 내는 것(1920×1080, 베젤 0.04 → 940×528)"
        left = wallsync.grid_crop(1920, 1080, 2, 1, 0, 0, fit="fill", bezel=0.04)
        right = wallsync.grid_crop(1920, 1080, 2, 1, 1, 0, fit="fill", bezel=0.04)
        self.assertEqual(left, (940, 528, 0, 275))
        self.assertEqual(right, (940, 528, 979, 275))

    def test_2x2_640x360_cell_is_320x180(self):
        # README/measure_sync: 640×360 영상을 2×2 로 나누면 칸 출력 크기 320x180
        got = [[wallsync.grid_crop(640, 360, 2, 2, c, r, fit="fill") for c in range(2)] for r in range(2)]
        self.assertEqual([[cell[:2] for cell in row] for row in got],
                         [[(320, 180), (320, 180)], [(320, 180), (320, 180)]])
        self.assertEqual(got[0][0], (320, 180, 0, 0))
        self.assertEqual(got[0][1], (320, 180, 320, 0))
        self.assertEqual(got[1][0], (320, 180, 0, 180))
        self.assertEqual(got[1][1], (320, 180, 320, 180))

    def test_2x2_1920x1080_fills_without_gaps(self):
        cells = [wallsync.grid_crop(1920, 1080, 2, 2, c, r, fit="fill") for r in range(2) for c in range(2)]
        self.assertEqual(cells, [(960, 540, 0, 0), (960, 540, 960, 0),
                                 (960, 540, 0, 540), (960, 540, 960, 540)])

    def test_4x1_row_tiles_across_the_width(self):
        cells = [wallsync.grid_crop(1920, 1080, 4, 1, c, 0, fit="fill") for c in range(4)]
        self.assertEqual([c[2] for c in cells], [0, 480, 960, 1440])
        self.assertEqual({(c[0], c[1], c[3]) for c in cells}, {(480, 270, 405)})
        self.assertEqual(sum(c[0] for c in cells), 1920)

    def test_half_mode_keeps_full_resolution(self):
        # 3840×1080(32:9) 영상을 half 로: 좌우로 반씩 그대로
        left = wallsync.grid_crop(3840, 1080, 2, 1, 0, 0, fit="half")
        right = wallsync.grid_crop(3840, 1080, 2, 1, 1, 0, fit="half")
        self.assertEqual(left, (1920, 1080, 0, 0))
        self.assertEqual(right, (1920, 1080, 1920, 0))

    def test_bezel_narrows_and_shifts_cells(self):
        plain = wallsync.grid_crop(1920, 1080, 2, 1, 1, 0, fit="fill", bezel=0.0)
        bezel = wallsync.grid_crop(1920, 1080, 2, 1, 1, 0, fit="fill", bezel=0.04)
        self.assertLess(bezel[0], plain[0])
        self.assertGreater(bezel[2], plain[2])

    def test_output_dimensions_are_even(self):
        # 홀수 폭은 FFmpeg crop / yuv420p 에서 문제가 되므로 항상 짝수로 맞춘다
        for iw, ih in [(640, 360), (1920, 1080), (1280, 720), (1366, 768), (3840, 1080)]:
            for cols, rows in [(2, 1), (2, 2), (4, 1), (1, 2)]:
                for fit in ("fill", "half"):
                    w, h, _, _ = wallsync.grid_crop(iw, ih, cols, rows, 0, 0, fit=fit)
                    self.assertEqual((w % 2, h % 2), (0, 0), "%dx%d %dx%d %s" % (iw, ih, cols, rows, fit))


class WrapTest(unittest.TestCase):
    """wrap — 반복 재생에서 끝과 처음을 넘나들 때 가까운 쪽 차이."""

    def test_loop_crosses_boundary(self):
        self.assertAlmostEqual(wallsync.wrap(-9.8, 10.0, True), 0.2, places=6)
        self.assertAlmostEqual(wallsync.wrap(9.8, 10.0, True), -0.2, places=6)
        self.assertAlmostEqual(wallsync.wrap(0.5, 10.0, True), 0.5, places=6)

    def test_no_loop_returns_error_unchanged(self):
        self.assertEqual(wallsync.wrap(-9.8, 10.0, False), -9.8)
        self.assertEqual(wallsync.wrap(3.0, 10.0, False), 3.0)

    def test_loop_without_duration_is_safe(self):
        self.assertEqual(wallsync.wrap(3.0, 0, True), 3.0)
        self.assertEqual(wallsync.wrap(3.0, None, True), 3.0)


class SyncConstantsTest(unittest.TestCase):
    """README·start-wall-lan.bat·install.ps1 이 약속한 기본값."""

    def test_constants_match_readme(self):
        self.assertEqual(wallsync.DEFAULT_PORT, 8765)      # README: UDP 8765
        self.assertEqual(wallsync.PING_INTERVAL, 0.2)      # 0.2초마다 묻는다
        self.assertEqual(wallsync.MAX_SPEED_DELTA, 0.25)   # README: 2~25%
        self.assertEqual(wallsync.CORRECT_TIME, 0.5)       # README: 보통 0.5초 이내
        self.assertEqual(wallsync.SEEK_THRESHOLD, 1.0)     # 1초 초과 차이면 건너뜀
        self.assertEqual(wallsync.DEADBAND, 0.008)
        self.assertEqual(wallsync.WINDOW, 10)
        self.assertEqual(wallsync.MIN_SAMPLES, 6)
        self.assertEqual(wallsync.LEADER_TIMEOUT, 3.0)

    def test_cli_help_shows_default_port(self):
        import subprocess
        import sys
        r = subprocess.run([sys.executable, str(WALLSYNC_DIR / "wallsync.py"), "--help"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("기본 8765", r.stdout)

    def test_report_interval_default_is_5_seconds(self):
        # README: "검은 창에 5초마다 차이 +3 ms 같은 상태가 나옵니다"
        m = re.search(r'--report"[^\n]*default=([0-9.]+)', read_text("wallsync/wallsync.py"))
        self.assertIsNotNone(m)
        self.assertEqual(float(m.group(1)), 5.0)


class ApplyGridTest(unittest.TestCase):
    """apply_grid — 가짜 mpv 로 칸 검증과 crop 명령 형식 확인."""

    class FakeMpv:
        def __init__(self, w=640, h=360):
            self.props = {"video-params/w": w, "video-params/h": h}
            self.calls = []

        def get(self, prop, default=None):
            return self.props.get(prop, default)

        def command(self, *args):
            self.calls.append(args)
            return {"error": "success"}

    def args(self, **kw):
        base = dict(grid="2x2", cell="1-1", fit="fill", bezel=0.0, screen_aspect=16.0 / 9.0)
        base.update(kw)
        return types.SimpleNamespace(**base)

    def test_sets_crop_command(self):
        mpv = self.FakeMpv()
        wallsync.apply_grid(self.args(), mpv)
        self.assertEqual(mpv.calls, [("vf", "set", "crop=320:180:320:180")])

    def test_rejects_cell_outside_grid(self):
        with self.assertRaises(RuntimeError):
            wallsync.apply_grid(self.args(cell="2-0"), self.FakeMpv())

    def test_rejects_unknown_video_size(self):
        with self.assertRaises(RuntimeError):
            wallsync.apply_grid(self.args(), self.FakeMpv(w=None, h=None))


class StartWallLanScriptTest(unittest.TestCase):
    """scripts/start-wall-lan.bat — wallsync 실행 배치의 약속."""

    def setUp(self):
        self.text = read_text("scripts/start-wall-lan.bat")

    def test_default_port_matches_wallsync(self):
        self.assertIn('if "%%PORT%%"=="" set "PORT=%d"' % wallsync.DEFAULT_PORT, self.text)

    def test_left_is_cell_0_0_and_right_is_1_0(self):
        self.assertIn('if /i "%SIDE%"=="left" set "CELL=0-0"', self.text)
        self.assertIn('if /i "%SIDE%"=="right" set "CELL=1-0"', self.text)

    def test_passes_grid_fit_bezel_and_port(self):
        self.assertIn("--grid %GRID% --cell %CELL% --fit %MODE% --bezel %BEZEL% --port %PORT%", self.text)

    def test_leader_runs_leader_and_follower_mutes(self):
        self.assertIn('leader --video "%VIDEO%" --mpv "%MPV%" %OPTS%', self.text)
        self.assertIn('follower --video "%VIDEO%" --mpv "%MPV%" --mute %OPTS%', self.text)

    def test_finds_mpv_installed_by_winget(self):
        # 2026-12-27 회귀: winget shinchiro.mpv 는 Program Files\MPV Player 에 설치된다
        self.assertIn(r'%ProgramFiles%\MPV Player\mpv.exe', self.text)

    def test_loop_flag_reaches_wallsync(self):
        self.assertIn('if "%LOOP%"=="1" set "OPTS=%OPTS% --loop"', self.text)


class StartWallSyncplayScriptTest(unittest.TestCase):
    """scripts/start-wall.bat — Syncplay 경유 실행 배치의 약속."""

    def setUp(self):
        self.text = read_text("scripts/start-wall.bat")

    def test_default_room_and_server(self):
        # README: 방이름 기본 videowall, 서버 기본값 syncplay.pl:8995
        self.assertIn('if "%ROOM%"=="" set "ROOM=videowall"', self.text)
        self.assertIn('if "%HOST%"=="" set "HOST=syncplay.pl:8995"', self.text)

    def test_only_right_side_is_muted(self):
        self.assertIn('if /i "%SIDE%"=="right" set "MUTE=--mute=yes"', self.text)

    def test_creates_syncplay_ini_for_ready_at_start(self):
        self.assertIn("readyatstart = True", self.text)
        self.assertIn("unpauseaction = Always", self.text)

    def test_prefers_console_syncplay(self):
        self.assertIn("SyncplayConsole.exe", self.text)

    def test_crop_filters_for_half_and_fill(self):
        self.assertIn('set "VF=crop=iw/(2+%BEZEL%):ih:%X%:0"', self.text)
        self.assertIn('crop=iw/(2+%BEZEL%):iw*9/(16*(2+%BEZEL%)):%X%', self.text)


class InstallScriptTest(unittest.TestCase):
    """scripts/install.ps1 — winget 패키지와 방화벽 규칙."""

    def setUp(self):
        self.text = read_text("scripts/install.ps1")

    def test_winget_packages(self):
        for pkg in ("shinchiro.mpv", "Syncplay.Syncplay", "Gyan.FFmpeg", "Python.Python.3.12"):
            self.assertIn(pkg, self.text)

    def test_firewall_port_matches_wallsync(self):
        self.assertIn("-LocalPort %d" % wallsync.DEFAULT_PORT, self.text)
        self.assertIn("UDP %d" % wallsync.DEFAULT_PORT, self.text)
        self.assertIn("Private,Domain", self.text)


class MpvConfigTest(unittest.TestCase):
    """config/mpv-left.conf · mpv-right.conf — 고정 설정의 crop 과 음소거."""

    def test_left_and_right_crops(self):
        left = read_text("config/mpv-left.conf")
        right = read_text("config/mpv-right.conf")
        self.assertIn("vf=crop=iw/2:ih:0:0", left)
        self.assertIn("vf=crop=iw/2:ih:iw/2:0", right)
        self.assertIn("mute=yes", right)
        self.assertNotIn("mute=yes", left)


class TargetPositionTest(unittest.TestCase):
    """target_position — 따라오는 PC가 맞출 목표 위치(왕복 시간·화면 지연 보정)."""

    def test_adds_half_of_round_trip(self):
        self.assertAlmostEqual(wallsync.target_position(10.0, False, 0.020), 10.010, places=6)

    def test_offset_moves_target_in_milliseconds(self):
        # --offset 30: 이 PC 화면이 30ms 늦게 보이므로 30ms 앞서 재생
        self.assertAlmostEqual(wallsync.target_position(10.0, False, 0.0, 30), 10.030, places=6)
        self.assertAlmostEqual(wallsync.target_position(10.0, False, 0.0, -30), 9.970, places=6)

    def test_paused_leader_ignores_round_trip_and_offset(self):
        self.assertEqual(wallsync.target_position(10.0, True, 0.5, 100), 10.0)


class CheckModeTest(unittest.TestCase):
    """wallsync.py check — 재생 없이 두 PC 사이 연결만 확인."""

    def _run(self, *argv, timeout=30):
        import subprocess
        import sys
        return subprocess.run([sys.executable, "-B", str(WALLSYNC_DIR / "wallsync.py"), *argv],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)

    def test_fails_when_nobody_answers(self):
        r = self._run("check", "--leader", "127.0.0.1", "--port", "8791", "--count", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_listener_and_checker_talk_over_udp(self):
        import subprocess
        import sys
        import time
        listener = subprocess.Popen([sys.executable, "-B", str(WALLSYNC_DIR / "wallsync.py"), "check", "--listen",
                                     "--bind", "127.0.0.1", "--port", "8792"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            time.sleep(1.0)
            r = self._run("check", "--leader", "127.0.0.1", "--port", "8792", "--count", "3", "--stop-listener")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(listener.wait(timeout=10), 0)
        finally:
            if listener.poll() is None:
                listener.kill()

    def test_playback_roles_still_need_a_video(self):
        r = self._run("follower")
        self.assertNotEqual(r.returncode, 0)


class HelperScriptsTest(unittest.TestCase):
    """연결 확인·바로가기·시험 영상 스크립트의 약속."""

    def test_lan_script_passes_offset(self):
        self.assertIn('if not "%OFFSET_MS%"=="" set "OPTS=%OPTS% --offset %OFFSET_MS%"',
                      read_text("scripts/start-wall-lan.bat"))

    def test_check_network_listens_on_left_and_uses_default_port(self):
        text = read_text("scripts/check-network.bat")
        self.assertIn('if "%%PORT%%"=="" set "PORT=%d"' % wallsync.DEFAULT_PORT, text)
        self.assertIn("check --listen --port %PORT%", text)
        self.assertIn('"%WALLSYNC%" check %OPTS%', text)

    def test_shortcut_runs_the_lan_script(self):
        text = read_text("scripts/make-shortcut.ps1")
        self.assertIn('Join-Path $PSScriptRoot "start-wall-lan.bat"', text)
        self.assertIn('[Environment]::GetFolderPath("Startup")', text)

    def test_lan_script_reads_local_settings_file(self):
        text = read_text("scripts/start-wall-lan.bat")
        self.assertIn('if exist "%~dp0wall-local.cfg" for /f "usebackq eol=# tokens=1,* delims=="', text)
        # 미리 set 한 값이 파일보다 우선하고, 정해진 이름만 받는다
        self.assertIn('for %%k in (GRID BEZEL LOOP PORT OFFSET_MS MPV MPV_ARGS) do if /i "%~1"=="%%k" if not defined %%k set "%%k=%~2"', text)

    def test_local_settings_load_before_defaults_and_stay_out_of_git(self):
        text = read_text("scripts/start-wall-lan.bat")
        self.assertLess(text.index("wall-local.cfg"), text.index('if "%BEZEL%"=="" set "BEZEL=0"'))
        self.assertIn("scripts/wall-local.cfg", read_text(".gitignore"))
        self.assertIn("OFFSET_MS=", read_text("config/wall-local.cfg.example"))

    def test_sweep_video_moves_a_bar_across_the_width(self):
        self.assertIn("overlay=x='mod(t*W/2", read_text("scripts/make-test-video.ps1"))


class SecurityRegressionTest(unittest.TestCase):
    """셸을 거치지 않는 실행 — 사용자 입력이 명령으로 흘러가지 않는다."""

    def test_no_shell_true_in_python(self):
        for rel in ("wallsync/wallsync.py", "tests/measure_sync.py"):
            self.assertNotIn("shell=True", read_text(rel), rel)

    def test_subprocess_uses_argument_lists(self):
        text = read_text("wallsync/wallsync.py")
        self.assertIn("subprocess.Popen(cmd)", text)
        self.assertNotIn("os.system(", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
