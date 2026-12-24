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
# File tinh cho trang web: duong dan -> (ten file, loai, da nen gzip)
FILE_WEB = {
    "/": ("index.html", "text/html; charset=utf-8", False),
    "/index.html": ("index.html", "text/html; charset=utf-8", False),
    "/robot3d.js": ("robot3d.js", "text/javascript; charset=utf-8", False),
    "/robot3d.bin": ("robot3d.bin.gz", "application/octet-stream", True),
}
# Lenh chi danh cho may chu (khong gui xuong mach): bao vi tri that cua truc, mm tinh tu goc.
LENH_KHOP = re.compile(r"^KHOP ([ZY]) (\d{1,4})$")
LENH_HOP_LE = re.compile(r"^(P|X|ARM [01]|RESET|J [ZY] -?\d{1,2}(\.\d)?|A [ZY] [012]|V [ZY] \d{1,3}|G [ZY] \d{3,4}|S (OFF|\d{1,3})|B [LR] -?\d{1,2})$")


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


class ViTri:
    """Doi so dem cua mach (tinh tu luc bat) thanh vi tri that, mm tinh tu cong tac goc.

    Truc vua chay vua cham cong tac -> biet chinh xac dang o dau ("khop"). Truoc do chi la
    vi tri gia dinh, hoac do nguoi dung tu dat bang lenh KHOP. Mach khoi dong lai hoac bi xoa bo
    dem thi giu nguyen vi tri dang ve.
    """
    # truc: hanh trinh, (cong tac dau "-", dau "+"), cho cong tac "+" gat (theo mo hinh 20/12/2026)
    TRUC = {"z": (970.0, (0, 1), 972.0), "y": (362.0, (2, 3), 365.0)}
    BAN_DAU = {"z": 400.0, "y": 174.0}
    TOC_DO = 600.0                      # mm/s, bang TOC_DO_MAX trong chan.h

    def __init__(self):
        self.khoa = threading.Lock()
        self.lech = dict(self.BAN_DAU)  # vi tri that = so dem + lech
        self.khop = {"z": False, "y": False}
        self.tho = {"z": 0.0, "y": 0.0}
        self.chay = {"z": (0, 0), "y": (0, 0)}   # (huong, luc chay gan nhat - ms cua mach)
        self.t = None
        self.vao = None

    def dat(self, truc, mm):
        with self.khoa:
            self.lech[truc] = min(max(mm, 0.0), self.TRUC[truc][0]) - self.tho[truc]
            self.khop[truc] = False

    def cap_nhat(self, d):
        """Them d["vt"] = {"z": mm, "y": mm, "zk": da khop, "yk": da khop}."""
        with self.khoa:
            t, vao = d["t"], d["in"]
            khoi_dong_lai = self.t is not None and t < self.t
            dt = 0 if self.t is None or khoi_dong_lai else (t - self.t) / 1000
            ho_day = all(vao[:4])       # ca 4 cung cham: chua cam day, khong tin duoc
            for truc, (_, ct, dau_duong) in self.TRUC.items():
                moi, cu = d[truc] / 10, self.tho[truc]
                di = moi - cu
                if self.t is None or khoi_dong_lai or abs(di) > self.TOC_DO * dt + 3:
                    # may chu vua bat, mach khoi dong lai, hoac bo dem bi xoa: truc khong he nhay
                    self.lech[truc] -= di
                    if khoi_dong_lai:
                        self.khop[truc] = False     # mat dien co the da bi tut
                elif di:
                    self.chay[truc] = (1 if di > 0 else -1, t)
                self.tho[truc] = moi
                huong, luc = self.chay[truc]
                if self.vao and not ho_day and not khoi_dong_lai and t - luc < 500:
                    for i, h, cho in ((ct[0], -1, 0.0), (ct[1], 1, dau_duong)):
                        if vao[i] and not self.vao[i] and huong == h:
                            self.lech[truc] = cho - moi
                            self.khop[truc] = True
            self.t, self.vao = t, list(vao)
            d["vt"] = {"z": round(self.tho["z"] + self.lech["z"], 1), "zk": self.khop["z"],
                       "y": round(self.tho["y"] + self.lech["y"], 1), "yk": self.khop["y"]}


