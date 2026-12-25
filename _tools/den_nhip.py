# -*- coding: utf-8 -*-
"""Den bat theo nhip: python den_nhip.py <anh den 1> <anh den 2> [...] (may va mo hinh dung yen, moi tam chi bat 1 den; 1 cay den doi cho cung duoc)
[--mau khong|cam_xanh|hong_tim|do_xanh] [--chi_anh] + tieu_de/nhac/dai. Ra them anh _tron.jpg: gop moi den thanh 1 tam nhu co du den that."""
import argparse, os, itertools, numpy as np, cv2
import video_nho as VN
from PIL import Image
NHUOM = {"khong": [], "cam_xanh": [(1.25, .92, .62), (.55, .85, 1.45)], "hong_tim": [(1.35, .62, 1.05), (.75, .6, 1.5)], "do_xanh": [(1.6, .45, .42), (.45, .75, 1.55)]}
MA = np.concatenate([np.power(np.arange(256) / 255.0, 2.2)]).astype(np.float32); TON = 4096
LUTR = np.array([255 * min(1, max(0, (x * 1.0 if x < .6 else .6 + .4 * (1 - np.exp(-(x - .6) / .4))))) ** (1 / 2.2) for x in np.linspace(0, 4, TON)]).astype(np.uint8)
ve = lambda x: LUTR[np.minimum(x * (TON - 1) / 4, TON - 1).astype(np.uint16)]
def canh(L):
    """may hoi nhuc nhich giua cac tam: dich lai cho trung (theo net vien)"""
    g = [cv2.Laplacian(cv2.GaussianBlur(cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (600, 600 * x.shape[0] // x.shape[1]), interpolation=cv2.INTER_AREA), (0, 0), 1.5).astype(np.float32), cv2.CV_32F) for x in L]; g = [np.abs(x) / (cv2.GaussianBlur(np.abs(x), (0, 0), 20) + 1) for x in g]; ra = [L[0]]
    for i in range(1, len(L)):
        (dx, dy), r = cv2.phaseCorrelate(g[0], g[i], cv2.createHanningWindow(g[0].shape[::-1], cv2.CV_32F)); k = L[0].shape[1] / 600; d = np.hypot(dx, dy) * k
        if r > .06 and 1 < d < L[0].shape[1] * .04: ra.append(cv2.warpAffine(L[i], np.float32([[1, 0, -dx * k], [0, 1, -dy * k]]), (L[i].shape[1], L[i].shape[0]), borderMode=cv2.BORDER_REPLICATE)); print("Tam %d lech %.0f px, da dich lai" % (i + 1, d))
        else: ra.append(L[i])
        if d >= L[0].shape[1] * .04 and r > .06: print("CANH BAO: tam %d lech nhieu, may co the da bi dich. Ke may that chac roi chup lai." % (i + 1))
    return ra
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); VN.tham_so(p); p.add_argument("--mau", default="khong"); p.add_argument("--chi_anh", action="store_true"); p.add_argument("--cx", type=float, default=.5); a = p.parse_args(); n = len(a.anh)
    if not 2 <= n <= 6: raise SystemExit("LOI: chon 2-6 tam, moi tam chi bat 1 den")
    L = [VN.doc(f, None) for f in a.anh]; s = L[0].shape
    if any(abs(x.shape[1] / x.shape[0] - s[1] / s[0]) > .01 for x in L): raise SystemExit("LOI: cac tam khac kho anh. Phai chup cung mot vi tri may")
    L = canh([x if x.shape == s else cv2.resize(x, (s[1], s[0])) for x in L]); nh = NHUOM.get(a.mau) or [(1, 1, 1)]; mau = [np.float32(nh[i % len(nh)]) for i in range(n)]
    tong = sum(MA[x] * c for x, c in zip(L, mau)); sang = .85 / max(float(np.percentile(tong[::8, ::8].max(-1), 99)), .02); sang = min(sang, 6); od = os.path.join(os.path.dirname(VN.RA), "chinh anh"); os.makedirs(od, exist_ok=True); anh = os.path.join(od, os.path.splitext(os.path.basename(a.anh[0]))[0] + "_tron%s.jpg" % ("" if a.mau == "khong" else "_" + a.mau)); Image.fromarray(ve(tong * sang)).save(anh, quality=95); print("Anh gop den:", anh, flush=True); del tong
    if a.chi_anh: return
    D = [MA[VN.cat_doc(x, a.cx)] * c * sang for x, c in zip(L, mau)]; del L; m, st, dai, beats, down, T = VN.nhac(a); buoc = max(1, int(round(.42 / T))); d0 = int(np.argmax(down)) % 4; B = [b for i, b in enumerate(beats) if (i - d0) % buoc == 0]
    B = [b for b in B if b > 1.65] or [1.7]; cao = B[0] + (dai - B[0]) * .62; cao = min(B, key=lambda b: abs(b - cao)); truoc = [b for b in B if b < cao]; don = [(i,) for i in range(n)]; cap = list(itertools.combinations(range(n), 2)) if n > 2 else []
    chuoi = list(itertools.islice(itertools.cycle(don + [don[0]] + cap), max(0, len(truoc) - n))) + [tuple(range(i + 1)) for i in range(n)]; chuoi = chuoi[-len(truoc):] if truoc else []
    tt = np.arange(0, dai + .02, 1 / 120); mt = np.full((len(tt), n), 1.0)
    for i, b in enumerate(truoc):
        r = np.full(n, .035); r[list(chuoi[i])] = {1: 1.75, 2: 1.3}.get(len(chuoi[i]), 1.0) if n > 1 else 1; e = truoc[i + 1] if i + 1 < len(truoc) else cao; mt[(tt >= b) & (tt < e)] = r
    w = mt.copy()
    for i in range(1, len(tt)):                                    # bat nhanh, tat cham: khong chop giat
        d = mt[i] - w[i - 1]; w[i] = w[i - 1] + d * np.where(d > 0, .22, .045)
    nhay = np.ones(len(tt))
    for b in [b for i, b in enumerate(beats) if b >= cao - .01 and b < dai - 1.5 and (i - d0) % 2 == 0]: x = tt - b; nhay += .38 * np.where(x >= 0, np.exp(-np.maximum(x, 0) / .22), np.exp(np.minimum(x, 0) / .025))
    print("%d den, %d lan doi den, sang het o giay %.1f" % (n, len(truoc), cao), flush=True)
    def khung(t):
        i = min(len(tt) - 1, int(t * 120)); f = D[0] * float(w[i, 0] * nhay[i])
        for k in range(1, n): cv2.scaleAdd(D[k], float(w[i, k] * nhay[i]), f, f)
        return VN.zoom(ve(f), 1 + .07 * t / dai)
    VN.xuat(a, "den_nhip", khung, dai, m, st, 1.65)
main()
