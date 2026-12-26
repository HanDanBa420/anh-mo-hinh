# -*- coding: utf-8 -*-
"""Album bo suu tap (2026-12-25): moi mo hinh 1 thu muc 'bo suu tap/<ten>/' gom ban sao anh, video (lien ket cung, khong ton them cho) va _thong_tin.json.
Xoa/doi anh goc trong 'anh lam edit' khong anh huong album."""
import os, re, json, time, shutil, hashlib, threading, unicodedata
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); GOC = os.environ.get("BST_GOC") or os.path.join(ROOT, "bo suu tap"); VIDEO = os.path.join(ROOT, "ket qua", "video"); KHOA = threading.RLock()
ANH = (".jpg", ".jpeg", ".png", ".webp"); CLIP = (".mp4", ".mov", ".webm"); O = ("ten", "nhat", "loai", "hang", "tinh_trang", "ngay_mua", "gia", "phu_kien", "sao", "ky_nang", "the", "ghi")
td = lambda p: os.path.relpath(p, ROOT).replace("\\", "/")
def tm(i):
    p = os.path.join(GOC, os.path.basename(str(i or ""))); 
    if not i or os.path.basename(str(i)) != str(i) or str(i).startswith(".") or not os.path.isfile(os.path.join(p, "_thong_tin.json")): raise ValueError("Không thấy trang này trong bộ sưu tập")
    return p
def doc(p): return json.load(open(os.path.join(p, "_thong_tin.json"), encoding="utf-8"))
def ghi(p, d):
    t = os.path.join(p, "_thong_tin.json.tam")
    with open(t, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(t, os.path.join(p, "_thong_tin.json"))
def ngay_chup(p):
    try:
        from PIL import Image
        e = Image.open(p).getexif(); s = e.get_ifd(0x8769).get(36867) or e.get(306); return time.mktime(time.strptime(str(s)[:19], "%Y:%m:%d %H:%M:%S"))
    except Exception: return None
def trang(p, het=True):
    d = doc(p); fs = [f for f in os.listdir(p) if f.lower().endswith(ANH + CLIP) and not f.startswith((".", "_"))]; tt = {f: i for i, f in enumerate(d.get("thu_tu", []))}; fs.sort(key=lambda f: (tt.get(f, 1e9), f))
    a = [f for f in fs if f.lower().endswith(ANH)]; v = [f for f in fs if f.lower().endswith(CLIP)]; bia = d.get("bia") if d.get("bia") in a else (a[0] if a else None); st = lambda f: os.stat(os.path.join(p, f))
    r = {k: d.get(k, "") for k in O}; r.update(id=os.path.basename(p), tao=d.get("tao", 0), so_anh=len(a), so_video=len(v), bia=td(os.path.join(p, bia)) if bia else None, bia_v="%d" % st(bia).st_size if bia else "", tu=d.get("chup_tu"), den=d.get("chup_den"), the_bai=td(os.path.join(p, "_the.png")) if os.path.isfile(os.path.join(p, "_the.png")) else None, the_v="%d" % os.path.getmtime(os.path.join(p, "_the.png")) if os.path.isfile(os.path.join(p, "_the.png")) else "")
    if het: r.update(anh=[{"f": f, "p": td(os.path.join(p, f)), "v": "%d" % st(f).st_size} for f in a], video=[{"f": f, "p": td(os.path.join(p, f))} for f in v])
    return r
def ds():
    r = []
    for f in os.listdir(GOC) if os.path.isdir(GOC) else []:
        p = os.path.join(GOC, f)
        if os.path.isfile(os.path.join(p, "_thong_tin.json")):
            try: r.append(trang(p, False))
            except Exception: pass
    return sorted(r, key=lambda x: -x["tao"])
def goi_y(ten):
    """video da dung co ten bat dau bang ten mo hinh (TACTICAL MAID -> TACTICAL_MAID_20s...)"""
    k = re.sub(r"[^A-Z0-9]+", "_", unicodedata.normalize("NFKD", ten.upper()).encode("ascii", "ignore").decode()).strip("_")
    if len(k) < 2 or not os.path.isdir(VIDEO): return []
    L = [f for f in os.listdir(VIDEO) if f.lower().endswith(".mp4") and re.match(re.escape(k) + r"(_|\.)", f, re.I) and not re.search(r"_(khong_nhac|nhe|NHAP)\.mp4$", f) and not re.match(r"(DEMO|TEST)_", f)]
    return [{"p": td(os.path.join(VIDEO, f)), "f": f, "bia": td(os.path.join(VIDEO, f[:-4] + "_bia.jpg")) if os.path.isfile(os.path.join(VIDEO, f[:-4] + "_bia.jpg")) else None} for f in sorted(L, key=lambda f: -os.path.getmtime(os.path.join(VIDEO, f)))]
def khung_net(p, vs, so=4):
    """khong con anh goc: lay vai khung net nhat, khac nhau trong video (bo doan tieu de va doan ket toi)"""
    import cv2; L = []
    for v in vs[:3]:
        c = cv2.VideoCapture(v); n = int(c.get(7)); f = c.get(5) or 30
        for k in range(18):
            c.set(1, int(min(4 * f, n * .3) + (n * .86 - min(4 * f, n * .3)) * k / 17)); ok, im = c.read()
            if ok: g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (270, 480)); L.append((float(cv2.Laplacian(g, cv2.CV_32F).var()) * (1 if g.mean() > 40 else .1), cv2.resize(g, (16, 28)).astype("f4"), im))
        c.release()
        if len(L) >= 12: break
    ra = []
    for d, h, im in sorted(L, key=lambda x: -x[0]):
        if all(abs(h - q).mean() > 18 for q, _ in ra): ra.append((h, im))
        if len(ra) == so: break
    d = doc(p)
    for i, (_, im) in enumerate(ra): f = "tu_video_%d.jpg" % (i + 1); cv2.imencode(".jpg", im, [1, 93])[1].tofile(os.path.join(p, f)); d.setdefault("thu_tu", []).append(f)
    ghi(p, d)