class Robot:
    """Black Pill qua cong USB ao. Tu ket noi lai sau khi rut cap hoac nap chuong trinh."""

    def __init__(self, hub, cong, vi_tri):
        self.hub = hub
        self.vi_tri = vi_tri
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
                                self.vi_tri.cap_nhat(d)
                                d.update(type="state", cong=ten)
                                self.hub.phat(d)
                                moi_nhat = time.time()
                            except (ValueError, AttributeError, KeyError, TypeError, IndexError):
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
    """Gia lap mach de xem giao dien: truc chay dung toc do that, cham cong tac thi dung."""

    def __init__(self, hub, vi_tri):
        self.hub = hub
        self.vi_tri = vi_tri
        self.arm = 0
        self.that = {"Z": 60.0, "Y": 40.0}     # vi tri that, mach khong biet
        self.dem = {"Z": 0.0, "Y": 0.0}        # so dem tu luc bat, thu mach gui len
        self.con = {"Z": 0.0, "Y": 0.0}
        self.dai = {"Z": 972.0, "Y": 365.0}
        self.tu_chay = {"Z": 0, "Y": 0}        # 0 tat, +1/-1 huong dang di
        self.lap = {"Z": 0, "Y": 0}
        self.toi_dau = {"Z": 0, "Y": 0}
        self.g = {"Z": 500, "Y": 2000}
        self.v = {"Z": 200, "Y": 400}            # mm/s khi tu chay (khong gia lap tang giam toc)
        self.sv = self.sv_dich = -1
        self.banh = [0, 0]
        self.t_banh = [0.0, 0.0]
        self.enc = [0.0, 0.0]
        self.cnt = [0] * 8
        self.truoc = [0] * 8
        self.mid = 0
        self.msg = ""
        self.khoa = threading.Lock()
        vi_tri.dat("z", self.that["Z"])
        vi_tri.dat("y", self.that["Y"])

    def bao(self, m):
        self.mid += 1
        self.msg = m

    def cong_tac(self):
        z, y = self.that["Z"], self.that["Y"]
        return [int(z <= 0), int(z >= self.dai["Z"]), int(y <= 0), int(y >= self.dai["Y"]), 0, 0, 0, 0]

    def buoc(self, dt):
        for k in ("Z", "Y"):
            if not self.con[k]:
                continue
            v = self.v[k] if self.tu_chay[k] else 12.5
            di = max(-v * dt, min(v * dt, self.con[k]))
            tran = 362.0 if k == "Y" and self.tu_chay[k] else self.dai[k]
            moi = max(0.0, min(max(tran, self.that[k]), self.that[k] + di))
            self.dem[k] += moi - self.that[k]
            self.that[k] = moi
            self.con[k] = 0.0 if abs(self.con[k] - di) < 1e-9 else self.con[k] - di
            if self.tu_chay[k] and moi in (0.0, tran):
                xong = self.tu_chay[k] < 0 and self.toi_dau[k] and not self.lap[k]
                self.toi_dau[k] = self.toi_dau[k] or self.tu_chay[k] > 0
                self.tu_chay[k] = 0 if xong else -self.tu_chay[k]
                self.con[k] = self.tu_chay[k] * 9999.0
                self.bao("TU_CHAY_XONG" if xong else "TU_CHAY_DOI_CHIEU")
            elif moi in (0.0, self.dai[k]):
                self.con[k] = 0.0
                self.bao("DUNG_DO_CONG_TAC")
        if self.sv != self.sv_dich:
            self.sv += max(-100 * dt, min(100 * dt, self.sv_dich - self.sv))
        for i in (0, 1):
            if time.time() - self.t_banh[i] > 0.5:
                self.banh[i] = 0
            # 130 vong/phut o 12 V; pin 24 V nen 50 % PWM ~ du toc; 1980 xung/vong
            self.enc[i] += self.banh[i] / 50 * 130 / 60 * 1980 * dt

    def chay(self):
        t0 = truoc = time.time()
        while True:
            now = time.time()
            with self.khoa:
                self.buoc(now - truoc)
                truoc = now
                vao = self.cong_tac()
                for i in range(8):
                    if vao[i] and not self.truoc[i]:
                        self.cnt[i] += 1
                self.truoc = vao
                d = {"type": "state", "cong": "mô phỏng", "fw": "mo-phong", "t": int((now - t0) * 1000),
                     "in": vao, "cnt": self.cnt[:], "el": int(self.enc[0]), "er": int(self.enc[1]),
                     "z": round(self.dem["Z"] * 10), "y": round(self.dem["Y"] * 10), "sv": int(self.sv),
                     "bl": self.banh[0], "br": self.banh[1],
                     "tc": [(1 if self.lap[k] else 2) if self.tu_chay[k] else 0 for k in "ZY"],
                     "v": [self.v["Z"], self.v["Y"]], "g": [self.g["Z"], self.g["Y"]],
                     "arm": self.arm, "mid": self.mid, "msg": self.msg}
            self.vi_tri.cap_nhat(d)
            self.hub.phat(d)
            time.sleep(0.1)

    def gui(self, lenh):
        with self.khoa:
            self.lam(lenh)
        return True

    def lam(self, lenh):
        p = lenh.split()
        if lenh == "X" or lenh == "ARM 0":
            self.arm = 0
            self.banh = [0, 0]
            self.con = {"Z": 0.0, "Y": 0.0}
            self.tu_chay = {"Z": 0, "Y": 0}
            self.sv_dich = self.sv
            self.bao("DA_DUNG" if lenh == "X" else "DA_KHOA")
        elif lenh == "ARM 1":
            self.arm = 1
            self.bao("DA_CHO_PHEP")
        elif lenh == "RESET":
            self.dem = {"Z": 0.0, "Y": 0.0}
            self.enc = [0.0, 0.0]
            self.cnt = [0] * 8
        elif p[0] in ("J", "S", "B", "A") and lenh != "S OFF" and not self.arm and p[-1] != "0":
            self.bao("CHUA_CHO_PHEP")
        elif p[0] == "A" or (p[0] == "J" and self.tu_chay[p[1]]):
            # chua gia lap dieu kien "phai bam thu 2 cong tac truoc" cua mach that
            k = p[1]
            o_dau = self.that[k] >= self.dai[k]
            huong = 0
            if p[0] == "A" and p[2] != "0":
                huong = -1 if self.that[k] > 0 and (k == "Y" or o_dau) else 1
            self.lap[k], self.toi_dau[k] = int(p[2] == "1"), int(o_dau)
            self.tu_chay[p[1]] = huong
            self.con[p[1]] = huong * 9999.0
            if huong:
                self.bao("TU_CHAY")
        elif p[0] == "J":
            mm = max(-10.0, min(10.0, float(p[2])))
            vao = self.cong_tac()
            dau = {"Z": 0, "Y": 2}[p[1]]
            if (mm < 0 and vao[dau]) or (mm > 0 and vao[dau + 1]):
                self.bao("DANG_CHAM_CONG_TAC")
            else:
                self.con[p[1]] = mm
        elif p[0] == "G":
            self.g[p[1]] = max(100, min(6000, int(p[2])))
        elif p[0] == "V":
            self.v[p[1]] = max(5, min(400 if p[1] == "Z" else 600, int(p[2])))
        elif p[0] == "S":
            if p[1] == "OFF":
                self.sv = self.sv_dich = -1
            else:
                self.sv_dich = min(180, int(p[1]))
                if self.sv < 0:
                    self.sv = self.sv_dich
        elif p[0] == "B":
            i = 0 if p[1] == "L" else 1
            self.banh[i] = max(-45, min(45, int(p[2])))
            self.t_banh[i] = time.time()


