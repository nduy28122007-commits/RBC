"""Giao dien xem va thu robot XYZ. Chay tren MAY DANG CAM BLACK PILL.

  python server.py                       tu tim cong USB cua Black Pill
  python server.py --cong COM5           chi dinh cong
  python server.py --mo-phong            khong can mach, de xem thu giao dien
  python server.py --dieu-khien-tu-xa    cho may khac trong mang bam lenh dong co

May nay mo http://localhost:8000, may khac cung mang mo http://<IP may nay>:8000.
May khac mac dinh chi XEM (va bam DUNG), khong chay duoc dong co.
Chi can thu vien pyserial (co san trong Python cua PlatformIO).
"""
import argparse
import json
import queue
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None

HERE = Path(__file__).resolve().parent
LENH_HOP_LE = re.compile(r"^(P|X|ARM [01]|RESET|J [ZY] -?\d{1,2}(\.\d)?|S (OFF|\d{1,3})|B [LR] -?\d{1,2})$")


class Hub:
    """Phat trang thai toi moi trinh duyet dang mo."""

    def __init__(self):
        self.ds = set()
        self.khoa = threading.Lock()

    def them(self):
        q = queue.Queue(maxsize=30)
        with self.khoa:
            self.ds.add(q)
        return q

    def bo(self, q):
        with self.khoa:
            self.ds.discard(q)

    def phat(self, obj):
        dong = json.dumps(obj, ensure_ascii=False)
        with self.khoa:
            for q in self.ds:
                if q.full():
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        pass
                try:
                    q.put_nowait(dong)
                except queue.Full:
                    pass


class Robot:
    """Black Pill qua cong USB ao. Tu ket noi lai sau khi rut cap hoac nap chuong trinh."""

    def __init__(self, hub, cong):
        self.hub = hub
        self.cong = cong
        self.ser = None
        self.khoa = threading.Lock()

    def tim_cong(self):
        for p in list_ports.comports():
            if p.vid == 0x0483 and p.pid == 0x5740:
                return p.device
        return None

    def chay(self):
        while True:
            ten = self.cong or self.tim_cong()
            if not ten:
                self.hub.phat({"type": "link", "ok": False, "ly_do": "Chưa thấy Black Pill trên cổng USB"})
                time.sleep(1)
                continue
            try:
                with serial.Serial(ten, 115200, timeout=0.3, write_timeout=0.3) as s:
                    s.reset_input_buffer()
                    self.ser = s
                    moi_nhat = time.time()
                    while True:
                        dong = s.readline()
                        if dong:
                            try:
                                d = json.loads(dong)
                                d.update(type="state", cong=ten)
                                self.hub.phat(d)
                                moi_nhat = time.time()
                            except (ValueError, AttributeError):
                                pass
                        if time.time() - moi_nhat > 1.5:
                            self.hub.phat({"type": "link", "ok": False,
                                           "ly_do": f"{ten} mở được nhưng không có dữ liệu (đã nạp đúng firmware chưa?)"})
                            moi_nhat = time.time()
            except (serial.SerialException, OSError) as e:
                ly_do = str(e)
                if "PermissionError" in ly_do or "Access is denied" in ly_do:
                    ly_do = f"{ten} đang bị chương trình khác giữ (tắt Serial Monitor của PlatformIO)"
                self.hub.phat({"type": "link", "ok": False, "ly_do": ly_do})
            finally:
                self.ser = None
            time.sleep(1)

    def gui(self, lenh):
        with self.khoa:
            if not self.ser:
                return False
            try:
                self.ser.write((lenh + "\n").encode("ascii"))
                return True
            except (serial.SerialException, OSError):
                return False


