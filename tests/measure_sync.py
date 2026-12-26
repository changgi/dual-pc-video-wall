#!/usr/bin/env python3
"""wallsync 동기화 정확도 측정 (한 대의 Linux/macOS 에서 mpv 두 개를 화면 없이 실행).

필요: mpv, ffmpeg.   실행: python3 tests/measure_sync.py [--network | --grid]
기준 쪽 mpv 에 건너뛰기·일시정지·반복을 일으키고, 두 mpv 의 재생 위치 차이를 잰다.
위치는 프레임 단위(30fps = 33ms)로 기록되므로 한 프레임보다 작은 차이는 구분하지 못한다.
"""
import heapq, os, random, signal, socket, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
WALLSYNC = os.path.join(HERE, "..", "wallsync", "wallsync.py")
LUA = os.path.join(HERE, "logpos.lua")


class DelayProxy(threading.Thread):
    """UDP 중계기: 두 PC 사이의 네트워크 지연·흔들림·유실을 흉내 낸다."""

    def __init__(self, listen_port, leader_port, up_ms, down_ms, jitter_ms, loss=0.0):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", listen_port))
        self.sock.settimeout(0.002)
        self.leader = ("127.0.0.1", leader_port)
        self.up, self.down, self.jitter, self.loss = up_ms / 1000, down_ms / 1000, jitter_ms / 1000, loss
        self.client = None
        self.stop = False

    def run(self):
        q = []
        n = 0
        while not self.stop:
            try:
                data, addr = self.sock.recvfrom(4096)
                if random.random() >= self.loss:
                    if addr == self.leader:
                        dest, base = self.client, self.down
                    else:
                        self.client, dest, base = addr, self.leader, self.up
                    n += 1
                    heapq.heappush(q, (time.monotonic() + base + random.uniform(0, self.jitter), n, data, dest))
            except socket.timeout:
                pass
            now = time.monotonic()
            while q and q[0][0] <= now:
                _, _, data, dest = heapq.heappop(q)
                if dest:
                    self.sock.sendto(data, dest)


def vf(side):
    x = "0" if side == "left" else "iw/2"
    return "crop=iw/2:iw*9/32:%s:(ih-iw*9/32)/2" % x


def run(tmp, video, name, secs, leader_env=None, extra=(), follower_delay=1.0, net=None):
    files = {s: os.path.join(tmp, "%s-%s.txt" % (name, s)) for s in ("left", "right")}

    def go(role, side, more, env):
        cmd = [sys.executable, WALLSYNC, role, "--video", video, "--vf", vf(side), *more, *extra,
               "--", "--vo=null", "--ao=null", "--script=" + LUA]
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True, env=dict(os.environ, LOGPOS_FILE=files[side], **env))
    proxy = None
    fport = []
    if net:
        proxy = DelayProxy(8766, 8765, *net)
        proxy.start()
        fport = ["--port", "8766"]
    l = go("leader", "left", [], leader_env or {})
    time.sleep(follower_delay)
    r = go("follower", "right", ["--leader", "127.0.0.1", "--mute", *fport], {})
    time.sleep(secs)
    if proxy:
        proxy.stop = True
        proxy.join()
        proxy.sock.close()
    for p in (l, r):
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    time.sleep(0.5)
    return files


def load(path):
    out = []
    for line in open(path):
        t, pos, pause = line.split()[:3]
        out.append((float(t), float(pos), pause == "yes"))
    return out


def diffs(files):
    L, R = load(files["left"]), load(files["right"])
    t0 = min(L[0][0], R[0][0])
    out = []
    for t, pos, paused in L:
        if paused:
            continue
        for a, b in zip(R, R[1:]):
            if a[0] <= t <= b[0] and not a[2] and not b[2] and b[1] >= a[1]:   # 처음으로 넘어가는 구간은 제외
                rp = a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0])
                out.append((t - t0, abs(pos - rp) * 1000))
                break
    return out