def tao_handler(hub, robot, vi_tri, cho_tu_xa, mo_phong):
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
            if self.path in FILE_WEB:
                self.tra_file(*FILE_WEB[self.path])
            elif self.path == "/events":
                self.su_kien()
            else:
                self.tra(404, "text/plain", b"khong co")

        def tra_file(self, ten, loai, nen):
            """Trinh duyet hoi lai moi lan tai trang; file khong doi thi khong gui lai (mo hinh 7 MB)."""
            f = HERE / ten
            if not f.is_file():
                return self.tra(404, "text/plain", b"thieu file")
            st = f.stat()
            dau_vet = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
            cu = self.headers.get("If-None-Match") == dau_vet
            than = b"" if cu else f.read_bytes()
            self.send_response(304 if cu else 200)
            self.send_header("ETag", dau_vet)
            self.send_header("Cache-Control", "no-cache")
            if not cu:
                self.send_header("Content-Type", loai)
                self.send_header("Content-Length", str(len(than)))
                if nen:
                    self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(than)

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
            khop = LENH_KHOP.match(lenh)
            if not khop and not LENH_HOP_LE.match(lenh):
                return self.tra(400, "text/plain", b"lenh sai")
            if lenh != "X" and not (self.la_may_nay() or cho_tu_xa):
                return self.tra(403, "text/plain", b"may nay chi duoc xem")
            if khop:                    # chi doi hinh ve, khong gui xuong mach
                vi_tri.dat(khop[1].lower(), float(khop[2]))
                return self.tra(200, "text/plain", b"ok")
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
    vi_tri = ViTri()
    if a.mo_phong:
        robot = MoPhong(hub, vi_tri)
    else:
        if serial is None:
            raise SystemExit("Thieu pyserial. Chay bang Python cua PlatformIO (file 3_giao_dien.bat).")
        robot = Robot(hub, a.cong, vi_tri)
    threading.Thread(target=robot.chay, daemon=True).start()

    dia_chi = "127.0.0.1" if a.chi_may_nay else "0.0.0.0"
    srv = ThreadingHTTPServer((dia_chi, a.http), tao_handler(hub, robot, vi_tri, a.dieu_khien_tu_xa, a.mo_phong))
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
