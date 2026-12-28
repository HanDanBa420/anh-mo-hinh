# -*- coding: utf-8 -*-
"""ANH 3D: 1 tam anh chup -> canh co chieu sau, may quay di chuyen that quanh mo hinh.
Mo hinh tach rieng va phong khoi (day o giua, mong o vien), nen phia sau duoc LaMa ve bu, mat san nam nghieng tu chan mo hinh ra xa.
  python anh_3d.py <anh..|@ds.txt> [--kieu tu_dong|luot|tien|gian|nang|chu] [--luc 1.0] + tieu de / nhac cua video_nho
  python anh_3d.py demo <anh..> --ra TEN     -> 5 kieu danh so"""
import os, sys, argparse, hashlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import video_nho as V, mat_na_chu as MN
W, H = V.W, V.H; TC = 1.4; XA = 2.3                               # tieu cu (lan chieu cao khung), do xa cua nen (mo hinh = 1)
KHO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "anh_3d")
KIEU = {"luot": "Lướt ngang quanh mô hình", "tien": "Tiến sâu vào", "gian": "Nền dâng lên sau lưng", "nang": "Từ thấp nâng lên", "chu": "Chữ đứng giữa mô hình và nền"}        # 06 "den" (den chay quanh) nguoi dung BO 2026-12-25, ham van giu
em = lambda u: u * u * (3 - 2 * u)

