# -*- coding: utf-8 -*-
"""DUNG KIEU PHIM (cinematic) tu anh chup: may quay di that trong canh (lop tach cua anh_3d), anh sang + mau phim chung ca clip,
nhac co doan lang roi bung, phu de vai cau, ten phim hien lai o cuoi. Khong vien den tren duoi, khong chop, khong lac.
  python phim.py <plan.json> [--nhap] [--khung ra.jpg]      (--khung: to anh giua moi canh, khong dung video)
Plan: {"kieu_anh": "tinh" (mac dinh, giu nguyen tam anh) | "3d" (tach lop), "ra","tieu_de","tieu_de_nhat","tai_khoan","anh_sang":"trailer|am|toi","nhac","bung": giay nhac bung,
  "canh":[{"anh","tu": phach so voi luc bung (am = truoc),"tam":[x,y,rong] 0..1,"di":"tien|lui|trai|phai|nang","luc":1,"mo": giay hoa tan vao,"lo_dan": true}],
  "het": phach ket thuc, "phu_de":[{"chu","tu","den"}], "ten_cuoi": phach hien ten phim | null, "toi_truoc_bung": true}"""
import os, sys, json, types
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import video_nho as V, anh_3d as A3, beat as BT, clip_edit as CE, title_card as TC, lut as LUT
W, H = V.W, V.H; GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); em = A3.em
# nen: do sang nen xa mo hinh, quang sang sau lung, mau nen; mh: moi truong, den chinh, huong den, mau den; LUT + do manh; mo nen
SANG = {"trailer": dict(nen=.13, quang=.40, mn=(.84, .95, 1.03), mt=.50, den=.62, huong=(-.75, -.45, .5), md=(1.05, 1., .94), lut="G", lm=.55, mo=5),
        "am": dict(nen=.46, quang=.50, mn=(1.08, .95, .80), mt=.78, den=.40, huong=(.7, -.5, .5), md=(1.06, .99, .90), lut="D", lm=.22, mo=5),
        "toi": dict(nen=.035, quang=.07, mn=(.80, .92, 1.10), mt=.17, den=1.05, huong=(-.95, -.30, .25), md=(1.02, 1., .97), lut="I", lm=.35, mo=4),
        "lo": dict(nen=.10, quang=.52, mn=(.80, .92, 1.10), mt=.46, den=.66, huong=(-.75, -.45, .5), md=(1.04, 1., .95), lut="I", lm=.35, mo=4)}

