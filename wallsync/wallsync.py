#!/usr/bin/env python3
"""wallsync - 여러 PC의 mpv를 같은 네트워크 안에서 프레임 단위로 맞추는 동기화 도구.

기준 PC(leader) 한 대가 재생 위치를 알려 주고, 나머지 PC(follower)가
재생 속도를 아주 조금씩 조절해 기준 PC를 따라갑니다. 표준 라이브러리만 씁니다.

    python wallsync.py leader   --video 영상.mp4 --vf "crop=..."
    python wallsync.py follower --video 영상.mp4 --vf "crop=..." --leader 192.168.0.10

동작 방식
    follower 가 0.2초마다 leader 에게 "지금 어디야?" (ping) 를 보내고,
    leader 는 그 순간의 재생 위치로 답합니다. 왕복 시간의 절반을 더해
    "지금 leader 가 있을 위치"를 계산하고, 자기 위치와의 차이를 줄입니다.
        차이가 크면(기본 1초 초과)  -> 그 위치로 건너뜀(seek)
        차이가 작으면               -> 재생 속도를 잠깐(약 0.5초) 올리거나 내림
        차이가 거의 없으면          -> 정속(1.0배)

    mpv 가 알려 주는 위치는 프레임 단위(30fps 면 33ms 간격)라서 한 번 잰 값은
    최대 한 프레임만큼 거칩니다. 그래서 묻는 간격을 일부러 불규칙하게 하고
    여러 번 잰 값을 평균 내어 프레임보다 작은 차이까지 가려냅니다.
"""
import argparse
import json
import os
import random
import socket
import subprocess
import sys
import time

DEFAULT_PORT = 8765
PING_INTERVAL = 0.2        # follower 가 leader 에게 묻는 간격(초), 잘 맞고 있을 때
FAST_INTERVAL = 0.05       # 아직 맞추는 중이거나 기준 PC가 멈춰 있을 때의 간격(초)
COARSE = 0.06              # 이보다 크게 어긋나면 평균을 기다리지 않고 바로 고침(초)
SEEK_THRESHOLD = 1.0       # 이보다 많이 어긋나면 건너뜀(초)
DEADBAND = 0.008           # 이 안쪽이면 맞은 것으로 봄(초)
MAX_SPEED_DELTA = 0.25     # 속도 조절 한계(±25%)
WINDOW = 10                # 차이를 평균 낼 표본 수
MIN_SAMPLES = 6            # 이만큼 모인 뒤에 속도를 조절
CORRECT_TIME = 0.5         # 한 번의 속도 조절로 차이를 메우는 데 쓰는 시간(초)
LEADER_TIMEOUT = 3.0       # leader 응답이 이만큼 없으면 경고(초)


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


class Mpv:
    """mpv JSON IPC. 명령을 보내고 그 응답을 받을 때까지만 읽는 단순한 방식.

    Windows 의 이름 있는 파이프는 읽기가 걸려 있는 동안 쓰기가 막히므로,
    항상 '쓰기 -> 응답 읽기' 순서로만 사용합니다.
    """

    def __init__(self, path, timeout=15.0, proc=None):
        self._id = 0
        self._buf = b""
        self._sock = None
        self._pipe = None
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            if proc is not None and proc.poll() is not None:
                raise RuntimeError("mpv 가 시작 직후 종료되었습니다 (경로와 영상 파일을 확인하세요)")
            try:
                if os.name == "nt":
                    self._pipe = open(path, "r+b", buffering=0)
                else:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.connect(path)
                    self._sock = s
                return
            except OSError as e:  # mpv 가 아직 준비 안 됨
                last = e
                time.sleep(0.1)
        raise RuntimeError("mpv 에 연결하지 못했습니다: %s (%s)" % (path, last))

    def _write(self, data):
        if self._pipe is not None:
            self._pipe.write(data)
        else:
            self._sock.sendall(data)

    def _readline(self):
        while b"\n" not in self._buf:
            chunk = self._pipe.read(4096) if self._pipe is not None else self._sock.recv(4096)
            if not chunk:
                raise ConnectionError("mpv 가 종료되었습니다")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        return line

    def command(self, *args):
        self._id += 1
        rid = self._id
        self._write(json.dumps({"command": list(args), "request_id": rid}).encode("utf-8") + b"\n")
        while True:
            try:
                msg = json.loads(self._readline().decode("utf-8", "replace"))
            except ValueError:
                continue
            if msg.get("request_id") == rid:
                return msg
            # 그 밖의 줄은 mpv 가 스스로 보내는 이벤트이므로 무시

    def get(self, prop, default=None):
        r = self.command("get_property", prop)
        return r.get("data", default) if r.get("error") == "success" else default

    def set(self, prop, value):
        return self.command("set_property", prop, value)


