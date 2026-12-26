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
PING_INTERVAL = 0.2        # follower 가 leader 에게 묻는 간격(초)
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


def run_follower(args, mpv, proc, duration):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(PING_INTERVAL)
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

    def set_speed(v):
        nonlocal speed
        v = round(v, 3)
        if v != speed:
            mpv.set("speed", v)
            speed = v

    while proc.poll() is None:
        t_send = time.monotonic()
        ping = {"t": "ping", "c": t_send, "ready": True}
        try:
            sock.sendto(json.dumps(ping).encode("utf-8"), leader)
        except OSError:
            time.sleep(PING_INTERVAL)
            continue

        reply = None
        while True:
            try:
                data, _ = sock.recvfrom(2048)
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
                break
        t_recv = time.monotonic()

        if reply is None:
            if time.time() - last_reply > LEADER_TIMEOUT and not warned:
                log("기준 PC 응답이 없습니다. 주소·방화벽(UDP %d)을 확인하세요. 계속 시도합니다." % args.port)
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
            l_paused = bool(reply.get("pause"))
            target = float(reply["pos"]) + (0.0 if l_paused else rtt / 2.0)
            err = wrap(target - float(my_pos), duration, args.loop)

            if l_paused:
                # 기준 PC가 멈춰 있으면 같이 멈추고 같은 위치에 섬
                if not my_paused:
                    mpv.set("pause", True)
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

            errs.append(err)
            if len(errs) > WINDOW:
                errs.pop(0)
            avg = sum(errs) / len(errs)

            if len(errs) >= MIN_SAMPLES and abs(avg) > args.deadband:
                delta = max(-MAX_SPEED_DELTA, min(MAX_SPEED_DELTA, avg / CORRECT_TIME))
                if abs(delta) < 0.02:
                    delta = 0.02 if delta > 0 else -0.02
                set_speed(1.0 + delta)
                correct_until = now + avg / delta   # 이 시간 동안만 속도를 바꿈

            if now - last_report > args.report:
                log("차이 %+4.0f ms (평균 %+4.0f ms)  속도 %.3f  왕복 %.1f ms"
                    % (err * 1000, avg * 1000, speed, rtt * 1000))
                last_report = now
        except (ConnectionError, OSError):
            break

        # 프레임 간격과 박자가 겹치지 않도록 묻는 간격을 불규칙하게 함
        rest = PING_INTERVAL * random.uniform(0.6, 1.4) - (time.monotonic() - t_send)
        if correct_until is not None:
            rest = min(rest, correct_until - time.monotonic())
        if rest > 0:
            time.sleep(rest)
    log("mpv 종료 - 마칩니다")


def main():
    argv = sys.argv[1:]
    mpv_args = []
    if "--" in argv:
        i = argv.index("--")
        argv, mpv_args = argv[:i], argv[i + 1:]

    p = argparse.ArgumentParser(description="mpv 비디오 월 동기화 (같은 네트워크용)")
    p.add_argument("role", choices=["leader", "follower"], help="leader=기준 PC, follower=따라오는 PC")
    p.add_argument("--video", required=True, help="영상 파일 경로")
    p.add_argument("--leader", help="기준 PC의 IP 주소 (follower 에서 필수)")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP 포트 (기본 %d)" % DEFAULT_PORT)
    p.add_argument("--bind", default="", help="leader 가 열 주소 (기본: 모든 주소)")
    p.add_argument("--vf", default="", help="mpv 비디오 필터 (예: crop=iw/2:ih:0:0)")
    p.add_argument("--mpv", default="mpv", help="mpv 실행 파일 경로")
    p.add_argument("--mute", action="store_true", help="이 PC 소리 끄기")
    p.add_argument("--loop", action="store_true", help="반복 재생")
    p.add_argument("--windowed", action="store_true", help="전체화면 대신 창으로 (시험용)")
    p.add_argument("--wait", type=int, default=1,
                   help="leader: 이만큼의 PC가 준비되면 재생 시작 (0=바로 시작, 기본 1)")
    p.add_argument("--seek-threshold", type=float, default=SEEK_THRESHOLD, help=argparse.SUPPRESS)
    p.add_argument("--deadband", type=float, default=DEADBAND, help=argparse.SUPPRESS)
    p.add_argument("--report", type=float, default=5.0, help="상태를 출력하는 간격(초)")
    args = p.parse_args(argv)
    args.mpv_args = mpv_args

    if args.role == "follower" and not args.leader:
        p.error("follower 에는 --leader 기준PC주소 가 필요합니다")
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
