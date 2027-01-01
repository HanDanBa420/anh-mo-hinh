# -*- coding: utf-8 -*-
"""Nut "Tu dong" cua Tung cong cu, Chinh theo quy trinh, Rua RAW: do anh (mo hinh va nen do rieng) roi tra ve muc nen dat.
lam(duong_dan, cong_cu, tuy_chon) -> {"dat": {o nhap: gia tri}, "noi": ly do ngan, ...}. Chi dat thanh, khong luu gi."""
import os, glob
import numpy as np, cv2
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEN8 = [("do", 0, "đỏ"), ("cam", 30, "cam"), ("vang", 58, "vàng"), ("luc", 120, "xanh lá"), ("ngoc", 180, "xanh ngọc"), ("lam", 222, "xanh dương"), ("tim", 268, "tím"), ("hong", 320, "hồng")]
kep = lambda x, a, b, n=2: round(float(np.clip(x, a, b)), n)
tron5 = lambda x, a, b, s=.05: round(round(float(np.clip(x, a, b)) / s) * s, 2)

def _sang(I): return I @ np.float32([.2126, .7152, .0722])

def do(fp):
    """do o anh nho: do sang, do am cua mo hinh va nen; mau noi nhat va truc nghieng cua mo hinh"""
    import xem_cc
    I = xem_cc.anh(fp, 700).astype(np.float32) / 255; H, W = I.shape[:2]; A = xem_cc.mat_na(fp, H, W); m, n = A > .6, A < .1; L = _sang(I)
    if m.sum() < 400: m = np.ones_like(m)
    if n.sum() < 400: n = np.ones_like(n)
    hsv = cv2.cvtColor(I, cv2.COLOR_RGB2HSV); hh, s, v = (hsv[..., i][m] for i in range(3)); w = np.where((s > .3) & (v > .18), s * v, 0); h8 = np.zeros(8); d = np.abs((hh[:, None] - [t[1] for t in TEN8] + 180) % 360 - 180); np.add.at(h8, d.argmin(1), w)
    ys, xs = np.nonzero(m); C = np.cov(np.stack([xs, ys])); gt, vt = np.linalg.eigh(C); g = float(np.degrees(np.arctan2(vt[1, 1], vt[0, 1]))); g = (g + 90) % 180 - 90
    tb = I[n].mean(0)
    return {"p": [float(x) for x in np.percentile(L[m], [5, 50, 95])], "nen": float(np.median(L[n])), "am_nen": float(tb[0] - tb[2]), "roi": float(cv2.Laplacian(L, cv2.CV_32F)[n].std()), "h8": (h8 / max(m.sum(), 1)).tolist(), "goc": g, "dai": float((gt[1] / max(gt[0], 1)) ** .5), "I": I, "m": m, "n": n}

def _sang_mh(D):
    p5, p50, p95 = D["p"]; return {"x_sang": int(100 * tron5((.42 - p50) * .9, 0, .3)), "x_tp": int(100 * tron5((.62 - (p95 - p5)) * .6, 0, .25)), "x_dam": 10}

def noi_nen(n): return "tối" if n < .22 else "sáng" if n > .6 else "vừa"

def spotlight(fp, tc):
    D = do(fp); n = D["nen"]; t = tron5(.2 / max(n, .12), .24, .8, .02); r = tron5(.2 + D["roi"] * 2.2, .2, .4)
    return {"dat": {"o_mo": r, "o_toi": t, "x_den": 60 if D["p"][2] > .93 else 100, **_sang_mh(D)}, "noi": f"Nền đang {noi_nen(n)}" + (", nhiều đồ vật nên làm mờ hơn" if r >= .3 else ", khá sạch nên chỉ mờ nhẹ") + "."}

def keo_vet(fp, tc):
    D = do(fp); g = D["goc"]; dung = abs(g) > 65 or D["dai"] < 1.25; goc = 0 if dung else int(round(g / 5) * 5); s = D["nen"] > .5
    return {"dat": {"o_goc": goc, "o_dai": .09 if dung else .12, "x_nen_toi": 20 if s else 0, **_sang_mh(D)}, "noi": "Mô hình đứng thẳng nên kéo vệt ngang." if dung else f"Mô hình nghiêng nên kéo vệt theo dáng, {goc} độ."}