def report(d, lo, hi, label):
    v = sorted(x for t, x in d if lo <= t < hi)
    if not v:
        print("  %-26s 표본 없음" % label)
        return
    print("  %-26s 표본 %3d  중앙값 %4.0f ms  90%% %4.0f ms  최대 %5.0f ms"
          % (label, len(v), v[len(v) // 2], v[int(len(v) * 0.9)], v[-1]))


def main():
    tmp = tempfile.mkdtemp(prefix="wallsync-test-")
    video = make_video(tmp)
    print("1. 기준 PC가 14초에 20초 지점으로 건너뜀")
    d = diffs(run(tmp, video, "seek", 34, {"LOGPOS_SEEK": "14"}))
    report(d, 4, 13, "건너뛰기 전"); report(d, 14, 17, "건너뛴 직후 3초"); report(d, 17, 34, "그 뒤")
    print("2. 따라오는 PC가 10초 늦게 시작")
    d = diffs(run(tmp, video, "late", 30, extra=["--wait", "0"], follower_delay=10))
    report(d, 11, 14, "합류 직후 3초"); report(d, 14, 30, "그 뒤")
    print("3. 반복 재생: 끝에서 처음으로 넘어감")
    d = diffs(run(tmp, video, "loop", 26, {"LOGPOS_SEEK": "6", "LOGPOS_SEEK_TO": "36"}, extra=["--loop"]))
    report(d, 9.5, 12.5, "넘어가는 순간 전후"); report(d, 12.5, 26, "그 뒤")
    print("4. 기준 PC 일시정지 4초 후 재개")
    d = diffs(run(tmp, video, "pause", 28, {"LOGPOS_PAUSE": "8"}))
    report(d, 4, 8, "정지 전"); report(d, 13, 16, "재개 직후 3초"); report(d, 16, 28, "그 뒤")


def make_video(tmp):
    video = os.path.join(tmp, "test video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=40",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=40", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", video], check=True)
    return video


def network():
    """네트워크 상태별 측정: (가는 지연, 오는 지연, 흔들림, 유실률)"""
    tmp = tempfile.mkdtemp(prefix="wallsync-net-")
    video = make_video(tmp)
    cases = [("유선 LAN 수준 (왕복 1ms, 흔들림 1ms)", (0.5, 0.5, 1, 0.0)),
             ("와이파이 수준 (왕복 6ms, 흔들림 10ms)", (3, 3, 10, 0.01)),
             ("나쁜 와이파이 (왕복 20ms, 흔들림 40ms, 유실 5%)", (10, 10, 40, 0.05)),
             ("가는 길만 느림 (30ms / 2ms, 흔들림 5ms)", (30, 2, 5, 0.0))]
    for i, (label, net) in enumerate(cases):
        print("%d. %s" % (i + 1, label))
        d = diffs(run(tmp, video, "net%d" % i, 30, net=net))
        report(d, 2, 6, "처음 4초"); report(d, 6, 30, "그 뒤")


def grid():
    """2x2 격자: 기준 1대 + 따라오는 3대(기준 PC 자동 찾기)."""
    tmp = tempfile.mkdtemp(prefix="wallsync-grid-")
    video = make_video(tmp)
    cells = ["0,0", "1,0", "0,1", "1,1"]
    files, procs = {}, []
    for cell in cells:
        files[cell] = os.path.join(tmp, "grid-%s.txt" % cell.replace(",", "_"))
        role, more = ("leader", []) if cell == "0,0" else ("follower", ["--mute"])
        cmd = [sys.executable, WALLSYNC, role, "--video", video, "--grid", "2x2", "--cell", cell, *more,
               "--", "--vo=null", "--ao=null", "--script=" + LUA]
        procs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      start_new_session=True, env=dict(os.environ, LOGPOS_FILE=files[cell])))
        time.sleep(0.7)
    time.sleep(20)
    for p in procs:
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    time.sleep(0.5)
    for cell in cells:
        last = open(files[cell]).read().strip().split("\n")[-1].split()
        print("칸 %s 출력 크기 %sx%s" % (cell, last[3], last[4]))
    for cell in cells[1:]:
        report(diffs({"left": files["0,0"], "right": files[cell]}), 3, 22, "칸 0,0 과 칸 %s" % cell)


if __name__ == "__main__":
    if "--grid" in sys.argv:
        grid()
        sys.exit(0)
    if "--network" in sys.argv:
        network()
        sys.exit(0)
    main()
