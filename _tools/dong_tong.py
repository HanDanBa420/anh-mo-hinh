# -*- coding: utf-8 -*-
"""Chinh ca bo cung tong voi 1 tam: python dong_tong.py <anh chuan> <anh khac...> [--manh 0.8]  -> ket qua/chinh anh/<ten>_cung_tong.jpg + bang so sanh
Chi doi do sang, tuong phan, am mau va do dam. Khong chep mau cua mo hinh nay sang mo hinh kia."""
import argparse, os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import video_nho as VN
P = [2, 10, 25, 50, 75, 90, 98]
def do(x):
    k = 500 / max(x.shape[:2]); l = cv2.cvtColor((cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) / 255).astype(np.float32), cv2.COLOR_RGB2LAB); C = np.hypot(l[..., 1], l[..., 2]); L = l[..., 0]; ng = (C < np.clip(np.percentile(C, 35), 5, 16)) & (L > 12) & (L < 96)
    return np.percentile(L, P), np.array([np.median(l[..., 1][ng]), np.median(l[..., 2][ng])]) if ng.sum() > 200 else np.zeros(2), float(np.percentile(C, 85))
def ap(x, a, b, manh):
    (pa, na, ca), (pb, nb, cb) = a, b; X = np.concatenate([[0], pb, [100]]); Y = np.concatenate([[0], pa, [100]]); Y = X + (Y - X) * manh; xs = np.linspace(0, 100, 101); y = np.interp(xs, np.maximum.accumulate(X + np.arange(len(X)) * 1e-3), Y); d = np.clip(np.diff(y), .55, 1.75); y = np.concatenate([[0], np.cumsum(d)]); y += np.interp(pb[3], xs, y) * 0 + (np.interp(pb[3], X, Y) - np.interp(pb[3], xs, y)) * np.sin(np.pi * np.clip(xs / 100, 0, 1)) ** .5; y = cv2.GaussianBlur(np.clip(np.maximum.accumulate(y), 0, 100).astype(np.float32)[:, None], (1, 0) if 0 else (1, 9), 2)[:, 0]
    dm = np.clip(na - nb, -14, 14) * manh; tg = lambda v: cv2.cvtColor(np.float32([[[70, v[0], v[1]]]]), cv2.COLOR_LAB2RGB)[0, 0] ** 2.2; k = tg(nb + dm) / np.maximum(tg(nb), .02); k = (k / (k @ np.float32([.21, .72, .07]))) ** (1 / 2.2)   # can trang kieu may anh: nhan tung kenh, vung den khong bi am mau
    l = cv2.cvtColor(np.clip((x / 255).astype(np.float32) * k.astype(np.float32), 0, 1), cv2.COLOR_RGB2LAB); l[..., 0] = np.interp(l[..., 0], xs, y); s = 1 + (float(np.clip(ca / max(cb, 1), .75, 1.3)) - 1) * manh; nb = nb + dm
    for i in (1, 2): l[..., i] = (l[..., i] - nb[i - 1]) * s + nb[i - 1]
    return (np.clip(cv2.cvtColor(l, cv2.COLOR_LAB2RGB), 0, 1) * 255 + .5).astype(np.uint8)
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--manh", type=float, default=.8); a = p.parse_args()
    if len(a.anh) < 2: raise SystemExit("LOI: chon tam chuan truoc, roi chon them it nhat 1 tam")
    od = os.path.join(os.path.dirname(VN.RA), "chinh anh"); os.makedirs(od, exist_ok=True); c = VN.doc(a.anh[0]); dc = do(c); nho = lambda x: Image.fromarray(x).resize((int(420 * x.shape[1] / x.shape[0]), 420), Image.LANCZOS); hang = [(nho(c), nho(c))]
    for i, f in enumerate(a.anh[1:]):
        x = VN.doc(f); r = ap(x, dc, do(x), a.manh); ra = os.path.join(od, os.path.splitext(os.path.basename(f))[0] + "_cung_tong.jpg"); Image.fromarray(r).save(ra, quality=95, subsampling=0); print("Xong:", ra); hang.append((nho(x), nho(r))); print("TIEN_DO %d/%d" % (i + 1, len(a.anh) - 1), flush=True)
    hang = hang[:9]; v = Image.new("RGB", (sum(x[0].width + 8 for x in hang), 890), (18, 18, 20)); d = ImageDraw.Draw(v); ft = ImageFont.truetype("segoeuib.ttf", 20); X = 0
    for i, (t, s) in enumerate(hang): v.paste(t, (X, 0)); v.paste(s, (X, 440)); d.text((X + 8, 6), "ẢNH CHUẨN" if i == 0 else "gốc", font=ft, fill=(255, 210, 80), stroke_width=3, stroke_fill=(0, 0, 0)); d.text((X + 8, 446), "ẢNH CHUẨN" if i == 0 else "cùng tông", font=ft, fill=(255, 210, 80), stroke_width=3, stroke_fill=(0, 0, 0)); X += t.width + 8
    b = os.path.join(od, os.path.splitext(os.path.basename(a.anh[0]))[0][:30] + "_so_sanh_tong.jpg"); v.save(b, quality=90); print("Bang so sanh:", b)
if __name__ == "__main__": main()