class Canh(A3.Canh):
    def __init__(s, path, tam=None, sang="trailer", mat=None):
        super().__init__(path); s.can = bool(tam); K = SANG[sang]; h, w = s.h, s.w
        if tam:
            x, y, r = tam; s.cw = min(r * w, w, h * W / H); s.ch = s.cw * H / W; s.f = s.ch * A3.TC
            s.cx = float(np.clip(x * w, s.cw / 2, w - s.cw / 2)); s.cy = float(np.clip(y * h, s.ch / 2, h - s.ch / 2))
            y = (np.arange(h) - s.y1 + .012 * h) / s.f; iz = 1 + y * 3.2 if s.dat else np.full(h, 1 / A3.XA); iz = cv2.GaussianBlur(np.clip(iz, 1 / A3.XA, 1.6).astype(np.float32)[:, None], (0, 0), h * .008)[:, 0]; s.Zn = (1 / iz).astype(np.float32)
        # nen: mo dan theo do xa, toi dan ra ria, quang sang sau lung mo hinh
        d = max(h, w); xa = np.clip((s.Zn - 1.05) / .8, 0, 1)[:, None, None]; N = s.N.astype(np.float32); mo = cv2.GaussianBlur(N, (0, 0), d / 1440 * K["mo"] * s.cw / w * 2); N += (mo - N) * xa
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); cao = s.y1 - s.y0; g = np.exp(-(((xx - (s.x0 + s.x1) / 2) / (.42 * cao)) ** 2 + ((yy - s.y0 - .34 * cao) / (.52 * cao)) ** 2))
        N *= (K["nen"] + K["quang"] * g)[..., None] * np.float32(K["mn"])
        # mo hinh: den chinh 1 ben theo khoi, diu dan xuong chan
        l = np.float32(K["huong"]); l /= np.linalg.norm(l); k = np.clip(s.nm @ l, 0, 1) ** 1.25; k = cv2.resize(cv2.GaussianBlur(k, (0, 0), 1.2), (w, h)); xuong = 1 - .30 * np.clip((yy - s.y0) / max(cao, 1), 0, 1)
        F = s.F.astype(np.float32) * (K["mt"] + K["den"] * k * 1.25)[..., None] * xuong[..., None] * np.float32(K["md"]); F = np.where(F > 200, 200 + 50 * np.tanh((F - 200) / 50), F)
        f = lambda x: LUT.apply(np.clip(x, 0, 255).astype(np.uint8), K["lut"], K["lm"]); s.N, s.F = f(N), f(F)
    def cam(s, di, u, luc, nhanh=False):
        e = 1 - (1 - u) ** 2.2 if nhanh else .55 * u + .45 * em(u); k = 2 * e - 1       # nhanh: lao toi roi cham lai (canh cat theo phach)
        if di in ("tien", "lui"): z = .17 * luc * (e if di == "tien" else 1 - e); return (0, 0, z, 1., 0 if s.can else (s.y0 + .10 * (s.y1 - s.y0) - s.cy) / s.f * z / (1 - z))      # toan than: dau dung yen tren khung
        if di in ("trai", "phai"): return ((1 if di == "phai" else -1) * k * .10 * luc, 0, .02 * e, 1.)
        return (0, (.07 - .14 * e) * luc, .03 * e, 1.)                                   # nang: tu thap len
    def vua(s, di, luc):
        while luc > .15 and max(s.lo(s.cam(di, x, luc)) for x in (0, .5, 1)) > .02: luc *= .9
        return luc

# anh tinh: sang giua, sang ria, ban kinh vung sang (theo be rong khung), gamma, mau, LUT + do manh
TINH = {"trailer": (.90, .26, .95, 1.45, (.93, .99, 1.05), "G", .55), "am": (.98, .50, 1.10, 1.20, (1.05, .97, .86), "D", .25),
        "toi": (.68, .045, .56, 1.55, (.94, .98, 1.05), "I", .35), "lo": (1.0, .24, 1.05, 1.45, (.95, .99, 1.05), "I", .35)}
