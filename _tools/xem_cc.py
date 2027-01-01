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
    import chinh_them as CT; t = CT.sach(tc.get("them"))
    if ten == "spotlight":
        import spotlight; o = spotlight.lam(F, A, den=t.get("den", 1.), mo=float(tc.get("mo", .3)), toi=float(tc.get("toi", .42)), khu_nhieu=0, tam=diem_den(vungs)) * 255
    elif ten == "keo_vet": o = hau_ky.keo_vet(F, A, float(tc.get("goc", 0)), float(tc.get("dai", .08))) * 255
    elif ten == "doi_nen":
        import doi_nen, tu_dong; k = str(tc.get("nen") or "studio"); f = tu_dong.anh_nen(k)
        if not f and not (k in doi_nen.KIEU or k.startswith("mau:")): raise ValueError("Không thấy ảnh làm nền nữa. Chọn ảnh khác nhé.")
        o = np.asarray(doi_nen.replace(Image.fromarray(I), f or k, alpha=doi_nen.gon(A), them=t))
    else: raise ValueError("Công cụ này chưa có xem trước")
    if ten != "doi_nen": o = CT.ca_anh(CT.tren_anh(o / 255, A, t) * 255, t)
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

# ------------------------------------------------------------------ nhom Sang tao: ve bang dung ham luc Chay (du co), gui ve ban thu nho
KHOA_ST = threading.Lock()
def chinh_sach(c):
    """vi tri nguoi dung keo tren anh xem truoc: chi giu so hop le"""
    so = lambda v, a, b, m: min(max(float(v if v is not None else m), a), b); ra = {}
    for k, q in list((c or {}).items())[:200]:
        ra[str(k)[:300]] = dict(dx=so(q.get("dx"), -2, 2, 0), dy=so(q.get("dy"), -2, 2, 0), z=so(q.get("z"), .4, 4, 1), **({"a": int(so(q["a"], 0, 99, 0))} if q.get("a") is not None else {}))
    return ra

def _gui(T, h=1150):
    T = T.convert("RGBA"); N = Image.new("RGBA", T.size, (13, 15, 17, 255)); N.alpha_composite(T); T = N.convert("RGB"); T.thumbnail((h, h), Image.LANCZOS); return "data:image/jpeg;base64," + base64.b64encode(jpg(np.asarray(T))).decode()

def sang_tao(ten, fs, tc, trang):
    """-> dict(anh, vung: [{k: khoa chinh, p: da giac 0..1}], so_trang)"""
    import unicodedata, argparse, poster as PO, truyen_tranh as TT, sang_tao as ST
    n = lambda s: unicodedata.normalize("NFC", str(s or "")).strip(); ch = chinh_sach(tc.get("chinh")); ca = [[0, 0], [1, 0], [1, 1], [0, 1]]
    for f in fs if ten != "truyen_tranh" else []: _tep(f)
    with KHOA_ST:
        mt = os.path.join(mat_na_chu.ROOT, "_work", "mat_tay.json"); d_ = tuple(_dau(f) for f in [mt] * os.path.isfile(mt) + fs)      # cham lai mat / thay anh thi doc lai
        if d_[:1] != sang_tao.dau[:1] or any(x[0] == y[0] and x != y for x in d_ for y in sang_tao.dau): TT._FN.clear()
        sang_tao.dau = d_
        try:
            if ten == "poster":
                a = argparse.Namespace(anh=fs[0], tieu_de=str(tc.get("tieu_de") or ""), nhat=str(tc.get("nhat") or ""), phu=str(tc.get("phu") or ""), tk=str(tc.get("tk") or ""), mau=",".join(x for x in str(trang) if x in "123456") or "1", ti_le="3:4" if tc.get("ti_le") == "3:4" else "9:16", mau_nhan=str(tc.get("mau_nhan") or ""), chinh=ch)
                L = [(j, _gui(i, 1150 if len(a.mau) == 1 else 420)) for j, i in PO.lam(a, lambda p: _nho(("po",) + _dau(p), lambda: PO.doc(p)))]
                return dict(anh=L[0][1], ds=L, vung=[dict(k=os.path.basename(fs[0]), p=ca)])
            if ten in ("the_bai", "ban_ve", "doi_dau"): ST.CHINH.clear(); ST.CHINH.update(ch)
            if ten == "the_bai":
                i = min(max(int(trang or 0), 0), len(fs) - 1); T = ST.mot_the(fs[i], i, ST.cac_ten(tc.get("ten")), tc.get("loai"), tc.get("chi_so"), tc.get("ky_nang"), int(tc.get("hang") or 5), "khung" if tc.get("kieu") == "khung" else "tran"); return dict(anh=_gui(T), vung=[dict(k=os.path.basename(fs[i]), p=ca)])
            if ten == "ban_ve":
                i = min(max(int(trang or 0), 0), len(fs) - 1); t = ST.cac_ten(tc.get("ten")); T = ST.ban_ve(fs[i], t[i % len(t)], n(tc.get("loai")), min(max(float(tc.get("cao") or 18), 1), 400), n(tc.get("chu_thich"))); return dict(anh=_gui(T), vung=[], map=ST.ban_ve.map)
            if ten == "doi_dau":
                t = [x.strip() for x in n(tc.get("ten")).upper().split(";")] + ["", ""]; T = ST.vs(fs[0], fs[1], t[0] or "PLAYER 1", t[1] or "PLAYER 2"); y0, y1 = .5 + .34 * 1440 / 2 / 2560, .5 - .34 * 1440 / 2 / 2560
                return dict(anh=_gui(T), vung=[dict(k=os.path.basename(fs[0]), p=[[0, 0], [1, 0], [1, y1], [0, y0]]), dict(k=os.path.basename(fs[1]), p=[[0, y0], [1, y1], [1, 1], [0, 1]])])
            loi = [n(x) for x in str(tc.get("loi") or "")[:12000].split("\n")]; kieu = tc.get("kieu") if tc.get("kieu") in ("den_trang", "mot_mau", "mau") else "mot_mau"; g = 0; P = []
            if str(tc.get("khung")) == "tap":
                P = TT.chia_trang(fs[:24], loi); g = min(max(int(trang or 0), 0), len(P))
                if g == 0: return dict(anh=_gui(TT.bia(fs[0], n(tc.get("tieu_de")) or "Chuyện trên kệ", min(max(int(tc.get("so_tap") or 1), 1), 99), tc.get("tk") and "@" + n(tc["tk"]).lstrip("@"))), vung=[], so_trang=len(P))
                q, p = P[g - 1]; T = TT.trang(q, p, kieu, len(p), "", g, g % 2 == 0, g, ch); dau = sum(len(x[1]) + 1 for x in P[:g - 1])
            else: T = TT.trang(fs[:6], loi, kieu, int(tc.get("khung") or 0), n(tc.get("tieu_de")), 1, chinh=ch); dau = 0
            return dict(anh=_gui(T, 1400), vung=[dict(k="%d.%d" % (g, i), p=[[float(x) / TT.W, float(y) / TT.H] for x, y in q], d=dau + i) for i, q in enumerate(TT.trang.khung)], so_trang=len(P))
        except SystemExit as e: raise ValueError(str(e).replace("LOI: khong tach duoc mo hinh trong anh nay", "Máy không tách được mô hình trong ảnh này"))
        finally:
            for k in list(TT._FN)[:-6]: TT._FN.pop(k, None)              # anh lon: chi giu vai tam gan nhat cho nhe RAM
sang_tao.dau = ()
