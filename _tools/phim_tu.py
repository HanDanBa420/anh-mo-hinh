# -*- coding: utf-8 -*-
"""TU LAP KE HOACH KIEU PHIM tu vai tam anh roi dung bang phim.py: tu tim cho nhac bung, tu chon goc can (dau, chi tiet), tu xep canh.
  python phim_tu.py @ds.txt --kieu trailer|lang|gioi_thieu [--ba_d] [--tieu_de T] [--nhat N] [--tk @x] [--nhac bai|ngau_nhien] [--thoai thoai.txt] [--dai 12] [--nhap] [--khung to.jpg]
Anh so 1: trailer, phim lang = canh mo dau ; gioi_thieu = canh lo toan than. Thoai: moi dong 1 cau, trong = khong chu."""
import os, sys, json, time, argparse, subprocess
import numpy as np, cv2
import beat as BT, clip_edit as CE, chu_the as CT, anh_3d as A3, video_nho as V
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); KHO = os.path.join(GOC, "_work", "nhac_bung.json"); LOG = os.path.join(GOC, "_work", "phim_nhac_log.txt")
SANG = {"trailer": "trailer", "lang": "am", "gioi_thieu": "toi"}

def tim_bung(I, truoc, sau, tu=None):
    """giay nhac bung: doan sau to hon han doan truoc, roi dung vao tieng trong manh gan nhat. Tra ve (giay, ti le to len) | None neu bai qua ngan"""
    fps, r, env = I["fps"], np.asarray(I["rms"], np.float64), np.asarray(I["env"]); c = np.r_[0, np.cumsum(r)]; n = len(r)
    m = lambda a, b: (c[min(int(b * fps), n)] - c[max(int(a * fps), 0)]) / max(min(int(b * fps), n) - max(int(a * fps), 0), 1)
    ts = [float(t) for t in I["beats"] if t >= truoc + .05 and t + sau <= I["dur"] - .1]
    if tu is not None: ts = [t for t in ts if abs(t - tu - truoc) <= 2.5] or ts[:0]       # nguoi dung tu chon doan nhac: chi tim quanh do
    if not ts: return None
    nen = r.mean() * .25; d = [(m(t, t + 2.5) + nen) / (m(t - 3.5, t - .15) + nen) * (m(t, t + 4) / (r.mean() + 1e-9)) ** .3 for t in ts]
    t = ts[int(np.argmax(d))]; a, b = max(int((t - .3) * fps), 1), int((t + .3) * fps); k = a + int(np.argmax(env[a:b])); return k / fps, float(max(d))

def chon_nhac(ten, kieu, truoc, sau, tu=None):
    """tra ve (duong dan, info, giay bung)"""
    lang = kieu == "lang"
    def xet(p):
        I = BT.analyze(p); x = tim_bung(I, 0 if lang else truoc, sau, tu); return (p, I) + (x or (None, 0))
    if ten and ten != "ngau_nhien":
        p, I, t, d = xet(CE.tim_nhac(ten))
        if t is None and tu is not None: sys.exit("LOI: đoạn nhạc bạn chọn nằm sát cuối bài, không đủ dài. Kéo khung sáng trên sóng nhạc về trước, hoặc bấm Tự động.")
        if t is None: sys.exit("LOI: bài nhạc này ngắn quá (%.0f giây), kiểu này cần ít nhất %.0f giây. Chọn bài dài hơn hoặc giảm độ dài." % (I["dur"], truoc + sau + 1))
        if not lang and d < 1.35: print("Lưu ý: bài này đều đều, không có chỗ bùng rõ. Kiểu này hay hơn với bài có đoạn lặng rồi bùng.", flush=True)
        return p, I, t
    import csv
    ds = {r["file"]: r for r in csv.DictReader(open(os.path.join(CE.NHAC_DIR, "_danh_sach_nhac.csv"), encoding="utf-8-sig"))}; nh = json.load(open(os.path.join(GOC, "_work", "nhip_nhac.json"), encoding="utf-8"))
    cu = open(LOG, encoding="utf-8").read().splitlines()[-20:] if os.path.exists(LOG) else []; kho = json.load(open(KHO, encoding="utf-8")) if os.path.exists(KHO) else {}
    L = []
    for f, x in ds.items():
        p = os.path.join(CE.NHAC_DIR, f); q = nh.get(f) or {}
        if x["loai"] != "nhac" or f in cu or not os.path.isfile(p) or float(x["dai_giay"] or 0) < truoc + sau + 2: continue
        if lang and not 70 <= float(q.get("bpm") or x["bpm"] or 0) <= 108: continue
        if not lang and q.get("muc") in ("kho", "cham"): continue
        L.append(p)
    if not L: sys.exit("LOI: không còn bài nào hợp, bạn chọn một bài ở thẻ Dựng video rồi thử lại")
    np.random.default_rng(int(time.time())).shuffle(L); tot = None
    for p in L[:14]:
        k = "%s|%d|%.0f" % (os.path.basename(p), os.path.getsize(p), 0 if lang else truoc)
        if k in kho and not lang and kho[k] < 1.6 and tot: continue
        x = xet(p); kho[k] = round(x[3], 2)
        if x[2] is None: continue
        if tot is None or x[3] > tot[3]: tot = x
        if lang or x[3] >= 1.9: break
    json.dump(kho, open(KHO, "w", encoding="utf-8"), ensure_ascii=False)
    if tot is None: sys.exit("LOI: chưa tìm được bài đủ dài, bạn chọn một bài hoặc giảm độ dài")
    open(LOG, "a", encoding="utf-8").write(os.path.basename(tot[0]) + "\n"); return tot[:3]