def grid_crop(iw, ih, cols, rows, col, row, fit="fill", bezel=0.0, screen_aspect=16.0 / 9.0):
    """영상(iw x ih)에서 격자의 한 칸이 보여 줄 영역 (w, h, x, y) 을 계산.

    화면 한 대의 가로를 1로 놓고, 화면 사이 간격(bezel)도 같은 단위로 셉니다.
    fit="fill": 전체 화면 묶음의 비율에 맞게 영상 가운데를 잘라 빈틈없이 채움
    fit="half": 영상을 자르지 않고 칸 수대로만 나눔 (비율이 안 맞으면 검은 여백)
    """
    total_w = cols + (cols - 1) * bezel
    total_h = rows / screen_aspect + (rows - 1) * bezel
    if fit == "fill":
        canvas = total_w / total_h
        if iw / ih > canvas:
            rw, rh = ih * canvas, float(ih)
        else:
            rw, rh = float(iw), iw / canvas
    else:
        rw, rh = float(iw), float(ih)
    ox, oy = (iw - rw) / 2.0, (ih - rh) / 2.0
    w = rw / total_w
    h = rh / total_h / screen_aspect
    x = ox + col * (1 + bezel) * rw / total_w
    y = oy + row * (1 / screen_aspect + bezel) * rh / total_h
    return int(w) // 2 * 2, int(h) // 2 * 2, int(round(x)), int(round(y))


def apply_grid(args, mpv):
    cols, rows = (int(v) for v in args.grid.lower().split("x"))
    col, row = (int(v) for v in args.cell.replace("-", ",").split(","))
    if not (0 <= col < cols and 0 <= row < rows):
        raise RuntimeError("--cell %s 은 --grid %s 범위를 벗어납니다 (0부터 셉니다)" % (args.cell, args.grid))
    iw, ih = mpv.get("video-params/w"), mpv.get("video-params/h")
    if not iw or not ih:
        raise RuntimeError("영상 크기를 알 수 없습니다")
    w, h, x, y = grid_crop(iw, ih, cols, rows, col, row, args.fit, args.bezel, args.screen_aspect)
    mpv.command("vf", "set", "crop=%d:%d:%d:%d" % (w, h, x, y))
    log("격자 %s 의 칸 %s: 영상 %dx%d 에서 %dx%d (x=%d, y=%d) 를 보여 줍니다" % (args.grid, args.cell, iw, ih, w, h, x, y))


def ipc_path():
    name = "wallsync-%d" % os.getpid()
    if os.name == "nt":
        return r"\\.\pipe\%s" % name
    return os.path.join(os.environ.get("TMPDIR", "/tmp"), name + ".sock")


def start_mpv(args, path):
    cmd = [args.mpv, "--input-ipc-server=" + path, "--pause=yes", "--keep-open=yes",
           "--idle=no", "--force-window=yes", "--no-terminal"]
    if not args.windowed:
        cmd += ["--fs", "--border=no"]
    if args.vf:
        cmd.append("--vf=" + args.vf)
    if args.mute:
        cmd.append("--mute=yes")
    if args.loop:
        cmd.append("--loop-file=inf")
    cmd += args.mpv_args
    cmd.append(args.video)
    log("mpv 실행: " + " ".join(cmd))
    return subprocess.Popen(cmd)