class MoPhong:
    """Gia lap de xem giao dien khi khong co mach. Cac cong tac tu nhay lan luot."""

    def __init__(self, hub):
        self.hub = hub
        self.arm = 0
        self.z = self.y = 0
        self.sv = -1
        self.banh = [0, 0]
        self.t_banh = [0.0, 0.0]
        self.enc = [0, 0]
        self.cnt = [0] * 8
        self.truoc = [0] * 8
        self.mid = 0
        self.msg = ""

    def bao(self, m):
        self.mid += 1
        self.msg = m

    def chay(self):
        t0 = time.time()
        while True:
            t = time.time() - t0
            vao = [0] * 8
            pha = int(t / 1.5) % 8
            if pha % 2 == 0:
                vao[(0, 1, 2, 3)[pha // 2]] = 1
            for i in range(8):
                if vao[i] and not self.truoc[i]:
                    self.cnt[i] += 1
            self.truoc = vao
            for i in (0, 1):
                if time.time() - self.t_banh[i] > 0.5:
                    self.banh[i] = 0
                self.enc[i] += self.banh[i] // 3
            self.hub.phat({"type": "state", "cong": "mô phỏng", "fw": "mo-phong", "t": int(t * 1000),
                           "in": vao, "cnt": self.cnt, "el": self.enc[0], "er": self.enc[1],
                           "z": self.z, "y": self.y, "sv": self.sv, "bl": self.banh[0], "br": self.banh[1],
                           "arm": self.arm, "mid": self.mid, "msg": self.msg})
            time.sleep(0.1)

    def gui(self, lenh):
        p = lenh.split()
        if lenh == "X" or lenh == "ARM 0":
            self.arm = 0
            self.banh = [0, 0]
            self.bao("DA_DUNG" if lenh == "X" else "DA_KHOA")
        elif lenh == "ARM 1":
            self.arm = 1
            self.bao("DA_CHO_PHEP")
        elif lenh == "RESET":
            self.z = self.y = 0
            self.enc = [0, 0]
            self.cnt = [0] * 8
        elif p[0] in ("J", "S", "B") and lenh != "S OFF" and not self.arm and p[-1] != "0":
            self.bao("CHUA_CHO_PHEP")
        elif p[0] == "J":
            mm10 = int(float(p[2]) * 10)
            if p[1] == "Z":
                self.z += mm10
            else:
                self.y += mm10
        elif p[0] == "S":
            self.sv = -1 if p[1] == "OFF" else min(180, int(p[1]))
        elif p[0] == "B":
            i = 0 if p[1] == "L" else 1
            self.banh[i] = max(-45, min(45, int(p[2])))
            self.t_banh[i] = time.time()
        return True


def tao_handler(hub, robot, cho_tu_xa, mo_phong):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def la_may_nay(self):
            return self.client_address[0] in ("127.0.0.1", "::1")

        def tra(self, ma, loai, than):
            self.send_response(ma)
            self.send_header("Content-Type", loai)
            self.send_header("Content-Length", str(len(than)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(than)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.tra(200, "text/html; charset=utf-8", (HERE / "index.html").read_bytes())
            elif self.path == "/events":
                self.su_kien()
            else:
                self.tra(404, "text/plain", b"khong co")

        def su_kien(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            q = hub.them()
            try:
                hello = {"type": "hello", "control": self.la_may_nay() or cho_tu_xa, "demo": mo_phong}
                self.wfile.write(f"data: {json.dumps(hello)}\n\n".encode())
                while True:
                    try:
                        dong = f"data: {q.get(timeout=2)}\n\n"
                    except queue.Empty:
                        dong = ": giu ket noi\n\n"
                    self.wfile.write(dong.encode("utf-8"))
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                hub.bo(q)

        def do_POST(self):
            # Header rieng de trang web la trong trinh duyet khong gui lenh duoc.
            if self.path != "/lenh" or self.headers.get("X-Robot") != "1":
                return self.tra(404, "text/plain", b"khong co")
            n = min(int(self.headers.get("Content-Length") or 0), 64)
            lenh = self.rfile.read(n).decode("ascii", "replace").strip()
            if not LENH_HOP_LE.match(lenh):
                return self.tra(400, "text/plain", b"lenh sai")
            if lenh != "X" and not (self.la_may_nay() or cho_tu_xa):
                return self.tra(403, "text/plain", b"may nay chi duoc xem")
            ok = robot.gui(lenh)
            self.tra(200 if ok else 503, "text/plain", b"ok" if ok else b"chua ket noi robot")

    return Handler


def dia_chi_mang():
    ds = set()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                ds.add(ip)
    except OSError:
        pass
    return sorted(ds)


def main():
    ap = argparse.ArgumentParser(description="Giao dien robot XYZ")
    ap.add_argument("--http", type=int, default=8000, help="cong web (mac dinh 8000)")
    ap.add_argument("--cong", help="cong serial, vi du COM5 (mac dinh: tu tim)")
    ap.add_argument("--mo-phong", action="store_true", help="chay khong can mach")
    ap.add_argument("--chi-may-nay", action="store_true", help="khong cho may khac trong mang truy cap")
    ap.add_argument("--dieu-khien-tu-xa", action="store_true", help="cho may khac bam lenh dong co")
    a = ap.parse_args()

    hub = Hub()
    if a.mo_phong:
        robot = MoPhong(hub)
    else:
        if serial is None:
            raise SystemExit("Thieu pyserial. Chay bang Python cua PlatformIO (file 3_giao_dien.bat).")
        robot = Robot(hub, a.cong)
    threading.Thread(target=robot.chay, daemon=True).start()

    dia_chi = "127.0.0.1" if a.chi_may_nay else "0.0.0.0"
    srv = ThreadingHTTPServer((dia_chi, a.http), tao_handler(hub, robot, a.dieu_khien_tu_xa, a.mo_phong))
    srv.daemon_threads = True
    print(f"May nay   : http://localhost:{a.http}")
    if not a.chi_may_nay:
        for ip in dia_chi_mang():
            print(f"May khac  : http://{ip}:{a.http}   (cung mang Wi-Fi)")
        print("May khac " + ("DUOC dieu khien dong co." if a.dieu_khien_tu_xa else "chi XEM va bam DUNG."))
    print("Ctrl+C de tat.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
