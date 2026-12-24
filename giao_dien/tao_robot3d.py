"""Tach mo hinh trong lap_rap_3d.html (bo file gui nhom) thanh robot3d.bin.gz cho giao dien.

  python tao_robot3d.py "D:/RBC/ROBOT_XYZ_GUI_NHOM_20-12/.../2_LAP_RAP_3D/lap_rap_3d.html"

Chi can chay lai khi may thiet ke xuat mo hinh moi. Khong can thu vien ngoai.
File ra (nen gzip): uint32 do dai dau + JSON dau (dem khoang trang cho chan 4) + du lieu luoi.
"""
import base64
import gzip
import json
import struct
import sys
from array import array
from pathlib import Path

# Con chay nam kin trong ranh nhom, khong nhin thay ma chiem 1/4 so tam giac.
BO = {"TNUT"}
# Luoi qua min: gop cac dinh nam chung o vuong canh nay (mm).
GOP = {"ro_trai": 1.0}


def gop_dinh(m, dinh, tam, canh):
    """Gop dinh theo o vuong, bo tam giac bi suy bien hoac trung nhau."""
    buoc = [canh / (s or 1) for s in m["s"]]      # canh o theo don vi luong tu
    o, moi, doi = {}, array("h"), []
    for k in range(0, len(dinh), 3):
        v = dinh[k:k + 3]
        khoa = tuple(round(v[j] / buoc[j]) for j in range(3))
        if khoa not in o:
            o[khoa] = len(moi) // 3
            moi.extend(v)
        doi.append(o[khoa])
    ra, da_co = array("I"), set()
    for k in range(0, len(tam), 3):
        a, b, c = doi[tam[k]], doi[tam[k + 1]], doi[tam[k + 2]]
        if a == b or b == c or a == c:
            continue
        khoa = tuple(sorted((a, b, c)))
        if khoa in da_co:
            continue
        da_co.add(khoa)
        ra.extend((a, b, c))
    return moi, ra


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    trang = Path(sys.argv[1]).read_text(encoding="utf-8")
    dau = '<script id="data" type="application/json">'
    if dau not in trang:
        raise SystemExit("File nay khong phai lap_rap_3d.html (khong thay du lieu mo hinh).")
    d = json.loads(trang.split(dau, 1)[1].split("</script>", 1)[0])

    luoi, khoi, so_moi = [], bytearray(), {}
    for k, m in enumerate(d["meshes"]):
        if m["name"] in BO:
            continue
        dinh = array("h", base64.b64decode(m["q"]))
        tam = array("I" if m["i32"] else "H", base64.b64decode(m["i"]))
        if m["name"] in GOP:
            dinh, tam = gop_dinh(m, dinh, tam, GOP[m["name"]])
        i32 = len(dinh) // 3 > 65535
        tam = array("I" if i32 else "H", tam)
        p = {"name": m["name"], "label": m["label"], "color": m["color"], "cat": m["cat"],
             "o": m["o"], "s": m["s"], "i32": i32, "n": len(tam)}
        for ten, du_lieu in (("v", dinh), ("i", tam)):
            p[ten] = [len(khoi), len(du_lieu)]
            khoi += du_lieu.tobytes()
            khoi += bytes(-len(khoi) % 4)
        so_moi[k] = len(luoi)
        luoi.append(p)

    dat = [{"m": so_moi[i["m"]], "R": i["R"], "t": i["t"], "g": i["g"], "l": i["l"], "sz": i["sz"]}
           for i in d["inst"] if i["m"] in so_moi]
    tieu_de = json.dumps({"sub": d["sub"], "K": d["K"], "meshes": luoi, "inst": dat},
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    tieu_de += b" " * (-len(tieu_de) % 4)
    ra = Path(__file__).resolve().parent / "robot3d.bin.gz"
    ra.write_bytes(gzip.compress(struct.pack("<I", len(tieu_de)) + tieu_de + khoi, 9, mtime=0))
    tong = sum(luoi[i["m"]]["n"] for i in dat) // 3
    print(f"{ra.name}: {ra.stat().st_size / 1e6:.1f} MB, {len(luoi)} luoi, {len(dat)} chi tiet, {tong} tam giac")


if __name__ == "__main__":
    main()
