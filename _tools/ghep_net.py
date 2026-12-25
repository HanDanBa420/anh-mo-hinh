# -*- coding: utf-8 -*-
"""Ghep nhieu tam lay net khac cho thanh 1 tam net toan bo: python ghep_net.py <anh 1..n> (2-30 tam, may dung yen, chi doi diem lay net)
Tu canh trung (ca do phong to doi khi lay net), chon cho net theo tung tang chi tiet. Ket qua: ket qua/ghep net/<ten>_net_het.jpg"""
import sys, os, numpy as np, cv2
from PIL import Image
import video_nho as VN
def canh(ref, x):
    k = 800 / max(ref.shape[:2]); f = lambda i: cv2.GaussianBlur(cv2.resize(cv2.cvtColor(i, cv2.COLOR_RGB2GRAY), None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (0, 0), 2.2).astype(np.float32); M = np.eye(2, 3, dtype=np.float32)
    try: cc, M = cv2.findTransformECC(f(ref), f(x), M, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-6), None, 5)
    except cv2.error: return x, 0, np.eye(2, 3, dtype=np.float32)
    M = M.copy(); M[:, 2] /= k; return cv2.warpAffine(x, M, (ref.shape[1], ref.shape[0]), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE), cc, M
def main(fs):
    if len(fs) < 2: raise SystemExit("LOI: chon it nhat 2 tam lay net khac cho")
    g = len(fs) // 2; ref = VN.doc(fs[g]); h, w = ref.shape[:2]; T = max(3, int(np.log2(min(h, w))) - 4); tot = [None] * T; diem = [None] * T; nen = np.zeros(0); mr = float(np.mean(ref)); ref0 = None; kq = []
    for i, f in enumerate(fs):
        x = ref if i == g else VN.doc(f)
        if x.shape != ref.shape:
            if abs(x.shape[1] / x.shape[0] - w / h) > .01: raise SystemExit("LOI: %s khac kho anh voi cac tam kia" % os.path.basename(f))
            x = cv2.resize(x, (w, h))
        if i != g:
            x, cc, M = canh(ref, x); lech = abs(M[0, 2]) + abs(M[1, 2]); print("%s: khop %.2f%s" % (os.path.basename(f), cc, " (CANH BAO: khop kem, may co the da xe dich)" if cc < .85 else ""), flush=True)
            if cc < .6: print("  bo tam nay"); continue
        c = x.astype(np.float32) * float(np.clip(mr / max(np.mean(x), 1), .85, 1.18)); kq.append(i)
        for t in range(T):                                          # kim tu thap Laplace: moi tang giu tam nao co chi tiet manh nhat quanh do
            d = cv2.pyrDown(c); l = c - cv2.pyrUp(d, dstsize=(c.shape[1], c.shape[0])); e = cv2.GaussianBlur(np.abs(l).max(-1), (0, 0), 2.0)
            if tot[t] is None: tot[t], diem[t] = l, e
            else: m = e > diem[t]; tot[t][m] = l[m]; diem[t][m] = e[m]
            c = d
        nen = c / 1.0 if ref0 is None else nen + c; ref0 = 1
        print("TIEN_DO %d/%d" % (i + 1, len(fs)), flush=True)
    r = nen / len(kq)
    for t in range(T - 1, -1, -1): r = cv2.pyrUp(r, dstsize=(tot[t].shape[1], tot[t].shape[0])) + tot[t]
    r = np.clip(r, 0, 255).astype(np.uint8); od = os.path.join(os.path.dirname(VN.RA), "ghep net"); os.makedirs(od, exist_ok=True); ra = os.path.join(od, os.path.splitext(os.path.basename(fs[0]))[0] + "_net_het.jpg"); Image.fromarray(r).save(ra, quality=96, subsampling=0); print("Xong: %s (%d tam)" % (ra, len(kq))); return r
if __name__ == "__main__": main(sys.argv[1:])
