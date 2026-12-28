# -*- coding: utf-8 -*-
"""Xem truoc ngay (anh nho) cho cac cong cu truoc day phai Chay moi thay: spotlight, keo_vet, doi_nen, bo_cuc, lam_net, dong_tong.
Cung ham voi luc Chay that nen xem sao ra vay. vung = cho nguoi dung bam them (cung dang voi hau_ky.vung_chon) de sua phan tach mo hinh."""
import base64, io, os, threading
import numpy as np, cv2
from PIL import Image, ImageOps
import hau_ky, mat_na_chu
KHOA = threading.Lock(); KHOA_T = threading.Lock(); NHO = {}      # KHOA_T: tach mo hinh tung anh mot (20 giay), khong chan cac xem truoc khac

def _nho(k, ham):
    with KHOA:
        if k in NHO: return NHO[k]
    v = ham()
    with KHOA:
        if len(NHO) > 24: NHO.clear()
        NHO[k] = v
    return v

def _dau(fp): st = os.stat(fp); return fp, st.st_mtime_ns, st.st_size

def anh(fp, w):
    def doc():
        im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB"); im.thumbnail((w, w), Image.LANCZOS) if w else None
        return np.asarray(im)
    return _nho(("a", w) + _dau(fp), doc)

def _tep(fp):
    p = os.path.join(mat_na_chu.KHO, mat_na_chu.khoa(fp) + ".png")
    if os.path.isfile(p): return p
    with KHOA_T: return mat_na_chu.tep(fp)

def mat_na(fp, H, W):
    p = _nho(("m",) + _dau(fp), lambda: _tep(fp)); return _nho(("n", H, W, p, os.path.getmtime(p)), lambda: np.asarray(mat_na_chu.chung(fp, (W, H)), np.float32) / 255)

def sua_mat_na(A, vungs):
    """moi vung: dang la nen thi tinh vao mo hinh, dang la mo hinh thi tra ve nen. Tra (mat na, [1 = giu them | 0 = bo ra])"""
    H, W = A.shape; A = A.copy(); ra = []
    for v in vungs or []:
        z = hau_ky.vung_chon(v, H, W) if v.get("k") != "den" else None
        if z is None: ra.append(-1); continue
        (x0, y0, x1, y1), m = z; m = m.astype(np.float32)
        if v["k"] == "co" and v.get("p"):
            m = np.zeros((H, W), np.uint8); P = np.round(np.array(v["p"]) * [W, H]).astype(np.int32); cv2.polylines(m, [P.reshape(-1, 1, 2)], False, 1, max(1, int(v["w"] * 2 * W))); m = m[y0:y1, x0:x1].astype(np.float32)
        o = A[y0:y1, x0:x1]; giu = float((o * m).sum() / max(m.sum(), 1)) < .5; m = cv2.GaussianBlur(m, (0, 0), max(.6, W / 3000))
        A[y0:y1, x0:x1] = np.maximum(o, m) if giu else np.minimum(o, 1 - m); ra.append(int(giu))
    return A, ra

def diem_den(vungs):
    return next((v["a"] for v in reversed(vungs or []) if v.get("k") == "den"), None)

def lam(fp, ten, tc, vungs, w):
    I = anh(fp, w); H, W = I.shape[:2]; A, dau = sua_mat_na(mat_na(fp, H, W), vungs); F = I.astype(np.float32) / 255
    if ten == "spotlight":
        import spotlight; o = spotlight.lam(F, A, mo=float(tc.get("mo", .3)), toi=float(tc.get("toi", .42)), khu_nhieu=0, tam=diem_den(vungs)) * 255
    elif ten == "keo_vet": o = hau_ky.keo_vet(F, A, float(tc.get("goc", 0)), float(tc.get("dai", .08))) * 255
    elif ten == "doi_nen":
        import doi_nen; o = np.asarray(doi_nen.replace(Image.fromarray(I), tc.get("nen", "studio"), alpha=doi_nen.gon(A)))
    else: raise ValueError("Công cụ này chưa có xem trước")
    return jpg(o), dau

def jpg(o, q=90):
    h = io.BytesIO(); Image.fromarray(np.clip(np.asarray(o, np.float32) + .5, 0, 255).astype(np.uint8)).save(h, "JPEG", quality=q); return h.getvalue()

def bo_cuc(fp, ti_le, vi_tri, xoay):
    """tinh tren anh goc nhu luc Chay (so khung khop nhau), chi thu nho anh gui ve"""
    import bo_cuc as BC
    def tinh():
        _tep(fp); I = anh(fp, 0); K = BC.phan_tich(fp, I, ti_le, vi_tri, xoay); J = K["I"]; H, W = J.shape[:2]; s = min(1, 1100 / max(H, W))
        return {"anh": "data:image/jpeg;base64," + base64.b64encode(jpg(cv2.resize(J, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))).decode(), "xoay": round(float(K["goc_x"]), 2), "tin": round(float(K["tin"]), 2),
                "khung": [{"r": r, "t": BC.TEN_VT.get(v.split("(")[-1].rstrip(")"), v), "k": [k[0] / W, k[1] / H, k[2] / W, k[3] / H]} for r, v, k in K["de_xuat"]]}
    return _nho(("bc", ti_le, vi_tri, str(xoay)) + _dau(fp), tinh)

def lam_net(fp, x, y, mau):
    """lam net thu 1 manh quanh cho bam: tra 2 manh cung co, truoc | sau"""
    import lam_net as LN, tempfile
    I = anh(fp, 0); H, W = I.shape[:2]; n = min(360, H, W); x0 = int(np.clip(x * W - n / 2, 0, W - n)); y0 = int(np.clip(y * H - n / 2, 0, H - n)); C = Image.fromarray(I[y0:y0 + n, x0:x0 + n])
    with tempfile.TemporaryDirectory(dir=os.path.join(mat_na_chu.ROOT, "_work")) as d:
        p = os.path.join(d, "vao.png"); C.save(p); LN.upscale(p, os.path.join(d, "ra.png"), mau, 2); S = Image.open(os.path.join(d, "ra.png")).convert("RGB")
    T = C.resize(S.size, Image.BICUBIC); o = Image.new("RGB", (S.width * 2 + 8, S.height), "white"); o.paste(T, (0, 0)); o.paste(S, (S.width + 8, 0)); return jpg(o, 93)

def dong_tong(chuan, fp, manh, w=300):
    import dong_tong as DT
    c = _nho(("dt",) + _dau(chuan), lambda: DT.do(anh(chuan, 900))); x = anh(fp, 900); y = np.asarray(DT.ap(x, c, DT.do(x), manh), np.float32); s = w / x.shape[1]; z = lambda a: cv2.resize(np.asarray(a, np.float32), None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    a, b = z(x), z(y); return jpg(np.hstack([a, np.full((a.shape[0], 4, 3), 255, np.float32), b]))