def doi_nen(fp, tc):
    D = do(fp); k = str(tc.get("nen") or ""); p50, h8 = D["p"][1], D["h8"]; i = int(np.argmax(h8)); dat = {"x_bong": 60, "x_nen_am": 0, **_sang_mh(D)}
    if "/" in k or "\\" in k:                     # dang ghep anh khac: giu anh do, chi lam cho hop nhau
        b = anh_nen(k); B = doc_nho(b) if b else None
        if B is None: raise ValueError("Không thấy ảnh làm nền, chọn lại nhé.")
        n = float(np.median(_sang(B))); ll = float(cv2.Laplacian(_sang(B), cv2.CV_32F).std()); am = float((B[..., 0] - B[..., 2]).mean()); ch = n - p50
        dat.update(x_nen_mo=int(100 * tron5(.12 + ll * 1.6, .1, .45)), x_nen_toi=int(100 * tron5(.3 - abs(ch) * 1.1 + max(n - .7, 0), 0, .5)), x_khop=45, x_am=int(100 * tron5(am * .5, -.2, .2)), x_bong=70)
        return {"dat": dat, "noi": "Giữ ảnh nền bạn chọn: làm mờ nhẹ cho mô hình nổi, chỉnh ấm lạnh cho hai ảnh khớp nhau."}
    if p50 < .28: nen, t, noi = "studio", -25, "Mô hình tối màu nên dùng nền Studio sáng hơn cho rõ viền."
    elif p50 > .6: nen, t, noi = "studio", 10, "Mô hình sáng màu nên dùng nền Studio trầm cho nổi."
    elif h8[i] > .12: nen, t, noi = "khoi", 0, f"Mô hình nổi màu {TEN8[i][2]} nên dùng nền Khói cùng tông."
    else: nen, t, noi = "studio", 0, "Nền Studio hợp với màu mô hình này."
    return {"dat": {**dat, "o_nen": nen, "x_nen_toi": t, "x_nen_mo": 0}, "noi": noi}

def mau_phim(fp, tc):
    D = do(fp); n = D["nen"]; am = float((D["I"][..., 0] - D["I"][..., 2]).mean())
    k, m, t, noi = ("toi", .9, .8, "Ảnh chụp nền tối nên hợp tông Trong bóng tối.") if n < .15 else ("am", .8, .6, "Ảnh đang ấm nên giữ tông Ấm, nhẹ.") if am > .05 else ("trailer", .75 if n > .6 else .9, .6 if n > .6 else .9, "Tông Lạnh, điện ảnh hợp ảnh này" + (", nền sáng nên để nhẹ tay." if n > .6 else "."))
    return {"dat": {"mp_k": k, "mp_m": m, "mp_t": t}, "noi": noi}

def lut(fp, tc):
    """ap thu tung LUT len anh nho roi cham: mo hinh du sang, khong chay, trang khong am mau, mau noi hon; tra ve 4 cai dung dau"""
    import lut as LU
    D = do(fp); k = 260 / max(D["m"].shape); I8 = cv2.resize((D["I"] * 255).astype(np.uint8), None, fx=k, fy=k, interpolation=cv2.INTER_AREA); m, n = (cv2.resize(D[x].astype(np.uint8), I8.shape[1::-1]) > 0 for x in "mn"); J = I8.astype(np.float32) / 255; sat = lambda X: X.max(2) - X.min(2); tr = m & (sat(J) < .12) & (_sang(J) > .45); s0 = float(sat(J)[m].mean()); ds = []
    for f in sorted(glob.glob(os.path.join(GOC, "preset", "LUT_*.cube"))):
        ma = os.path.basename(f).split("_")[1]; O = LU.apply(I8, ma, .75).astype(np.float32) / 255; L = _sang(O); p = np.percentile(L[m], [5, 50, 95]); tach = abs(float(L[m].mean() - L[n].mean()))
        am = float(np.abs(O[tr].mean(0) - O[tr].mean()).max()) if tr.sum() > 60 else 0.; amn = float(np.abs(O[n].mean(0) - O[n].mean()).max()) - float(np.abs(J[n].mean(0) - J[n].mean()).max())
        d = -1.3 * max(.36 - p[1], 0) - 1.3 * max(p[1] - .72, 0) - 2 * float((L[m] > .985).mean()) - 1.2 * float((L[m] < .015).mean()) - 3.2 * max(am - .03, 0) - 1.6 * max(amn - .03, 0) + .9 * min(float(sat(O)[m].mean()) - s0, .09) + .5 * min(p[2] - p[0], .8) + .35 * min(tach, .4); ds.append((d, ma))
    ds.sort(reverse=True); return {"dat": {"o_manh": .75}, "lut": [x[1] for x in ds[:4]], "noi": "Đã thử hết màu trên ảnh này"}

