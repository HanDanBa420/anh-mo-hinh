# -*- coding: utf-8 -*-
"""Xoa chan de, thanh do: python chan_de.py <anh> --mask <png trang = cho nguoi dung to len chan de> [--rong_vien 1.0] [--giu_y] [--ra ten]
1) bam vien: MobileSAM khoanh dung thanh do trong vung to (to lem ra ngoai chut khong sao). 2) ve lai nen bang LaMa, luc ve GIAU CA MO HINH di de mau mo hinh khong lem vao nen.
3) chi dan vao dung cho chan de, them hat cho giong anh goc. Ket qua: ket qua/xoa vat/<ten>_sach.jpg (cung kieu voi xoa_vat de trang so sanh truoc/sau dung duoc)."""
import argparse, os, sys, numpy as np, cv2
from PIL import Image, ImageOps
import xoa_vat as XV
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); RA = os.path.join(ROOT, "ket qua", "xoa vat")
def mo_hinh(path, im):
    import mat_na_chu; return np.asarray(mat_na_chu.chung(path, im.size))
def bam_vien(I, to, r):
    """to: vung nguoi dung to (bool). Tra ve vung chan de da bam theo vien that."""
    import sam
    n, lab, st, ct = cv2.connectedComponentsWithStats(to.astype(np.uint8), 8); ra = np.zeros_like(to)
    for c in range(1, n):
        x, y, w, h, s = st[c]
        if s < 80: continue
        m = int(max(w, h) * .25) + 4 * r; x0, y0, x1, y1 = max(0, x - m), max(0, y - m), min(I.shape[1], x + w + m), min(I.shape[0], y + h + m); C = I[y0:y1, x0:x1]; T = lab[y0:y1, x0:x1] == c; A = sam.Anh(C); D = cv2.distanceTransform(T.astype(np.uint8), cv2.DIST_L2, 5); gop = np.zeros_like(T); D2 = D.copy(); k = 0
        rong_ = cv2.dilate(T.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
        lan = cv2.dilate(T.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (10 * r + 1, 10 * r + 1))) > 0     # to hut thi lan theo mep thanh do toi 5r
        while k < 14:                                             # cham lan luot vao cho day nhat chua duoc khoanh
            j = int(np.argmax(D2)); v = D2.flat[j]
            if v < max(2, r * .25): break
            py, px = divmod(j, T.shape[1]); k += 1; tot = None
            for q, iou in A.khoanh([(px, py)], [1]):
                a = q.sum(); trong = (q & rong_).sum() / max(a, 1)
                if (trong > .82 or (trong > .6 and iou > .8 and (q & lan).sum() > .93 * a)) and iou > .6 and (tot is None or a > tot.sum()): tot = q
            if tot is not None: gop |= tot
            cv2.circle(D2, (px, py), int(max(v * 1.6, r)), 0, -1)
            if tot is not None: D2[tot] = 0
        loi = cv2.erode(T.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0; q = (gop & lan) | (loi if gop.any() else T); phu = (q & T).sum() / T.sum(); print("Cum %d: %d diem cham, khop %.0f%% vung to" % (c, k, phu * 100))
        if phu < .45: q = T                                       # SAM khong chac: dung dung vung nguoi dung to
        ra[y0:y1, x0:x1] |= q
    return ra
def mat_de(I, X, A, r):
    """mat phang do chan de (tam de, mat ban) bi tach nen tuong la mo hinh: cham SAM quanh goc tru, lay mang rong nam o phia duoi."""
    import sam
    H, W = X.shape; ys, xs = np.where(X); y0, y1 = ys.min(), ys.max(); h = y1 - y0; rg = np.zeros_like(X); vong = (cv2.dilate(X.astype(np.uint8), np.ones((6 * r + 1,) * 2, np.uint8)) > 0) & (cv2.dilate(X.astype(np.uint8), np.ones((2 * r + 1,) * 2, np.uint8)) == 0) & A; vong[: int(y1 - .3 * h)] = False; q = np.argwhere(vong)
    if len(q) < 60: return rg
    k = 1500 / max(H, W); C = cv2.resize(I, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); S = sam.Anh(C); rong = max(xs.max() - xs.min(), 1); q = q[np.linspace(0, len(q) - 1, 14).astype(int)]
    for y, x in q:
        for m, iou in S.khoanh([(x * k, y * k)], [1]):
            yy, xx = np.where(m)
            if len(yy) < 200 or iou < .6: continue
            w = (np.percentile(xx, 97) - np.percentile(xx, 3)) / k; hh = (np.percentile(yy, 97) - np.percentile(yy, 3)) / k; tren = np.percentile(yy, 5) / k
            if w > 1.6 * rong and w > 1.5 * hh and tren > y0 + .45 * h: rg |= cv2.resize(m.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
    return rg
def hat(I, bo, r=3):
    g = I.astype(np.float32); c = g - cv2.GaussianBlur(g, (0, 0), 1.6); v = c[bo]; return float(np.clip(np.median(np.abs(v)) * 1.48, 0, 6)) if len(v) > 500 else 0
def ve_nen(I, xoa, an):
    """LaMa ve nen trong 'xoa' voi phan 'an' (mo hinh) cung bi giau. Ve tho ca khung roi ve lai tung o nho cho ro."""
    H, W = xoa.shape; ys, xs = np.where(xoa); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); canh = int(min(max(x1 - x0, y1 - y0) * 1.7 + 160, max(H, W))); cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    X0, Y0 = int(np.clip(cx - canh // 2, 0, max(0, W - canh))), int(np.clip(cy - canh // 2, 0, max(0, H - canh))); X1, Y1 = min(W, X0 + canh), min(H, Y0 + canh); C = I[Y0:Y1, X0:X1]; M = (xoa | an)[Y0:Y1, X0:X1]
    # neu mo hinh che gan het khung thi chi giau dai sat chan de
    f = lambda img, m: cv2.resize(XV.lama_512(cv2.resize(img, (512, 512), interpolation=cv2.INTER_AREA), (cv2.resize(m.astype(np.float32), (512, 512), interpolation=cv2.INTER_AREA) > .02).astype(np.uint8) * 255), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    tho = f(C, M); r = C.copy(); r[M] = tho[M]; ra = I.copy(); ra[Y0:Y1, X0:X1] = r; net = canh / 512
    if net > 1.7:                                                 # o nho: chi giau chan de con lai, nen quanh do da co ban tho nen khong lem
        o = int(max(512, canh / 2.2)); lop = ra.copy().astype(np.float32); ts = np.zeros((H, W), np.float32); luoi = lambda a, b, L: [max(0, min(L - o, int(v))) for v in np.linspace(a - o * .25, b - o * .75, max(1, int(np.ceil((b - a) / (o * .5)))))] if L > o else [0]; tong = np.zeros((H, W, 3), np.float32)
        for yy in sorted(set(luoi(y0, y1, H))):
            for xx in sorted(set(luoi(x0, x1, W))):
                s = np.s_[yy:min(H, yy + o), xx:min(W, xx + o)]
                if not xoa[s].any(): continue
                m = xoa[s]; k = f(ra[s], m).astype(np.float32); hh, ww = m.shape; w = np.outer(np.hanning(hh + 2)[1:-1], np.hanning(ww + 2)[1:-1]).astype(np.float32) + 1e-3; tong[s] += k * w[..., None]; ts[s] += w
        d = ts > 0; tb = tong[d] / ts[d][:, None]; g = ra.astype(np.float32); t = g[d]; g2 = g.copy(); g2[d] = tb; tan = lambda z: cv2.GaussianBlur(z, (0, 0), net * 6); lai = tan(g) + (g2 - tan(g2)) ; ra = np.where((xoa & d)[..., None], np.clip(lai, 0, 255), g).astype(np.uint8)     # mau theo ban tho, chi tiet theo ban o nho
    return ra
def cum_gan(X, k):
    """tach vung xoa thanh cac cum xa nhau, moi cum ve nen rieng cho net"""
    H, W = X.shape; s = 8; N = cv2.resize(X.astype(np.uint8), (W // s, H // s), interpolation=cv2.INTER_AREA) > 0; N |= cv2.resize(X.astype(np.float32), (W // s, H // s), interpolation=cv2.INTER_AREA) > .01
    n, lab = cv2.connectedComponents(cv2.dilate(N.astype(np.uint8), np.ones((max(3, k // s) | 1,) * 2, np.uint8))); L = cv2.resize(lab.astype(np.int32).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST).astype(int); return [X & (L == i) for i in range(1, n) if (X & (L == i)).any()] or [X]
def xoa(path, to, rong_vien=1.0, giu_y=False):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB"); I = np.asarray(im); H, W = I.shape[:2]; to = cv2.resize(to, (W, H), interpolation=cv2.INTER_LINEAR) > 100
    if to.sum() < 50: raise SystemExit("LOI: chua to len chan de")
    r = max(4, int(min(H, W) * .006)); V = to if giu_y else bam_vien(I, to, r); A = mo_hinh(path, im) > 90; e = lambda m, k: cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))) > 0
    V = cv2.morphologyEx(V.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((2 * r + 1,) * 2, np.uint8)) > 0; than = A & ~e(V, 2); than = cv2.morphologyEx(than.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2 * r + 1,) * 2, np.uint8)) > 0      # mo hinh that (bo mau vun cua chan de con sot)
    k1 = max(2, int(r * .8 * rong_vien)); X = (e(V, k1) & ~than) | V | (e(to, 1) & ~than & e(V, 3 * r) & A)                                                             # no ra phia nen, khong an vao mo hinh; don manh vun trong vung to
    if giu_y:                                                     # manh nho cua mon do con sot (tach nen tuong la mo hinh) nam sat cho xoa: xoa luon
        n, lab, st, _ = cv2.connectedComponentsWithStats(than.astype(np.uint8), 8); gan = np.unique(lab[e(X, 3 * r)]); lon = st[1:, 4].max() if n > 1 else 1
        for i in gan:
            if i and st[i, 4] < min(.04 * lon, .8 * X.sum()): X |= e(lab == i, r); than &= lab != i
        X |= e(A & ~e(than, r) & e(X, 5 * r), r // 2) & ~than
    if giu_y:                                                     # do roi nam rieng: an rong them de lay ca bong do sat chan no
        for c in cum_gan(X, 4 * r):
            v = e(c, 2 * r) & ~c
            X |= e(c, int((3.2 if (v & than).sum() < .06 * v.sum() else 1.6) * r)) & ~than
    B = mat_de(I, X, A, r); print("Mat de: %s" % ("co, %.0f%% anh" % (B.mean() * 100) if B.any() else "khong")); print("Dang ve lai nen...", flush=True); an = e(than & ~cv2.morphologyEx(B.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((8 * r + 1,) * 2, np.uint8)).astype(bool), r) & ~B; xoa.B = B; nen = I
    for c in cum_gan(X, 20 * r) if giu_y else [X]: nen = ve_nen(nen, c, an | (X & ~c))
    s = hat(I, e(X, 6 * r) & ~X & ~A)
    if s > .4: nen = np.where(X[..., None], np.clip(nen + np.random.default_rng(1).normal(0, s, I.shape), 0, 255), nen)
    a = cv2.GaussianBlur(X.astype(np.float32), (0, 0), 1.3); a = np.where(than, np.minimum(a, .5) * .8, np.where(X, np.maximum(a, .55), a))[..., None]; return I, (I * (1 - a) + nen * a + .5).clip(0, 255).astype(np.uint8), X
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh"); p.add_argument("--mask", required=True); p.add_argument("--rong_vien", type=float, default=1); p.add_argument("--giu_y", action="store_true"); p.add_argument("--ra", default=""); a = p.parse_args(); m = Image.open(a.mask); m = np.asarray(m.convert("L"))
    I, R, X = xoa(a.anh, m, a.rong_vien, a.giu_y); os.makedirs(RA, exist_ok=True); goc = a.ra or os.path.splitext(os.path.basename(a.anh))[0]; f = os.path.join(RA, goc + "_sach.jpg"); n = 2
    while os.path.exists(f): f = os.path.join(RA, "%s_sach%d.jpg" % (goc, n)); n += 1
    Image.fromarray(R).save(f, quality=95, subsampling=0); print("Xong:", f)
if __name__ == "__main__": main()