def quet():
    """de xuat trang tu cac ke hoach dung video cu: gom theo tieu de, lay anh con dung (chua bi thay sau khi dung) + video ban that. Bo ten chung chung va anh mau cua nguoi khac."""
    import glob; BO = {"MY GUNPLA", "GUNPLA", "GUNDAM", "MAID", "SHOWCASE", "MANGA", "MY COLLECTION", "CLIP", "VIDEO"}; co = {x["ten"].strip().upper() for x in ds()}; G = {}
    for f in glob.glob(os.path.join(ROOT, "_work", "plan_*.json")) + glob.glob(os.path.join(ROOT, "_work", "plan_phan_mem_*.json")):
        try: d = json.load(open(f, encoding="utf-8")); t = re.sub(r"\s+", " ", str(d.get("tieu_de") or "")).strip().upper()
        except Exception: continue
        if not t or t in BO or t in co or re.search(r"\b(DEMO|TEST|THU|READY)\b", t) or not isinstance(d.get("anh"), list): continue
        g = G.setdefault(t, {"ten": t, "nhat": "", "anh": {}, "video": {}}); g["nhat"] = g["nhat"] or str(d.get("tieu_de_nhat") or ""); m = os.path.getmtime(f); tm_ = os.path.abspath(os.path.join(ROOT, str(d.get("thu_muc") or "")))
        for a in d["anh"]:
            p = os.path.abspath(os.path.join(tm_, str(a.get("file") if isinstance(a, dict) else a)))
            if not p.startswith(ROOT + os.sep) or p.startswith(os.path.join(ROOT, "mau")) or not p.lower().endswith(ANH) or not os.path.isfile(p) or os.path.getmtime(p) > m + 60: continue
            g["anh"][td(p)] = 1
        v = os.path.join(VIDEO, os.path.basename(str(d.get("ra") or "").replace("\\", "/")))      # video dat ten khac tieu de van nhan ra qua ke hoach
        if v.lower().endswith(".mp4") and os.path.isfile(v) and not re.search(r"_(thu|demo)(_|\.)|NHAP|^(DEMO|TEST|MAU)_", os.path.basename(v), re.I): b = v[:-4] + "_bia.jpg"; g["video"][td(v)] = {"p": td(v), "f": os.path.basename(v), "bia": td(b) if os.path.isfile(b) else None}
    for g in G.values():
        for v in goi_y(g["ten"]):
            if not re.search(r"_(thu|demo)(_|\.)", v["f"], re.I): g["video"][v["p"]] = v
    da = {p for g in G.values() for p in g["video"]}                    # video con lai: doan ten tu ten file (DYNAMES_20s_v6 -> DYNAMES)
    for f in sorted(os.listdir(VIDEO), key=lambda f: -os.path.getmtime(os.path.join(VIDEO, f))) if os.path.isdir(VIDEO) else []:
        q = td(os.path.join(VIDEO, f)); m = re.match(r"(.+?)_(\d+s|kieu|nhac|v\d|dem|edit|\d{4,})", f)
        if not f.lower().endswith(".mp4") or q in da or not m or re.search(r"_(khong_nhac|nhe|NHAP|khong_tieng)\.mp4$|_(thu|demo)(_|\.)|^(DEMO|TEST|MAU|CS2|CLIP|THU|SO)_", f, re.I): continue
        t = m[1].replace("_", " ").upper(); d = next((x for x in G if x.startswith(t + " ") or x == t), t)
        if t in BO or d in co or (d == t and t not in G and len(t) < 5): continue
        b = q[:-4] + "_bia.jpg"; G.setdefault(d, {"ten": d, "nhat": "", "anh": {}, "video": {}})["video"].setdefault(q, {"p": q, "f": f, "bia": b if os.path.isfile(os.path.join(ROOT, b)) else None})
    dai = sorted(G, key=len, reverse=True)
    for t in dai:                                                      # ten dai hon (CRIMSON BLADE MAID) giu video cua no, ten ngan khong lay lai
        k = re.sub(r"[^A-Z0-9]+", "_", t)
        for u in dai:
            if u != t and re.sub(r"[^A-Z0-9]+", "_", u).startswith(k + "_"): [G[t]["video"].pop(p, None) for p in list(G[u]["video"])]
    r = [dict(ten=g["ten"], nhat=g["nhat"], anh=list(g["anh"])[:24], video=[v for v in sorted(g["video"].values(), key=lambda v: -os.path.getmtime(os.path.join(ROOT, v["p"])))[:6]], so_video=len(g["video"])) for g in G.values()]; return sorted([x for x in r if x["anh"] or x["video"]], key=lambda x: -(x["so_video"] * 2 + len(x["anh"])))
