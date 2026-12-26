# -*- coding: utf-8 -*-
"""BO LOC MAU PHIM cho anh tinh: dung dung 4 tong sang + mau cua kieu phim (phim.py). Giu nguyen khung va do phan giai, khong tach nen, khong ghi de anh goc.
  python mau_phim.py --kieu trailer|am|toi|lo [--manh 1] [--toi 1] <anh..>      -> ket qua/chinh anh/<ten>_phim_<kieu>.jpg"""
import os, sys, json, argparse
import numpy as np
from PIL import Image
import lut as LUT
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# sang giua, sang ria, ban kinh vung sang (theo be rong khung), gamma, mau, LUT + do manh
TINH = {"trailer": (.90, .26, .95, 1.45, (.93, .99, 1.05), "G", .55), "am": (.98, .50, 1.10, 1.20, (1.05, .97, .86), "D", .25),
        "toi": (.68, .045, .56, 1.55, (.94, .98, 1.05), "I", .35), "lo": (1.0, .24, 1.05, 1.45, (.95, .99, 1.05), "I", .35)}
# ban cho anh tinh: xem lau nen "toi" sang hon trong clip, "lo" thanh den roi that (giua sang, quanh toi han)
ANH = {**TINH, "toi": (.92, .05, .60, 1.40, (.94, .98, 1.05), "I", .35), "lo": (1.12, .09, .72, 1.12, (1.04, 1., .95), "I", .30)}

def to(I, kieu, cx, cy, cw, mau_do, manh=1., toi=1., ria=False, bo=None):
    """I: anh RGB uint8; (cx, cy) tam vung sang, cw: be rong khung (px); mau_do: vung de do anh von toi hay sang"""
    a, z, bk, gm, mau, l, lm = (bo or TINH)[kieu]; h, w = I.shape[:2]; v = float(np.percentile(mau_do.max(2), 60)) / 255
    if v < .62: q = np.clip((.62 - v) / .42, 0, 1); gm += (.80 - gm) * q; a *= 1 + .18 * q; z = z * (1 + .5 * q)       # anh von toi san: bot keo toi, khong thi den sam
    gm = 1 + (gm - 1) * min(.35 + .65 * toi, 1); a += (1 - a) * max(1 - toi, 0) * .8; z = max(a - (a - z) * toi, 0); bang = (np.arange(256, dtype=np.float32) / 255) ** gm; O = np.empty_like(I); xx = np.arange(w, dtype=np.float32)[None]
    for y in range(0, h, 400):                                          # tung dai cho nhe bo nho voi anh dien thoai 12-50 MP
        X = I[y:y + 400]; yy = np.arange(y, y + len(X), dtype=np.float32)[:, None]; g = z + (a - z) * np.exp(-(((xx - cx) / (bk * cw)) ** 2 + ((yy - cy) / (bk * cw * 1.45)) ** 2))
        if ria: r = ((xx - w / 2) / (w * .72)) ** 2 + ((yy - h * .46) / (h * .66)) ** 2; g = g * np.clip(1 - .42 * toi * np.clip(r, 0, 1.4) ** 1.5, .3, 1)
        o = LUT.apply(np.clip(bang[X] * g[..., None] * np.float32(mau) * 255, 0, 255).astype(np.uint8), l, lm)
        O[y:y + 400] = o if manh >= 1 else np.clip(X * (1 - manh) + o * np.float32(manh) + .5, 0, 255).astype(np.uint8)
    return O

def tam(p):
    """tam vung sang (0..1): mat cham tay > dau mo hinh > giua anh"""
    import chu_the as CT
    b = (CT.find(p) or {}).get("bbox") or [.15, .08, .85, .95]
    try: t = json.load(open(os.path.join(GOC, "_work", "mat_tay.json"), encoding="utf-8")).get(os.path.relpath(p, GOC).replace("\\", "/")); d = (t["cx"], t["cy"]) if t else CT.diem_zoom(p)
    except Exception: d = CT.diem_zoom(p)
    d = d or ((b[0] + b[2]) / 2, b[1] + .15 * (b[3] - b[1])); return d[0] * .5 + (b[0] + b[2]) / 4, .55 * d[1] + .45 * (b[1] + b[3]) / 2

def loc(I, t, kieu, manh=1., toi=1.):
    h, w = I.shape[:2]; cx, cy = t[0] * w, t[1] * h; cw = max(min(w, h * 9 / 16), .6 * w); k = max(h, w) // 700 + 1
    X = I[int(max(cy - .6 * cw, 0)):int(cy + .6 * cw):k, int(max(cx - .35 * cw, 0)):int(cx + .35 * cw):k]; return to(I, kieu, cx, cy, cw, X if X.size else I[::k, ::k], manh, toi, True, ANH)

def main():
    import video_nho as V
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--kieu", default="trailer", choices=list(TINH)); p.add_argument("--manh", type=float, default=1); p.add_argument("--toi", type=float, default=1); a = p.parse_args(); od = os.path.join(GOC, "ket qua", "chinh anh"); os.makedirs(od, exist_ok=True)
    for i, f in enumerate(a.anh):
        f = os.path.abspath(f); goc = os.path.join(od, "%s_phim_%s" % (os.path.splitext(os.path.basename(f))[0], a.kieu)); r = goc + ".jpg"; n = 2
        while os.path.exists(r): r = "%s_%d.jpg" % (goc, n); n += 1
        Image.fromarray(loc(V.doc(f), tam(f), a.kieu, a.manh, a.toi)).save(r, quality=95, subsampling=0); print("TIEN_DO %d/%d\nXong: %s" % (i + 1, len(a.anh), r), flush=True)
if __name__ == "__main__": main()