def phat_sang(fp, tc):
    """tim mat, den: dom nho, co mau, khac han xung quanh, nam o phan dau mo hinh"""
    import xem_cc, quy_trinh as QT, chu_the as CT
    I = xem_cc.anh(fp, 1400); H, W = I.shape[:2]; A = xem_cc.mat_na(fp, H, W); b = QT.tam(fp)[1]; z = CT.diem_zoom(fp) or ((b[0] + b[2]) / 2, b[1] + .12 * (b[3] - b[1]), "ct"); r = .09 * (b[3] - b[1]) * H * (1.15 if z[2] == "mat" else 1.3); cx, cy = z[0] * W, z[1] * H
    x0, x1, y0, y1 = (int(np.clip(v, 0, g)) for v, g in ((cx - r, W), (cx + r, W), (cy - r, H), (cy + r, H))); C = I[y0:y1, x0:x1]
    if min(C.shape[:2]) < 20: raise ValueError("Không tìm ra đầu mô hình. Bấm thẳng vào mắt hoặc đèn trên ảnh nhé.")
    f = C.astype(np.float32); l = cv2.cvtColor(f / 255, cv2.COLOR_RGB2LAB); hsv = cv2.cvtColor(f / 255, cv2.COLOR_RGB2HSV); q = max(r / 5, 4); dm = np.linalg.norm(l[..., 1:] - cv2.GaussianBlur(l, (0, 0), q)[..., 1:], axis=2); M = ((hsv[..., 1] > .38) & (hsv[..., 2] > .3) & (dm > 14) & (A[y0:y1, x0:x1] > .5)).astype(np.uint8); M = cv2.morphologyEx(M, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); k, lab, st, ct = cv2.connectedComponentsWithStats(M, 8); dt = C.shape[0] * C.shape[1]; ra = []
    for i in range(1, k):
        x, y, w, h, s = st[i]; u, v = ct[i]
        if .0012 * dt < s < .03 * dt and max(w, h) < .36 * C.shape[1] and s > .3 * w * h and w < 4 * h and h < 2.2 * w: ra.append((float(dm[lab == i].mean() * hsv[..., 2][lab == i].mean()), x, y, w, h, v, float(np.median(hsv[..., 0][lab == i]))))
    ra.sort(reverse=True); doi = None
    for i in range(len(ra)):                       # uu tien 2 dom ngang hang, co gan bang nhau = hai mat
        for j in range(i + 1, len(ra)):
            a, c = ra[i], ra[j]
            if doi is None and z[2] == "mat" and abs((a[6] - c[6] + 180) % 360 - 180) < 28 and abs(a[5] - c[5]) < .8 * max(a[4], c[4]) and .4 < a[3] * a[4] / (c[3] * c[4]) < 2.5 and abs(a[1] - c[1]) > max(a[3], c[3]): doi = [a, c]
    ch = doi          # robot, mat nghieng: may hay nham sung, den trang tri, nen de nguoi dung bam
    if not ch: raise ValueError("Máy chỉ tự tìm được khi thấy rõ hai mắt figure. Ảnh này bạn bấm thẳng vào mắt hoặc đèn trên ảnh nhé.")
    vg = [{"k": "tron", "a": [round(float(v), 5) for v in ((x0 + x - w * .15) / W, (y0 + y - h * .15) / H, (x0 + x + w * 1.15) / W, (y0 + y + h * 1.15) / H)]} for _, x, y, w, h, *_ in ch]
    return {"dat": {"o_ms": 1, "o_ca": "0"}, "vung": vg, "noi": "Đã chọn hai bên mắt. Chưa đúng thì bấm ✕ rồi bấm thẳng vào mắt."}