def them(p, tep):
    d = doc(p); co = {(os.path.getsize(os.path.join(p, f)), f): 1 for f in os.listdir(p)}; bam = lambda x: hashlib.sha256(open(x, "rb").read()).digest(); moi = 0
    for t in tep:
        g = os.path.abspath(os.path.join(ROOT, t))
        if os.path.commonpath([g, ROOT]) != ROOT or not os.path.isfile(g) or not g.lower().endswith(ANH + CLIP): continue
        n = os.path.getsize(g); trung = [f for (s, f) in co if s == n and f != "_the.png" and f.lower().endswith(ANH + CLIP)]
        if any(os.path.samefile(g, os.path.join(p, f)) or bam(g) == bam(os.path.join(p, f)) for f in trung): continue
        st, e = os.path.splitext(os.path.basename(g)); st = st.lstrip("._")[:80] or "anh"; ra = os.path.join(p, st + e); i = 2
        while os.path.exists(ra): ra = os.path.join(p, "%s_%d%s" % (st, i, e)); i += 1
        if e.lower() in CLIP:
            try: os.link(g, ra)
            except OSError: shutil.copy2(g, ra)
        else: shutil.copy2(g, ra)
        moi += 1; co[(n, os.path.basename(ra))] = 1; d.setdefault("thu_tu", []).append(os.path.basename(ra)); c = ngay_chup(ra) if e.lower() not in CLIP else None
        if c: d["chup_tu"] = min(d.get("chup_tu") or c, c); d["chup_den"] = max(d.get("chup_den") or c, c)
    ghi(p, d); return moi
def lenh(d, thung_rac):
    v = d.get("viec")
    with KHOA:
        if v == "luu":
            x = {k: unicodedata.normalize("NFC", str(d.get(k) or "")).strip()[:4000 if k in ("the", "ghi") else 80] for k in O}
            if not x["ten"]: raise ValueError("Điền tên mô hình trước đã")
            if d.get("id"): p = tm(d["id"]); y = doc(p); y.update(x)
            else:
                st = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", x["ten"]).strip(" .")[:60] or "mo hinh"; p = os.path.join(GOC, st); i = 2
                if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", st): p += "_"
                while os.path.exists(p): p = os.path.join(GOC, "%s %d" % (st, i)); i += 1
                os.makedirs(p); y = dict(x, tao=time.time(), thu_tu=[])
            ghi(p, y); return trang(p)
        if v == "them": p = tm(d.get("id")); n = them(p, d.get("tep") or []); return dict(trang(p), moi=n)
        if v == "tao_nhieu":                                          # tu de xuat: cung ten thi vao chung 1 trang
            n = 0
            for x in (d.get("ds") or [])[:60]:
                t = unicodedata.normalize("NFC", str(x.get("ten") or "")).strip()[:80]
                if not t: continue
                c = next((y for y in ds() if y["ten"].strip().upper() == t.upper()), None) or lenh({"viec": "luu", "ten": t, "nhat": x.get("nhat"), "tinh_trang": "xong"}, thung_rac); p = tm(c["id"]); them(p, x.get("tep") or []); n += 1; q = trang(p, False)
                if not q["bia"]:                                       # khong con anh goc: lay anh bia video lam bia trang
                    khung_net(p, [os.path.join(p, y["f"]) for y in trang(p)["video"]])
            return {"so": n}
        if v == "bia": p = tm(d.get("id")); y = doc(p); y["bia"] = os.path.basename(d.get("f", "")); ghi(p, y); return trang(p)
        if v == "bo":
            p = tm(d.get("id")); f = os.path.join(p, os.path.basename(d.get("f", "")))
            if not f.lower().endswith(ANH + CLIP) or not os.path.isfile(f): raise ValueError("Không thấy tệp")
            thung_rac([f]); return trang(p)
        if v == "xoa": thung_rac([tm(d.get("id"))]); return {"ok": True}
    raise ValueError("không có việc này")
