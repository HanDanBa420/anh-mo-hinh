# -*- coding: utf-8 -*-
"""CAN MAU CHUAN ca loat: python can_mau.py <anh...> [--g r,g,b] [--m 0..1]  -> ket qua/chinh anh/<ten>_can_mau.jpg
Khong co --g: may tu tim vung trang rieng tung anh. Cong thuc nam o quy_trinh.do_can / can_mau."""
import argparse, os
from PIL import Image
import quy_trinh as T

def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--g", default=""); p.add_argument("--m", type=float, default=1); a = p.parse_args(); os.makedirs(T.RA, exist_ok=True); g = [float(x) for x in a.g.split(",")] if a.g else None; xong = 0
    for i, f in enumerate(a.anh):
        f = os.path.abspath(f); d = {"g": g} if g else T.do_can(f)
        if not d.get("g"): print("Bỏ qua %s: máy không thấy vùng trắng đủ chắc, ảnh này nên bấm tay." % os.path.basename(f), flush=True)
        else:
            goc = os.path.join(T.RA, os.path.splitext(os.path.basename(f))[0] + "_can_mau"); r = goc + ".jpg"; n = 2
            while os.path.exists(r): r = "%s_%d.jpg" % (goc, n); n += 1
            Image.fromarray(T.can_mau(T.doc(f, None), {"g": d["g"], "m": a.m})).save(r, quality=95, subsampling=0); xong += 1; print("Xong: " + r, flush=True)
        print("TIEN_DO %d/%d" % (i + 1, len(a.anh)), flush=True)
    if not xong: raise SystemExit("LOI: không cân được ảnh nào. Hãy bấm tay vào một chỗ trắng trên ảnh.")
if __name__ == "__main__": main()