def qt(fp, tc):
    """cho quy_trinh.html: as (sang toi), nen, tron (mau noi nhat cua mo hinh)"""
    import quy_trinh as Q
    D = do(fp); n = D["nen"]; h8 = D["h8"]; i = int(np.argmax(h8)); a = Q.do(fp)["as"]; mo = tron5(.15 + D["roi"] * 4, .15, .5); toi = tron5((n - .2) * .55, 0, .35); T, noi = None, "Mô hình gần như đen trắng nên giữ nguyên màu."
    if h8[i] > .02: T = {TEN8[i][0]: [0, .25, 0]}; noi = f"Màu nổi nhất trên mô hình là {TEN8[i][2]}, máy cho đậm hơn một chút."
    return {"as": a, "nen": {"mo": mo, "toi": toi, "am": 0}, "tron": T, "noi": {"tron": noi, "nen": f"Nền đang {noi_nen(n)}" + (", nhiều chi tiết." if D["roi"] > .03 else ", khá sạch.")}}

def raw(fp):
    """muc rua RAW: do tren ban rua nhanh co nho, khong cho thu vien tu keo sang"""
    import rawpy
    with rawpy.imread(fp) as r: I = r.postprocess(half_size=True, use_camera_wb=True, no_auto_bright=True)
    L = _sang(I[::6, ::6].astype(np.float32) / 255); p2, p50, p98 = np.percentile(L, [2, 50, 98]); t = float((L < .12).mean()); k = 3 if t > .55 or p98 > .97 and t > .35 else 2 if t > .15 else 1; s = 3 if p2 > .16 else 2 if p2 > .05 else 1; h = 2 if t > .55 else 1
    return {"dat": {"r_keo": str(k), "r_suong": str(s), "r_nhieu": str(h), "r_net": "1" if h == 1 else "0"}, "noi": ("Ảnh tối nhiều nên kéo sáng mạnh, khử hạt mạnh." if t > .55 else "Ảnh sáng tối vừa." if t > .15 else "Ảnh đã sáng nên chỉ kéo nhẹ.") + (" Ảnh bị mờ sương nên khử mạnh." if s == 3 else "")}

def anh_nen(p):
    """anh lam nen: chi nhan tep anh nam trong thu muc du an"""
    if "/" not in str(p) and "\\" not in str(p): return None
    f = os.path.abspath(os.path.join(GOC, str(p)))
    try: trong = os.path.commonpath([f, GOC]) == GOC
    except ValueError: trong = False
    return f if trong and f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and os.path.isfile(f) else None

def doc_nho(f):
    import xem_cc
    return xem_cc.anh(f, 500).astype(np.float32) / 255

def _mat(fp):
    """o vuong mat / dau mo hinh, 0..1"""
    import quy_trinh as QT, chu_the as CT
    from PIL import Image, ImageOps
    b = QT.tam(fp)[1]; z = CT.diem_zoom(fp) or ((b[0] + b[2]) / 2, b[1] + .12 * (b[3] - b[1]))
    with Image.open(fp) as im: w, h = ImageOps.exif_transpose(im).size
    r = .085 * (b[3] - b[1]); return [round(float(v), 4) for v in (z[0] - r * h / w, z[1] - r, z[0] + r * h / w, z[1] + r)], w, h

def chu(fp, tc):
    """ban do o nho cho Chen chu: m = mo hinh chiem bao nhieu, r = nen roi bao nhieu, mat = o mat can tranh. Trinh duyet tu tim cho dat"""
    D = do(fp); A = D["m"].astype(np.float32); H, W = A.shape; n = 40; k = max(int(round(n * H / W)), 8); L = _sang(D["I"]); g = np.abs(L - cv2.GaussianBlur(L, (0, 0), W / 60)); z = lambda x: np.round(cv2.resize(x.astype(np.float32), (n, k), interpolation=cv2.INTER_AREA), 3).tolist()
    return {"dat": {}, "m": z(A), "r": z(np.clip(g * 8, 0, 1)), "mat": _mat(fp)[0], "noi": ""}