def wait_loaded(mpv, proc, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("mpv 가 시작 직후 종료되었습니다")
        if mpv.get("duration") is not None and mpv.get("time-pos") is not None:
            mpv.command("disable_event", "all")
            return float(mpv.get("duration"))
        time.sleep(0.1)
    raise RuntimeError("영상을 열지 못했습니다")


# ---------------------------------------------------------------- leader ---

def run_leader(args, mpv, proc, duration):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.bind, args.port))
    sock.settimeout(0.25)
    log("기준 PC(leader) 대기 중: UDP %s:%d" % (args.bind or "0.0.0.0", args.port))
    followers = {}
    started = args.wait == 0
    if started:
        mpv.set("pause", False)
    else:
        log("따라오는 PC %d대가 준비되면 재생을 시작합니다" % args.wait)

    while proc.poll() is None:
        try:
            data, addr = sock.recvfrom(2048)
        except socket.timeout:
            continue
        except OSError:
            continue
        try:
            msg = json.loads(data.decode("utf-8"))
        except ValueError:
            continue
        if msg.get("t") != "ping":
            continue
        try:
            pos = mpv.get("time-pos")
            paused = bool(mpv.get("pause", True))
        except (ConnectionError, OSError):
            break
        reply = {"t": "state", "c": msg.get("c"), "pos": pos, "pause": paused,
                 "dur": duration, "started": started}
        sock.sendto(json.dumps(reply).encode("utf-8"), addr)

        if addr not in followers:
            log("따라오는 PC 연결됨: %s" % addr[0])
        followers[addr] = (time.time(), bool(msg.get("ready")))
        now = time.time()
        for a in [a for a, (t, _) in followers.items() if now - t > 5.0]:
            log("따라오는 PC 응답 없음: %s" % a[0])
            del followers[a]
        if not started:
            ready = sum(1 for _, r in followers.values() if r)
            if ready >= args.wait:
                log("모두 준비됨 - 재생 시작")
                mpv.set("pause", False)
                started = True
    log("mpv 종료 - 마칩니다")


# -------------------------------------------------------------- follower ---

def wrap(err, duration, loop):
    """반복 재생 중 끝과 처음을 넘나들 때 차이를 가까운 쪽으로 계산."""
    if loop and duration and duration > 0:
        half = duration / 2.0
        return (err + half) % duration - half
    return err


def target_position(leader_pos, leader_paused, rtt, offset_ms=0.0):
    """기준 PC가 '지금' 있을 위치(초). 따라오는 PC가 맞춰야 할 목표.

    응답이 오는 데 걸린 시간(왕복의 절반)만큼 기준 PC는 더 나아가 있다.
    offset_ms 는 화면 표시 지연 보정: 이 PC 화면이 늦게 보이면 양수로 주어 그만큼 앞서 재생한다.
    기준 PC가 멈춰 있으면 둘 다 더하지 않고 같은 위치에 선다.
    """
    if leader_paused:
        return leader_pos
    return leader_pos + rtt / 2.0 + offset_ms / 1000.0


