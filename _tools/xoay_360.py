# -*- coding: utf-8 -*-
"""Video mo hinh xoay vong khop nhac: python xoay_360.py <anh 1..n theo thu tu xoay | 1 video ban xoay> [--tieu_de] [--nhac] [--dai 15] [--vong 0=tu dong] [--giat 0..1] [--nguoc]
Anh: 12-72 tam cach deu nhau, du 1 vong. Tam sat nhau (quay video, hoac 60-72 anh) thi may ve them khung giua cho min; tam cach xa thi giu nguyen anh that, chay kieu stop motion, khong ve bua."""
import argparse, numpy as np, cv2
import video_nho as VN
def deu_sang(L):
    """can do sang + mau giua cac tam (may tu chinh sang nen nhap nhay)"""
    tb = np.array([[np.median(x[::16, ::16, c]) + 1 for c in range(3)] for x in L]); m = np.median(tb, 0)
    return [cv2.LUT(x, np.stack([np.clip(np.arange(256) * float(np.clip(m[c] / tb[i, c], .8, 1.25)), 0, 255) for c in range(3)], -1).astype(np.uint8)[None]) for i, x in enumerate(L)]
def dong_chay(A, B):
    k = 3; f = lambda x: cv2.cvtColor(cv2.resize(x, (x.shape[1] // k, x.shape[0] // k), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY); d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); a, b = f(A), f(B)
    return d.calc(a, b, None), d.calc(b, a, None), k
def giua(A, B, fl, u):
    fab, fba, k = fl; h, w = A.shape[:2]; big = lambda f: cv2.resize(f, (w, h), interpolation=cv2.INTER_LINEAR) * k; global LX, LY
    if "LX" not in globals() or LX.shape != (h, w): LX, LY = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    Fa, Fb = big(fab), big(fba); a = cv2.remap(A, LX - Fa[..., 0] * u, LY - Fa[..., 1] * u, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); b = cv2.remap(B, LX - Fb[..., 0] * (1 - u), LY - Fb[..., 1] * (1 - u), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    v = u * u * (3 - 2 * u); return cv2.addWeighted(a, 1 - v, b, v, 0)
def main():
    p = argparse.ArgumentParser(); p.add_argument("vao", nargs="+"); VN.tham_so(p); p.add_argument("--vong", type=float, default=0); p.add_argument("--giat", type=float, default=0.6); p.add_argument("--nguoc", action="store_true"); a = p.parse_args(); vid = a.vao[0].lower().endswith((".mp4", ".mov", ".mkv", ".webm"))
    if vid:
        c = cv2.VideoCapture(a.vao[0]); n = int(c.get(7)); buoc = max(1, n // 150); L = []; i = 0
        while True:
            ok, x = c.read()
            if not ok: break
            if i % buoc == 0: k = min(1, 1920 / max(x.shape[:2])); x = cv2.cvtColor(cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else x, cv2.COLOR_BGR2RGB); L.append(VN.CF.cv2_709(x) if VN.CF.ma_tran(a.vao[0]) == "bt709" else x)
            i += 1
        if len(L) >= 24:                                           # video dai hon 1 vong: cat dung 1 vong; chua du vong: chay toi roi chay lui
            g = np.stack([cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (60, 60 * x.shape[0] // x.shape[1]), interpolation=cv2.INTER_AREA) for x in L]).astype(np.float32); d = np.abs(g - g[0]).mean((1, 2)); lon = float(np.percentile(d, 90)); xa = int(np.argmax(d > lon * .6)); k = xa + int(np.argmin(d[xa:]))
            if d[k] < lon * .3: L = L[:k] if k < len(L) - 1 or d[k] < lon * .12 else L; print("Video: lay %d/%d khung lam 1 vong" % (len(L), len(g)))
            elif d[-1] < lon * .45: print("Video: gan du 1 vong, noi cuoi voi dau")
            else: L = L + L[-2:0:-1]; print("Video chua du 1 vong: cho xoay toi roi xoay lui cho lien mach")
    else: L = [VN.doc(f, 2000) for f in a.vao]
    if len(L) < 8: raise SystemExit("LOI: can it nhat 8 tam (nen 24-36 tam cach deu nhau, du 1 vong)")
    if len({x.shape for x in L}) > 1: s = L[0].shape; L = [x if x.shape == s else cv2.resize(x, (s[1], s[0])) for x in L]
    L = deu_sang(L); nho = np.stack([cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (90, 90 * x.shape[0] // x.shape[1]), interpolation=cv2.INTER_AREA) for x in L[::max(1, len(L) // 24)]]).astype(np.float32).std(0); nho[nho < np.percentile(nho, 70)] = 0
    cx = float((nho.sum(0) * np.arange(90)).sum() / max(nho.sum(), 1) / 90 + .005); L = [VN.cat_doc(x, cx) for x in L]
    if a.nguoc: L = L[:1] + L[:0:-1]
    n = len(L); m, st, dai, beats, down, T = VN.nhac(a); print("%d tam, moi tam %.0f do, tam xoay o %.2f" % (n, 360 / n, cx), flush=True)
    def sai(i):                                                    # ve thu tam giua i va i+2 tu 2 tam do, so voi tam i+1 that: rach thi khong ve them khung
        A, B, C = [cv2.resize(L[(i + k) % n], (270, 480), interpolation=cv2.INTER_AREA) for k in (0, 1, 2)]; g = giua(A, C, dong_chay(A, C), .5); d = np.abs(g.astype(np.float32) - B).mean(-1); vat = np.abs(A.astype(np.float32) - C).mean(-1) > 12
        return float((d[vat] > 40).mean()) if vat.sum() > 300 else 0.0
    loi = float(np.mean([sai(int(i)) for i in np.linspace(0, n - 1, 8)])); min_ = loi < .16 and n >= 30
    print("Do rach khi ve them khung: %.2f -> %s" % (loi, "ve them khung cho min" if min_ else "giu nguyen anh that (stop motion)"), flush=True)
    if not min_: print("Muon min hon: quay 1 video ban xoay quay deu, hoac chup 60-72 tam.")
    # toc do xoay: deu cham luc mo dau, moi 2 beat bung nhanh roi cham lai; tong so vong chan de ket dung mat truoc
    tt = np.arange(0, dai + .02, .01); v = np.full_like(tt, 1.0); nhanh = [b for i, b in enumerate(beats) if b > 1.7 and b < dai - 1.6 and (i - int(np.argmax(down))) % 2 == 0]
    for b in nhanh: d = tt - b; v += a.giat * 3.2 * np.where(d >= 0, np.exp(-np.maximum(d, 0) / .16), np.exp(np.minimum(d, 0) / .03))
    v *= np.clip(.45 + (tt / 1.8), .45, 1) * np.clip((dai - tt) / 1.6, .12, 1); s = np.concatenate([[0], np.cumsum(v)[:-1]]) * .01; vong = a.vong or (max(1, round(dai / 5)) if min_ else max(1, round(dai * min(9 / n, 1 / 2.6)))); s *= vong / s[-1]; cache = {}
    def khung(t):
        q = float(np.interp(t, tt, s)) * n; i = int(q) % n; u = q - int(q); j = (i + 1) % n
        if not min_: r = L[int(q + .5) % n]
        elif u < .02: r = L[i]
        elif u > .98: r = L[j]
        else:
            if i not in cache: cache[i] = dong_chay(L[i], L[j])
            r = giua(L[i], L[j], cache[i], u)
        return VN.zoom(r, 1 + .05 * t / dai)
    VN.xuat(a, "xoay_360", khung, dai, m, st, 1.7)
if __name__ == "__main__": main()