def goc_can(p):
    """{'dau': tam, 'chi_tiet': tam, 'toan': diem cho canh toan than, 'mat': diem dau, 'ro': do nhieu chi tiet}"""
    import truyen_tranh as TT
    I = V.doc(p, 1000); h, w = I.shape[:2]; z = TT.anh_vao(p); d = z["z"][:2] if z["z"] else None; b = z["b"]; d = d or ((b[0] + b[2]) / 2, b[1] + .12 * (b[3] - b[1]))
    cao = (b[3] - b[1]) * h; rmax = min(1, h * 9 / 16 / w); r = min(float(np.clip(.44 * cao * 9 / 16 / w, .42, .62)), rmax * .8); ch = r * w * 16 / 9 / h
    kep = lambda x, y, r, ch: [round(float(np.clip(x, r / 2, 1 - r / 2)), 3), round(float(np.clip(y, ch / 2, 1 - ch / 2)), 3), round(r, 3)]
    r2 = max(r * .88, .40); c2 = r2 * w * 16 / 9 / h; g = cv2.cvtColor(I, cv2.COLOR_RGB2GRAY); L = np.minimum(np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 1.2), cv2.CV_32F)), 25)
    e = cv2.boxFilter(L, -1, (max(int(r2 * w * .6), 3), max(int(c2 * h * .45), 3)))      # cho nhieu chi tiet nhat, nam duoi mat
    yy, xx = np.mgrid[0:h, 0:w]; ok = (xx > (b[0] + .12 * (b[2] - b[0])) * w) & (xx < (b[2] - .12 * (b[2] - b[0])) * w) & (yy > (d[1] + .30 * c2) * h) & (yy < (b[1] + .80 * (b[3] - b[1])) * h); ro = 0
    if ok.any(): i = int(np.argmax(np.where(ok, e, -1))); ct = kep((i % w) / w, max((i // w) / h, d[1] + .56 * c2), r2, c2); ro = float(e.flat[i])
    else: ct = kep(d[0], d[1] + .56 * c2, r2, c2)
    return {"dau": kep(d[0], d[1] + .10 * ch, r, ch), "chi_tiet": ct, "toan": (1 if h > w * 1.2 else 0) + min(b[3] - b[1], .9), "mat": [round(float(x), 3) for x in d], "ro": ro}

def lap(fs, a):
    k, D = a.kieu, min(max(a.dai, 8), 30); truoc = {"trailer": min(6., D * .44), "gioi_thieu": D * .62, "lang": 0}[k]; m, I, b0 = chon_nhac(a.nhac, k, truoc + 1, D - truoc + .8, a.tu if a.tu >= 0 else None)
    if k == "lang": b0 = max(b0 - .0, 0)
    x0 = max(b0 - .5, 0); T = float(BT.grid(I, x0, min(12, I["dur"] - x0))[2]); G = [goc_can(f) for f in fs]; n = len(fs); C = []; dung = {}
    def lay(loai, tru=()):       # anh it dung nhat, dung thu tu, khong trung canh ngay truoc, khong lap y het khung
        cuoi = C[-1]["i"] if C else -1; L = [i for i in range(n) if (i != cuoi or n == 1) and i not in tru] or [i for i in range(n) if i != cuoi] or [0]
        i = min(L, key=lambda i: (dung.get((i, loai), 0) * 3 + sum(v for (j, _), v in dung.items() if j == i), -round(G[i]["toan"]) if loai == "toan" else -G[i]["ro"] if loai == "chi_tiet" else 0, i)); return i
    def them(i, loai, tu, di, luc, mo=0, **kw):
        dung[(i, loai)] = dung.get((i, loai), 0) + 1; q = dict(anh=fs[i], mat=G[i]["mat"], i=i, tu=tu, di=di, luc=luc, **kw)
        if loai != "toan": q["tam"] = G[i][loai]
        if mo: q["mo"] = mo
        C.append(q)
    if k == "trailer":
        p = max(int(truoc / T), 6); s = [-p, -p + round(p * .37), -p + round(p * .73)]; them(0, "toan", s[0], "tien", 1); them(lay("chi_tiet"), "chi_tiet", s[1], "nang", 1, .5); them(lay("dau"), "dau", s[2], "tien", .8, .4)
        het = max(round((D - p * T) / T), 9); giu = 6; o = het - giu; buoc = max(int(np.ceil(o / max(n * 3 - 3, 6))), 1 if T >= .4 else 2); cd = ["tien", "trai", "tien", "phai"]
        for j, t in enumerate(range(0, o, buoc)): l = "dau" if j % 2 else "toan"; them(lay(l), l, t, cd[j % 4], 1.2 if l == "toan" else 1)
        them(lay("toan"), "toan", o, "lui", 1); P = dict(het=het, ten_cuoi=het - 4.5, toi_truoc_bung=True); cho = [(s[1] + .4, s[2] - .3), (s[2] + .3, -.6)]
    elif k == "lang":
        nc = max(round(D / 2.8), 3); ph = max(round(D / nc / T), 3); nc = max(min(nc, int((I["dur"] - b0 - .5) / (ph * T))), 2); vt = ["toan", "dau", "chi_tiet", "dau", "toan"]
        for j in range(nc): l = "toan" if j == 0 else vt[j % 5]; them(0 if j == 0 else lay(l), l, j * ph, ["tien", "trai", "tien", "phai"][j % 4], 1.3 if l != "dau" else 1, .7 if j else 0)
        P = dict(het=nc * ph, ten_cuoi=None); cho = [(j * ph + ph * .3, j * ph + ph * .92) for j in range(1, nc)]
    else:
        ph = max(round(2.0 / T), 3); nc = max(int((truoc + .5) / (ph * T)), 2); tru = {0} if n > 2 else ()
        for j in range(nc): l = "dau" if j % 3 == 0 else "chi_tiet"; them(lay(l, tru), l, -(nc - j) * ph, ["phai", "nang", "trai", "tien"][j % 4], .9, .5 if j else 0)
        het = max(round((D - nc * ph * T) / T), 8); them(0, "toan", 0, "lui", 1, lo_dan=True); P = dict(het=het, ten_cuoi=min(3, het / 3)); cho = [(q["tu"] + ph * .15, q["tu"] + ph * .9) for q in C[1:-1]] or [(C[0]["tu"] + ph * .5, C[0]["tu"] + ph * .95)]
    chu = [x.strip()[:60] for x in open(a.thoai, encoding="utf-8").read().splitlines() if x.strip()] if a.thoai else []
    if len(chu) > len(cho): print("Lưu ý: kiểu này chỉ đủ chỗ cho %d câu thoại, bỏ %d câu cuối." % (len(cho), len(chu) - len(cho)), flush=True)
    if len(chu) < len(cho) and k == "lang": cho = [cho[int(round(x))] for x in np.linspace(0, len(cho) - 1, len(chu) + 2)[1:-1]] if chu else []
    for q in C: q.pop("i")
    ten = (a.tieu_de.strip() or "MODEL"); import title_card as TC; a.nhat = a.nhat.strip() or TC.DICH.get(ten.upper(), "模型撮影")      # dau va cuoi clip cung 1 tieu de
    s0 = "".join(c if c.isalnum() else "_" for c in ten.upper()).strip("_")[:30]
    P.update(tieu_de=ten, tieu_de_nhat=a.nhat, tai_khoan=a.tk, ra=a.ra or "%s_phim_%s%s_%s" % (s0, k, "_3d" if a.ba_d else "", time.strftime("%H%M%S")), anh_sang=SANG[k], kieu_anh="3d" if a.ba_d else "tinh", nhac=m, bung=b0, canh=C, phu_de=[dict(chu=c, tu=x, den=y) for c, (x, y) in zip(chu, cho)])
    return P

def main():
    p = argparse.ArgumentParser(); p.add_argument("anh", nargs="+"); p.add_argument("--kieu", default="trailer", choices=list(SANG)); p.add_argument("--ba_d", action="store_true"); p.add_argument("--dai", type=float, default=12); p.add_argument("--nhap", action="store_true"); p.add_argument("--khung", default="")
    p.add_argument("--tu", type=float, default=-1)
    for x in ("tieu_de", "nhat", "tk", "thoai", "ra"): p.add_argument("--" + x, default="")
    p.add_argument("--nhac", default="ngau_nhien"); a = p.parse_args(); fs = [os.path.abspath(f) for f in A3.doc_ds(a.anh)]
    if len(fs) < 3: sys.exit("LOI: cần ít nhất 3 ảnh, nên từ 6 ảnh trở lên")
    print("Xem ảnh, tìm góc cận và chỗ nhạc bùng…", flush=True); P = lap(fs[:16], a); f = os.path.join(GOC, "_work", "plan_phan_mem_phim_%s_%d.json" % (time.strftime("%Y%m%d_%H%M%S"), os.getpid())); json.dump(P, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(subprocess.call([sys.executable, os.path.join(GOC, "_tools", "phim.py"), f] + (["--nhap"] if a.nhap else []) + (["--khung", a.khung] if a.khung else [])))
if __name__ == "__main__": main()
