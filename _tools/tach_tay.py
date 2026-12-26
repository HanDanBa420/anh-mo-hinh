# -*- coding: utf-8 -*-
"""TACH NEN TU CHON VUNG: nguoi dung khoanh quanh mo hinh, roi to cho giu / cho bo; may bam theo mep that.
Moi anh la 1 danh sach buoc, luon tinh lai tu dau (co nho) nen hoan tac duoc:
  {"k":"tu_dong"}                              mat na may tu tach (ban da tach ky neu co, khong thi kho chung)
  {"k":"khoanh","p":[[x,y]..]}                 BiRefNet chi nhin trong vong khoanh; vong dau thay ban tu dong, vong sau cong them
  {"k":"net","giu":1|0,"w":ban_kinh,"p":[..],"bam":1|0}   to giu / bo; bam=1: MobileSAM keo theo mep; cham 1 cai = lay ca mang
Toa do 0..1, w = ban kinh co / be rong anh. Dong lenh `o <anh> x0,y0,x1,y1 <vong.png> <ra.png>` chay rieng cho nhe may chu."""
import hashlib, io, json, os, subprocess, sys, threading
import numpy as np, cv2
from PIL import Image, ImageOps
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); sys.path.insert(0, TOOLS)
import mat_na_chu as MC
NHO = os.path.join(ROOT, "_work", "tach_tay"); RA = os.path.join(ROOT, "ket qua", "tach nen"); CANH = 1800
KHOA = threading.Lock(); _anh = {}; _mn = {}

def doc(p):
    k = MC.khoa(p)
    if k not in _anh:
        _anh.clear(); _mn.clear(); im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((CANH, CANH), Image.LANCZOS); _anh[k] = np.asarray(im)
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
    r = subprocess.run([sys.executable] + list(a), cwd=TOOLS, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode: raise RuntimeError((r.stdout + r.stderr).decode("utf-8", "replace")[-1500:])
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
def don_vun(M, T, r):
    """bo manh vun con sot quanh cho vua to bo"""
    n, lab, st, _ = cv2.connectedComponentsWithStats((M > 10).astype(np.uint8), 8); vung = set(np.unique(lab[cv2.dilate(T.astype(np.uint8), elip(r)) > 0])) - {0}; tong = max(1, st[1:, 4].sum()) if n > 1 else 1
    b = [i for i in vung if st[i, 4] < .006 * tong]
    if b: M = M.copy(); M[cv2.dilate(np.isin(lab, b).astype(np.uint8), elip(1)) > 0] = 0
    return M
def tinh(p, B):
    """mat na uint8 theo danh sach buoc"""
    k, I = doc(p); H, W = I.shape[:2]; os.makedirs(NHO, exist_ok=True); M = np.zeros((H, W), np.uint8); vong = False; s = k
    for b in B:
        s = hashlib.md5((s + json.dumps(b, sort_keys=True)).encode()).hexdigest(); co = _mn.get(s)
        if co is None:
            if b["k"] == "tu_dong": co = tu_dong(p, W, H)
            elif b["k"] == "khoanh": v = khoanh(p, k, I, b["p"]); co = np.maximum(M, v) if vong else v
            else:
                T = net(I, M, b); V = cv2.GaussianBlur(T.astype(np.float32), (0, 0), .8); co = (np.maximum(M, V * 255) if b["giu"] else M * (1 - V)).astype(np.uint8)
                if not b["giu"]: co = don_vun(co, T, max(3, int(b["w"] * W)))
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
def luu(p, B, cat=False):
    M = tinh(p, B)
    if (M > 128).sum() < 200: raise ValueError("Chưa có phần nào được giữ lại. Khoanh quanh mô hình trước đã.")
    img = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); W, H = img.size; a = cv2.resize(M.astype(np.float32) / 255, (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    ys, xs = np.where(a > .02); m = 80; o = (slice(max(0, ys.min() - m), ys.max() + m), slice(max(0, xs.min() - m), xs.max() + m)); I = np.asarray(img); F, ao = vien(I[o].astype(np.float32) / 255, a[o])
    a[:] = 0; a[o] = ao; X = np.dstack([I, (a * 255 + .5).astype(np.uint8)]); X[o][..., :3] = (F * 255 + .5).astype(np.uint8)
    if cat:
        ys, xs = np.where(a > .04); m = int(.02 * max(W, H)); X = X[max(0, ys.min() - m):ys.max() + m, max(0, xs.min() - m):xs.max() + m]
    os.makedirs(RA, exist_ok=True); t = os.path.join(RA, os.path.splitext(os.path.basename(p))[0] + "_tay"); r = t + ".png"; i = 2
    while os.path.exists(r): r = "%s_%d.png" % (t, i); i += 1
    Image.fromarray(X, "RGBA").save(r, compress_level=2); return r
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
    B = [b for b in (d.get("buoc") or []) if b.get("k") in ("tu_dong", "khoanh", "net")][:400]; v = d.get("viec")
    if v == "mo": return {"co": bool(da_tach(p)), "chung": os.path.isfile(os.path.join(MC.KHO, MC.khoa(p) + ".png.goc"))}
    with KHOA:
        if v == "luu": return {"p": os.path.relpath(luu(p, B, d.get("cat")), ROOT).replace("\\", "/")}
        if v == "chung": dung_chung(p, B, d.get("bo")); return {"ok": 1}
        import base64
        M = tinh(p, B); return {"m": "data:image/png;base64," + base64.b64encode(anh_ra(M)).decode(), "phan": round(float((M > 128).mean()), 4)}
if __name__ == "__main__":
    _, _, p, b, v, ra = sys.argv; b = [int(x) for x in b.split(",")]; I = doc(p)[1]; L = np.asarray(Image.open(v)); d = max(6, I.shape[1] // 90)
    N = cv2.GaussianBlur(cv2.dilate(L, elip(d)), (0, 0), d).astype(np.float32)[..., None] / 255; X = (I * N + cv2.GaussianBlur(I, (0, 0), I.shape[1] / 40) * (1 - N)).astype(np.uint8)[b[1]:b[3], b[0]:b[2]]      # ngoai vong: lam nhoe de may khong nham con khac
    from rembg import new_session, remove
    remove(Image.fromarray(X), session=new_session("birefnet-general"), only_mask=True).convert("L").save(ra)