class CanhTinh:
    """giu nguyen tam anh (khong tach mo hinh, khong ve nen): chi chinh sang + mau ca tam, zoom cham quanh mat"""
    def __init__(s, path, tam=None, sang="trailer", mat=None):
        import chu_the as CT
        I = V.doc(path, 1800); s.h, s.w = h, w = I.shape[:2]; s.can = bool(tam); d = mat or CT.diem_zoom(path); b = (CT.find(path) or {}).get("bbox")
        if tam: x, y, r = tam; s.cw = min(r * w, w, h * W / H); s.cx, s.cy = x * w, y * h; s.dx, s.dy = s.cx, s.cy
        else: s.cw = min(w, h * W / H); s.cx = ((b[0] + b[2]) / 2 if b else .5) * w; s.cy = h / 2; s.dx, s.dy = (d[0] * w, d[1] * h) if d else (s.cx, h * .3)
        s.ch = s.cw * H / W; s.cx = float(np.clip(s.cx, s.cw / 2, w - s.cw / 2)); s.cy = float(np.clip(s.cy, s.ch / 2, h - s.ch / 2)); s.dx = float(np.clip(s.dx, s.cx - s.cw / 2, s.cx + s.cw / 2))
        a, z, bk, gm, mau, l, lm = TINH[sang]; X = I[int(max(s.cy - s.ch * .35, 0)):int(s.cy + s.ch * .35), int(max(s.cx - s.cw * .35, 0)):int(s.cx + s.cw * .35)]; v = float(np.percentile(X.max(2), 60)) / 255
        if v < .62: q = np.clip((.62 - v) / .42, 0, 1); gm += (.80 - gm) * q; a *= 1 + .18 * q; z = z * (1 + .5 * q)       # anh von toi san: bot keo toi, khong thi den sam
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); gy = s.cy if tam else .55 * s.dy + .45 * s.cy
        g = np.exp(-(((xx - s.cx) / (bk * s.cw)) ** 2 + ((yy - gy) / (bk * s.cw * 1.45)) ** 2)); g = z + (a - z) * g
        s.I = LUT.apply(np.clip((I.astype(np.float32) / 255) ** gm * g[..., None] * np.float32(mau) * 255, 0, 255).astype(np.uint8), l, lm)
    def cam(s, di, u, luc, nhanh=False):
        e = 1 - (1 - u) ** 2.2 if nhanh else .55 * u + .45 * em(u); return 1 + .10 * luc * (1 - e if di in ("lui", "trai") else e)       # khong lia, khong nang: chi zoom vao / ra
    def vua(s, di, luc): return min(luc, 1.2)
    def ve(s, k):
        q = W / s.cw * k; x0, y0 = s.dx - (s.dx - s.cx + s.cw / 2) / k, s.dy - (s.dy - s.cy + s.ch / 2) / k       # diem mat dung yen tren khung
        return cv2.warpAffine(s.I, np.float32([[q, 0, -x0 * q], [0, q, -y0 * q]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

def goc_toi():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = ((xx - W / 2) / (W * .72)) ** 2 + ((yy - H * .46) / (H * .66)) ** 2
    return (1 - .42 * np.clip(r, 0, 1.4) ** 1.5)[..., None].clip(.35, 1)

def lop_phu_de(chu):
    c = 58; d0 = ImageDraw.Draw(Image.new("L", (8, 8))); f = lambda c: ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", c)
    while c > 30 and max(d0.textlength(x, font=f(c)) for x in chu.split("\n")) > W * .82: c -= 2
    im = Image.new("L", (W, H)); ImageDraw.Draw(im).multiline_text((W / 2, H * .735), chu, font=f(c), fill=255, anchor="mm", align="center", spacing=14)
    a = np.asarray(im).astype(np.float32) / 255; b = cv2.GaussianBlur(a, (0, 0), 9) * .9; return a[..., None], np.clip(b, 0, .75)[..., None]

def main():
    P = json.load(open(sys.argv[1], encoding="utf-8")); nhap = "--nhap" in sys.argv; to = sys.argv[sys.argv.index("--khung") + 1] if "--khung" in sys.argv else None
    m = CE.tim_nhac(P["nhac"], 1, 5); I = BT.analyze(m); Q = P["canh"]; tu, het = float(Q[0]["tu"]), float(P["het"])
    b0 = float(P["bung"]); d0 = max(b0 - .5, 0); g = BT.grid(I, d0, min(12, I["dur"] - d0)); T = float(g[2]); x = g[0] + d0; b0 = float(x[np.argmin(np.abs(x - b0))])      # do nhip tu luc bung tro di: doan lang it trong, do hay sai
    st = b0 + tu * T; LECH = .03                                    # hinh nhinh truoc nhac 0.03s
    if st < 0: sys.exit("LOI: truoc luc bung chi co %.1fs, canh dau doi %.1fs" % (b0, -tu * T))
    if st + (het - tu) * T > I["dur"]: sys.exit("LOI: nhac khong du dai")
    gi = lambda k: max((k - tu) * T - (LECH if k > tu else 0), 0); total = gi(het); cat = [gi(q["tu"]) for q in Q] + [total]; bung = gi(0) if tu < 0 else -9
    print("Nhac: %s | %.0f BPM | tu %.2fs, bung %.2fs | %d canh, %.1fs: %s" % (os.path.basename(m), 60 / T, st, b0, len(Q), total, " ".join("%.2f" % x for x in cat)), flush=True)
    kho, C = {}, []
    for i, q in enumerate(Q):
        print("Dung canh %d/%d" % (i + 1, len(Q)), flush=True); p = q["anh"] if os.path.isabs(q["anh"]) else os.path.join(GOC, q["anh"]); ds = []
        for sg in ([P["anh_sang"]] + (["lo"] if q.get("lo_dan") else [])):
            kh = (p, str(q.get("tam")), sg); kho[kh] = kho.get(kh) or (Canh if P.get("kieu_anh") == "3d" else CanhTinh)(p, q.get("tam"), q.get("sang", sg) if sg != "lo" else sg, q.get("mat")); ds.append(kho[kh])
        C.append((ds, q.get("di", "tien"), ds[0].vua(q.get("di", "tien"), float(q.get("luc", 1)))))
    GT = goc_toi(); PD = [(gi(x["tu"]), gi(x["den"]), *lop_phu_de(x["chu"])) for x in P.get("phu_de", [])]
    tc = gi(P["ten_cuoi"]) if P.get("ten_cuoi") is not None else 1e9; rt, at = TC.render("nhat_anh", P["tieu_de"].upper(), P.get("tieu_de_nhat", ""))
    def ve(i, t):
        ds, di, luc = C[i]; q = Q[i]; c0, c1 = cat[i] - (float(q.get("mo", 0)) if i else 0), cat[i + 1]; dai = c1 - c0; u = min(max((t - c0) / dai, 0), 1); cam = ds[0].cam(di, u, luc, dai < 1.1); o = ds[0].ve(cam)
        if len(ds) > 1: r = em(min(max((t - cat[i]) / .9, 0), 1)); o = cv2.addWeighted(ds[1].ve(cam), r, o, 1 - r, 0) if r > 0 else o       # den len dan cho lo toan than
        return o
    def khung(t):
        i = min(int(np.searchsorted(cat, t + 1e-6, "right")) - 1, len(Q) - 1); o = ve(i, t)
        if i < len(Q) - 1:
            mo, r = float(Q[i + 1].get("mo", 0)), cat[i + 1] - t
            if 0 < r < mo: k = em(1 - r / mo); o = cv2.addWeighted(ve(i + 1, t), k, o, 1 - k, 0)
        o = o.astype(np.float32) * GT
        if P.get("toi_truoc_bung") and 0 < bung - t < .7: o *= em(min((bung - t) / .7, 1))
        for a, b, chu, bo in PD:
            k = min(max(min((t - a) / .22, (b - t) / .22), 0), 1)
            if k > 0: o = o * (1 - bo * k); o += (np.float32((250, 248, 240)) - o) * chu * k
        if t > tc: k = em(min((t - tc) / .5, 1)); o = o * (1 - .28 * k); o = o * (1 - at * k) + rt * at * k
        return np.clip(o, 0, 255).astype(np.uint8)
    if to:
        ts = [(cat[i] + cat[i + 1]) / 2 for i in range(len(Q))] + [total - .1 if total - .1 > tc else total * .98]; X = [cv2.resize(khung(t), (270, 480), interpolation=cv2.INTER_AREA) for t in ts]
        while len(X) % 7: X.append(np.zeros_like(X[0]))
        Image.fromarray(np.vstack([np.hstack(X[j:j + 7]) for j in range(0, len(X), 7)])).save(to, quality=92); print("Xong:", to); return
    a = types.SimpleNamespace(tieu_de=P["tieu_de"], nhat=P.get("tieu_de_nhat", ""), tk=P.get("tai_khoan", ""), nhap=nhap, ra=P["ra"]); n = int(total * (15 if nhap else V.FPS)); fps = 15 if nhap else V.FPS
    g = A3.chay(lambda f: khung(f / fps), n); V.xuat(a, "phim", lambda t: next(g), total, m, st, float(P.get("tat_tieu_de", min(cat[1], 1.9))))
if __name__ == "__main__": main()