def run_follower(args, mpv, proc, duration):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(PING_INTERVAL)
    searching = args.leader == "auto"
    if searching:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        leader = ("255.255.255.255", args.port)
        log("기준 PC(leader)를 같은 네트워크에서 찾는 중 (UDP %d)..." % args.port)
    else:
        leader = (args.leader, args.port)
        log("기준 PC(leader) %s:%d 를 따라갑니다" % leader)

    errs = []
    speed = 1.0
    last_reply = time.time()
    warned = False
    last_report = 0.0
    settle_until = 0.0     # seek 직후에는 표본을 잠깐 버림
    seek_lead = 0.10       # seek 에 걸리는 시간만큼 앞을 겨냥(스스로 보정)
    pending_seek = None
    correct_until = None   # 속도 조절이 끝날 시각
    rtts = []              # 최근 왕복 시간 (느리게 온 응답을 걸러내는 데 사용)
    locked = False         # 잘 맞고 있는지 (맞으면 묻는 간격을 늘림)

    def set_speed(v):
        nonlocal speed
        v = round(v, 3)
        if v != speed:
            mpv.set("speed", v)
            speed = v

    next_ping = 0.0
    while proc.poll() is None:
        # 프레임 간격과 박자가 겹치지 않도록 묻는 간격을 불규칙하게 함
        wake = next_ping
        if correct_until is not None:
            wake = min(wake, correct_until)
        rest = wake - time.monotonic()
        if rest > 0:
            time.sleep(rest)
        t_send = time.monotonic()
        next_ping = t_send + (PING_INTERVAL if locked else FAST_INTERVAL) * random.uniform(0.6, 1.4)  # nextsast:ignore KR-GOV-KISA-2-09-RAND-001, KR-GOV-KISA-2-03-RAND-WEAK — 핑 간격 지터(프레임 박자와 겹치지 않게 흔드는 값), 토큰·인증·비밀 아님
        ping = {"t": "ping", "c": t_send, "ready": True}
        try:
            sock.sendto(json.dumps(ping).encode("utf-8"), leader)
        except OSError as e:
            if not warned:
                log("보내기 실패 (%s). 계속 시도합니다." % e)
                warned = True
            time.sleep(0.5)
            continue

        reply = None
        while True:
            try:
                data, src = sock.recvfrom(2048)
            except socket.timeout:
                break
            except OSError:
                break
            try:
                m = json.loads(data.decode("utf-8"))
            except ValueError:
                continue
            if m.get("t") == "state" and m.get("c") == t_send:
                reply = m
                if searching:
                    searching = False
                    leader = (src[0], args.port)
                    log("기준 PC를 찾았습니다: %s" % src[0])
                break
        t_recv = time.monotonic()

        if reply is None:
            if time.time() - last_reply > LEADER_TIMEOUT and not warned:
                log("기준 PC 응답이 없습니다. 기준 PC가 실행 중인지, 방화벽(UDP %d)이 열려 있는지 확인하세요. "
                    "자동으로 못 찾으면 --leader 에 IP 주소를 직접 넣으세요. 계속 시도합니다." % args.port)
                warned = True
                try:
                    set_speed(1.0)
                except (ConnectionError, OSError):
                    break
            continue
        if warned:
            log("기준 PC와 다시 연결되었습니다")
            warned = False
        last_reply = time.time()

        try:
            my_pos = mpv.get("time-pos")
            my_paused = bool(mpv.get("pause", True))
            if my_pos is None or reply.get("pos") is None:
                continue
            rtt = t_recv - t_send
            rtts.append(rtt)
            if len(rtts) > 25:
                rtts.pop(0)
            best = min(rtts)
            # 평소보다 많이 늦게 온 응답은 "왕복의 절반" 추정이 부정확하므로 위치 계산에 쓰지 않음
            noisy = rtt > best + max(0.004, best)
            l_paused = bool(reply.get("pause"))
            target = target_position(float(reply["pos"]), l_paused, rtt, args.offset)
            err = wrap(target - float(my_pos), duration, args.loop)

            if l_paused:
                # 기준 PC가 멈춰 있으면 같이 멈추고 같은 위치에 섬
                if not my_paused:
                    mpv.set("pause", True)
                locked = False     # 재개를 빨리 알아채도록 자주 물음
                set_speed(1.0)
                correct_until = None
                errs.clear()
                if abs(err) > 0.02 and time.monotonic() > settle_until:
                    mpv.command("seek", float(reply["pos"]), "absolute", "exact")
                    settle_until = time.monotonic() + 0.5
                continue

            if my_paused:
                mpv.set("pause", False)
                errs.clear()
                continue

            now = time.monotonic()
            if now < settle_until:
                continue
            if pending_seek is not None:
                # 직전 seek 이 얼마나 빗나갔는지 보고 다음 겨냥을 보정
                seek_lead = min(1.0, max(0.0, seek_lead + 0.7 * err))
                pending_seek = None

            if abs(err) > args.seek_threshold:
                dest = target + seek_lead
                if args.loop and duration:
                    dest %= duration
                mpv.command("seek", max(0.0, dest), "absolute", "exact")
                set_speed(1.0)
                correct_until = None
                locked = False
                errs.clear()
                pending_seek = True
                settle_until = now + 0.6
                log("위치 맞춤(건너뜀): %+.2f초 차이" % err)
                continue

            if correct_until is not None:
                # 속도 조절 중: 정해 둔 시간이 지나면 정속으로 돌아가 다시 잼
                if now >= correct_until:
                    set_speed(1.0)
                    correct_until = None
                    errs.clear()
                    settle_until = now + 0.15
                continue

            if noisy:
                continue
            errs.append(err)
            if len(errs) > WINDOW:
                errs.pop(0)
            avg = sum(errs) / len(errs)

            # 크게 어긋난 것은 두 번 연속 확인되면 바로, 작은 차이는 여러 번 평균 낸 뒤에 고침
            coarse = len(errs) >= 2 and min(abs(errs[-1]), abs(errs[-2])) > COARSE and errs[-1] * errs[-2] > 0
            if coarse:
                avg = (errs[-1] + errs[-2]) / 2.0
            if coarse or (len(errs) >= MIN_SAMPLES and abs(avg) > args.deadband):
                delta = max(-MAX_SPEED_DELTA, min(MAX_SPEED_DELTA, avg / CORRECT_TIME))
                if abs(delta) < 0.02:
                    delta = 0.02 if delta > 0 else -0.02
                set_speed(1.0 + delta)
                correct_until = now + avg / delta   # 이 시간 동안만 속도를 바꿈
                locked = False
            elif len(errs) >= MIN_SAMPLES:
                locked = True

            if now - last_report > args.report:
                log("차이 %+4.0f ms (평균 %+4.0f ms)  속도 %.3f  왕복 %.1f ms"
                    % (err * 1000, avg * 1000, speed, rtt * 1000))
                last_report = now
        except (ConnectionError, OSError):
            break

    log("mpv 종료 - 마칩니다")