class Canh:
    def __init__(s, path, chu="", gan=1.0):
        I = V.doc(path, 1800); h, w = I.shape[:2]; A = np.asarray(MN.chung(path, (w, h))).astype(np.float32) / 255
        n, lb, st, _ = cv2.connectedComponentsWithStats((A > .5).astype(np.uint8), 8)      # bo manh vun
        if n > 2:
            to = st[1:, 4].max(); bo = np.isin(lb, [i for i in range(1, n) if st[i, 4] < .01 * to]); A[cv2.dilate(bo.astype(np.uint8), np.ones((7, 7))) > 0] = 0
        s.A, s.h, s.w = A, h, w; ys, xs = np.nonzero(A > .5)
        if len(ys) < .01 * h * w: raise SystemExit("LOI: khong tim thay mo hinh trong anh " + os.path.basename(path))
        s.x0, s.x1, s.y0, s.y1 = np.percentile(xs, 1), np.percentile(xs, 99), ys.min(), ys.max(); d = max(h, w)
        os.makedirs(KHO, exist_ok=True); kp = os.path.join(KHO, MN.khoa(path) + "_nen.jpg")
        r = int(d * .012) | 1; lo = cv2.dilate((A > .04).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
        if os.path.isfile(kp): N = np.asarray(Image.open(kp).convert("RGB"))
        else:
            import xoa_vat as XV
            print("Dang ve bu nen phia sau mo hinh...", flush=True); c = max(h, w); tr, ph = (c - h) // 2, (c - w) // 2; bi = lambda x, kieu: cv2.copyMakeBorder(x, tr, c - h - tr, ph, c - w - ph, kieu)
            N = np.asarray(XV.inpaint(bi(I, cv2.BORDER_REFLECT_101), bi(lo, cv2.BORDER_CONSTANT)))[tr:tr + h, ph:ph + w]        # dem thanh hinh vuong: LaMa ve theo o vuong, anh dai thi sot hai dau
            Image.fromarray(N).save(kp, quality=96)
        s.N = N if N.shape == I.shape else cv2.resize(N, (w, h))
        v = np.where(A > .97, 1., 0.).astype(np.float32); so = cv2.GaussianBlur(v, (0, 0), d * .0025); mau = cv2.GaussianBlur(I.astype(np.float32) * v[..., None], (0, 0), d * .0025) / np.maximum(so, 1e-4)[..., None]
        k = ((A < .97) & (so > .02))[..., None]; s.F = np.where(k, mau, I).clip(0, 255).astype(np.uint8)          # mau vien khong lan mau nen
        q = 4; a = cv2.resize(A, (w // q, h // q), interpolation=cv2.INTER_AREA); D = cv2.distanceTransform((a > .5).astype(np.uint8), cv2.DIST_L2, 5); m = np.percentile(D[D > 0], 97)
        khoi = np.sqrt(np.clip(D / m, 0, 1)); g = lambda x, z: cv2.GaussianBlur(x, (0, 0), d / q * z); khoi = g(khoi, .012); s.khoi = khoi
        s.Zf = (1 - .15 * khoi).astype(np.float32); s.q = q
        gy, gx = np.gradient(g(khoi, .006)); L = cv2.cvtColor(cv2.resize(I, (w // q, h // q), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255; ly, lx = np.gradient(g(L, .0012)); kk = d / q
        nx, ny = -(gx * .10 * kk + lx * .022 * kk), -(gy * .10 * kk + ly * .022 * kk); z = np.sqrt(nx * nx + ny * ny + 1); s.nm = np.dstack([nx / z, ny / z, 1 / z]).astype(np.float32)
        s.dat = s.y1 < h * .985                                     # thay chan -> co mat san
        cao = (s.y1 - s.y0) / .93; s.ch = min(h, w * H / W); s.ch = min(s.ch, max(s.ch / 1.10, cao)) / gan; s.cw = s.ch * W / H; cx = (s.x0 + s.x1) / 2
        if s.x1 - s.x0 > s.cw * .9: b = A[int(s.y0):int(s.y0 + (s.y1 - s.y0) * .35)].sum(0); cx = .5 * cx + .5 * float((b * np.arange(w)).sum() / b.sum())
        s.cx = float(np.clip(cx, s.cw / 2, w - s.cw / 2)); cy = (s.y0 + s.y1) / 2 if s.y1 - s.y0 < s.ch * .92 else s.y0 - .06 * s.ch + s.ch / 2; s.cy = float(np.clip(cy, s.ch / 2, h - s.ch / 2)); s.f = s.ch * TC
        y = (np.arange(h) - s.y1 + .012 * h) / s.f; iz = 1 + y * 3.2 if s.dat else np.full(h, 1 / XA); iz = np.clip(iz, 1 / XA, 1.6); iz = cv2.GaussianBlur(iz.astype(np.float32)[:, None], (0, 0), h * .008)[:, 0]; s.Zn = (1 / iz).astype(np.float32)
        s.T = s._chu(chu) if chu else None; s.lm = {}; s.kd = 1.
        gx_, gy_ = np.meshgrid((np.arange(0, W + 8, 8, dtype=np.float32) - W / 2) / (H * TC), (np.arange(0, H + 8, 8, dtype=np.float32) - H / 2) / (H * TC)); s.U = gx_, gy_
    def _chu(s, chu):
        """chu to dung sau lung mo hinh, ve theo toa do anh (mat phang o do sau 1.55)"""
        w, h = int(s.cw * 1.5), int(s.ch * .5); im = Image.new("L", (w, h)); d = ImageDraw.Draw(im); cjk = any(ord(c) > 0x2e80 for c in chu); f = "C:/Windows/Fonts/" + ("YuGothB.ttc" if cjk and os.path.isfile("C:/Windows/Fonts/YuGothB.ttc") else "msyhbd.ttc" if cjk else "impact.ttf"); c = 600
        while c > 20:
            b = d.textbbox((0, 0), chu, font=ImageFont.truetype(f, c))
            if b[2] - b[0] <= s.cw * .80 and b[3] - b[1] <= s.ch * .30: break
            c = int(c * .95)
        d.text(((w - b[2] - b[0]) / 2, (h - b[3] - b[1]) / 2), chu, font=ImageFont.truetype(f, c), fill=255); s.tx, s.ty = s.cx - w / 2, s.y0 + .10 * min(s.y1 - s.y0, s.ch) - h / 2; s.ty = max(s.ty, s.cy - s.ch * .46 - (h - b[3] + b[1]) / 2)
        a = np.asarray(im).astype(np.float32) / 255; vu = s.N[int(max(s.ty, 0)):int(min(s.ty + h, s.h))]; s.mt = (255, 255, 255) if vu.mean() < 150 else (22, 22, 28); return a
    def _map(s, Z, cam, lap=1):
        """khung ra -> toa do anh; Z = so | mang theo hang | mang 2 chieu (thu nho q)"""
        cx, cy, cz, zm = cam[:4]; ux, uy = s.U[0] / zm - cx / (1 - cz), s.U[1] / zm - cy / (1 - cz) + (cam[4] if len(cam) > 4 else 0)
        if np.isscalar(Z): z = Z
        else: z = np.float32(1.0)
        for _ in range(lap):
            x, y = s.cx + s.f * (cx + ux * (z - cz)) / z, s.cy + s.f * (cy + uy * (z - cz)) / z
            if np.isscalar(Z): break
            if Z.ndim == 1: z = np.interp(y, np.arange(len(Z)), Z).astype(np.float32)
            else: z = cv2.remap(Z, (x / s.q).astype(np.float32), (y / s.q).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        to = lambda m: cv2.resize(np.float32(m), ((m.shape[1]) * 8, m.shape[0] * 8), interpolation=cv2.INTER_LINEAR)
        lech = lambda m: cv2.warpAffine(np.float32(m), np.float32([[8, 0, 0], [0, 8, 0]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return lech(x), lech(y)
    def ve(s, cam, den=None, mo=0., chu=1.):
        x, y = s._map(s.Zn, cam, 14 if s.dat else 2); o = cv2.remap(s.N, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        if mo > .3: o = cv2.GaussianBlur(o, (0, 0), mo)
        o = o.astype(np.float32)
        if den: o *= den[3]
        if s.T is not None and chu > 0:
            x, y = s._map(1.4, cam); a = cv2.remap(s.T, x - np.float32(s.tx), y - np.float32(s.ty), cv2.INTER_LINEAR)[..., None] * (.94 * chu); o += (np.float32(s.mt) - o) * a
        x, y = s._map(s.Zf, cam, 5); a = cv2.remap(s.A, x, y, cv2.INTER_LINEAR)[..., None]; f = cv2.remap(s.F, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        if den:
            goc, mau, luc, toi = den; n = cv2.remap(s.nm, x / s.q, y / s.q, cv2.INTER_LINEAR); l = np.float32([np.sin(goc) * .92, -.38, .28 * np.cos(goc)]); l /= np.linalg.norm(l)
            k = np.clip(n @ l, 0, 1)[..., None] ** 1.5; f = f * (toi + .16) + (f * .85 + 16) * k * luc * np.float32(mau); f = np.where(f > 190, 190 + 65 * np.tanh((f - 190) / 65), f)
        return np.clip(o + (f - o) * a, 0, 255).astype(np.uint8)
    def khung(s, kieu, u, dao=1, luc=1.):
        """u 0..1 trong canh; moi canh chi di 1 chieu, khong lac qua lai"""
        luc = s.do(kieu, dao, luc); c = s._cam(kieu, u, dao, luc)
        if kieu == "den": g = dao * (2 * (.35 * u + .65 * em(u)) - 1) * 1.75; return s.ve(c, (g, (1.0, .93, .84), 1.25, .46))
        return s.ve(c)
    def do(s, kieu, dao, luc):
        """quang di chuyen lon nhat ma khong lo mep anh; goi truoc khi ve nhieu luong"""
        kh = (kieu, dao, luc)
        if kh not in s.lm:                                        # may quay di xa qua thi lo mep anh -> tu giam quang di
            m, do = luc, lambda m: max(s.lo(s._cam(kieu, x, dao, m)) for x in (0, .5, 1))
            if kieu == "tien": s.kd = 1.
            while kieu == "tien" and s.kd > .4 and do(luc) > .025: s.kd -= .15        # bot khoa dau truoc, roi moi bot quang tien
            while m > .3 * luc and do(m) > .025: m *= .92
            s.lm[kh] = m
        return s.lm[kh]
    def lo(s, cam):
        """phan khung hinh nam ngoai mep anh o mat phang xa nhat (theo ti le canh khung)"""
        cx, cy, cz, zm = cam[:4]; ng = cam[4] if len(cam) > 4 else 0; r = 0
        for a in (-1, 1):
            x = s.cx + s.f * (cx + (a * W / H / 2 / TC / zm - cx / (1 - cz)) * (XA - cz)) / XA; r = max(r, -x / s.cw, (x - s.w) / s.cw)
        y = s.cy + s.f * (cy + (-.5 / TC / zm - cy / (1 - cz) + ng) * (XA - cz)) / XA; r = max(r, -y / s.ch)
        z = 1. if s.dat else XA; y = s.cy + s.f * (cy + (.5 / TC / zm - cy / (1 - cz) + ng) * (z - cz)) / z; return max(r, (y - s.h) / s.ch)
    def _cam(s, kieu, u, dao, luc):
        e = .35 * u + .65 * em(u); k = 2 * e - 1; c = (0, 0, 0, 1.)
        if kieu in ("luot", "chu"): c = (dao * k * .15 * luc, -.012 * luc, .03 * e, 1.)
        elif kieu == "tien": z = .30 * e * luc; c = (dao * (1 - e) * .07 * luc, 0, z, 1., (s.y0 + .10 * (s.y1 - s.y0) - s.cy) / s.f * z / (1 - z) * s.kd)      # dau mo hinh dung yen tren khung
        elif kieu == "gian": z = -.95 * e * luc; c = (0, 0, z, 1 - z)
        elif kieu == "nang": c = (dao * k * .04 * luc, (.11 - .17 * e) * luc, .05 * e, 1.)
        elif kieu == "den": c = (dao * k * .06 * luc, 0, .06 * e, 1.)
        return c

def chay(sinh, n):
    """ve nhieu khung cung luc nhung tra ve dung thu tu"""
    cv2.setNumThreads(2)
    with ThreadPoolExecutor(6) as ex:
        ho, i = [], 0
        while i < n or ho:
            while i < n and len(ho) < 12: ho.append(ex.submit(sinh, i)); i += 1
            yield ho.pop(0).result()

def doc_ds(ds): return [l.strip() for l in open(ds[0][1:], encoding="utf-8") if l.strip()] if ds and ds[0].startswith("@") else ds

def demo(ds, ra, giay=2.8):
    import subprocess, clip_fx as CF
    fn = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 40); K = list(KIEU); C = {}; nh = []
    for i, k in enumerate(K):
        f = ds[i % len(ds)]; q = (f, k == "chu"); C[k] = C.get(q) or Canh(f, "BARBATOS" if k == "chu" else ""); C[q] = C[k]
        im = Image.new("L", (W, 90)); ImageDraw.Draw(im).text((44, 14), "%02d  %s" % (i + 1, KIEU[k]), font=fn, fill=255); nh.append(np.asarray(im).astype(np.float32)[..., None] / 255)
    m = int(giay * 30)
    for i, k in enumerate(K): C[k].do(k, 1 if i % 2 == 0 else -1, 1.)
    def sinh(j):
        i, r = divmod(j, m); o = C[K[i]].khung(K[i], r / (m - 1), 1 if i % 2 == 0 else -1); a = nh[i]; b = cv2.GaussianBlur(a, (0, 0), 5)[..., None]; v = o[40:130].astype(np.float32); v = v * (1 - .7 * np.clip(b * 1.6, 0, 1)); o[40:130] = np.clip(v + (255 - v) * a, 0, 255); return o
    v = os.path.join(V.RA, ra + ".mp4"); p = subprocess.Popen([CF.ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", "30", "-i", "-", *CF.XUAT709, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", v], stdin=subprocess.PIPE)
    for o in chay(sinh, m * len(K)): p.stdin.write(np.ascontiguousarray(o).tobytes())
    p.stdin.close(); p.wait(); print("Xong:", v)

def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--kieu", default="tu_dong"); p.add_argument("--luc", type=float, default=1.); p.add_argument("--chu", default=""); V.tham_so(p); a = p.parse_args(); a.luc = min(max(a.luc, .3), 1.6)
    ds = doc_ds(a.anh)[:12]; m, st, total, beats, down, T = V.nhac(a); C = []
    for i, f in enumerate(ds): print("Dung canh 3D %d/%d" % (i + 1, len(ds)), flush=True); C.append([Canh(f, a.chu if a.kieu == "chu" else "")])
    d = [float(x) for x in beats[down]]; cat = [0.]; dai = max(2.6, total / max(len(ds) * 2, 4) if len(ds) < 4 else 2.6)          # moi canh du lau de thay chieu sau, cat o dau o nhip
    for x in d:
        if x - cat[-1] >= dai and total - x >= 2.4: cat.append(x)
    cat.append(total); TU = [k for k in a.kieu.split(",") if k in KIEU] or ["luot", "gian", "tien", "nang"]; n = len(cat) - 1; print("%d canh: %s" % (n, " ".join("%.1f" % x for x in cat)), flush=True)
    P = len(C); chon = []                                          # moi canh: anh nao, toan hay can, kieu may quay nao
    for i in range(n):
        v, c = i // P, C[i % P]; cuoi = i == n - 1
        if a.chu and a.kieu != "chu" and cuoi: q, k = Canh(ds[i % P], a.chu), "chu"
        else:
            if v % 2 and not cuoi and len(c) < 2: c.append(Canh(ds[i % P], a.chu if a.kieu == "chu" else "", 1.5))       # gap lai anh cu thi quay can hon
            q, j = c[1] if v % 2 and not cuoi else c[0], (i + v if P % len(TU) == 0 else i); k = TU[j % len(TU)]
            if len(TU) > 1 and q.do(k, 1, a.luc) < .5 * a.luc: k = next((x for x in TU[j % len(TU) + 1:] + TU if q.do(x, 1, a.luc) >= .5 * a.luc and (not chon or x != chon[-1][1])), k)       # anh khong du cho cho kieu nay thi doi kieu
        chon.append((q, k))
    for i, (q, k) in enumerate(chon): q.do(k, 1 if (i // 2) % 2 == 0 else -1, a.luc)
    print("Kieu: " + ", ".join(k for _, k in chon), flush=True)
    def canh(i, t):
        c0, c1 = cat[i] - (HT if i else 0), cat[i + 1]; q, k = chon[i]
        return q.khung(k, min(max((t - c0) / (c1 - c0), 0), 1), 1 if (i // 2) % 2 == 0 else -1, a.luc)
    HT = .4; fps = 15 if a.nhap else V.FPS; N = int(total * fps)
    def sinh(f):
        t = f / fps; i = min(int(np.searchsorted(cat, t + 1e-6, "right")) - 1, n - 1); o = canh(i, t); r = cat[i + 1] - t
        if i < n - 1 and r < HT: o = cv2.addWeighted(canh(i + 1, t), em(1 - r / HT), o, 1 - em(1 - r / HT), 0)
        return o
    g = chay(sinh, N); V.xuat(a, "anh_3d", lambda t: next(g), total, m, st, 2.0)
if __name__ == "__main__":
    if sys.argv[1] == "demo": i = sys.argv.index("--ra") if "--ra" in sys.argv else len(sys.argv); demo(doc_ds(sys.argv[2:i]), sys.argv[i + 1] if i < len(sys.argv) else "DEMO_anh_3d")
    else: main()
