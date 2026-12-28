# -*- coding: utf-8 -*-
"""TACH NEN TU CHON VUNG: nguoi dung khoanh quanh mo hinh, roi to cho giu / cho bo; may bam theo mep that.
Moi anh la 1 danh sach buoc, luon tinh lai tu dau (co nho) nen hoan tac duoc:
  {"k":"tu_dong"}                              mat na may tu tach (ban da tach ky neu co, khong thi kho chung)
  {"k":"khoanh","p":[[x,y]..]}                 BiRefNet chi nhin trong vong khoanh; vong dau thay ban tu dong, vong sau cong them
  {"k":"net","giu":1|0,"w":ban_kinh,"p":[..],"bam":1|0}   to giu / bo; bam=1: MobileSAM keo theo mep; cham 1 cai = lay ca mang
  {"k":"mang","giu","x","y","v":[khung dang nhin],"co":"nho|vua|to"}   bam 1 cai: MobileSAM lay ca mang (re chuot da thay truoc bang viec "do")
  {"k":"vung","giu":1|0|2,"p":[..]}            khung / da giac dung net; giu=2: chi giu ben trong
  {"k":"mau","giu","x","y","ng":sai_so,"lien":1|0}   cung mau
  {"k":"mep","px":+-n} {"k":"mem","px":n} {"k":"lap_lo"} {"k":"bo_vun"} {"k":"khe"} {"k":"de"}   sua mep, lap lo, don vun, cat khe toc, bo de
  "khoanh" co "tu":1 ma vong nho (khong om mo hinh dang co) thi chi lay / bo vat trong vong
Toa do 0..1, w = ban kinh co / be rong anh. Dong lenh `o <anh> x0,y0,x1,y1 <vong.png> <ra.png>` chay rieng cho nhe may chu."""
import hashlib, io, json, os, subprocess, sys, threading
import numpy as np, cv2
from PIL import Image, ImageOps
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); sys.path.insert(0, TOOLS)
import mat_na_chu as MC
NHO = os.path.join(ROOT, "_work", "tach_tay"); RA = os.path.join(ROOT, "ket qua", "tach nen"); CANH = 1800
KHOA = threading.Lock(); KHOA_S = threading.Lock(); _anh = {}; _mn = {}; _ma = {}; _con = {}      # _con: viec tach dang chay (dung lai khi nguoi dung mo anh khac)

def doc(p):
    k = MC.khoa(p)
    if k not in _anh:
        _anh.clear(); _mn.clear(); _ma.clear(); im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((CANH, CANH), Image.LANCZOS); _anh[k] = np.asarray(im)
    return k, _anh[k]
def elip(r): return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
def da_tach(p):
    """mat na co san: ban tach ky (ket qua/tach nen) moi hon anh, hoac kho dung chung"""
    m = os.path.join(RA, os.path.splitext(os.path.basename(p))[0] + "_mat_na.png")
    if os.path.isfile(m) and os.path.getmtime(m) >= os.path.getmtime(p):
        with Image.open(p) as a, Image.open(m) as b:
            if ImageOps.exif_transpose(a).size == b.size: return m
    m = os.path.join(MC.KHO, MC.khoa(p) + ".png"); return m if os.path.isfile(m) else None
def goi(*a, env=None):
    r = subprocess.Popen([sys.executable] + list(a), cwd=TOOLS, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)); _con.update(p=r, anh=a[2] if a[0] == "tach_tay.py" else a[1])
    try: o = r.communicate(timeout=600)[0]
    finally: _con.clear()
    if r.returncode: raise RuntimeError(o.decode("utf-8", "replace")[-1500:] or "Đã dừng")
    return o.decode("utf-8", "replace")
def tu_dong(p, W, H):
    m = da_tach(p)
    if not m: os.makedirs(MC.KHO, exist_ok=True); t = os.path.join(NHO, "tam.png"); goi("mat_na_chu.py", p, t); m = os.path.join(MC.KHO, MC.khoa(p) + ".png")
    im = Image.open(m); return np.asarray((im.getchannel("A") if im.mode == "RGBA" else im.convert("L")).resize((W, H), Image.LANCZOS))