def lam_net(fp, tc):
    """anh that hay tranh ve, da net chua; tra them cho mat de thu ngay"""
    import xem_cc
    m, w, h = _mat(fp); I = xem_cc.anh(fp, 0); c = [(m[0] + m[2]) / 2, (m[1] + m[3]) / 2]
    R = (m[3] - m[1]) * h / 2; x0, x1, y0, y1 = [int(v) for v in (max(c[0] * w - .8 * R, 0), min(c[0] * w + .8 * R, w), max(c[1] * h - .3 * R, 0), min(c[1] * h + 1.1 * R, h))]; P = I[y0:y1, x0:x1].astype(np.float32)
    try: v = [g["a"] for g in phat_sang(fp, {})["vung"]]
    except ValueError: v = None
    if v: c = [sum(a[0] + a[2] for a in v) / 2 / len(v), sum(a[1] + a[3] for a in v) / 2 / len(v)]      # thay hai mat thi lay giua hai mat
    elif min(P.shape[:2]) > 60:     # khong thi lay cho nhieu net nhat tren dau mo hinh
        k = max(min(360, *P.shape[:2]) // 2, 15); e = sum(np.abs(cv2.GaussianBlur(P[..., i], (0, 0), 2) - cv2.GaussianBlur(P[..., i], (0, 0), 12)) for i in range(3)); e = cv2.GaussianBlur(e * (xem_cc.mat_na(fp, h, w)[y0:y1, x0:x1] > .6), (0, 0), k / 2); yy, xx = np.unravel_index(int(e.argmax()), e.shape); c = [(x0 + xx) / w, (y0 + yy) / h]
    r = int(np.clip((m[3] - m[1]) * h * .5, 80, 400)); x, y = int(np.clip(c[0], 0, 1) * w), int(np.clip(c[1], 0, 1) * h); L = _sang(I[max(y - r, 0):y + r, max(x - r, 0):x + r].astype(np.float32))
    s = lambda q: float(np.percentile(np.abs(L - cv2.GaussianBlur(L, (0, 0), q)), 97)); net = s(.8) / max(s(3.), .5); l = np.abs(cv2.Laplacian(L, cv2.CV_32F)); phang = float((l < .6).mean()); ve = phang > .8
    dai = max(w, h); co = f"Ảnh {w}×{h}"
    if dai >= 4096: n = f"{co} đã rất to, làm nét không phóng thêm được. Chỉ nên làm khi mặt bị mờ."
    elif net > .42 and dai >= 2400: n = f"{co} đã to và khá nét, không làm cũng được."
    elif net < .25: n = f"{co} đang hơi mờ, nên làm nét."
    else: n = f"{co} còn nhỏ, phóng lên sẽ rõ hơn." if dai < 2400 else f"{co}, làm nét sẽ rõ thêm chút."
    return {"dat": {"o_ln": "anime" if ve else "that"}, "thu": [round(float(np.clip(v, .02, .98)), 4) for v in c], "do": [round(net, 3), round(phang, 3)], "noi": n + (" Giống tranh vẽ nên chọn kiểu Anime." if ve else "") + (" Đang thử ở hai mắt, xem bên dưới." if v else " Đang thử một chỗ trên đầu mô hình, bấm chỗ khác trên ảnh để thử tiếp.")}

CO = {"chu": chu, "lam_net": lam_net, "spotlight": spotlight, "keo_vet": keo_vet, "doi_nen": doi_nen, "mau_phim": mau_phim, "lut": lut, "phat_sang": phat_sang, "qt": qt}
def lam(fp, ten, tc):
    if ten not in CO: raise ValueError("Công cụ này chưa có nút Tự động.")
    return CO[ten](fp, tc if isinstance(tc, dict) else {})