# ----------------------------------------------------------------- check ---

def run_check(args):
    """mpv 없이 두 PC 사이의 연결(자동 찾기·방화벽·왕복 시간)만 확인한다.

    기준 PC:      python wallsync.py check --listen
    따라오는 PC:  python wallsync.py check [--leader 기준PC주소]
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if args.listen:
        sock.bind((args.bind, args.port))
        sock.settimeout(1.0)
        log("연결 확인: 기준 PC 쪽에서 대기 중 (UDP %d). 다른 PC에서 check 를 실행하세요. 끝내려면 Ctrl+C" % args.port)
        seen = {}
        try:
            while True:
                try:
                    data, addr = sock.recvfrom(2048)
                    msg = json.loads(data.decode("utf-8"))
                except socket.timeout:
                    continue
                except (ValueError, OSError):
                    continue
                if msg.get("t") != "ping":
                    continue
                reply = {"t": "state", "c": msg.get("c"), "pos": 0.0, "pause": True, "dur": 0.0, "started": False}
                sock.sendto(json.dumps(reply).encode("utf-8"), addr)
                seen[addr[0]] = seen.get(addr[0], 0) + 1
                if seen[addr[0]] == 1:
                    log("연결됨: %s" % addr[0])
                if args.count and msg.get("last"):
                    log("%s 와 %d회 주고받음 - 확인 끝" % (addr[0], seen[addr[0]]))
                    if msg.get("stop"):
                        return 0
        except KeyboardInterrupt:
            return 0

    searching = args.leader == "auto"
    if searching:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        leader = ("255.255.255.255", args.port)
        log("연결 확인: 기준 PC를 같은 네트워크에서 찾는 중 (UDP %d)..." % args.port)
    else:
        leader = (args.leader, args.port)
        log("연결 확인: 기준 PC %s:%d" % leader)
    sock.settimeout(1.0)
    rtts, lost = [], 0
    for i in range(args.count):
        t_send = time.monotonic()
        ping = {"t": "ping", "c": t_send, "ready": False, "last": i == args.count - 1, "stop": args.stop_listener}
        try:
            sock.sendto(json.dumps(ping).encode("utf-8"), leader)
            while True:
                data, src = sock.recvfrom(2048)
                m = json.loads(data.decode("utf-8"))
                if m.get("t") == "state" and m.get("c") == t_send:
                    break
        except (socket.timeout, OSError, ValueError):
            lost += 1
            continue
        rtts.append((time.monotonic() - t_send) * 1000.0)
        if searching:
            searching = False
            leader = (src[0], args.port)
            log("기준 PC를 찾았습니다: %s" % src[0])
        time.sleep(0.1)
    if not rtts:
        log("실패: 기준 PC에서 응답이 없습니다.")
        log("  1) 기준 PC에서 'check --listen' 또는 start-wall-lan.bat left 가 실행 중인지")
        log("  2) 기준 PC 방화벽에서 UDP %d 수신이 허용돼 있는지 (install.ps1 -OpenFirewall)" % args.port)
        log("  3) 두 PC가 같은 네트워크인지. 자동 찾기가 안 되면 --leader 에 IP 주소를 직접 넣으세요")
        return 1
    rtts.sort()
    log("성공: %d회 중 %d회 응답 (유실 %d). 왕복 시간 최소 %.1f / 중앙 %.1f / 최대 %.1f ms"
        % (args.count, len(rtts), lost, rtts[0], rtts[len(rtts) // 2], rtts[-1]))
    spread = rtts[-1] - rtts[0]
    if lost > args.count * 0.2 or spread > 50:
        log("주의: 유실이 많거나 왕복 시간이 크게 흔들립니다. 유선 LAN 을 권합니다.")
    return 0


def main():
    # 출력을 파일로 돌렸을 때 한글을 못 쓰는 환경에서도 멈추지 않게 함
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:]
    mpv_args = []
    if "--" in argv:
        i = argv.index("--")
        argv, mpv_args = argv[:i], argv[i + 1:]

    p = argparse.ArgumentParser(description="mpv 비디오 월 동기화 (같은 네트워크용)")
    p.add_argument("role", choices=["leader", "follower", "check"],
                   help="leader=기준 PC, follower=따라오는 PC, check=재생 없이 두 PC 사이 연결만 확인")
    p.add_argument("--video", help="영상 파일 경로 (leader/follower 에서 필수)")
    p.add_argument("--leader", default="auto",
                   help="기준 PC의 IP 주소. 생략하면 같은 네트워크에서 자동으로 찾음")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP 포트 (기본 %d)" % DEFAULT_PORT)
    p.add_argument("--bind", default="", help="leader 가 열 주소 (기본: 모든 주소)")
    p.add_argument("--vf", default="", help="mpv 비디오 필터 (예: crop=iw/2:ih:0:0)")
    p.add_argument("--grid", help="화면 배열 가로x세로 (예: 2x1, 2x2, 4x1). --cell 과 함께 쓰면 --vf 대신 자동 계산")
    p.add_argument("--cell", help="이 PC의 칸: 열,행 또는 열-행 (왼쪽 위가 0,0)")
    p.add_argument("--fit", choices=["fill", "half"], default="fill", help="fill=잘라서 꽉 채움, half=자르지 않고 나눔")
    p.add_argument("--bezel", type=float, default=0.0, help="화면 사이 간격 / 화면 한 대의 가로 폭 (예: 0.04)")
    p.add_argument("--screen-aspect", type=float, default=16.0 / 9.0, help=argparse.SUPPRESS)
    p.add_argument("--mpv", default="mpv", help="mpv 실행 파일 경로")
    p.add_argument("--mute", action="store_true", help="이 PC 소리 끄기")
    p.add_argument("--loop", action="store_true", help="반복 재생")
    p.add_argument("--windowed", action="store_true", help="전체화면 대신 창으로 (시험용)")
    p.add_argument("--wait", type=int, default=None,
                   help="leader: 이만큼의 PC가 준비되면 재생 시작 (0=바로 시작, 기본: 나머지 칸 수 또는 1)")
    p.add_argument("--seek-threshold", type=float, default=SEEK_THRESHOLD, help=argparse.SUPPRESS)
    p.add_argument("--deadband", type=float, default=DEADBAND, help=argparse.SUPPRESS)
    p.add_argument("--report", type=float, default=5.0, help="상태를 출력하는 간격(초)")
    p.add_argument("--offset", type=float, default=0.0,
                   help="follower: 화면 표시 지연 보정(ms). 이 PC 화면이 늦게 보이면 양수, 빨리 보이면 음수")
    p.add_argument("--listen", action="store_true", help="check: 기준 PC 쪽에서 응답 대기")
    p.add_argument("--count", type=int, default=20, help="check: 주고받을 횟수 (기본 20)")
    p.add_argument("--stop-listener", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    args.mpv_args = mpv_args

    if bool(args.grid) != bool(args.cell):
        p.error("--grid 와 --cell 은 함께 써야 합니다")
    if args.grid and args.vf:
        p.error("--grid 와 --vf 는 함께 쓸 수 없습니다")
    if args.grid:
        try:
            cols, rows = (int(v) for v in args.grid.lower().split("x"))
            col, row = (int(v) for v in args.cell.replace("-", ",").split(","))
        except ValueError:
            p.error("--grid 는 2x1, --cell 은 0,0 같은 형식이어야 합니다")
        if cols < 1 or rows < 1 or not (0 <= col < cols and 0 <= row < rows):
            p.error("--cell %s 은 --grid %s 범위를 벗어납니다 (0부터 셉니다)" % (args.cell, args.grid))
    if args.wait is None:
        args.wait = cols * rows - 1 if args.grid else 1
    if args.role == "check":
        return run_check(args)
    if not args.video:
        p.error("--video 영상파일경로 가 필요합니다")
    if not os.path.isfile(args.video):
        p.error("영상 파일이 없습니다: " + args.video)

    path = ipc_path()
    try:
        proc = start_mpv(args, path)
    except OSError as e:
        log("mpv 를 실행하지 못했습니다 (%s). --mpv 로 경로를 지정하세요." % e)
        return 1
    try:
        mpv = Mpv(path, proc=proc)
        duration = wait_loaded(mpv, proc)
        if args.grid:
            apply_grid(args, mpv)
        if args.role == "leader":
            run_leader(args, mpv, proc, duration)
        else:
            run_follower(args, mpv, proc, duration)
    except KeyboardInterrupt:
        pass
    except (RuntimeError, ConnectionError) as e:
        log("오류: %s" % e)
        return 1
    finally:
        if proc.poll() is None:
            proc.terminate()
        if os.name != "nt" and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