def khoanh(p, k, I, P):
    H, W = I.shape[:2]; L = np.zeros((H, W), np.uint8); cv2.fillPoly(L, [np.round(np.array(P) * [W, H]).astype(np.int32)], 255); ys, xs = np.where(L)
    if len(ys) < 400: return np.zeros((H, W), np.uint8)
    d = int(.05 * max(np.ptp(ys), np.ptp(xs))) + 8; b = [max(0, xs.min() - d), max(0, ys.min() - d), min(W, xs.max() + d), min(H, ys.max() + d)]
    f = os.path.join(NHO, k + "_" + hashlib.md5(L.tobytes()).hexdigest()[:16] + ".png")
    if not os.path.isfile(f):
        v = f[:-4] + "_vong.png"; Image.fromarray(L).save(v)
        try: goi("tach_tay.py", "o", p, ",".join(map(str, b)), v, f)
        finally: os.path.isfile(v) and os.remove(v)
    m = np.zeros((H, W), np.float32); m[b[1]:b[3], b[0]:b[2]] = np.asarray(Image.open(f).convert("L"), np.float32)
    if (m > 128).sum() < .06 * (L > 0).sum():                              # may khong thay vat noi bat: khoanh bang khung
        import sam
        q = sam.Anh(I[b[1]:b[3], b[0]:b[2]]).khoanh([(xs.min() - b[0], ys.min() - b[1]), (xs.max() - b[0], ys.max() - b[1])], [2, 3]); m[b[1]:b[3], b[0]:b[2]] = max(q, key=lambda t: t[1])[0] * 255.
    r = max(3, W // 300); return (m * cv2.GaussianBlur(cv2.dilate(L, elip(max(4, W // 70))), (0, 0), r) / 255).astype(np.uint8)
def net(I, M, n):
    """tra ve vung (bool) cua net to"""
    H, W = I.shape[:2]; r = max(1, int(round(float(n["w"]) * W))); T = np.zeros((H, W), np.uint8); P = np.round(np.array(n["p"], np.float64) * [W, H]).astype(np.int32)
    if len(P) > 1: cv2.polylines(T, [P], False, 1, 2 * r)
    for q in P: cv2.circle(T, (int(q[0]), int(q[1])), r, 1, -1)
    T = T > 0
    if not n.get("bam"): return T
    dai = np.abs(np.diff(P, axis=0)).sum() if len(P) > 1 else 0; ys, xs = np.where(T)
    if not len(ys): return T
    import sam
    if dai < r:                                                             # cham 1 cai: lay ca mang do
        c = P[0]; o = int(max(W, H) * .3); x0, y0 = max(0, c[0] - o), max(0, c[1] - o); S = sam.Anh(I[y0:c[1] + o, x0:c[0] + o]); L = [(q, s) for q, s in S.khoanh([(c[0] - x0, c[1] - y0)], [1]) if q.mean() < .45 and q.sum() > 60]
        V = T.copy()
        if L: q = max(L, key=lambda t: t[1])[0]; V = np.zeros_like(T); V[y0:y0 + q.shape[0], x0:x0 + q.shape[1]] = q
        return V
    import contextlib, chan_de
    with contextlib.redirect_stdout(io.StringIO()): V = chan_de.bam_vien(I, T, max(3, int(r * .45)))
    loi = cv2.erode(T.astype(np.uint8), elip(max(1, int(r * .55)))) > 0     # giua net thi chac chan
    return (V & (cv2.dilate(T.astype(np.uint8), elip(max(2, int(r * .8)))) > 0)) | loi
def ma_hoa(k, I, b):
    """anh da ma hoa cho SAM (nho 6 vung nhin gan nhat); b = khung diem anh"""
    import sam
    kk = (k,) + tuple(b)
    with KHOA_S:
        if kk not in _ma:
            if len(_ma) >= 6: _ma.pop(next(iter(_ma)))
            _ma[kk] = sam.Anh(I[b[1]:b[3], b[0]:b[2]])
        return _ma[kk]
def giai(A, diem, nhan, to=1024):
    """nhu sam.Anh.khoanh nhung ra mat na co nho cho nhanh -> (mat na, diem tin cay, ti le thu nho)"""
    import sam
    s = min(1., to / max(A.H, A.W)); h, w = int(round(A.H * s)), int(round(A.W * s)); hop = 3 in nhan
    P = np.array([[[x * A.k, y * A.k] for x, y in diem] + ([] if hop else [[0, 0]])], np.float32); L = np.array([list(nhan) + ([] if hop else [-1])], np.float32)
    m, u, _ = sam._dec.run(None, {"image_embeddings": A.emb, "point_coords": P, "point_labels": L, "mask_input": np.zeros((1, 1, 256, 256), np.float32), "has_mask_input": np.zeros(1, np.float32), "orig_im_size": np.array([h, w], np.float32)})
    return [(m[0, i] > 0, float(u[0, i])) for i in range(m.shape[1])], s
def khung_nhin(v, W, H):
    v = v or [0, 0, 1, 1]; b = [int(max(0, v[0]) * W), int(max(0, v[1]) * H), int(min(1, v[2]) * W), int(min(1, v[3]) * H)]
    return b if b[2] - b[0] > 60 and b[3] - b[1] > 60 else [0, 0, W, H]
def mang(k, I, M, x, y, giu, v=None, co="vua", to=1024, xoa=0):
    """mang o diem (x, y) theo diem anh: (mat na nho, khung, ti le) hoac None. Khong bao gio lay ca mo hinh / ca nen."""
    H, W = I.shape[:2]; b = khung_nhin(v, W, H); L, s = giai(ma_hoa(k, I, b), [(x - b[0], y - b[1])], [1], to); ra = []
    h, w = L[0][0].shape; K = cv2.resize(M[b[1]:b[3], b[0]:b[2]], (w, h), interpolation=cv2.INTER_AREA) > 128; ca = max(1., (M > 128).sum()) * s * s; py, px = min(h - 1, int((y - b[1]) * s)), min(w - 1, int((x - b[0]) * s))
    for q, u in L:
        n = q.sum(); e = q & (~K if giu else K); a = e.sum()
        if n < 25 or a < 20 or not q[max(0, py - 2):py + 3, max(0, px - 2):px + 3].any() or u < .5 or a > ((.3 if co == "to" else .08) * W * H * s * s if giu else (9 if xoa else .55 if co == "to" else .28) * ca): continue
        ra.append((u + .25 * a / n, a, e, u))
    if not ra: return None
    t = [z for z in ra if z[3] > .6] or ra
    z = min(t, key=lambda z: z[1]) if co == "nho" else max(t, key=lambda z: z[1]) if co == "to" else max(ra, key=lambda z: z[0]); return z[2], b, s
def mang_ky(k, I, M, d):
    """ban ky: tim nhu luc re chuot roi khoanh lai sat hon quanh mang do"""
    H, W = I.shape[:2]; x, y = int(d["x"] * W), int(d["y"] * H); V = np.zeros((H, W), bool); g = mang(k, I, M, x, y, d["giu"], d.get("v"), d.get("co", "vua"), xoa=d.get("xoa"))
    if g is None: cv2.circle(t := np.zeros((H, W), np.uint8), (x, y), max(3, W // 200), 1, -1); return t > 0
    q, b, _ = g; V[b[1]:b[3], b[0]:b[2]] = cv2.resize(q.astype(np.float32), (b[2] - b[0], b[3] - b[1])) > .5; ys, xs = np.where(V)
    if not len(ys): return V
    e = int(.18 * max(np.ptp(ys), np.ptp(xs))) + 24; c = [max(0, xs.min() - e), max(0, ys.min() - e), min(W, xs.max() + e), min(H, ys.max() + e)]
    if (c[2] - c[0]) * (c[3] - c[1]) > .55 * (b[2] - b[0]) * (b[3] - b[1]): return V
    L, s = giai(ma_hoa(k, I, c), [(x - c[0], y - c[1])], [1]); C = V[c[1]:c[3], c[0]:c[2]]; t = None
    for q, u in L:
        q = cv2.resize(q.astype(np.float32), (C.shape[1], C.shape[0])) > .5; i = (q & C).sum() / max(1, (q | C).sum())
        if i > .72 and (t is None or i > t[0]): t = (i, q)
    if t: V[:] = False; V[c[1]:c[3], c[0]:c[2]] = t[1]
    return V
def vong_nho(k, I, M, P):
    """vong khoanh quanh 1 vat nho: (vung, giu)"""
    H, W = I.shape[:2]; L = np.zeros((H, W), np.uint8); cv2.fillPoly(L, [np.round(np.array(P) * [W, H]).astype(np.int32)], 1); L = L > 0; ys, xs = np.where(L); e = int(.2 * max(np.ptp(ys), np.ptp(xs))) + 20; c = [max(0, xs.min() - e), max(0, ys.min() - e), min(W, xs.max() + e), min(H, ys.max() + e)]
    Q, s = giai(ma_hoa(k, I, c), [(xs.min() - c[0], ys.min() - c[1]), (xs.max() - c[0], ys.max() - c[1])], [2, 3]); C = L[c[1]:c[3], c[0]:c[2]]; t = None
    for q, u in Q:
        q = cv2.resize(q.astype(np.float32), (C.shape[1], C.shape[0])) > .5; z = u + (q & C).sum() / max(1, q.sum())
        if (q & C).sum() > .08 * C.sum() and (t is None or z > t[0]): t = (z, q & C)
    V = np.zeros((H, W), bool); V[c[1]:c[3], c[0]:c[2]] = C if t is None else t[1]; return V, int((M[V] > 128).mean() < .5)
def cung_mau(I, d):
    H, W = I.shape[:2]; x, y = min(W - 1, int(d["x"] * W)), min(H - 1, int(d["y"] * H)); L = cv2.cvtColor(cv2.GaussianBlur(I, (0, 0), 1.2), cv2.COLOR_RGB2LAB).astype(np.float32); c = np.median(L[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3), 0); T = np.sqrt((((L - c) * [.6, 1, 1]) ** 2).sum(-1)) < float(d.get("ng", 14))
    if d.get("lien", 1): n, lab = cv2.connectedComponents(T.astype(np.uint8), connectivity=4); T = lab == lab[y, x] if T[y, x] else T & False
    return T
def khep(M, T, giu, r):
    """sau khi lay / bo 1 vung: don soi mong va vun con dinh o ranh gioi"""
    d = cv2.dilate(T.astype(np.uint8), elip(r)) > 0
    if giu: X = cv2.morphologyEx((M > 128).astype(np.uint8), cv2.MORPH_CLOSE, elip(max(2, r // 2))) > 0; M = M.copy(); M[X & d] = np.maximum(M[X & d], 255); return M
    X = (M > 10).astype(np.uint8); m = (X > 0) & (cv2.dilate(cv2.morphologyEx(X, cv2.MORPH_OPEN, elip(max(2, r // 2))), elip(1)) == 0) & d; M = M.copy(); M[m] = 0; return don_vun(M, T, r)
def sua(p, k, I, M, b):
    H, W = I.shape[:2]; v = b["k"]
    if v == "mep":
        n = int(np.clip(b["px"], -20, 20)); return cv2.dilate(M, elip(n)) if n > 0 else cv2.erode(M, elip(-n)) if n else M
    if v == "mem": return cv2.GaussianBlur(M, (0, 0), float(np.clip(b["px"], .5, 12)))
    if v in ("lap_lo", "bo_vun"):
        X = (M > 128).astype(np.uint8); tong = max(1, X.sum()); X = 1 - X if v == "lap_lo" else (M > 10).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(X, 4 if v == "lap_lo" else 8); M = M.copy()
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if v == "lap_lo" and a < .01 * tong and x > 0 and y > 0 and x + w < W and y + h < H: M[cv2.dilate((lab == i).astype(np.uint8), elip(1)) > 0] = 255
            if v == "bo_vun" and a < .012 * tong: M[lab == i] = 0
        return M
    if v == "khe":
        import tach_nen as TN
        return (TN.sua_khe(Image.fromarray(I), M.astype(np.float32) / 255, log=lambda *a: None)[0] * 255).astype(np.uint8)
    f = os.path.join(NHO, k + "_de_" + hashlib.md5(M.tobytes()).hexdigest()[:16] + ".png")
    if not os.path.isfile(f):
        t = f[:-4] + "_vao.png"; Image.fromarray(M).save(t)
        try: goi("tach_tay.py", "de", p, "0", t, f)
        finally: os.path.isfile(t) and os.remove(t)
    return np.asarray(Image.open(f).convert("L"))
def don_vun(M, T, r):
    """bo manh vun con sot quanh cho vua to bo"""
    n, lab, st, _ = cv2.connectedComponentsWithStats((M > 10).astype(np.uint8), 8); vung = set(np.unique(lab[cv2.dilate(T.astype(np.uint8), elip(r)) > 0])) - {0}; tong = max(1, st[1:, 4].sum()) if n > 1 else 1
    b = [i for i in vung if st[i, 4] < .006 * tong]
    if b: M = M.copy(); M[cv2.dilate(np.isin(lab, b).astype(np.uint8), elip(1)) > 0] = 0
    return M
def dat(M, T, giu, r):
    V = cv2.GaussianBlur(T.astype(np.float32), (0, 0), .8); M = (np.maximum(M, V * 255) if giu else M * (1 - V)).astype(np.uint8)
    return khep(M, T, giu, r) if r and T.any() else M
def ma_buoc(k, B):
    s = k
    for b in B: s = hashlib.md5((s + json.dumps(b, sort_keys=True)).encode()).hexdigest()
    return s
def do(p, d):
    """re chuot: vien cua mang duoi con tro"""
    k, I = doc(p); H, W = I.shape[:2]; M = _mn.get(d.get("ma")); x, y = min(W - 1, max(0, int(d["x"] * W))), min(H - 1, max(0, int(d["y"] * H)))
    if M is None: M = np.zeros((H, W), np.uint8)
    if d.get("ky"):                              # bam that: khoanh lai sat mep (cong cu Phat sang dung)
        if mang(k, I, M, x, y, 1, d.get("v"), d.get("co", "vua"), 640) is None: return {"v": []}
        q, b, s = mang_ky(k, I, M, {**d, "giu": 1}), [0, 0], 1.
    else:
        g = mang(k, I, M, x, y, d["giu"], d.get("v"), d.get("co", "vua"), 640, d.get("xoa"))
        if g is None: return {"v": []}
        q, b, s = g
    C, _ = cv2.findContours(q.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); ra = []
    for c in sorted(C, key=cv2.contourArea, reverse=True)[:14]:
        if cv2.contourArea(c) > 8: ra.append([[round((b[0] + (u + .5) / s) / W, 4), round((b[1] + (w + .5) / s) / H, 4)] for u, w in cv2.approxPolyDP(c, .7, True)[:, 0]])
    return {"v": ra}
def tinh(p, B):
    """mat na uint8 theo danh sach buoc"""
    k, I = doc(p); H, W = I.shape[:2]; os.makedirs(NHO, exist_ok=True); M = np.zeros((H, W), np.uint8); vong = False; s = k
    for b in B:
        s = hashlib.md5((s + json.dumps(b, sort_keys=True)).encode()).hexdigest(); co = _mn.get(s)
        if co is None:
            if b["k"] == "tu_dong": co = tu_dong(p, W, H)
            elif b["k"] == "khoanh":
                T = None
                if b.get("nho"): T, g = vong_nho(k, I, M, b["p"])
                elif b.get("tu") and (M > 128).any():
                    L = np.zeros((H, W), np.uint8); cv2.fillPoly(L, [np.round(np.array(b["p"]) * [W, H]).astype(np.int32)], 1)
                    if ((M > 128) & (L > 0)).sum() < .7 * (M > 128).sum(): T, g = vong_nho(k, I, M, b["p"])
                if T is None: v = khoanh(p, k, I, b["p"]); co = np.maximum(M, v) if vong and not b.get("tu") else v
                else: co = dat(M, T, g, max(4, W // 220))
            elif b["k"] in ("mep", "mem", "lap_lo", "bo_vun", "khe", "de"): co = sua(p, k, I, M, b)
            elif b["k"] == "vung":
                L = np.zeros((H, W), np.uint8); cv2.fillPoly(L, [np.round(np.array(b["p"]) * [W, H]).astype(np.int32)], 1); T = L > 0; co = M * T if b["giu"] == 2 else dat(M, T, b["giu"], 0)
            elif b["k"] == "mang": co = dat(M, mang_ky(k, I, M, b), b["giu"], max(4, W // 220))
            elif b["k"] == "mau": co = dat(M, cung_mau(I, b), b["giu"], max(3, W // 400))
            else:
                T = net(I, M, b); co = dat(M, T, b["giu"], max(3, int(b["w"] * W)) if b.get("bam") else 0)
            if len(_mn) > 60: _mn.pop(next(iter(_mn)))
            _mn[s] = co
        M = co; vong = vong or b["k"] == "khoanh"
    return M
def anh_ra(M):
    o = Image.new("RGBA", (M.shape[1], M.shape[0]), (255, 255, 255, 0)); o.putalpha(Image.fromarray(M)); f = io.BytesIO(); o.save(f, "PNG", compress_level=1); return f.getvalue()
def vien(I, a):
    """nhu mat_na_net.tinh_vien + tach_nen.khu_vien_mau, nhung uoc luong mau o co nho cho nhanh"""
    import mat_na_net as MN
    H, W = a.shape; k = 4; nho = lambda x: cv2.resize(x, (W // k, H // k), interpolation=cv2.INTER_AREA); to = lambda x: cv2.resize(x, (W, H), interpolation=cv2.INTER_LINEAR); Is = nho(I); e = np.ones((5, 5), np.uint8)
    f = cv2.erode((a > .97).astype(np.uint8), e).astype(np.float32); b = cv2.erode((a < .03).astype(np.uint8), e).astype(np.float32); F = to(MN._fill(Is, nho(f), (2, 4, 8, 16))); B = to(MN._fill(Is, nho(b), (2, 4, 8, 16)))
    m = (a > .03) & (a < .97); d = (F - B)[m]; n = (d * d).sum(-1); est = np.clip(((I - B)[m] * d).sum(-1) / np.maximum(n, 1e-4), 0, 1); c = np.clip((np.sqrt(n) - .04) / .1, 0, 1); a = a.copy(); a[m] += c * (est - a[m])
    import tach_nen as TN
    a = np.clip(cv2.GaussianBlur(TN.lam_gon(a, max(4., 6. * W / 3072)), (0, 0), .6), 0, 1); m = (a > .01) & (a < .97); X = I.copy(); X[m] = np.clip(B[m] + (I[m] - B[m]) / np.maximum(a[m], .5)[:, None], 0, 1); return X, a
def luu(p, B, cat=False, nen=""):
    M = tinh(p, B)
    if (M > 128).sum() < 200: raise ValueError("Chưa có phần nào được giữ lại. Khoanh quanh mô hình trước đã.")
    img = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); W, H = img.size; a = cv2.resize(M.astype(np.float32) / 255, (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    ys, xs = np.where(a > .02); m = 80; o = (slice(max(0, ys.min() - m), ys.max() + m), slice(max(0, xs.min() - m), xs.max() + m)); I = np.asarray(img); F, ao = vien(I[o].astype(np.float32) / 255, a[o])
    a[:] = 0; a[o] = ao; X = np.dstack([I, (a * 255 + .5).astype(np.uint8)]); X[o][..., :3] = (F * 255 + .5).astype(np.uint8)
    if cat:
        ys, xs = np.where(a > .04); m = int(.02 * max(W, H)); X = X[max(0, ys.min() - m):ys.max() + m, max(0, xs.min() - m):xs.max() + m]
    os.makedirs(RA, exist_ok=True); t = os.path.join(RA, os.path.splitext(os.path.basename(p))[0] + "_tay" + ("_nen" if nen else "")); r = t + ".png"; i = 2
    while os.path.exists(r): r = "%s_%d.png" % (t, i); i += 1
    im = Image.fromarray(X, "RGBA")
    if nen: n = Image.new("RGB", im.size, nen); n.paste(im, mask=im.getchannel("A")); im = n
    im.save(r, compress_level=2); return r
def xoa(p, B):
    """xoa han nhung cho da chon, ve lai nen (chan_de.py: giau mo hinh luc ve nen de mau khong lem)"""
    M = tinh(p, B)
    if (M > 128).sum() < 40: raise ValueError("Chưa chọn chỗ nào để xóa.")
    f = os.path.join(NHO, MC.khoa(p) + "_xoa.png"); Image.fromarray(M).save(f)
    try: o = goi("chan_de.py", p, "--giu_y", "--mask", f, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    finally: os.path.isfile(f) and os.remove(f)
    return [l for l in o.splitlines() if l.startswith("Xong:")][-1][5:].strip()
def dung_chung(p, B, bo=False):
    """ban tach nay thanh mat na chung cua anh (poster, thiet ke, truyen tranh, the bai...); giu ban may tach o .goc de tra lai"""
    f = os.path.join(MC.KHO, MC.khoa(p) + ".png"); g = f + ".goc"; os.makedirs(MC.KHO, exist_ok=True)
    if bo:
        if os.path.isfile(g): os.replace(g, f)
        elif os.path.isfile(f): os.remove(f)
        return
    M = tinh(p, B)
    if (M > 128).sum() < 200: raise ValueError("Chưa có phần nào được giữ lại.")
    if os.path.isfile(f) and not os.path.isfile(g): os.replace(f, g)
    t = f + ".tam"; open(t, "wb").write(anh_ra(M)); os.replace(t, f)
def lam(d, p):
    B = [b for b in (d.get("buoc") or []) if b.get("k") in ("tu_dong", "khoanh", "net", "mang", "vung", "mau", "mep", "mem", "lap_lo", "bo_vun", "khe", "de")][:400]; v = d.get("viec")
    if v == "mo": return {"co": bool(da_tach(p)), "chung": os.path.isfile(os.path.join(MC.KHO, MC.khoa(p) + ".png.goc"))}
    if v == "do": return do(p, d)
    c = dict(_con)
    if v == "ve" and c and c.get("anh") != p: c["p"].kill()
    with KHOA:
        if v == "luu": return {"p": os.path.relpath(luu(p, B, d.get("cat"), d["nen"] if __import__("re").fullmatch(r"#[0-9a-f]{6}", str(d.get("nen") or "")) else ""), ROOT).replace("\\", "/")}
        if v == "xoa": return {"p": os.path.relpath(xoa(p, B), ROOT).replace("\\", "/")}
        if v == "chung": dung_chung(p, B, d.get("bo")); return {"ok": 1}
        import base64
        M = tinh(p, B); return {"m": "data:image/png;base64," + base64.b64encode(anh_ra(M)).decode(), "ma": ma_buoc(MC.khoa(p), B), "phan": round(float((M > 128).mean()), 4)}
if __name__ == "__main__":
    _, viec, p, b, v, ra = sys.argv
    if viec == "de":
        import tach_nen as TN
        I = doc(p)[1]; a = TN.bo_de(Image.fromarray(I), np.asarray(Image.open(v)).astype(np.float32) / 255); Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(ra); sys.exit()
    b = [int(x) for x in b.split(",")]; I = doc(p)[1]; L = np.asarray(Image.open(v)); d = max(6, I.shape[1] // 90)
    N = cv2.GaussianBlur(cv2.dilate(L, elip(d)), (0, 0), d).astype(np.float32)[..., None] / 255; X = (I * N + cv2.GaussianBlur(I, (0, 0), I.shape[1] / 40) * (1 - N)).astype(np.uint8)[b[1]:b[3], b[0]:b[2]]      # ngoai vong: lam nhoe de may khong nham con khac
    from rembg import new_session, remove
    remove(Image.fromarray(X), session=new_session("birefnet-general"), only_mask=True).convert("L").save(ra)
