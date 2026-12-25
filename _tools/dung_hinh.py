# -*- coding: utf-8 -*-
"""Ghep stop motion: python dung_hinh.py <thu muc anh | anh 1..n | @danh_sach.txt> [--toc_do 10] [--kieu tu_dong|mot_lan|toi_lui|lap] [--dai 0=tu dong] [--doi_khung 1] [--min 0] [--on_dinh 1] + tieu de, nhac nhu xoay_360.
Lam: can sang deu giua cac tam, giu khung dung yen khi may bi xe dich, chay theo nhip (moi phach 1 so tam chan nen dang chot roi dung beat), doi khung toan / vua / can o dau o nhip, giu tam dau khi co tieu de va tam cuoi khi ket."""
import argparse, glob, os, re, numpy as np, cv2
import video_nho as VN
from xoay_360 import deu_sang, dong_chay, giua
def so(f): return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", os.path.basename(f))]
def dung_yen(L):
    """khu xe dich may: khop diem voi tam dau (mo hinh cu dong la so it nen RANSAC bo qua). Chi sua khi chac chan va xe dich nho."""
    h, w = L[0].shape[:2]; k = 640 / max(h, w); g = [cv2.cvtColor(cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for x in L]; orb = cv2.ORB_create(1600, fastThreshold=7); kd = [orb.detectAndCompute(x, None) for x in g]; bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True); M = [np.eye(3)]; dich = []; bo = 0
    def khop(i, j):
        if kd[i][1] is None or kd[j][1] is None: return None
        m = sorted(bf.match(kd[i][1], kd[j][1]), key=lambda z: z.distance)[:500]
        if len(m) < 25: return None
        a, b = np.float32([kd[i][0][z.queryIdx].pt for z in m]), np.float32([kd[j][0][z.trainIdx].pt for z in m]); T, ok = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=1.5)
        if T is None or ok.sum() < max(20, .3 * len(m)): return None
        s = float(np.hypot(T[0, 0], T[1, 0])); return np.vstack([T, [0, 0, 1]]) if abs(s - 1) < .05 and abs(np.arctan2(T[1, 0], T[0, 0])) < .08 and np.hypot(T[0, 2], T[1, 2]) < 60 else None
    for i in range(1, len(L)):
        T = khop(i, 0)
        if T is None: q = khop(i, i - 1); T = M[-1] @ q if q is not None else None
        if T is None: bo += 1; T = M[-1]
        M.append(T); c = T @ np.array([g[0].shape[1] / 2, g[0].shape[0] / 2, 1]); dich.append(float(np.hypot(c[0] - g[0].shape[1] / 2, c[1] - g[0].shape[0] / 2)) / g[0].shape[1])
    xa = max(dich); print("May xe dich nhieu nhat %.1f%% be ngang%s" % (xa * 100, ", %d tam khong khop duoc nen giu nguyen" % bo if bo else ""), flush=True)
    if xa < .0012 or bo > len(L) * .4: return L
    D = np.diag([k, k, 1.]); ra = [L[0]]; mep = np.ones((h, w), np.uint8) * 255
    for x, T in zip(L[1:], M[1:]): T = np.linalg.inv(D) @ T @ D; ra.append(cv2.warpAffine(x, T[:2], (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)); mep &= cv2.warpAffine(np.ones((h, w), np.uint8) * 255, T[:2], (w, h), flags=cv2.INTER_NEAREST)
    d = 0                                                          # cat bot mep vi da dich khung
    while d < int(.12 * w) and not (mep[int(d * h / w):h - int(d * h / w) or h, d:w - d or w] == 255).all(): d += 2
    e = int(d * h / w); return [x[e:h - e or h, d:w - d or w] for x in ra]
def vung_dong(L):
    """khung (x0, y0, x1, y1 theo ti le) cua phan CU DONG o tung tam: khac voi anh giua cua ca loat"""
    g = np.stack([cv2.GaussianBlur(cv2.resize(x, (108, 192), interpolation=cv2.INTER_AREA), (0, 0), 1.2) for x in L]).astype(np.float32); d = np.abs(g - np.median(g, 0)).max(-1); ng = max(16., float(np.percentile(d, 60)) * 3); ra = []
    for x in d:
        m = cv2.morphologyEx((x > ng).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); ys, xs = np.nonzero(m); ra.append((np.percentile(xs, 3) / 108, np.percentile(ys, 3) / 192, np.percentile(xs, 97) / 108, np.percentile(ys, 97) / 192) if len(xs) > 40 else None)
    co = [q for q in ra if q]; return np.array([q or tuple(np.median(co, 0)) for q in ra]) if len(co) >= max(3, len(L) * .25) else None
def main():
    p = argparse.ArgumentParser(); p.add_argument("vao", nargs="+"); VN.tham_so(p); p.set_defaults(dai=0); p.add_argument("--toc_do", type=float, default=10); p.add_argument("--kieu", default="tu_dong"); p.add_argument("--doi_khung", type=int, default=1); p.add_argument("--min", type=int, default=0); p.add_argument("--on_dinh", type=int, default=1); a = p.parse_args()
    if a.vao[0].startswith("@"): F = [x.strip() for x in open(a.vao[0][1:], encoding="utf-8-sig").read().split("\n") if x.strip()]
    elif os.path.isdir(a.vao[0]): F = sorted([f for f in glob.glob(os.path.join(a.vao[0], "*")) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))], key=so)
    else: F = a.vao
    if len(F) < 6: raise SystemExit("LOI: can it nhat 6 tam, nen 40 tam tro len")
    buoc = max(1, int(np.ceil(len(F) / 400))); F = F[::buoc]; L = [VN.doc(f, 1920) for f in F]; s0 = L[0].shape; L = [x if x.shape == s0 else cv2.resize(x, (s0[1], s0[0]), interpolation=cv2.INTER_AREA) for x in L]; print("%d tam" % len(L), flush=True); L = deu_sang(L)
    if a.on_dinh: L = dung_yen(L)
    L = [VN.cat_doc(x) for x in L]; n = len(L); dau, cuoi = 1.7, 1.5; tn = (n - 1) / a.toc_do                 # thoi gian chay 1 luot
    kieu = a.kieu if a.kieu != "tu_dong" else "mot_lan" if tn >= 6 else "toi_lui"; a.dai = a.dai or float(np.clip(dau + cuoi + (tn if kieu == "mot_lan" else tn * 2 * max(1, round(4.2 / tn))), 8, 40)); m, st, dai, beats, down, T = VN.nhac(a); moi = max(1, round(a.toc_do * T)); bu = T / moi     # moi phach `moi` tam
    t0 = float(min(beats, key=lambda b: abs(b - dau))) if len(beats) else dau; ks = max(1, int((dai - cuoi - t0) / bu)); chay = list(range(1, n)) if kieu == "mot_lan" else None
    if kieu == "mot_lan": seq = [0] + [min(i, n - 1) for i in range(1, ks + 1)] if ks >= n - 1 else [int(round(x)) for x in np.linspace(0, n - 1, ks + 1)]
    elif kieu == "lap": seq = [i % n for i in range(ks + 1)]
    else: v = list(range(n)) + list(range(n - 2, 0, -1)); seq = [v[i % len(v)] for i in range(ks + 1)]
    print("Kieu %s: %d tam/giay that (%d tam moi phach), video %.1f giay" % ({"mot_lan": "chay 1 luot", "lap": "lap lai", "toi_lui": "chay toi roi lui"}[kieu], round(1 / bu), moi, dai), flush=True)
    if kieu == "mot_lan" and ks < n - 1: print("Bai / do dai ngan hon canh quay: bo bot tam cho vua, muon du thi tang do dai")
    # doi khung o dau o nhip: toan -> vua -> toan -> can, quanh mat (hoac dau mo hinh)
    can = []
    if a.doi_khung:
        import chu_the, face, tempfile; d = tempfile.mkdtemp(); K = sorted(set(np.linspace(0, n - 1, min(n, 7)).astype(int))); Q = []; fs = []
        for i in K: f = os.path.join(d, "%d.jpg" % i); x = cv2.resize(L[i], (540, 960), interpolation=cv2.INTER_AREA); cv2.imencode(".jpg", cv2.cvtColor(x, cv2.COLOR_RGB2BGR))[1].tofile(f); fs.append(f)
        goc = chu_the.diem_zoom(fs[0]); goc = goc if goc else (.5, .36, "")                                     # chi hoi AI 1 lan
        for f in fs: z = face.find(f) if goc[2] == "mat" else None; z = z if z and abs(z[0] - goc[0]) < .3 and abs(z[1] - goc[1]) < .2 else None; Q.append(z[:2] if z else (Q[-1] if Q else goc[:2]))
        import shutil; shutil.rmtree(d, ignore_errors=True); Q = np.array(Q, float); mx, my = np.interp(range(n), K, Q[:, 0]), np.interp(range(n), K, Q[:, 1]); vd = vung_dong(L)
        if vd is not None:                                         # nham vao con dang cu dong, khong phai con dung yen phia sau
            b = np.median(vd, 0); w_, h_ = b[2] - b[0], b[3] - b[1]; gan = b[0] - .25 * w_ - .05 < np.median(mx) < b[2] + .25 * w_ + .05 and b[1] - .5 * h_ - .05 < np.median(my) < b[1] + .45 * h_
            if not gan: lam = lambda v: cv2.GaussianBlur(np.float32(v)[None], (0, 0), 3, borderType=cv2.BORDER_REPLICATE)[0]; mx, my = lam((vd[:, 0] + vd[:, 2]) / 2), lam(vd[:, 1] + .22 * (vd[:, 3] - vd[:, 1]))
            print("Khung can nham vao %s" % ("mat / dau mo hinh" if gan else "phan dang cu dong"), flush=True)
        ds = [b for b in beats[down] if t0 + 1.2 < b < dai - cuoi - .5]; bc = 1 if T * 4 > 2.0 else 2; can = [(t0, 1.0)] + [(float(b), (1.42, 1.0, 1.85, 1.0)[i % 4]) for i, b in enumerate(ds[::bc])] + [(dai - cuoi, 1.0)]
    cac = {}
    def khung(t):
        q = (t - t0) / bu; i = int(np.floor(q + 1e-6)) + 1 if t >= t0 else 0; i = min(i, len(seq) - 1); r = L[seq[i]]; u = q - np.floor(q + 1e-6)
        if a.min and 0 < i and t >= t0 and i < len(seq) and seq[i] != seq[i - 1]:                                    # ve them khung giua cho bot giat
            k = (seq[i - 1], seq[i])
            if k not in cac:
                if len(cac) > 40: cac.clear()
                cac[k] = dong_chay(L[k[0]], L[k[1]])
            r = giua(L[k[0]], L[k[1]], cac[k], float(np.clip(u, 0, 1))) if u < .97 else r
        s = 1.0; g0 = 0
        for g, x in can:
            if t >= g: s, g0 = x, g
        s *= 1 + .012 * min(3, t - g0) if t >= t0 else 1 + .012 * t
        if s <= 1.003: return r
        j = seq[i]; cx, cy = (mx[j], my[j] + (.05 if s > 1.3 else 0)) if can else (.5, .5); w_, h_ = VN.W / s, VN.H / s; x, y = np.clip(cx * VN.W - w_ / 2, 0, VN.W - w_), np.clip(cy * VN.H - h_ / 2, 0, VN.H - h_)
        if s < 1.3: x, y = (VN.W - w_) / 2, (VN.H - h_) / 2
        return cv2.warpAffine(r, np.float32([[s, 0, -x * s], [0, s, -y * s]]), (VN.W, VN.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    VN.xuat(a, "stop_motion", khung, dai, m, st, min(1.7, t0))
if __name__ == "__main__": main()
